"""教学页和题库共用的赛事显示名、判罚矩阵顺序。"""

COMP_ALIAS = {
    "中超": "中超联赛",
    "中甲": "中甲联赛",
    "中乙": "中乙联赛",
    "女超": "女超联赛",
    "女甲": "女甲联赛",
    "足协杯": "中国足协杯",
    "运动会": "全运会",
}


def competition(c: dict) -> str:
    comp = COMP_ALIAS.get(c.get("comp", ""), c.get("comp", ""))
    if comp:
        return comp
    for k, v in COMP_ALIAS.items():
        if k in c.get("match_info", ""):
            return v
    return ""


R_LABELS = {
    "playon": "不犯规（比赛继续）",
    "directfk": "直接任意球",
    "indirectfk": "间接任意球",
    "penalty": "罚球点球",
    "retake": "重罚球点球",
    "goal_valid": "进球有效",
    "goal_invalid": "进球无效",
}
C_LABELS = {"none": "不出牌", "yellow": "黄牌", "red": "红牌"}

DECISION_ORDER = [
    "不犯规",
    "间接任意球",
    "直接任意球",
    "罚球点球",
    "不出牌",
    "黄牌",
    "红牌",
    "不越位犯规",
    "干扰比赛",
    "越位犯规",
    "干扰对方队员",
    "越位位置获得利益",
]


def ordered_decisions(decisions: list) -> list:
    rank = {label: i for i, label in enumerate(DECISION_ORDER)}
    return sorted(decisions, key=lambda item: rank.get(item["label"], len(rank)))
