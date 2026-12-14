"""把各季复核结果映射到比赛和受损队。"""

import json
import re
from typing import Union

from lib.atomic_json import write_json
from lib.paths import DATA
from lib.team_names import normalize_name

SCOPE = ("中超联赛", "中甲联赛", "中乙联赛", "中国足协杯")
GOAL_DELTA = {"denied_goal": (1, 0), "opp_goal_should_disallow": (0, -1)}
SWING = {kind: sum(delta) for kind, delta in GOAL_DELTA.items()}
ALL_LABELS = {
    "denied_goal": "漏判进球（应有效）",
    "opp_goal_should_disallow": "对方进球应无效",
    "missed_penalty": "漏判点球（机会）",
    "wrong_penalty_against": "错判点球",
    "missed_red_opponent": "漏判对方红牌",
    "wrong_red_self": "错判本队红牌",
    "missed_yellow_opponent": "漏判对方黄牌",
    "wrong_yellow_self": "错判本队黄牌",
    "wrong_foul_called_self": "错判犯规",
    "missed_foul_called": "漏判犯规",
    "wrong_offside_self": "误判越位",
}
LABELS = {k: v for k, v in ALL_LABELS.items() if k != "missed_foul_called"}


def round_number(text: str) -> Union[int, str]:
    m = re.search(
        r"第(\d+|[一二三四五六七八九]?十[一二三四五六七八九]?|[一二三四五六七八九])轮",
        text,
    )
    if not m:
        return text or 0
    r = m[1]
    if r.isdigit():
        return int(r)
    digits = "零一二三四五六七八九"
    if "十" not in r:
        return digits.index(r)
    tens, _, units = r.partition("十")
    return digits.index(tens or "一") * 10 + digits.index(units or "零")


def match_key(league, number, home, away) -> str:
    return f"{league}|{number}|{normalize_name(home)}|{normalize_name(away)}"


def has_score(row) -> bool:
    return bool(
        isinstance(row, dict)
        and isinstance(row.get("source"), str)
        and row["source"].strip() not in ("", "待补")
        and all(type(row.get(k)) is int and row[k] >= 0 for k in ("h", "a"))
    )


def build_impact(cases, annotations, excluded, *, notes=None, labels=LABELS):
    wrong = {c["seq"]: c for c in cases if c["referee_verdict"] == "wrong"}
    overlap = annotations.keys() & excluded.keys()
    missing = wrong.keys() - annotations.keys() - excluded.keys()
    stale = (annotations.keys() | excluded.keys()) - wrong.keys()
    if overlap or missing or stale:
        raise ValueError(
            f"错漏判标注重复 {sorted(overlap)}，缺失 {sorted(missing)}，失效 {sorted(stale)}"
        )
    if not all(
        isinstance(reason, str) and reason.strip() for reason in excluded.values()
    ):
        raise ValueError("排除判例缺少原因")

    notes = notes or {}
    unused = set(notes)
    impacts = {}
    for seq, items in annotations.items():
        c = wrong[seq]
        league = c["comp"]
        if league not in SCOPE or not items:
            raise ValueError(f"#{seq} 赛事不在统计范围或没有影响项")
        home, away = normalize_name(c["home"]), normalize_name(c["away"])
        number = round_number(c["round"])
        key = match_key(league, number, home, away)
        unused.discard(key)
        rows = []
        for it in items:
            team, kind = normalize_name(it["team"]), it["type"]
            if team not in (home, away) or kind not in labels:
                raise ValueError(f"#{seq} 受损队或影响类型无效：{team} / {kind}")
            rows.append(
                {
                    "team": team,
                    "type": kind,
                    "swing": SWING.get(kind, 0),
                    "note": it["note"],
                }
            )
        impacts[str(seq)] = {
            "league": league,
            "round": number,
            "home": home,
            "away": away,
            "issue": c["issue"],
            "case_no": c["no"],
            "match_note": notes.get(key, ""),
            "items": rows,
        }
    if unused:
        raise ValueError(f"比赛备注没有对应场次: {sorted(unused)}")
    return {
        "scope": list(SCOPE),
        "type_labels": labels,
        "swing": SWING,
        "match_notes": notes,
        "impacts": impacts,
    }


def write_impact(year, annotations, excluded, **options):
    cases = json.loads((DATA / f"cases-{year}.json").read_bytes())["cases"]
    result = build_impact(cases, annotations, excluded, **options)
    write_json(DATA / f"impact-{year}.json", result)
    return result
