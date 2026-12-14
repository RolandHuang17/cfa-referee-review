from io import BytesIO
from unittest.mock import Mock

import pytest

import verify_videos
from lib import safe_http
from lib.issue_sources import SEASONS
from lib.videos import Video, season_videos, video_manifest

URL = "https://videooss.thecfa.cn/upload/video/a.mp4"


@pytest.mark.parametrize("year", SEASONS)
def test_download_list_and_verification_use_same_pairs(year):
    manifest = season_videos(year)
    assert manifest and len(set(manifest)) == len(manifest)
    assert all(m.file.startswith(year + "/") for m in manifest)


@pytest.mark.parametrize(
    "names,urls",
    [
        (["2025/a.mp4"], []),
        (["2024/a.mp4"], [URL]),
        (["2025/../a.mp4"], [URL]),
        (["2025/a.mp4"], ["https://example.invalid/a.mp4"]),
        (["2025/a.mp4", "2025/a.mp4"], [URL, URL + "?v=2"]),
        (["2025/a.mp4", "2025/b.mp4"], [URL, URL]),
    ],
)
def test_bad_manifest_rejected_before_io(names, urls):
    with pytest.raises(ValueError):
        video_manifest("2025", [{"seq": 1, "video_files": names, "video_urls": urls}])


def test_unknown_length_never_counts_as_verified(monkeypatch, tmp_path):
    monkeypatch.setattr(verify_videos, "SITE_VIDEOS", tmp_path)
    remote = Mock(side_effect=[None, 99, 3, 3])
    monkeypatch.setattr(verify_videos, "head_size", remote)
    videos = [
        Video(URL, name)
        for name in (
            "2024/i26c02-2.mp4",
            "2024/unknown.mp4",
            "2024/bad.mp4",
            "2025/i26c02-2.mp4",
            "2025/i26c07-2.mp4",
        )
    ]
    for year in ("2024", "2025"):
        root = tmp_path / year
        root.mkdir()
        for name in ("i27c02-2", "i27c02-3", "unknown", "bad"):
            (root / f"{name}.mp4").write_bytes(b"abc")
    (tmp_path / "2025/i26c07-2.mp4").write_bytes(b"xyz")
    assert verify_videos.verify(videos) == {
        "ok": 2,
        "missing": ["2024/i26c02-2.mp4"],
        "unknown": ["2024/unknown.mp4"],
        "mismatch": [("2024/bad.mp4", 3, 99)],
    }
    assert (tmp_path / "2024/i27c02-2.mp4").read_bytes() == b"abc"
    assert (tmp_path / "2025/i26c02-2.mp4").read_bytes() == b"abc"
    assert (tmp_path / "2025/i27c02-3.mp4").read_bytes() == b"abc"
    assert (tmp_path / "2025/i26c07-2.mp4").read_bytes() == b"xyz"


@pytest.mark.parametrize(
    "status,header,body,expected",
    [
        (206, "bytes 3-5/6", b"def", b"abcdef"),
        (200, "", b"new", b"new"),
        (416, "bytes */3", b"", b"abc"),
        (416, "bytes */2", b"", None),
        (416, "", b"", None),
        (206, "bytes 2-4/5", b"def", None),
        (206, "", b"def", None),
        (206, "bytes 3-4/5", b"def", None),
        (200, "", b"", None),
    ],
)
def test_resume_requires_matching_offset_and_size(
    monkeypatch, tmp_path, status, header, body, expected
):
    dest = tmp_path / "a.mp4"
    part = tmp_path / "a.mp4.part"
    part.write_bytes(b"abc")
    response = BytesIO(body)
    conn = Mock()
    request = Mock(
        return_value=(
            status,
            {"content-range": header, "content-length": str(len(body))},
            response,
            conn,
        )
    )
    monkeypatch.setattr(safe_http, "safe_request", request)
    if expected is None:
        with pytest.raises(RuntimeError):
            safe_http.download(URL, dest, retries=1)
        assert not dest.exists()
        assert part.read_bytes() == b"abc"
    else:
        assert safe_http.download(URL, dest, retries=1) == (200, len(expected))
        assert dest.read_bytes() == expected and not part.exists()
    assert request.call_args.kwargs["headers"]["Range"] == "bytes=3-"
    assert response.closed
    conn.close.assert_called_once()


def test_interrupted_response_resumes_at_the_first_unwritten_byte(
    monkeypatch, tmp_path
):
    dest = tmp_path / "a.mp4"
    dest.write_bytes(b"")
    request = Mock(
        side_effect=[
            (200, {"content-length": "6"}, BytesIO(b"abc"), Mock()),
            (206, {"content-range": "bytes 3-5/6"}, BytesIO(b"def"), Mock()),
        ]
    )
    monkeypatch.setattr(safe_http, "safe_request", request)
    monkeypatch.setattr(safe_http.time, "sleep", lambda _: None)
    assert safe_http.download(URL, dest, retries=2) == (200, 6)
    assert dest.read_bytes() == b"abcdef"
    assert "Range" not in request.call_args_list[0].kwargs["headers"]
    assert request.call_args_list[1].kwargs["headers"]["Range"] == "bytes=3-"
    assert safe_http.download(URL, dest, retries=1) == (200, 6)
    assert request.call_count == 2
