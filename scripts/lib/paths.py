# -*- coding: utf-8 -*-
"""仓库共享路径。"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SCRIPTS = ROOT / "scripts"
SRC = ROOT / "src"
THEME_CSS = SRC / "theme.css"

# GitHub Pages 发布根（.github/workflows/pages.yml 的 path: site）。
SITE = ROOT / "site"
SITE_ASSETS = SITE / "assets"
SITE_VIDEOS = SITE / "videos"

ASSETS = ROOT / "assets"
CRESTS_DIR = ASSETS / "crests"
SCALE_POSTERS = ASSETS / "scale"
RULES_IMG_DIR = ASSETS / "rules"

DATA = ROOT / "data"
TEAMS_JSON = DATA / "teams.json"
CRESTS_JSON = DATA / "crests.json"
CREST_OVERRIDES_JSON = DATA / "crest_overrides.json"
LAWS_JSON = DATA / "laws.json"
SCALE_JSON = DATA / "scale.json"
UEFA_JSON = DATA / "uefa.json"
RAP_JSON = DATA / "rap.json"  # UEFA RAP 各期索引（人工策展+脚本核对）
UEFA_ZH_JSON = DATA / "uefa-zh.json"  # UEFA 中文译文层（与 UEFA_JSON 并存，勿互相覆写）
RFEF_JSON = DATA / "rfef.json"  # RFEF《Criterios Arbitrales》（fetch_rfef.py 产物）
RFEF_ZH_JSON = DATA / "rfef-zh.json"  # RFEF 中文译文层（与 RFEF_JSON 并存，勿互相覆写）
PRO_JSON = DATA / "pro.json"  # 美国 PRO 评议周报索引（fetch_pro.py 产物）
INTL_JSON = DATA / "intl.json"  # 全球评议资源导航（人工策展）
CONMEBOL_JSON = (
    DATA / "conmebol.json"
)  # 南美足联 VAR 逐案判例（fetch_conmebol.py 产物）
CONMEBOL_ZH_JSON = (
    DATA / "conmebol-zh.json"
)  # conmebol 中文译制层（与 CONMEBOL_JSON 并存，勿互相覆写）
WEEKLY_JSON = DATA / "weekly.json"  # 全球周更评议节目判例索引（fetch_weekly.py 产物）
WEEKLY_ZH_JSON = (
    DATA / "weekly-zh.json"
)  # weekly 中文译注层（与 WEEKLY_JSON 并存，勿互相覆写）
IFAB_JSON = DATA / "ifab.json"  # IFAB VAR 协议/统一尺度材料（fetch_ifab.py 产物）
IFAB_ZH_JSON = DATA / "ifab-zh.json"  # IFAB 中文译文层（与 IFAB_JSON 并存，勿互相覆写）
HNS_JSON = (
    DATA / "hns.json"
)  # 克罗地亚 HNS《Sudačka analiza》逐轮判例（fetch_hns.py 产物）
HNS_ZH_JSON = DATA / "hns-zh.json"  # HNS 中文译制层（与 HNS_JSON 并存，勿互相覆写）
ISSUES = DATA / "issues"

LOCAL = DATA / "local"
LOCAL_LOGS = LOCAL / "logs"
SHOTS = LOCAL / "shots"
IFAB_PDF = LOCAL / "laws" / "lotg-202627-tc-single.pdf"
UEFA_CACHE = LOCAL / "uefa-cache"
RFEF_CACHE = LOCAL / "rfef-cache"
DUTCHREF_CACHE = LOCAL / "dutchref-cache"
PRO_CACHE = LOCAL / "pro-cache"
CONMEBOL_CACHE = LOCAL / "conmebol-cache"
WEEKLY_CACHE = LOCAL / "weekly-cache"
IFAB_CACHE = LOCAL / "ifab-cache"
HNS_CACHE = LOCAL / "hns-cache"
# 2024 官方统一尺度材料包（3.3GB，第三代 EXE+XML）。2025/2026 两包在仓库外
# 的 ROOT.parent，见 build_scale.PACKAGES。
SCALE_PACK_2024 = LOCAL / "scale-2024"
