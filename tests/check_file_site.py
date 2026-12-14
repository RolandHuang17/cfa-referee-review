"""在独立浏览器配置中直接打开离线包，检查 JS 生成的搜索结果。"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import quote

SITE = Path(__file__).resolve().parents[1] / "site"


def main():
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    if not chrome:
        candidates = (
            Path(os.environ[key]) / "Google/Chrome/Application/chrome.exe"
            for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
            if key in os.environ
        )
        chrome = next((path for path in candidates if path.is_file()), None)
    if not chrome:
        raise SystemExit("离线验收需要可用的 Chrome 或 Chromium")
    with tempfile.TemporaryDirectory() as scratch:
        url = (SITE / "search.html").as_uri() + "?q=" + quote("实操指南")
        result = subprocess.run(
            [
                str(chrome),
                "--headless",
                "--disable-background-networking",
                "--no-first-run",
                f"--user-data-dir={scratch}",
                "--dump-dom",
                url,
            ],
            stdout=subprocess.PIPE,
            timeout=45,
            check=True,
        )
        dom = result.stdout.decode("utf-8")
        if (
            '<a class="sr" href="ifab.html#guidelines-introduction"' not in dom
            or "<mark>实操指南</mark>" not in dom
        ):
            raise SystemExit(
                "file:// 打开后没有生成可检索的 IFAB 配套页链接或关键词高亮"
            )
        print("PASS file:// 离线检索和配套页锚点")


if __name__ == "__main__":
    main()
