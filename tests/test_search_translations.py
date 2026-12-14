import json
import re

import pytest

import build_ifab
import build_hns
import build_search
from lib.paths import DATA, SITE
from lib.translations import ifab_block, hns_incident


def paragraph(text):
    return {"k": "p", "t": text}


def test_all_bilingual_targets_resolve():
    docs = build_search.build_docs()
    assert all(len(row) == 5 and all(isinstance(v, str) for v in row) for row in docs)
    assert {row[0] for row in docs} == {g[0] for g in build_search.GROUPS}
    inline = (
        (SITE / "search.html").read_text(encoding="utf8").split("const DOCS = ", 1)[1]
    )
    assert json.JSONDecoder().raw_decode(inline)[0] == [list(row) for row in docs]
    targets = [row[3] for row in docs if row[1] in ("IFAB", "HNS") and row[0] == "intl"]
    assert len(set(targets)) == len(targets)
    ifab = json.loads((DATA / "ifab.json").read_bytes())
    hns = json.loads((DATA / "hns.json").read_bytes())
    expected = {f"ifab.html#{x['id']}" for x in ifab["sections"] + ifab["extras"]}
    expected.update(f"ifab.html#faq-{q['id']}" for q in ifab["faq"])
    expected.update(
        f"hns.html#hns-{r['id']}-{i['no']}"
        for r in hns["rounds"]
        for i in r["incidents"]
    )
    assert set(targets) == expected
    by_target = {row[3]: row[4] for row in docs}
    for doc in ifab["sections"] + ifab["extras"]:
        searchable = by_target["ifab.html#" + doc["id"]]
        for q in doc.get("faq", []):
            for key in ("q", "a"):
                assert " ".join(q[key].lower().split()) in searchable
        for block in doc["blocks"]:
            for item in block["items"]:
                assert " ".join(item["t"].lower().split()) in searchable
    for page in ("ifab.html", "hns.html"):
        html = (SITE / page).read_text(encoding="utf-8")
        for url in targets:
            if url.startswith(page + "#"):
                assert html.count(f'id="{url.split("#")[1]}"') == 1, url


@pytest.mark.parametrize(
    "zh",
    [
        [],
        [paragraph("残缺")],
        [paragraph("残缺")] * 3,
        [paragraph("残缺"), paragraph("  ")],
        [paragraph("残缺"), {"k": "li", "t": "错位"}],
    ],
)
def test_ifab_falls_back_by_block_and_by_faq(zh):
    blocks = [
        {"h": "", "items": [paragraph("First"), paragraph("Last")]},
        {"h": "Adjacent", "items": [paragraph("Next")]},
    ]
    q = {"id": "q1", "q": "Question", "a": "Answer"}
    doc = {"id": "guide", "h": "Guidelines", "blocks": blocks, "faq": [q]}
    row = {
        "h": "指南",
        "blocks": {
            "_head": zh,
            "Adjacent": {"h": "相邻", "items": [paragraph("相邻正文")]},
        },
        "faq": {"q1": {"q": "不全", "a": ""}},
    }
    pages = list(
        build_search._ifab_docs(
            {"extras": [doc], "faq": [q]},
            {"extras": {"guide": row}, "faq": {"q1": {"q": "主问", "a": "主答"}}},
        )
    )
    assert len(pages) == 2
    title, anchor, text = pages[1]
    assert title.endswith("指南") and anchor == "guide"
    assert all(
        t in text
        for t in (
            "Guidelines",
            "Adjacent",
            "相邻",
            "First",
            "Last",
            "Next",
            "相邻正文",
            "Question",
            "Answer",
        )
    )
    assert "残缺" not in text and "不全" not in text
    assert pages[0][1] == "faq-q1"
    assert all(t in pages[0][2] for t in ("主问", "主答", "Question", "Answer"))
    html = build_ifab.render_doc_body(blocks, row, "guide")
    assert "<p>First</p>" in html and "<p>Last</p>" in html and "残缺" not in html


def test_hns_round_scoping_and_inline_roundtrip(monkeypatch, tmp_path):
    url = "hns.html#hns-"
    source, target = tmp_path / "hns.json", tmp_path / "hns-zh.json"
    monkeypatch.setattr(build_search, "SITE", tmp_path)
    monkeypatch.setattr(build_search, "HNS_JSON", source)
    monkeypatch.setattr(build_search, "HNS_ZH_JSON", target)
    marker = '"</ScRiPt><b>回合</b>\nEND'
    source.write_text(
        json.dumps(
            {
                "rounds": [
                    {
                        "id": n,
                        "title": f"Round{n}",
                        "incidents": [
                            {
                                "no": 1,
                                "paras": [paragraph(f"First{n}"), paragraph(marker)],
                            }
                        ],
                    }
                    for n in (1, 2)
                ]
            }
        ),
        encoding="utf8",
    )
    target.write_text(
        json.dumps(
            {
                "rounds": {
                    "1": {
                        "title": "首轮",
                        "incidents": {
                            "1": {"paras": [paragraph("译首"), paragraph("译末")]}
                        },
                    },
                    "2": {"incidents": {"1": {"paras": [paragraph("残缺")]}}},
                }
            }
        ),
        encoding="utf8",
    )
    build_search.main()
    html = (tmp_path / "search.html").read_text(encoding="utf8")
    payload = re.search(r"const DOCS = (.*);", html)[1]
    assert "</script" not in payload.lower()
    docs = {r[3]: r for r in json.loads(payload)}
    first, second = docs[url + "1-1"], docs[url + "2-1"]
    assert "首轮" in first[2]
    assert all(
        t in first[4] for t in ("first1", "译首", "译末", "</script><b>回合</b> end")
    )
    assert "first2" in second[4]
    assert all(t not in second[4] for t in ("first1", "译末", "残缺"))


@pytest.mark.parametrize(
    "defect", ["absent", "short", "surplus", "blank", "mismatched", "invalid"]
)
def test_hns_incomplete_translation_is_never_rendered(defect):
    incident = {"no": 4, "paras": [paragraph("Prvi"), paragraph("Drugi")]}
    paras = [paragraph("第一段"), paragraph("第二段")]
    bad = {"paras": paras, "type": "不能泄漏的译文"}
    if defect == "absent":
        del bad["paras"]
    elif defect == "short":
        paras.pop()
    elif defect == "surplus":
        paras.append(paragraph("多余"))
    elif defect == "blank":
        paras[1]["t"] = " \n\t"
    elif defect == "mismatched":
        paras[0]["k"] = "li"
    else:
        bad = "错误类型"
    good = {"paras": [paragraph("甲"), paragraph("乙")]}
    layer = {"incidents": {"4": bad, "5": good}}
    assert hns_incident(layer, dict(incident, no=5)) == good
    chosen = hns_incident(layer, incident)
    assert chosen == {}
    html = build_hns.render_body(incident, chosen, 1)
    assert "第一段" not in html and "第二段" not in html
    assert "Prvi" in html and "Drugi" in html


def test_complete_main_and_nested_questions_and_block_boundaries():
    q = {"id": "q1", "q": "Question", "a": "Answer"}
    tail = "长" * 1800 + "结尾"
    blocks = [
        {"h": "", "items": [paragraph("Source first")]},
        {"h": "Named", "items": [paragraph("X" * 1800 + "Tail")]},
    ]
    doc = {"id": "p", "h": "Source header", "blocks": blocks, "faq": [q]}
    named = {"h": "具名", "items": [paragraph(tail)]}
    translated = {
        "h": "配套",
        "blocks": {"_head": [paragraph("首行")], "Named": named},
        "faq": {"q1": {"q": "子问", "a": "子答"}},
    }
    source = {"extras": [doc], "faq": [q]}
    layer = {"extras": {"p": translated}, "faq": {"q1": {"q": "半句", "a": " "}}}
    (title, anchor, main), (heading, link, body) = list(
        build_search._ifab_docs(source, layer)
    )
    assert anchor == "faq-q1" and link == "p"
    assert "Question" in title and "半句" not in main
    assert "配套" in heading
    assert all(
        word in body
        for word in (
            "Source header",
            "Source first",
            "首行",
            "Named",
            "具名",
            "Tail",
            "结尾",
            "子问",
            "子答",
            "Question",
            "Answer",
        )
    )
    for missing in ("h", "items"):
        translated["blocks"]["Named"] = {k: v for k, v in named.items() if k != missing}
        assert ifab_block(blocks[1], translated) == ("", [])
        text = list(build_search._ifab_docs(source, layer))[1][2]
        assert (
            "具名" not in text
            and "结尾" not in text
            and "首行" in text
            and "Tail" in text
        )


def test_bilingual_html_escapes_both_languages_exactly_once():
    html = build_ifab.pair("规则 <甲> & 乙", "Rule <A> & B")
    assert "规则 &lt;甲&gt; &amp; 乙" in html
    assert "Rule &lt;A&gt; &amp; B" in html
    assert "&amp;amp;" not in html


def test_translation_keys_are_scoped_and_unique():
    def same_keys(records, translated):
        ids = list(records)
        assert len(ids) == len(set(ids))
        assert set(ids) == set(translated)

    source, zh = [
        json.loads((DATA / name).read_bytes()) for name in ("ifab.json", "ifab-zh.json")
    ]
    same_keys((q["id"] for q in source["faq"]), zh["faq"])
    for key in ("sections", "extras"):
        same_keys((page["id"] for page in source[key]), zh[key])
        for page in source[key]:
            target = zh[key][page["id"]]
            same_keys((b.get("h") or "_head" for b in page["blocks"]), target["blocks"])
            same_keys((q["id"] for q in page.get("faq", [])), target.get("faq", {}))

    hns, translations = [
        json.loads((DATA / name).read_bytes()) for name in ("hns.json", "hns-zh.json")
    ]
    same_keys((str(r["id"]) for r in hns["rounds"]), translations["rounds"])
    for r in hns["rounds"]:
        row = translations["rounds"][str(r["id"])]
        same_keys((str(i["no"]) for i in r["incidents"]), row["incidents"])


def test_complete_bilingual_titles_survive_search_and_blank_fallback():
    indexed = {r[3]: r[2] for r in build_search.build_docs()}
    translated = json.loads((DATA / "ifab-zh.json").read_bytes())
    for key, q in translated["faq"].items():
        assert indexed["ifab.html#faq-" + key].endswith(q["q"])
    original = "Official question " * 9 + "finish?"
    faq = {"faq": [{"q": original, "a": "answer", "id": "long"}]}
    for question in ["", " \n ", "题干" * 60 + "请判断？"]:
        layer = {"faq": {"long": {"q": question, "a": "答案"}}}
        ((title, anchor, text),) = build_search._ifab_docs(faq, layer)
        assert anchor == "faq-long" and original in text
        assert title.endswith(question if question.strip() else original)
