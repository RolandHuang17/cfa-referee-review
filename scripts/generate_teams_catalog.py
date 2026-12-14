# -*- coding: utf-8 -*-
"""根据赛季判例和人工登记重建正式队伍目录。"""

import json
import re

from lib.atomic_json import write_text
from lib.crest_catalog import verified_paths, validate_catalog
from lib.issue_sources import SEASONS
from lib.paths import CRESTS_JSON, CREST_OVERRIDES_JSON, DATA, TEAMS_JSON
from lib.team_names import normalize_name, PARENT


def build_catalog():
    overrides = json.loads(CREST_OVERRIDES_JSON.read_text(encoding="utf-8"))
    teams = {}
    for season in reversed(SEASONS):
        data = json.loads((DATA / f"cases-{season}.json").read_text(encoding="utf-8"))
        for case in data["cases"]:
            for raw in (case.get("home"), case.get("away")):
                if not raw:
                    continue
                name = normalize_name(raw)
                teams.setdefault(name, {"aliases": []})["aliases"].append(raw)

    unknown = overrides.keys() - teams.keys()
    if unknown:
        raise ValueError(f"未登记的标准队名: {sorted(unknown)}")
    palette = [
        ("#0b4c8c", "#e9f2fb"),
        ("#9c2f2f", "#fbe9e7"),
        ("#176b4d", "#e7f5ee"),
        ("#7b4b9a", "#f3eafa"),
        ("#a56816", "#fff3dc"),
        ("#315b86", "#e8f0f8"),
    ]
    result = {}
    for index, name in enumerate(sorted(teams)):
        aliases = sorted(set(teams[name]["aliases"]) - {name})
        initials = re.sub(r"(俱乐部|足球俱乐部|队|女足)$", "", name)[:2] or name[:2]
        fg, bg = palette[index % len(palette)]
        ov = overrides.get(name, {})
        status = ov.get("status", "fallback")
        if status == "fallback":
            ov = {}
        result[f"team-{index + 1:03d}"] = {
            "name": name,
            "aliases": aliases,
            "slug": f"team-{index + 1:03d}",
            "path": ov.get("path"),
            "source_url": ov.get("source_url", ""),
            "source_type": ov.get("source_type", ""),
            "status": status,
            "initials": initials,
            "fg": fg,
            "bg": bg,
            "parent": PARENT.get(name),
        }
    problems = validate_catalog(result)
    if problems:
        raise ValueError("\n".join(problems))
    return {
        "version": 1,
        "generated_from": [
            *(f"cases-{season}.json" for season in reversed(SEASONS)),
            "crest_overrides.json",
        ],
        "teams": result,
    }


def main():
    payload = build_catalog()
    compat = verified_paths(payload["teams"])
    write_text(TEAMS_JSON, json.dumps(payload, ensure_ascii=False, indent=2))
    write_text(CRESTS_JSON, json.dumps(compat, ensure_ascii=False, indent=1))
    print(f"生成队伍目录: {len(payload['teams'])} 队，已核验 {len(compat)} 支")


if __name__ == "__main__":
    main()
