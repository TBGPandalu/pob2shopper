from __future__ import annotations

import base64
import hashlib
import re
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


USER_AGENT = "pob2shopper/0.1 (local deterministic build analyzer)"
POBBIN_ID_RE = re.compile(r"(?:https?://(?:www\.)?pobb\.in/)?([A-Za-z0-9_-]{4,})/?$")
MAX_POB_BYTES = 12 * 1024 * 1024
META_PREFIXES = (
    "Rarity:",
    "Unique ID:",
    "Item Level:",
    "Quality:",
    "Sockets:",
    "Rune:",
    "LevelReq:",
    "Radius:",
    "Limited to:",
    "Implicits:",
    "Armour:",
    "Evasion:",
    "Energy Shield:",
    "Ward:",
    "Block:",
    "Spirit:",
    "Charm Slots:",
    "Charges:",
    "Selected Variant:",
    "Has Alt Variant",
    "Variant:",
    "League:",
    "Source:",
)


class PobInputError(ValueError):
    pass


@dataclass(slots=True)
class PobItem:
    item_id: str
    slot: str
    rarity: str
    name: str
    base: str
    item_level: int | None
    quality: int | None
    corrupted: bool
    stat_lines: list[str]
    raw_text: str

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("raw_text")
        return data


@dataclass(slots=True)
class PobBuild:
    source_id: str | None
    source_url: str
    fingerprint: str
    game: str
    class_name: str
    ascendancy: str | None
    level: int
    main_skill: str | None
    stats: dict[str, float]
    items: list[PobItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "source_url": self.source_url,
            "fingerprint": self.fingerprint,
            "game": self.game,
            "class_name": self.class_name,
            "ascendancy": self.ascendancy,
            "level": self.level,
            "main_skill": self.main_skill,
            "stats": self.stats,
            "items": [item.as_dict() for item in self.items],
            "warnings": self.warnings,
        }


def _read_bytes(url: str, timeout: float = 20.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def pobbin_id(source: str) -> str | None:
    clean = source.strip()
    if not clean.startswith(("http://", "https://")):
        return None
    parsed = urlparse(clean)
    if parsed.hostname not in {"pobb.in", "www.pobb.in"}:
        return None
    match = POBBIN_ID_RE.match(clean)
    return match.group(1) if match else None


def load_source_text(source: str, *, timeout: float = 20.0) -> tuple[str, str | None]:
    clean = source.strip()
    if not clean:
        raise PobInputError("POB input is empty")

    candidate_path = Path(clean)
    if "\n" not in clean and len(clean) < 512 and candidate_path.is_file():
        if candidate_path.suffix.lower() not in {".xml", ".txt"}:
            raise PobInputError("Local POB files must use .xml or .txt")
        if candidate_path.stat().st_size > MAX_POB_BYTES:
            raise PobInputError("POB file is too large")
        return candidate_path.read_text(encoding="utf-8"), candidate_path.name

    share_id = pobbin_id(clean)
    if share_id:
        raw_url = f"https://pobb.in/{share_id}/raw"
        return _read_bytes(raw_url, timeout=timeout).decode("utf-8").strip(), share_id

    if clean.startswith(("http://", "https://")):
        raise PobInputError("Only pobb.in share URLs are supported")

    return clean, None


def decode_build_payload(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        raise PobInputError("POB payload is empty")
    if len(stripped.encode("utf-8")) > MAX_POB_BYTES:
        raise PobInputError("POB payload is too large")
    if stripped.startswith("<") or "<PathOfBuilding" in stripped[:500]:
        return stripped

    compact = re.sub(r"\s+", "", stripped)
    padded = compact + "=" * ((4 - len(compact) % 4) % 4)
    try:
        compressed = base64.urlsafe_b64decode(padded)
    except Exception as exc:
        raise PobInputError(f"Invalid POB base64 payload: {exc}") from exc

    try:
        return zlib.decompress(compressed, zlib.MAX_WBITS | 32).decode("utf-8")
    except (zlib.error, UnicodeDecodeError) as exc:
        raise PobInputError(f"Invalid compressed POB payload: {exc}") from exc


def _int_or_none(value: str | None) -> int | None:
    if value is None:
        return None
    match = re.search(r"\d+", value)
    return int(match.group(0)) if match else None


def parse_item_text(raw_text: str, *, item_id: str, slot: str) -> PobItem:
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    rarity = "NORMAL"
    if lines and lines[0].upper().startswith("RARITY:"):
        rarity = lines[0].split(":", 1)[1].strip().upper()
        lines = lines[1:]

    content_lines = [
        line
        for line in lines
        if not any(line.startswith(prefix) for prefix in META_PREFIXES)
    ]
    name = content_lines[0] if content_lines else "Unknown"
    base = content_lines[1] if len(content_lines) > 1 else name

    item_level = None
    quality = None
    corrupted = any(line.upper() == "CORRUPTED" or line.upper() == "TWICE CORRUPTED" for line in lines)
    for line in lines:
        if line.startswith("Item Level:"):
            item_level = _int_or_none(line)
        elif line.startswith("Quality:"):
            quality = _int_or_none(line)

    stat_lines = [
        line
        for line in content_lines[2:]
        if line.upper() not in {"CORRUPTED", "TWICE CORRUPTED"}
    ]
    return PobItem(
        item_id=item_id,
        slot=slot,
        rarity=rarity,
        name=name,
        base=base,
        item_level=item_level,
        quality=quality,
        corrupted=corrupted,
        stat_lines=stat_lines,
        raw_text=raw_text,
    )


def _item_slots(root: ET.Element) -> dict[str, str]:
    slots: dict[str, str] = {}
    items = root.find("Items")
    if items is None:
        return slots
    for slot in items.findall("Slot"):
        item_id = slot.get("itemId")
        name = slot.get("name")
        if item_id and item_id != "0" and name:
            slots[item_id] = name

    tree = root.find("Tree")
    if tree is not None:
        for spec in tree.findall("Spec"):
            sockets = spec.find("Sockets")
            if sockets is not None:
                for socket in sockets.findall("Socket"):
                    item_id = socket.get("itemId")
                    node_id = socket.get("nodeId")
                    if item_id and node_id:
                        slots[item_id] = f"Jewel socket {node_id}"
    return slots


def parse_build_xml(
    xml_text: str,
    *,
    source_url: str = "",
    source_id: str | None = None,
) -> PobBuild:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise PobInputError(f"Invalid POB XML: {exc}") from exc

    build = root.find("Build")
    if build is None:
        raise PobInputError("POB XML has no Build node")

    stats: dict[str, float] = {}
    for row in build.findall("PlayerStat"):
        key = row.get("stat")
        value = row.get("value")
        if not key or value is None:
            continue
        try:
            stats[key] = float(value)
        except ValueError:
            continue

    skills = root.find("Skills")
    main_skill: str | None = None
    main_group = build.get("mainSocketGroup")
    if skills is not None:
        skill_set = skills.find("SkillSet")
        groups = skill_set.findall("Skill") if skill_set is not None else []
        selected = None
        if main_group and main_group.isdigit() and 1 <= int(main_group) <= len(groups):
            selected = groups[int(main_group) - 1]
        elif groups:
            selected = groups[0]
        if selected is not None:
            gem = selected.find("Gem")
            if gem is not None:
                main_skill = gem.get("nameSpec")

    slot_map = _item_slots(root)
    parsed_items: list[PobItem] = []
    items = root.find("Items")
    if items is not None:
        for item in items.findall("Item"):
            item_id = item.get("id") or ""
            raw_text = item.text or ""
            if not raw_text.strip():
                continue
            slot = slot_map.get(item_id, f"Unassigned {item_id}")
            parsed_items.append(parse_item_text(raw_text, item_id=item_id, slot=slot))

    fingerprint = hashlib.sha256(xml_text.encode("utf-8")).hexdigest()
    return PobBuild(
        source_id=source_id,
        source_url=source_url,
        fingerprint=fingerprint,
        game="poe2",
        class_name=build.get("className") or "Unknown",
        ascendancy=build.get("ascendClassName"),
        level=int(build.get("level") or 0),
        main_skill=main_skill,
        stats=stats,
        items=parsed_items,
    )


def parse_pob(source: str, *, timeout: float = 20.0) -> PobBuild:
    text, source_id = load_source_text(source, timeout=timeout)
    xml_text = decode_build_payload(text)
    return parse_build_xml(xml_text, source_url=source, source_id=source_id)

