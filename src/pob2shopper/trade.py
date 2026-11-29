from __future__ import annotations

import base64
import gzip
import html
import json
from urllib.parse import quote

from .pob import PobItem


CN_LEAGUE = "周年庆巅峰挑战"
CN_TRADE_BASE = (
    "https://poe.game.qq.com/trade2/search/poe2/"
    + quote(CN_LEAGUE)
    + "/"
)

CATEGORY_BY_BASE = {
    "Obliterator Bow": "weapon.bow",
    "Twin Bow": "weapon.bow",
    "Primed Quiver": "armour.quiver",
    "Imperial Greathelm": "armour.helmet",
    "Sleek Jacket": "armour.chest",
    "Sirenscale Gloves": "armour.gloves",
    "Runeforged Apostle Leggings": "armour.boots",
    "Heavy Belt": "accessory.belt",
    "Solar Amulet": "accessory.amulet",
    "Prismatic Ring": "accessory.ring",
    "Gold Ring": "accessory.ring",
    "Emerald": "jewel",
    "Sapphire": "jewel",
    "Diamond": "jewel",
}


def encode_trade_query(query: dict) -> str:
    payload = json.dumps(query, ensure_ascii=False, separators=(",", ":")).encode()
    token = base64.urlsafe_b64encode(gzip.compress(payload, mtime=0)).decode().rstrip("=")
    return CN_TRADE_BASE + token


def query_for_item(item: PobItem) -> dict:
    rarity = item.rarity.lower()
    query: dict = {
        "status": {"option": "any"},
        "filters": {
            "type_filters": {
                "filters": {
                    "rarity": {"option": "unique" if rarity == "unique" else "rare"},
                }
            }
        },
    }
    if rarity == "unique":
        query["name"] = item.name
        query["type"] = item.base
    else:
        query["type"] = item.base

    category = CATEGORY_BY_BASE.get(item.base)
    if category:
        query["filters"]["type_filters"]["filters"]["category"] = {"option": category}
    return query


def fallback_search_url(item: PobItem) -> str:
    return encode_trade_query(query_for_item(item))


def compact_item(item: PobItem) -> dict:
    return {
        "slot": item.slot,
        "name": item.name,
        "base": item.base,
        "rarity": item.rarity,
        "item_level": item.item_level,
        "corrupted": item.corrupted,
        "search_url": fallback_search_url(item),
        "verified": False,
    }


def safe_text(value: object) -> str:
    return html.escape(str(value), quote=True)

