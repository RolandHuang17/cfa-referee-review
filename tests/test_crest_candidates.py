import hashlib
import json
from unittest.mock import Mock

import pytest

import fetch_crests_online as online
import fetch_crests_round2 as round2
import generate_teams_catalog as catalog
from lib import crest_candidates, safe_http
from lib.crest_catalog import validate_catalog, verified_paths
from lib.paths import CRESTS_DIR, CRESTS_JSON, TEAMS_JSON

IMAGE = (CRESTS_DIR / "henan.png").read_bytes()


@pytest.fixture(autouse=True)
def no_live_connection(monkeypatch):
    monkeypatch.setattr(
        safe_http, "_connect", Mock(side_effect=AssertionError("队徽测试不应联网"))
    )


def test_registered_crests_reproduce_both_catalogs():
    generated = catalog.build_catalog()
    assert generated == json.loads(TEAMS_JSON.read_bytes())
    assert verified_paths(generated["teams"]) == json.loads(CRESTS_JSON.read_bytes())


@pytest.mark.parametrize("module", [online, round2])
def test_harvest_is_review_only(module, monkeypatch, tmp_path):
    team = {"name": "甲队", "slug": "team-001", "status": "fallback"}
    verified = {"name": "乙队", "status": "verified"}
    source = tmp_path / "teams.json"
    original = json.dumps({"teams": {"x": team, "y": verified}}).encode()
    source.write_bytes(original)
    root = tmp_path / "local"
    old = tmp_path / "team-001.png"
    old.write_bytes(IMAGE)
    monkeypatch.setattr(crest_candidates, "TEAMS_JSON", source)
    monkeypatch.setattr(crest_candidates, "LOCAL", root)
    if module is online:
        discover = Mock(return_value=(5, "crest.png", "甲队"))
        monkeypatch.setattr(module, "candidate", discover)
    else:
        discover = Mock(
            return_value=(
                "commons.wikimedia.org",
                "crest.png",
                "https://commons.wikimedia.org/wiki/1",
            )
        )
        monkeypatch.setattr(module, "commons_candidates", discover)
    images = [
        "https://upload.wikimedia.org/" + i for i in ("a", "a", "b", "bad", "offline")
    ]
    monkeypatch.setattr(module, "image_url", Mock(side_effect=images))
    calls = []

    def download(url, dest, **kwargs):
        assert root in dest.parents
        calls.append(url)
        if url.endswith("offline"):
            dest.with_suffix(".part").write_bytes(b"incomplete")
            raise RuntimeError("offline")
        body = IMAGE[:8] if url.endswith("bad") else IMAGE
        dest.write_bytes(body)
        return 200, len(body)

    monkeypatch.setattr(safe_http, "download", download)
    for _ in images:
        module.main()
    assert len(discover.call_args_list) == len(images)
    assert all(call.args == ("甲队",) for call in discover.call_args_list)
    assert calls == [images[0], *images[2:]]
    assert source.read_bytes() == original and old.read_bytes() == IMAGE
    assert {p.name for p in root.rglob("*") if p.is_file()} == {
        "candidate.json",
        "crest.png",
    }
    records = []
    for path in root.rglob("candidate.json"):
        row = json.loads(path.read_bytes())
        assert path.parent.name.startswith("甲队-")
        assert row["team"] == "甲队" and row["source_url"].startswith("https://")
        assert (path.parent / row["file"]).read_bytes() == IMAGE
        assert row["sha256"] == hashlib.sha256(IMAGE).hexdigest()
        records.append(row["image_url"])
    assert sorted(records) == [images[0], images[2]]


def test_incomplete_registration_cannot_become_verified(tmp_path, monkeypatch):
    overrides = tmp_path / "register.json"
    monkeypatch.setattr(catalog, "CREST_OVERRIDES_JSON", overrides)
    entry = {"path": "assets/crests/henan.png"}
    overrides.write_text(json.dumps({"河南俱乐部": entry}), encoding="utf8")
    teams = catalog.build_catalog()["teams"]
    assert "河南俱乐部" not in verified_paths(teams)
    assert next(t for t in teams.values() if t["name"] == "河南俱乐部")["path"] is None
    for missing in ("source_type", "source_url"):
        registered = dict(
            entry, status="verified", source_url="manual:供图", source_type="manual"
        )
        del registered[missing]
        overrides.write_text(json.dumps({"河南俱乐部": registered}), encoding="utf8")
        with pytest.raises(ValueError, match="来源"):
            catalog.build_catalog()
    for path in ("assets/crests/../crests/henan.png", "assets/crests/", "unknown.png"):
        assert validate_catalog(
            {
                "x": dict(
                    entry,
                    status="verified",
                    source_type="manual",
                    source_url="manual:x",
                    path=path,
                )
            }
        )


def test_multiple_discoveries_consistently_prefer_team_crest(monkeypatch):
    names = [
        "File:甲队 shield.jpg",
        "File:甲队 flag.jpg",
        "File:甲队 Football Club logo.png",
    ]
    article = "甲队足球俱乐部"
    monkeypatch.setattr(online, "own_article_images", lambda name: (names, article))
    assert online.candidate("甲队")[1:] == (names[-1], article)
    responses = [
        {"query": {"pages": {"1": {"title": "A club"}}}},
        {"query": {"pages": {"1": {"images": [{"title": title} for title in names]}}}},
    ]
    monkeypatch.setattr(round2, "api", Mock(side_effect=responses))
    host, title, source = round2.enwiki_candidates("甲队")
    assert host == "en.wikipedia.org" and title == names[-1]
    assert source == "https://en.wikipedia.org/wiki/A%20club"
    for title in [
        "File:乙队 Sponsor logo.jpg",
        "File:甲队 kit.png",
        "File:甲队 flag logo.png",
    ]:
        assert online.score_image(title, "甲队") is None


@pytest.mark.parametrize("damage", ["image", "source", "file"])
def test_candidate_pair_cannot_be_reused_after_corruption(
    monkeypatch, tmp_path, damage
):
    row = crest_candidates.Candidate(
        "crest",
        "https://zh.wikipedia.org/wiki/Test",
        "https://upload.wikimedia.org/Test.png",
    )

    def download(url, dest, **kw):
        dest.write_bytes(IMAGE)
        return 200, len(IMAGE)

    stub = Mock(side_effect=download)
    monkeypatch.setattr(safe_http, "download", stub)
    path = crest_candidates.store("甲队", row, tmp_path)
    metadata = path / "candidate.json"
    if damage == "image":
        # 保持文件头和尾部有效，专门验证内容摘要能识别替换过的图片。
        (path / "crest.png").write_bytes(
            IMAGE[:80] + bytes([IMAGE[80] ^ 1]) + IMAGE[81:]
        )
    else:
        data = json.loads(metadata.read_bytes())
        if damage == "source":
            data["source_url"] = "https://zh.wikipedia.org/wiki/Another"
        else:
            data["file"] = ["not-a-filename"]
        metadata.write_text(json.dumps(data), encoding="utf8")
    previous = metadata.read_bytes()
    with pytest.raises(ValueError, match="不匹配"):
        crest_candidates.store("甲队", row, tmp_path)
    stub.assert_called_once()
    assert metadata.read_bytes() == previous


@pytest.mark.parametrize(
    "content",
    [IMAGE[:8], IMAGE[:8] + b"x" * 2000, IMAGE[:-20], b"<html>" + b"." * 2000],
)
def test_malformed_download_leaves_no_review_record(tmp_path, monkeypatch, content):
    def download(url, dest, **kwargs):
        dest.write_bytes(content)
        return 200, len(content)

    monkeypatch.setattr(safe_http, "download", download)
    item = crest_candidates.Candidate(
        "队徽",
        "https://zh.wikipedia.org/wiki/Team",
        "https://upload.wikimedia.org/Team.png",
    )
    with pytest.raises(ValueError):
        crest_candidates.store("甲队", item, tmp_path)
    assert not list(tmp_path.iterdir())
