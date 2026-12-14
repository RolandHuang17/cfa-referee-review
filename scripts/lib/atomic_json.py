"""原子写入数据及站点文件，失败时保留上一份。"""

import json
import os
import tempfile
from pathlib import Path


def write_json(path, data, *, ignore_key_order=False):
    path = Path(path)
    contents = json.dumps(data, ensure_ascii=False, indent=1)
    if ignore_key_order and path.is_file():
        try:
            previous = json.loads(path.read_bytes())
        except (json.JSONDecodeError, UnicodeError):
            pass
        else:
            # 同一内容保留原字段顺序。按 JSON 类型比较，以免把 true 与 1 视为相等。
            if json.dumps(previous, sort_keys=True) == json.dumps(
                json.loads(contents), sort_keys=True
            ):
                return
    write_text(path, contents)


def write_generated(path: Path, text: str) -> None:
    contents = text.replace("\r\n", "\n")
    if path.is_file() and path.read_bytes().replace(b"\r\n", b"\n") == contents.encode(
        "utf-8"
    ):
        return
    write_text(path, contents.replace("\n", os.linesep), public=True)


def write_text(path, text, *, public=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        if public and os.name != "nt":
            os.chmod(name, 0o644)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)
