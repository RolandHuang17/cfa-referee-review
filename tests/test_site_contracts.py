"""校验真实构建结果、缺资源的离线包和版本库边界。"""

from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

import pytest

import build_pwa
import package_site
from lib.atomic_json import write_generated
from lib.pages import PAGE_FILES
from lib.paths import ROOT, SITE, THEME_CSS
from translation_status import coverage


class OfflinePage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.players = []
        self.resources = []
        self.styles = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        assert tag not in {"iframe", "embed", "object", "base"}, tag
        if tag == "video":
            self.players.append(a)
        if tag == "a":
            self.links.append(a)
        if tag == "script":
            assert "src" not in a, a
        if tag == "link":
            rel = (a.get("rel") or "").lower().split()
            assert "stylesheet" not in rel, a
            if "canonical" not in rel:
                self.resources.append(a["href"])
        if tag in {"use", "image"}:
            self.resources.append(a.get("href") or a.get("xlink:href") or "")
        for key in ("src", "poster"):
            if a.get(key):
                self.resources.append(a[key])
        if a.get("srcset"):
            self.resources.extend(
                part.split()[0] for part in a["srcset"].split(",") if part.strip()
            )
        if a.get("style"):
            self.styles.append(a["style"])


def check_page(text):
    page = OfflinePage()
    page.feed(text)
    page.close()
    for css in page.styles + re.findall(
        r"<style\b[^>]*>(.*?)</style>", text, re.S | re.I
    ):
        assert not re.search(r"@import\b", css, re.I)
        page.resources.extend(re.findall(r"""url\(\s*['"]?([^'")]+)""", css, re.I))
    for resource in page.resources:
        url = urlsplit(resource.strip())
        if url.scheme == "data":
            continue
        path = unquote(url.path)
        assert not (url.scheme or url.netloc or path.startswith("/") or "\\" in path), (
            resource
        )
        assert ".." not in Path(path).parts, resource
        if path and not path.startswith("videos/"):
            assert (SITE / path).is_file(), resource
    return page


@pytest.mark.parametrize("name", PAGE_FILES)
def test_generated_page(name):
    html = (SITE / name).read_text(encoding="utf8")
    page = check_page(html)
    assert html.count("<style data-cfa-theme>") == 1
    assert THEME_CSS.read_text(encoding="utf8") in html
    for css in re.findall(r"<style>(.*?)</style>", html, re.S | re.I):
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        assert not re.search(
            r"(?m)(?:^|[{},])\s*(?:\:root|\.(?:btn|chip|topbar|badge|card|team-badge))\s*[{,]",
            css,
        )
        assert not re.search(r"(?i)#[\da-f]{3,8}\b", css)
    if name.startswith("season-") or name == "quiz.html":
        assert '<meta name="referrer" content="no-referrer">' in html
    if name.startswith("season-"):
        assert [v["id"] for v in page.players] == ["dvid"]
        assert page.players[0]["referrerpolicy"] == "no-referrer"
    if name in {"uefa.html", "weekly.html", "hns.html", "conmebol.html"}:
        assert not page.players
    if name == "index.html":
        for year in [p for p in PAGE_FILES if p.startswith("season-")]:
            assert any(
                link.get("href") == year and "ecard" in link.get("class", "").split()
                for link in page.links
            )
    for link in page.links:
        if (link.get("href") or "").startswith("https://videooss.thecfa.cn/"):
            assert "noreferrer" in link.get("rel", "").split()
            assert link.get("referrerpolicy") == "no-referrer"


@pytest.mark.parametrize(
    "html",
    [
        "<script async src='https://cdn.invalid/x.js'></script>",
        "<link href='x.css' rel='stylesheet'>",
        "<style>@import 'https://cdn.invalid/fonts.css'</style>",
        '<div style="background:url(//cdn.invalid/bg.jpg)">',
        '<img src="data:image/png,." srcset="https://cdn.invalid/bg 1x">',
        '<video poster="https://cdn.invalid/clip.jpg"></video>',
        '<source src="videos/%2e%2e/secret.mp4">',
        '<iframe src="https://www.youtube.com/"></iframe>',
    ],
)
def test_nonportable_resource_is_blocked(html):
    with pytest.raises(AssertionError):
        check_page(html)


def test_deploy_manifest_and_translation_coverage():
    assert set(PAGE_FILES) == {f.name for f in SITE.glob("*.html")}
    assert len(set(PAGE_FILES)) == len(PAGE_FILES)
    assert (ROOT / "NOTICE.md").read_bytes() == (SITE / "NOTICE.md").read_bytes()
    for row in coverage():
        assert row.total and not row.missing, row


def test_release_contains_offline_lessons_without_videos_or_posters(
    tmp_path, monkeypatch
):
    site = tmp_path / "site"
    for path in (
        "index.html",
        "assets/crests/team.png",
        "videos/2026/test.mp4",
        "assets/scale/scene.png",
        "NOTICE.md",
    ):
        f = site / path
        f.parent.mkdir(exist_ok=True, parents=True)
        f.write_bytes(b"fixture")
    monkeypatch.setattr(package_site, "SITE", site)
    monkeypatch.setattr(package_site, "DIST", tmp_path / "dist")
    monkeypatch.setattr(sys, "argv", ["package_site.py", "test"])
    package_site.main()
    with ZipFile(next((tmp_path / "dist").glob("*.zip"))) as z:
        assert z.testzip() is None
        assert set(z.namelist()) == {
            "index.html",
            "assets/crests/team.png",
            "NOTICE.md",
        }


def test_source_encodings_and_versioned_boundaries():
    assert (ROOT / "requirements-build.txt").read_bytes().splitlines()[
        0
    ] == b"# -*- coding: utf-8 -*-"
    assert "*.bat text eol=crlf" in (ROOT / ".gitattributes").read_text(encoding="utf8")
    if not (ROOT / ".git").exists():
        pytest.skip("源文件归档没有 Git 索引")
    files = (
        subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        .decode("utf8")
        .split("\0")
    )
    for rel in filter(None, files):
        p = ROOT / rel
        if not p.is_file():
            continue
        assert not rel.startswith(
            ("site/videos/", "site/assets/", "data/local/", "dist/")
        ), rel
        assert p.suffix.lower() not in {
            ".mp4",
            ".mov",
            ".flv",
            ".pdf",
            ".log",
            ".pem",
            ".key",
        }, rel
        assert p.name not in {".env", "credentials.json", "auth.json"}, rel
        if p.suffix == ".bat":
            assert b"\n" not in p.read_bytes().replace(b"\r\n", b""), rel
        elif p.suffix in {
            ".py",
            ".js",
            ".json",
            ".yml",
            ".md",
            ".css",
            ".html",
            ".toml",
            ".txt",
        }:
            p.read_text(encoding="utf8")
    assert SITE.name == "site" and "path: site" in (
        ROOT / ".github/workflows/pages.yml"
    ).read_text(encoding="utf8")
    assert (
        json.loads((SITE / "manifest.webmanifest").read_bytes())["start_url"]
        in PAGE_FILES
    )


def test_public_markdown_links_resolve():
    pages = [*ROOT.glob("*.md"), *(ROOT / ".github").rglob("*.md"), SITE / "NOTICE.md"]
    for page in pages:
        text = page.read_text(encoding="utf8")
        text = re.sub(r"\x60[^\x60]*\x60", "", text)
        for href in re.findall(r"\[[^\]\n]*\]\(([^()\s]+)\)", text):
            ref = urlsplit(href)
            if ref.scheme or ref.netloc or not ref.path:
                continue
            target = (page.parent / unquote(ref.path)).resolve()
            assert ROOT in target.parents and target.exists(), (page.name, href)


def test_pwa_version_tracks_content_and_ignores_platform_newlines(
    tmp_path, monkeypatch
):
    assert f'const VERSION = "{build_pwa.cache_version()}"' in (
        SITE / "sw.js"
    ).read_text(encoding="utf8")
    monkeypatch.setattr(build_pwa, "SITE", tmp_path)
    monkeypatch.setattr(build_pwa, "PAGE_FILES", ["index.html", "404.html"])
    for page in build_pwa.PAGE_FILES:
        (tmp_path / page).write_bytes(b"same\nline")
    first = build_pwa.cache_version()
    (tmp_path / "index.html").write_bytes(b"same\r\nline")
    assert build_pwa.cache_version() == first
    (tmp_path / "404.html").write_bytes(b"revision")
    changed = build_pwa.cache_version()
    assert changed != first
    monkeypatch.setattr(build_pwa, "ICON_SVG", "new icon")
    assert build_pwa.cache_version() != changed


def test_unchanged_page_is_not_reopened_for_writing_and_failures_are_atomic(
    tmp_path, monkeypatch
):
    page = tmp_path / "已发布.html"
    original = b"old\r\nfile"
    page.write_bytes(original)

    def deny(path, dest):
        assert Path(path).read_text(encoding="utf8") == "new"
        assert dest == page
        raise OSError("busy")

    with monkeypatch.context() as m:
        m.setattr("lib.atomic_json.os.replace", deny)
        write_generated(page, "old\nfile")
        assert page.read_bytes() == original
        with pytest.raises(OSError, match="busy"):
            write_generated(page, "new")
        assert page.read_bytes() == original and list(tmp_path.iterdir()) == [page]
    write_generated(page, "new")
    assert page.read_bytes() == b"new"
