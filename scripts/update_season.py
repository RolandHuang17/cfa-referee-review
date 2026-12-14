# -*- coding: utf-8 -*-
"""串行更新赛季。--dry-run 打印实际命令，--skip-fetch 从本地归档重建。"""

import argparse

from build_all import run
from lib.issue_sources import SEASONS
from lib.paths import ROOT

IMPACT_BUILDERS = {
    "2024": "make_impact_2024.py",
    "2025": "make_impact.py",
    "2026": "make_impact_2026.py",
}


def plan(season: str, *, discover=False, skip_fetch=False):
    if season not in SEASONS:
        raise ValueError(f"未知赛季: {season}")
    if discover:
        yield "enum_issues.py", [], "探测新期，核对后登记到 lib.issue_sources"
    if not skip_fetch:
        yield "fetch_issues.py", [season], "抓取官方页面"
    yield "rebuild_cases.py", [season], "重建并验证判例"
    yield IMPACT_BUILDERS[season], [], "标注错漏判影响"
    yield "generate_teams_catalog.py", [], "重建队伍目录"
    yield "build_all.py", [], "重建全站"
    yield str(ROOT / "tests" / "test_integrity.py"), [], "完整性检查"


def main():
    ap = argparse.ArgumentParser(description="赛季增量更新一键编排")
    ap.add_argument("season", choices=SEASONS, help="赛季")
    ap.add_argument(
        "--skip-fetch", action="store_true", help="跳过 fetch_issues（页面已抓过）"
    )
    ap.add_argument("--dry-run", action="store_true", help="只打印命令序列，不执行")
    ap.add_argument(
        "--discover", action="store_true", help="先跑 enum_issues 探测新期 URL"
    )
    args = ap.parse_args()
    steps = list(plan(args.season, discover=args.discover, skip_fetch=args.skip_fetch))

    print(f"=== {args.season} 赛季更新，共 {len(steps)} 步 ===")
    for i, (script, argv, desc) in enumerate(steps, 1):
        print(f"  {i}. {script} {' '.join(argv)}  — {desc}")
    if args.dry_run:
        print("(--dry-run：未执行)")
        return

    for i, (script, argv, _desc) in enumerate(steps, 1):
        print(f"\n[{i}/{len(steps)}] python {script} {' '.join(argv)}")
        run(script, *argv)

    print(f"""
=== 完成。人工环节提醒（按需补做）===
- 新增错漏判的比分查证：data/match-scores-{args.season}.json，补齐后重跑本脚本 --skip-fetch
- pending 判定的复核：见 classify_cases 输出与 cases-{args.season}.json
- 视频下载（耗时长，单独跑）：python scripts/download_videos_parallel.py {args.season}
  完成后可 python scripts/verify_videos.py {args.season} 校验
- 若判例数/判定分布变化：tests/test_integrity.py 的 EXPECTED 基准需同步
""")


if __name__ == "__main__":
    main()
