# -*- coding: utf-8 -*-
"""枚举 thecfa.cn /cppy/ 栏目(裁判评议结果发布)的列表页，输出评议文章 URL+标题+日期。
核对后在 lib.issue_sources 中登记。
"""

import re

from lib import safe_http as S
from lib.issue_sources import BASE, require_article

ITEM_RE = re.compile(r'href="(/cppy/\d{8}/\d+\.html)"[^>]*>([^<]*评议[^<]*)<')
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def fetch(url):
    return require_article(*S.fetch_text(url, timeout=15, retries=2))


def main():
    seen = {}
    for page in range(1, 8):
        url = (
            BASE + "/cppy/index.html" if page == 1 else f"{BASE}/cppy/index_{page}.html"
        )
        try:
            html = fetch(url)
        except Exception as exc:
            print(f"!! 列表页 {page}: {exc}")
            break
        for path, title in ITEM_RE.findall(html):
            if path not in seen:
                seen[path] = title.strip()
        dates = DATE_RE.findall(html)
        print(f"列表页 {page}: {len(seen)} 个候选, 页面日期样本 {dates[:3]}")
        if page > 1 and not ITEM_RE.search(html):
            break
    for path, title in sorted(seen.items(), key=lambda kv: kv[0], reverse=True):
        print(f"{path}  {title[:60]}")
    print(f"共 {len(seen)} 条")


if __name__ == "__main__":
    main()
