"""赛季和期号到足协文章的映射。"""

import re

BASE = "https://www.thecfa.cn"

ISSUE_URL: dict[str, dict[int, str]] = {
    "2026": {
        1: "https://www.thecfa.cn/cppy/20260318/37435.html",
        2: "https://www.thecfa.cn/cppy/20260408/37528.html",
        3: "https://www.thecfa.cn/cppy/20260415/37566.html",
        4: "https://www.thecfa.cn/cppy/20260422/37586.html",
        5: "https://www.thecfa.cn/cppy/20260429/37600.html",
        6: "https://www.thecfa.cn/cppy/20260506/37623.html",
        7: "https://www.thecfa.cn/cppy/20260513/37665.html",
        8: "https://www.thecfa.cn/cppy/20260527/37734.html",
        9: "https://www.thecfa.cn/cppy/20260604/37755.html",
        10: "https://www.thecfa.cn/cppy/20260618/37791.html",
        11: "https://www.thecfa.cn/cppy/20260701/37826.html",
        12: "https://www.thecfa.cn/cppy/20260708/37857.html",
        13: "https://www.thecfa.cn/cppy/20260716/37963.html",
        14: "https://www.thecfa.cn/cppy/20260722/37975.html",
        15: "https://www.thecfa.cn/cppy/20260729/38010.html",
        16: "https://www.thecfa.cn/cppy/20260806/38045.html",
        17: "https://www.thecfa.cn/cppy/20260812/38063.html",
        18: "https://www.thecfa.cn/cppy/20260819/38072.html",
        19: "https://www.thecfa.cn/cppy/20260826/38088.html",
        20: "https://www.thecfa.cn/cppy/20260909/38123.html",
        21: "https://www.thecfa.cn/cppy/20260916/38169.html",
        22: "https://www.thecfa.cn/cppy/20260923/38210.html",
        23: "https://www.thecfa.cn/cppy/20261014/38283.html",
        24: "https://www.thecfa.cn/cppy/20261028/38340.html",
        25: "https://www.thecfa.cn/cppy/20261105/38390.html",
        26: "https://www.thecfa.cn/cppy/20261111/38415.html",
    },
    "2025": {
        1: "https://www.thecfa.cn/zyls1/20250227/35667.html",
        2: "https://www.thecfa.cn/zyls1/20250305/35703.html",
        3: "https://www.thecfa.cn/zyls1/20250319/35769.html",
        4: "https://www.thecfa.cn/zyls1/20250328/35803.html",
        5: "https://www.thecfa.cn/zyls1/20250402/35819.html",
        6: "https://www.thecfa.cn/zyls1/20250409/35844.html",
        7: "https://www.thecfa.cn/zyls1/20250416/35868.html",
        8: "https://www.thecfa.cn/zyls1/20250423/35901.html",
        9: "https://www.thecfa.cn/zyls1/20250501/35914.html",
        10: "https://www.thecfa.cn/zyls1/20250507/36449.html",
        11: "https://www.thecfa.cn/zyls1/20250514/36471.html",
        12: "https://www.thecfa.cn/zyls1/20250521/36493.html",
        13: "https://www.thecfa.cn/zyls1/20250604/36545.html",
        14: "https://www.thecfa.cn/zyls1/20250618/36597.html",
        15: "https://www.thecfa.cn/zyls1/20250625/36616.html",
        16: "https://www.thecfa.cn/zyls1/20250703/36647.html",
        17: "https://www.thecfa.cn/zyls1/20250709/36668.html",
        18: "https://www.thecfa.cn/zyls1/20250718/36707.html",
        19: "https://www.thecfa.cn/zyls1/20250724/36722.html",
        20: "https://www.thecfa.cn/zyls1/20250730/36757.html",
        21: "https://www.thecfa.cn/zyls1/20250806/36774.html",
        22: "https://www.thecfa.cn/zyls1/20250813/36785.html",
        23: "https://www.thecfa.cn/zyls1/20250820/36819.html",
        24: "https://www.thecfa.cn/cppy/20250827/36854.html",
        25: "https://www.thecfa.cn/cppy/20250903/36876.html",
        26: "https://www.thecfa.cn/cppy/20250917/36917.html",
        27: "https://www.thecfa.cn/cppy/20250924/36927.html",
        28: "https://www.thecfa.cn/cppy/20251001/36955.html",
        29: "https://www.thecfa.cn/cppy/20251008/36962.html",
        30: "https://www.thecfa.cn/cppy/20251022/37010.html",
        31: "https://www.thecfa.cn/cppy/20251029/37036.html",
        32: "https://www.thecfa.cn/cppy/20251105/37055.html",
    },
    "2024": {
        1: "https://www.thecfa.cn/zyls1/20240311/33847.html",
        2: "https://www.thecfa.cn/zyls1/20240403/34026.html",
        3: "https://www.thecfa.cn/zyls1/20240417/34203.html",
        4: "https://www.thecfa.cn/zyls1/20240424/34242.html",
        5: "https://www.thecfa.cn/zyls1/20240430/34273.html",
        6: "https://www.thecfa.cn/zyls1/20240504/34283.html",
        7: "https://www.thecfa.cn/zyls1/20240508/34347.html",
        8: "https://www.thecfa.cn/zyls1/20240515/34422.html",
        9: "https://www.thecfa.cn/zyls1/20240529/34512.html",
        10: "https://www.thecfa.cn/zyls1/20240612/34609.html",
        11: "https://www.thecfa.cn/zyls1/20240619/34632.html",
        12: "https://www.thecfa.cn/zyls1/20240703/34717.html",
        13: "https://www.thecfa.cn/zyls1/20240710/34755.html",
        14: "https://www.thecfa.cn/zyls1/20240717/34776.html",
        15: "https://www.thecfa.cn/zyls1/20240725/34794.html",
        16: "https://www.thecfa.cn/zyls1/20240731/34836.html",
        17: "https://www.thecfa.cn/zyls1/20240807/34876.html",
        18: "https://www.thecfa.cn/zyls1/20240821/34955.html",
        19: "https://www.thecfa.cn/zyls1/20240829/34973.html",
        20: "https://www.thecfa.cn/20240904/35000.html",
        21: "https://www.thecfa.cn/zyls1/20240912/35042.html",
        22: "https://www.thecfa.cn/zyls1/20240919/35054.html",
        23: "https://www.thecfa.cn/zyls1/20240925/35077.html",
        24: "https://www.thecfa.cn/zyls1/20241009/35116.html",
        25: "https://www.thecfa.cn/zyls1/20241023/35228.html",
        26: "https://www.thecfa.cn/zyls1/20241030/35271.html",
        27: "https://www.thecfa.cn/zyls1/20241130/35387.html",
    },
}

SEASONS = tuple(sorted(ISSUE_URL, reverse=True))


def require_article(status: int, html: str) -> str:
    """足协的失效链接可能重定向到返回 200 的维护页。"""
    if status != 200 or not html or not html.strip():
        raise ValueError(f"足协页面无效 (HTTP {status})")
    if re.search(r"/upgrade(?:/|[?#]|$)|<title[^>]*>[^<]*升级维护", html, re.I):
        raise ValueError("足协页面已重定向到升级维护页")
    return html
