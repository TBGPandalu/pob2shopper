from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .cache import JsonCache
from .plans import default_data_dir, load_manifests
from .pob import PobBuild, PobInputError, parse_pob
from .trade import compact_item


class ShoppingPipeline:
    def __init__(
        self,
        *,
        data_dir: Path | None = None,
        cache_path: Path | None = None,
    ) -> None:
        self.data_dir = data_dir or default_data_dir()
        self.cache = JsonCache(cache_path or self.data_dir / "cache.sqlite3")
        self.manifests = load_manifests(self.data_dir)

    @staticmethod
    def _cache_key(source: str) -> str:
        return hashlib.sha256(source.strip().lower().encode("utf-8")).hexdigest()

    def _build_summary(self, build: PobBuild) -> dict[str, Any]:
        stats = build.stats
        movement_mod = stats.get(
            "EffectiveMovementSpeedMod",
            stats.get("MovementSpeedMod", 0),
        )
        movement_pct = (movement_mod - 1) * 100 if movement_mod > 1 else movement_mod * 100
        return {
            "class_name": build.class_name,
            "ascendancy": build.ascendancy,
            "level": build.level,
            "main_skill": build.main_skill,
            "combined_dps": round(stats.get("CombinedDPS", 0), 2),
            "total_dps": round(stats.get("TotalDPS", 0), 2),
            "crit_chance": round(stats.get("CritChance", 0), 2),
            "crit_multiplier": round(stats.get("CritMultiplier", 0) * 100, 2),
            "attack_rate": round(stats.get("Speed", 0), 4),
            "ehp": round(stats.get("TotalEHP", 0), 2),
            "item_rarity": round(stats.get("ItemRarity", 0), 2),
            "movement_speed": round(movement_pct, 2),
        }

    def _manifest_response(
        self,
        build: PobBuild,
        manifest: dict[str, Any],
        *,
        cache_hit: bool = False,
    ) -> dict[str, Any]:
        response = dict(manifest)
        response["build"] = {
            **self._build_summary(build),
            **manifest.get("verified_stats", {}),
        }
        response["pob"] = {
            "source": manifest.get("source"),
            "source_id": build.source_id,
            "fingerprint": build.fingerprint,
        }
        response["cache_hit"] = cache_hit
        response["llm_tokens"] = 0
        response["pipeline"] = [
            "POB link resolved",
            "POB XML decoded",
            "Items and stats normalized",
            "Verified procurement manifest matched",
            "Cached exact listing links returned",
        ]
        return response

    def _generic_response(self, build: PobBuild) -> dict[str, Any]:
        equipped = []
        for item in build.items:
            if item.slot.startswith(("Weapon 1 Swap", "Weapon 2 Swap", "Arm Ring", "Leg Ring")):
                continue
            equipped.append(compact_item(item))

        response = {
            "pob_id": build.source_id,
            "source": build.source_url,
            "title": "Generic POB procurement scan",
            "status": "fallback",
            "confidence": "low",
            "verified_at": None,
            "build": self._build_summary(build),
            "groups": [
                {
                    "id": "parsed-items",
                    "title": "POB 已装备物品",
                    "items": equipped,
                }
            ],
            "totals": [],
            "notes": [
                "This build has no verified procurement manifest yet.",
                "Search links use item name/base/category only and must be reviewed before purchase.",
                "Add a curated manifest to turn this build into a zero-token verified result.",
            ],
            "cache_hit": False,
            "llm_tokens": 0,
            "pipeline": [
                "POB link resolved",
                "POB XML decoded",
                "Items and stats normalized without an LLM",
                "Fallback trade searches generated",
            ],
        }
        return response

    def analyze(self, source: str, *, use_cache: bool = True) -> dict[str, Any]:
        cache_key = self._cache_key(source)
        if use_cache:
            cached = self.cache.get(cache_key)
            if cached is not None:
                return cached

        try:
            build = parse_pob(source)
        except Exception as exc:
            raise PobInputError(str(exc)) from exc

        manifest = self.manifests.get(build.source_id or "")
        if manifest is None:
            response = self._generic_response(build)
        else:
            response = self._manifest_response(build, manifest)

        self.cache.put(cache_key, response, ttl_seconds=900)
        return response

    def analyze_fixture(
        self,
        source: str,
        xml_path: Path,
        *,
        source_id: str | None = None,
        use_cache: bool = False,
    ) -> dict[str, Any]:
        from .pob import decode_build_payload, parse_build_xml

        xml = decode_build_payload(xml_path.read_text(encoding="utf-8"))
        build = parse_build_xml(xml, source_url=source, source_id=source_id)
        manifest = self.manifests.get(build.source_id or "")
        if manifest is None:
            return self._generic_response(build)
        return self._manifest_response(build, manifest, cache_hit=use_cache)

