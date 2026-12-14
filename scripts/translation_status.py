# -*- coding: utf-8 -*-
"""按实际匹配键检查译制层。"""

import argparse
import json
from typing import NamedTuple

from lib.translations import ifab_block, faq_pair, hns_incident, has_text
from lib.paths import (
    CONMEBOL_JSON,
    CONMEBOL_ZH_JSON,
    HNS_JSON,
    HNS_ZH_JSON,
    IFAB_JSON,
    IFAB_ZH_JSON,
    RFEF_JSON,
    RFEF_ZH_JSON,
    UEFA_JSON,
    UEFA_ZH_JSON,
    WEEKLY_JSON,
    WEEKLY_ZH_JSON,
)


def _read(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


class Row(NamedTuple):
    layer: str
    what: str
    total: int
    missing: list


def coverage():
    def check(layer, what, pairs):
        pairs = list(pairs)
        return Row(layer, what, len(pairs), sorted(str(k) for k, ok in pairs if not ok))

    uefa, uzh = _read(UEFA_JSON), _read(UEFA_ZH_JSON)
    yield check(
        "uefa-zh",
        "判例标题",
        (
            (
                it["id"],
                has_text((uzh.get("items", {}).get(it["id"]) or {}).get("title")),
            )
            for g in uefa["groups"]
            for it in g["items"]
        ),
    )
    rfef, rzh = _read(RFEF_JSON), _read(RFEF_ZH_JSON)
    yield check(
        "rfef-zh",
        "判例情形",
        (
            (
                it["id"],
                has_text((rzh.get("items", {}).get(it["id"]) or {}).get("situation")),
            )
            for s in rfef["sections"]
            for g in s["groups"]
            for it in g["items"]
            if it.get("situation_es")
        ),
    )
    con, czh = _read(CONMEBOL_JSON), _read(CONMEBOL_ZH_JSON)
    yield check(
        "conmebol-zh",
        "情境描述",
        (
            (
                c["url"],
                has_text((czh.get("cases", {}).get(c["url"]) or {}).get("situation")),
            )
            for c in con["cases"]
            if c.get("situacion_es")
        ),
    )
    weekly, wzh = _read(WEEKLY_JSON), _read(WEEKLY_ZH_JSON)
    yield check(
        "weekly-zh",
        "期目译注",
        (
            (e["id"], has_text((wzh.get("items", {}).get(e["id"]) or {}).get("note")))
            for e in weekly["episodes"]
        ),
    )
    yield check(
        "weekly-zh",
        "节目简介",
        (
            (key, has_text((wzh.get("shows", {}).get(key) or {}).get("intro")))
            for key in weekly["shows"]
        ),
    )
    ifab, izh = _read(IFAB_JSON), _read(IFAB_ZH_JSON)
    yield check(
        "ifab-zh", "FAQ 问答", ((q["id"], faq_pair(izh, q["id"])) for q in ifab["faq"])
    )
    for group, label in (("sections", "VAR 协议"), ("extras", "配套材料")):
        pairs = []
        for doc in ifab[group]:
            key = doc["id"]
            zh = (izh.get(group) or {}).get(key) or {}
            pairs.append((key, has_text(zh.get("h"))))
            for block in doc.get("blocks", []):
                translated = ifab_block(block, zh)
                pairs.append(
                    (
                        f"{key}/{block.get('h') or '_head'}",
                        (not block.get("h") or translated.heading)
                        and (not block["items"] or translated.items),
                    )
                )
            for q in doc.get("faq", []):
                pairs.append((f"{key}/{q['id']}", faq_pair(zh, q["id"])))
        yield check("ifab-zh", label, pairs)
    hns, hzh = _read(HNS_JSON), _read(HNS_ZH_JSON)
    yield check(
        "hns-zh",
        "判例正文",
        (
            (
                f"{r['id']}-{i['no']}",
                hns_incident((hzh.get("rounds") or {}).get(str(r["id"])) or {}, i),
            )
            for r in hns["rounds"]
            for i in r["incidents"]
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true", help="列出全部缺失键")
    parser.add_argument("--check", action="store_true", help="缺译时以非零状态退出")
    args = parser.parse_args()
    missing = 0
    for layer, what, total, keys in coverage():
        missing += len(keys)
        done = total - len(keys)
        pct = f"{done / total:.0%}" if total else "-"
        print(
            f"{layer:<14} {what:<8} {done}/{total} {pct}"
            + (" ← 有缺口" if keys else "")
        )
        if args.verbose:
            for key in keys:
                print(f"    缺失: {key}")
    if not missing:
        print("全部译文层覆盖完整")
    return int(args.check and bool(missing))


if __name__ == "__main__":
    raise SystemExit(main())
