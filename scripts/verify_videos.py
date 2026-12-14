"""逐个核对本地视频大小与官方响应，未能核实的文件单列。"""

import sys
from lib.atomic_json import write_json
from lib.paths import LOCAL_LOGS, SITE_VIDEOS
from lib.safe_http import head_size
from lib.videos import season_videos

LEGACY_2025 = {
    "2025/i26c02-2.mp4": "2025/i27c02-2.mp4",
    "2025/i26c07-2.mp4": "2025/i27c02-3.mp4",
}


def verify(videos):
    missing, mismatch, unknown = [], [], []
    names = {item.file for item in videos}
    for url, name in videos:
        path = SITE_VIDEOS / name
        old = LEGACY_2025.get(name)
        if not path.is_file() and (
            not old or old in names or not (SITE_VIDEOS / old).is_file()
        ):
            missing.append(name)
            continue
        remote = head_size(url)
        if remote is None or remote <= 0:
            unknown.append(name)
            continue
        if not path.is_file():
            legacy = SITE_VIDEOS / old
            if legacy.stat().st_size != remote:
                missing.append(name)
                continue
            legacy.rename(path)
            print(f"改名 {old} → {name}")
        size = path.stat().st_size
        if size != remote:
            mismatch.append((name, size, remote))
    return {
        "ok": len(videos) - len(missing) - len(mismatch) - len(unknown),
        "missing": missing,
        "mismatch": mismatch,
        "unknown": unknown,
    }


def main():
    year = sys.argv[1] if len(sys.argv) > 1 else "2025"
    videos = season_videos(year)
    result = verify(videos)
    log = LOCAL_LOGS / "verify_result.json"
    write_json(log, {"season": year, **result})
    print(
        f"{year} 已核验 {result['ok']}/{len(videos)}，缺失 {len(result['missing'])}，大小不符 {len(result['mismatch'])}，无法核实 {len(result['unknown'])}，明细 {log}"
    )
    return result["ok"] != len(videos)


if __name__ == "__main__":
    raise SystemExit(main())
