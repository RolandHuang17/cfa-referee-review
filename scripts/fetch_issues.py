# -*- coding: utf-8 -*-
"""抓取中国足协裁判评议文章页HTML
用法: python fetch_issues.py [赛季] [期数...]
输出: data/issues/{season}/issue_NN.html
"""

import re
import sys
import time

from lib.atomic_json import write_text
from lib.issue_sources import ISSUE_URL, require_article
from lib.paths import ISSUES as ISSUES_DIR
from lib.safe_http import fetch_text


def strip_tags(html: str) -> str:
    return re.sub(r"<[^>]+>", "", html).strip()


def main():
    season = sys.argv[1] if len(sys.argv) > 1 else "2025"
    issues = ISSUE_URL[season]
    only = [int(x) for x in sys.argv[2:]] or sorted(issues)
    outdir = ISSUES_DIR / season
    outdir.mkdir(parents=True, exist_ok=True)
    fails = []
    for n in only:
        out = outdir / f"issue_{n:02d}.html"
        if out.exists() and out.stat().st_size > 10000:
            try:
                require_article(200, out.read_text(encoding="utf-8"))
            except ValueError:
                pass
            else:
                print(f"[{season}-{n:02d}] 已存在，跳过")
                continue
        try:
            html = require_article(*fetch_text(issues[n]))
            m = re.search(r"<title>(.*?)</title>", html, re.S)
            title = strip_tags(m.group(1)) if m else ""
            write_text(out, html)
            print(f"[{season}-{n:02d}] OK {len(html)}字节  {title[:46]}")
        except Exception as e:  # noqa: BLE001
            fails.append(n)
            print(f"[{season}-{n:02d}] 失败: {e}")
        time.sleep(0.4)
    print(f"\n{season}赛季完成，失败: {fails if fails else '无'}")
    if fails:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
