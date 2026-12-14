"""只保存可供目检的候选，正式队徽由人工登记。"""

import hashlib
import json
import re
from pathlib import Path
import tempfile
from typing import Callable, NamedTuple, Optional
from urllib.parse import urlsplit

from lib import safe_http
from lib.paths import LOCAL, TEAMS_JSON


class Candidate(NamedTuple):
    title: str
    source_url: str
    image_url: str


_PREFER = re.compile(r"logo|crest|队徽|徽标|shield|football.?club|\.fc\b|\.f\.c", re.I)
_NOISE = re.compile(
    r"flag|kit|stadium|map|icon|commons|wikimedia|nike|adidas|(?<!foot)ball|sponsor|jersey|shirt",
    re.I,
)


def score_image(title: str, team: str) -> Optional[int]:
    if _NOISE.search(title) or not _PREFER.search(title):
        return None
    score = 4 if re.search(r"logo|crest|队徽", title, re.I) else 2
    return score + (2 if team[:2] in title else 0)


def _extension(image: Path) -> str:
    size = image.stat().st_size
    if size < 1500:
        raise ValueError("队徽文件过小")
    with image.open("rb") as f:
        header = f.read(24)
        f.seek(-12, 2)
        tail = f.read()
    if (
        header.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
        and int.from_bytes(header[16:20], "big")
        and int.from_bytes(header[20:24], "big")
        and tail == b"\x00\x00\x00\x00IEND\xaeB\x60\x82"
    ):
        return ".png"
    if header.startswith(b"\xff\xd8\xff") and tail.endswith(b"\xff\xd9"):
        return ".jpg"
    if (
        header.startswith(b"RIFF")
        and header[8:12] == b"WEBP"
        and int.from_bytes(header[4:8], "little") + 8 == size
    ):
        return ".webp"
    if header.startswith((b"GIF87a", b"GIF89a")) and tail.endswith(b";"):
        return ".gif"
    raise ValueError("队徽文件不完整或格式无法识别")


def store(team: str, candidate: Candidate, root: Path) -> Path:
    if not all(
        url.startswith("https://") and urlsplit(url).hostname for url in candidate[1:]
    ):
        raise ValueError("缺少 HTTPS 来源")
    record = {"team": team, **candidate._asdict()}
    key = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()
    label = re.sub(r"[^\w-]", "_", team)[:24]
    target = root / f"{label}-{key}"
    if target.is_dir():
        cached = json.loads((target / "candidate.json").read_bytes())
        if not isinstance(cached, dict):
            raise ValueError(f"候选登记已损坏：{target}")
        file = cached.pop("file", None)
        digest = cached.pop("sha256", None)
        if (
            cached != record
            or not isinstance(file, str)
            or file not in {"crest.png", "crest.jpg", "crest.webp", "crest.gif"}
            or file != "crest" + _extension(target / file)
            or digest != hashlib.sha256((target / file).read_bytes()).hexdigest()
        ):
            raise ValueError(f"候选和来源不匹配：{target}")
        return target
    root.mkdir(parents=True, exist_ok=True)
    # 图片和来源作为一个目录发布。失败时连同断点文件一起清理。
    with tempfile.TemporaryDirectory(dir=root) as staging:
        tmp = Path(staging) / "candidate"
        tmp.mkdir()
        image = tmp / "download"
        safe_http.download(candidate.image_url, image, timeout=20, retries=1)
        name = "crest" + _extension(image)
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        image.rename(tmp / name)
        (tmp / "candidate.json").write_text(
            json.dumps(
                {**record, "file": name, "sha256": digest}, ensure_ascii=False, indent=2
            ),
            encoding="utf-8",
        )
        tmp.rename(target)
    return target


def collect(discover: Callable[[str], Optional[Candidate]]) -> None:
    teams = json.loads(TEAMS_JSON.read_text(encoding="utf-8"))["teams"]
    for item in teams.values():
        if item.get("status") != "fallback":
            continue
        team = item["name"]
        try:
            candidate = discover(team)
            if candidate:
                path = store(team, candidate, LOCAL / "crest-candidates")
                print(f"待目检 {team} → {path}")
        except (OSError, ValueError, RuntimeError, safe_http.SecurityError) as exc:
            print(f"跳过 {team}：{exc}")
