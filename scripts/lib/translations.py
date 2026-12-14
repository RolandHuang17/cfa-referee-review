"""IFAB、HNS 正文对齐，由阅读页、索引和校验共用。"""

from typing import NamedTuple


def has_text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def text_or(value, fallback: str = "") -> str:
    return value if has_text(value) else fallback


def aligned_items(source: list, translated) -> list:
    if not isinstance(translated, list) or len(translated) != len(source):
        return []
    for orig, zh in zip(source, translated):
        if (
            not isinstance(zh, dict)
            or not has_text(zh.get("t"))
            or zh.get("k") != orig.get("k")
        ):
            return []
    return translated


class Block(NamedTuple):
    heading: str
    items: list


def ifab_block(block: dict, translation: dict) -> Block:
    key = block.get("h") or "_head"
    raw = (translation.get("blocks") or {}).get(key)
    if block.get("h"):
        if not isinstance(raw, dict) or not has_text(raw.get("h")):
            return Block("", [])
        heading, items = raw["h"], raw.get("items")
    else:
        heading, items = "", raw
    aligned = aligned_items(block.get("items", []), items)
    return Block(heading if aligned else "", aligned)


def faq_pair(translation: dict, key: str) -> dict:
    pair = (translation.get("faq") or {}).get(key)
    if isinstance(pair, dict) and all(has_text(pair.get(k)) for k in ("q", "a")):
        return pair
    return {}


def hns_incident(translation: dict, incident: dict) -> dict:
    entry = (translation.get("incidents") or {}).get(str(incident["no"])) or {}
    if not isinstance(entry, dict) or not aligned_items(
        incident["paras"], entry.get("paras")
    ):
        return {}
    return entry
