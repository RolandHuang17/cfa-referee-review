import ast
import importlib
import shutil
from datetime import datetime
import json
import re
from pathlib import Path
from unittest.mock import Mock

import pytest

import build_page
import build_quiz
import fetch_weekly
import build_scale
import build_stats
import fetch_issues
import gen_quiz_answers
import update_season
from lib import impact, safe_http
from lib.issue_sources import ISSUE_URL, SEASONS, require_article
from lib.jsonschema_lite import validate
from lib.pages import PAGE_FILES
from lib.paths import DATA, ROOT, SCRIPTS
from test_integrity import EXPECTED, EXPECTED_QUIZ
from validate_schemas import PAIRS


def read(name):
    return json.loads((DATA / name).read_bytes())


def test_season_registrations_are_complete():
    seasons = set(SEASONS)
    assert seasons == set(EXPECTED) == set(EXPECTED_QUIZ)
    assert seasons == set(build_stats.SEASONS) == set(build_page.SEASONS)
    assert seasons == set(update_season.IMPACT_BUILDERS)
    assert seasons == {p.name[6:-5] for p in DATA.glob("cases-*.json")}
    assert seasons == {p.name for p in (DATA / "issues").iterdir() if p.is_dir()}
    for prefix in ("season", "stats"):
        assert {p for p in PAGE_FILES if p.startswith(prefix + "-")} == {
            f"{prefix}-{year}.html" for year in seasons
        }
    assert (
        set(build_scale.PACKAGES)
        == set(build_scale.SCALE_SOURCE_URLS)
        == set(read("scale.json"))
    )
    assert all(
        u.startswith("https://www.thecfa.cn/")
        for u in build_scale.SCALE_SOURCE_URLS.values()
    )


@pytest.mark.parametrize("year", SEASONS)
def test_update_plan_and_video_mapping(year):
    commands = list(update_season.plan(year))
    assert [s for s, _, _ in commands] == [
        "fetch_issues.py",
        "rebuild_cases.py",
        update_season.IMPACT_BUILDERS[year],
        "generate_teams_catalog.py",
        "build_all.py",
        str(ROOT / "tests/test_integrity.py"),
    ]
    assert all(Path(SCRIPTS / entry).is_file() for entry, _, _ in commands)
    assert list(update_season.plan(year, skip_fetch=True)) == commands[1:]
    assert list(update_season.plan(year, discover=True))[1:] == commands
    data = read(f"cases-{year}.json")
    cases = data["cases"]
    assert data.get("season", year) == year
    assert [c["seq"] for c in cases] == list(range(1, len(cases) + 1))
    assert {c["issue"] for c in cases} == set(ISSUE_URL[year])
    expected_videos = sum(i["video_count"] for i in data["issues"])
    files = {}
    for case in cases:
        assert len(case["video_files"]) == len(case["video_urls"]), case["seq"]
        for name, url in zip(case["video_files"], case["video_urls"]):
            assert name.startswith(year + "/") and Path(name).suffix == ".mp4"
            assert name == year + "/" + Path(name).name and "\\" not in name
            assert url.startswith("https://videooss.thecfa.cn/")
            assert name not in files
            files[name] = url
    assert len(set(files.values())) == len(files) == expected_videos
    for row in data["issues"]:
        assert datetime.strptime(row["date"], "%Y%m%d").strftime("%Y") == year


@pytest.mark.parametrize("year", SEASONS)
def test_impacts_and_scores_match_published_scope(year):
    impact = read(f"impact-{year}.json")
    assert set(impact["scope"]) == {"中超联赛", "中甲联赛", "中乙联赛", "中国足协杯"}
    assert impact["swing"] == {"denied_goal": 1, "opp_goal_should_disallow": -1}
    cases = {c["seq"]: c for c in read(f"cases-{year}.json")["cases"]}
    for key, row in impact["impacts"].items():
        case = cases[int(key)]
        assert row["league"] in impact["scope"]
        assert (row["issue"], row["case_no"]) == (case["issue"], case["no"])
        for item in row["items"]:
            assert item["type"] in impact["type_labels"]
            assert item["swing"] == impact["swing"].get(item["type"], 0)
            assert item["swing"] == sum(
                build_stats.GOAL_DELTA.get(item["type"], (0, 0))
            )
    for key, row in read(f"match-scores-{year}.json")["scores"].items():
        assert row["source"].strip(), key
        assert all(type(row[k]) is int and row[k] >= 0 for k in ("h", "a")), key


@pytest.mark.parametrize(
    "filename,field,bad",
    [
        ("impact-2024.json", "type", "unknown"),
        ("impact-2025.json", "swing", 3),
        ("quiz-answers.json", "reviewed", 1),
        ("quiz-answers.json", "r", "unknown"),
    ],
)
def test_dynamic_keys_are_validated(filename, field, bad):
    schema = next(name for name, files in PAIRS if filename in files)
    spec = json.loads((ROOT / "schemas" / schema).read_bytes())
    data = read(filename)
    if "impacts" in data:
        target = next(iter(data["impacts"].values()))["items"][0]
    else:
        target = next(iter(data["answers"].values()))
    target[field] = bad
    assert any(f".{field}:" in p for p in validate(data, spec))


def test_quiz_drafting_protects_reviewed_answers(tmp_path, monkeypatch):
    target = tmp_path / "answers.json"
    approved = {
        "r": "penalty",
        "reviewed": True,
        "auto": False,
        "review_note": "人工校订",
    }
    target.write_text(json.dumps({"answers": {"2026-1": approved}}), encoding="utf8")
    monkeypatch.setattr(gen_quiz_answers, "OUT", target)
    monkeypatch.setattr(gen_quiz_answers, "collect", lambda: [("2026", {"seq": 1})])
    assert gen_quiz_answers.draft_all()[0]["2026-1"] == approved
    monkeypatch.setattr(gen_quiz_answers, "collect", lambda: [])
    with pytest.raises(ValueError, match="2026-1"):
        gen_quiz_answers.draft_all()
    monkeypatch.setattr(gen_quiz_answers, "REVIEW_DIR", tmp_path)
    (tmp_path / "overrides.tsv").write_text(
        "2026-1\tpenalty\tunknown\n", encoding="utf8"
    )
    original = target.read_bytes()
    with pytest.raises(ValueError, match="2026-1"):
        gen_quiz_answers.apply_review()
    assert target.read_bytes() == original


@pytest.mark.parametrize(
    "status,html",
    [
        (301, "page"),
        (404, "page"),
        (200, " "),
        (200, "." * 800 + "/UPGRADE/index.html"),
        (200, "<title>网站升级维护</title>"),
    ],
)
def test_failed_article_does_not_replace_archive(tmp_path, monkeypatch, status, html):
    with pytest.raises(ValueError):
        require_article(status, html)
    path = tmp_path / "2026/issue_01.html"
    path.parent.mkdir()
    path.write_bytes(b"previous")
    monkeypatch.setattr(fetch_issues, "ISSUES_DIR", tmp_path)
    monkeypatch.setattr(fetch_issues, "fetch_text", lambda url: (status, html))
    monkeypatch.setattr(fetch_issues.time, "sleep", lambda _: None)
    monkeypatch.setattr("sys.argv", ["fetch_issues.py", "2026", "1"])
    with pytest.raises(SystemExit, match="1"):
        fetch_issues.main()
    assert path.read_bytes() == b"previous"


def test_network_policy_applies_to_every_redirect(monkeypatch, tmp_path):
    conn = Mock()
    response = conn.getresponse.return_value
    response.status = 302
    response.getheader.return_value = "http://www.thecfa.cn/other"
    connect = Mock(return_value=conn)
    monkeypatch.setattr(safe_http, "_connect", connect)
    with pytest.raises(safe_http.SecurityError):
        safe_http.safe_request(ISSUE_URL["2026"][1])
    connect.assert_called_once()
    conn.close.assert_called_once()
    for url in (
        "https://example.org",
        "https://u:p@www.thecfa.cn",
        "https://www.thecfa.cn:444",
    ):
        with pytest.raises(safe_http.SecurityError):
            safe_http.safe_request(url)
    for host in ("www.youtube.com", "www.uefa.com"):
        with pytest.raises(safe_http.SecurityError):
            safe_http.download(f"https://{host}/abc", tmp_path / "file")
    with pytest.raises(ValueError):
        safe_http.fetch_text("https://www.thecfa.cn", retries=0)
    connect.assert_called_once()


def test_script_layout_and_shared_registries():
    assert (SCRIPTS / "lib/__init__.py").is_file()
    sources = {
        "ALIASES": "lib/team_names.py",
        "PAGES": "lib/pages.py",
        "PAGE_FILES": "lib/pages.py",
        "ISSUE_URL": "lib/issue_sources.py",
        "ALLOWED_HOSTS": "lib/safe_http.py",
        "ROOT": "lib/paths.py",
        "DECISION_ORDER": "lib/case_fields.py",
        "COMP_ALIAS": "lib/case_fields.py",
        "SWING": "lib/impact.py",
        "GOAL_DELTA": "lib/impact.py",
    }
    for p in SCRIPTS.rglob("*.py"):
        if p.parent not in (SCRIPTS, SCRIPTS / "lib"):
            continue
        tree = ast.parse(p.read_bytes(), filename=str(p))
        guards = [
            node
            for node in tree.body
            if isinstance(node, ast.If)
            and "__name__" in ast.unparse(node.test)
            and "__main__" in ast.unparse(node.test)
        ]
        assert bool(guards) == (p.parent == SCRIPTS), p
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Name)
                and isinstance(node.ctx, ast.Store)
                and node.id in sources
            ):
                assert p == SCRIPTS / sources[node.id], (p, node.id)
        if p.name.startswith("fetch_"):
            assert not any(
                isinstance(n, ast.alias) and n.name.endswith("_ZH_JSON")
                for n in ast.walk(tree)
            ), p


@pytest.mark.parametrize("year", SEASONS)
def test_annotations_replay_in_isolation(year, tmp_path, monkeypatch):
    source = DATA / f"cases-{year}.json"
    shutil.copyfile(source, tmp_path / source.name)
    monkeypatch.setattr(impact, "DATA", tmp_path)
    builder = importlib.import_module(Path(update_season.IMPACT_BUILDERS[year]).stem)
    builder.main()
    name = f"impact-{year}.json"
    assert (tmp_path / name).read_text(encoding="utf8") == (DATA / name).read_text(
        encoding="utf8"
    )


def test_annotation_coverage_fails_closed():
    wrong = [{"seq": 1, "referee_verdict": "wrong", "comp": "女超联赛"}]
    assert not impact.build_impact(wrong, {}, {1: "女超"})["impacts"]
    for included, excluded in [
        ({}, {}),
        ({1: []}, {1: "女超"}),
        ({1: []}, {}),
        ({}, {1: "女超", 2: "过期"}),
    ]:
        with pytest.raises(ValueError):
            impact.build_impact(wrong, included, excluded)
    with pytest.raises(ValueError, match="备注"):
        impact.build_impact([], {}, {}, notes={"中超|23|甲|乙": "调赛"})
    assert [
        impact.round_number(t) for t in ("第一轮", "第二十一轮", "第12轮", "半决赛")
    ] == [1, 21, 12, "半决赛"]


def test_unreviewed_axes_are_not_quizzed(tmp_path, monkeypatch):
    actual = read("quiz-answers.json")
    key = next(
        k for k, v in actual["answers"].items() if v.get("reviewed") and v.get("c")
    )
    actual["answers"][key]["reviewed"] = False
    for f in DATA.glob("*.json"):
        if f.name != "quiz-answers.json":
            shutil.copyfile(f, tmp_path / f.name)
    (tmp_path / "quiz-answers.json").write_text(json.dumps(actual), encoding="utf8")
    monkeypatch.setattr(build_quiz, "DATA", tmp_path)
    bank, *_ = build_quiz.build_bank()
    q = next(item for item in bank if item["k"] == key)
    assert "ans" not in q and "discipline_target" not in q
    assert set(actual["answers"]) <= {item["k"] for item in bank}
    assert dict(build_quiz.R_OPTIONS) == actual["rLabels"] == gen_quiz_answers.R_LABELS
    assert dict(build_quiz.C_OPTIONS) == actual["cLabels"] == gen_quiz_answers.C_LABELS


def test_rss_refuses_dtd_anywhere_and_oversized_input(monkeypatch):
    parse = Mock(side_effect=AssertionError("不应进入解析器"))
    monkeypatch.setattr(fetch_weekly.ET, "fromstring", parse)
    for feed in (
        " " * 5000 + "<!DOCTYPE feed><feed/>",
        "<!ENTITY x 'abc'>",
        "x" * (fetch_weekly.RSS_MAX + 1),
    ):
        assert fetch_weekly.parse_rss(feed) == []
    parse.assert_not_called()


def test_link_only_policy_on_redirect(monkeypatch):
    conn = Mock()
    response = conn.getresponse.return_value
    response.status = 302
    response.getheader.return_value = "https://www.youtube.com/watch?v=video"
    connect = Mock(return_value=conn)
    monkeypatch.setattr(safe_http, "_connect", connect)
    with pytest.raises(safe_http.SecurityError):
        safe_http.safe_request(ISSUE_URL["2026"][1], for_download=True)
    connect.assert_called_once()


def test_negative_scores_are_rejected_without_requiring_missing_scores():
    schema = json.loads((ROOT / "schemas/match-scores.schema.json").read_bytes())
    bad = {"scores": {"联赛|1|甲|乙": {"h": -1, "a": 0, "source": "赛报"}}}
    assert any("minimum" in e for e in validate(bad, schema))
    assert not validate({"scores": {}}, schema)
    assert not validate(
        {"scores": {"联赛|1|甲|乙": {"h": 0, "a": 0, "source": "赛报"}}}, schema
    )
    assert not validate({"x": None}, {"type": "object", "additionalProperties": True})
    assert validate({"x": None}, {"type": "object", "additionalProperties": False})


@pytest.mark.parametrize(
    "score",
    [
        None,
        {},
        {"source": 123, "h": 0, "a": 0},
        {"source": "待补", "h": 0, "a": 0},
        {"source": "赛报", "h": None, "a": 0},
        {"source": "", "h": 1, "a": 2},
        {"source": "赛报", "h": False, "a": 0},
    ],
)
def test_missing_score_does_not_become_a_goalless_draw(score):
    impacts, _, cases = build_stats.load("2026")
    row = impacts["impacts"]["1"]
    key = impact.match_key(row["league"], row["round"], row["home"], row["away"])
    match = build_stats.build_matches(impacts, {key: score}, cases)[key]
    assert match["score"] is None
    assert set(match["status"].values()) == {"pending"}
    assert "corrected_score" not in match


def test_chinese_rounds_share_the_stats_match_key():
    impacts, scores, cases = build_stats.load("2025")
    record = impacts["impacts"]["9"]
    key = impact.match_key(
        record["league"], record["round"], record["home"], record["away"]
    )
    assert record["match_note"] == impacts["match_notes"][key]
    assert build_page.rule_context(cases[9], scores, [])["date"] == scores[key]["date"]
    assert (
        build_stats.build_matches(impacts, scores, cases)[key]["match_note"]
        == record["match_note"]
    )


def test_valid_article_with_upgrade_insecure_requests_is_accepted():
    html = '<meta http-equiv="Content-Security-Policy" content="upgrade-insecure-requests">有效评议'
    assert require_article(200, html) == html


def test_weekly_sources_use_identifiers_and_separate_translations():
    lineup = read("weekly.json")
    keys = [s["key"] for s in fetch_weekly.SOURCES]
    assert len(keys) == len(set(keys))
    assert set(keys) == set(lineup["shows"]) == set(read("weekly-zh.json")["shows"])
    for source in fetch_weekly.SOURCES:
        if source.get("type") == "article":
            safe_http._validate_url(source["url"])
            continue
        channel = source.get("channel")
        playlists = source.get("playlists", [])
        assert channel or playlists
        if channel:
            assert re.fullmatch(r"UC[A-Za-z0-9_-]{22}", channel)
        for entry in playlists:
            assert re.fullmatch(r"[A-Za-z0-9_-]+", entry)
    ids = {entry["id"] for entry in lineup["episodes"]}
    assert len(ids) == len(lineup["episodes"])
    assert ids == set(read("weekly-zh.json")["items"])
    for entry in lineup["episodes"]:
        assert len(entry.get("desc", "")) <= 3500
        assert entry["date_src"] in {"approx", "exact"}
        if entry["date_src"] == "exact":
            datetime.strptime(entry["date"], "%Y-%m-%d")


def test_quiz_keys_are_unique_and_legacy_scale_links_survive():
    bank, *_ = build_quiz.build_bank()
    by_key = {q["k"]: q for q in bank}
    assert len(bank) == len(by_key)
    expected = {
        "1": "var",
        "2": "var",
        **{n: "highlights" for n in ("3", "4", "5", "7", "8", "9")},
    }
    for number, series in expected.items():
        assert by_key["sc-2025-" + number]["series"] == series
        assert by_key["sc-2025-reckless-" + number]["series"] == "reckless"
    assert by_key["sc-2025-highlights-1"]["series"] == "highlights"
    assert by_key["sc-2025-highlights-2"]["series"] == "highlights"
    html = (ROOT / "site" / "scale.html").read_text(encoding="utf8")
    scene_links = [
        f"h{q['s']}-{q['series']}-{q['id']}" for q in bank if q["t"] == "scale"
    ]
    assert len(scene_links) == len(set(scene_links))
    for anchor in scene_links:
        assert html.count(f'id="{anchor}"') == 1
    dup = {"t": "scale", "k": "sc-2025-1", "series": "var", "s": "2025", "id": "1"}
    with pytest.raises(ValueError, match="重复"):
        build_quiz._separate_scale_keys([dup.copy(), dup.copy()])


@pytest.mark.parametrize("year", SEASONS)
def test_learning_paths_resolve_to_distinct_eligible_cases(year):
    cases = read(f"cases-{year}.json")["cases"]
    rules = {p["id"]: p["rule"] for p in read("paths.json")["paths"]}
    paths = build_page.build_paths(cases)
    assert set(rules) == {p["id"] for p in paths}
    assert paths == build_page.build_paths(list(reversed(cases)))
    by_seq = {
        c["seq"]: c for c in cases if c["video_files"] and c["conclusion"].strip()
    }
    for p in paths:
        seqs = p["seqs"]
        assert seqs and len(set(seqs)) == len(seqs)
        choices = [by_seq[n] for n in seqs]
        rule = rules[p["id"]]
        if rule["type"] == "category":
            assert all(c["category"] == rule["cat"] for c in choices)
        if rule["type"] == "recent_wrong":
            assert all(c["referee_verdict"] == "wrong" for c in choices)
        if rule["type"] == "cat_top":
            assert all(
                sum(c["category"] == cat for c in choices) <= rule["n"]
                for cat, _, _ in build_page.CATEGORY_ORDER
            )
        else:
            assert len(seqs) <= rule["n"]
