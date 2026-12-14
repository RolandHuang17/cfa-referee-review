"""下载和核验共用的赛季视频清单。"""

import json
import re
from typing import NamedTuple

from lib.issue_sources import SEASONS
from lib.paths import DATA


class Video(NamedTuple):
    url: str
    file: str


def video_manifest(year: str, cases: list) -> list[Video]:
    if year not in SEASONS:
        raise ValueError(f"未登记赛季 {year}")
    seen = {}
    names = {}
    for case in cases:
        urls, files = case["video_urls"], case["video_files"]
        if len(urls) != len(files):
            raise ValueError(f"判例 {case['seq']} 的视频与链接数量不匹配")
        for url, file in zip(urls, files):
            if not re.fullmatch(rf"{year}/[\w-]+\.mp4", file):
                raise ValueError(f"无效的赛季视频路径 {file}")
            if not url.startswith("https://videooss.thecfa.cn/"):
                raise ValueError(f"非官方视频地址 {url}")
            if seen.setdefault(url, file) != file or names.setdefault(file, url) != url:
                raise ValueError(f"视频与路径对应冲突 {file}")
    return [Video(url, file) for url, file in seen.items()]


def season_videos(year: str) -> list[Video]:
    if year not in SEASONS:
        raise ValueError(f"未登记赛季 {year}")
    return video_manifest(
        year, json.loads((DATA / f"cases-{year}.json").read_bytes())["cases"]
    )
