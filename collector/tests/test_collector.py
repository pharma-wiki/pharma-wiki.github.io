import io
import json
import time
import types
import zipfile

import pytest

from collector import hwpx, main, summarize
from collector.sources import kp, mfds_guide, mhra

RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/" version="2.0"><channel><title>제개정고시등</title>
<item><title>「가상제제 기준 및 시험방법」 일부개정고시(제2026-81호, 2026.12.8.)</title><link>https://www.mfds.go.kr/brd/m_207/view.do?seq=1</link>
<content:encoded>가상제제 고시 본문</content:encoded><pubDate>Mon, 07 Dec 2026 22:01:44 GMT</pubDate><guid isPermaLink="false">data0008_1</guid></item>
<item><title>「식품의 기준 및 규격」 일부개정고시</title><link>https://www.mfds.go.kr/brd/m_207/view.do?seq=2</link>
<pubDate>Mon, 07 Dec 2026 09:00:00 GMT</pubDate><guid isPermaLink="false">data0008_2</guid></item>
</channel></rss>"""
PAGE = """<strong>고시(제2026-81호).hwpx</strong>
  <a href="./down.do?brd_id=data0008&amp;seq=1&amp;data_tp=A&amp;file_seq=1" class="x">다운받기</a>"""
LINES = ["별표 4 가나다정의 정량법을 다음과 같이 한다.", "일반시험법 중 엔도톡신시험법 제3법을 신설한다.", "제1조(시행일) 이 고시는 고시한 날부터 시행한다."]


def make_hwpx(lines):
    ns = 'xmlns:hp="urn:p" xmlns:hs="urn:s"'
    cell = "<hp:p><hp:run><hp:tbl><hp:tc><hp:p><hp:run><hp:t>표 안 글자</hp:t></hp:run></hp:p></hp:tc></hp:tbl></hp:run></hp:p>"
    xml = f"<hs:sec {ns}>" + "".join(f"<hp:p><hp:run><hp:t>{x}</hp:t></hp:run></hp:p>" for x in lines) + cell + "</hs:sec>"
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("Contents/section0.xml", xml)
    return b.getvalue()


def fake_get(url, **_):
    return RSS.encode() if "rss" in url else make_hwpx(LINES) if "down.do" in url else PAGE.encode()


def answer(**over):
    d = {"title": "가상제제 일부개정(제2026-81호)", "sum": "가나다정의 정량법이 바뀝니다. 2026년 12월 8일부터 시행됩니다.",
         "items": [{"name_ko": "가나다정", "name_en": None, "change": "정량법"}],
         "gen": [{"name": "엔도톡신시험법", "change": "제3법 신설"}], "eff": "2026-12-08",
         "head": "엔도톡신시험에 제3법이 생겼습니다", "topic": "vials",
         "chg": [{"name": "엔도톡신시험법", "before": "규정 없음", "after": "제3법 신설", "todo": {"QC": "시험법 검토", "QA": None, "DI": None}}],
         "todo": {"QC": "시험기준서 확인", "QA": "변경관리 검토", "DI": None}}
    return json.dumps({**d, **over}, ensure_ascii=False)


def test_hwpx_text_once():
    assert hwpx.text(make_hwpx(["가", "나"])) == "가\n나\n표 안 글자"


def test_fetch_filters_and_uses_korean_date():
    total, found = kp.fetch("kp_final", get=fake_get)
    assert total == 2 and len(found) == 1
    e = found[0]
    assert e["posted"] == "2026-12-08" and e["short"] == "가상제제 2026-81" and e["all"] is None
    assert e["files"][0]["url"] == "https://www.mfds.go.kr/brd/m_207/down.do?brd_id=data0008&seq=1&data_tp=A&file_seq=1"


def test_empty_feed_and_changed_attachment_markup_are_failures():
    with pytest.raises(ValueError):
        kp.parse_feed("<rss><channel/></rss>")
    with pytest.raises(ValueError):
        kp.parse_files('<b>a.hwpx</b><a href="./down.do?x=1">', "https://www.mfds.go.kr/brd/m_207/view.do?seq=1")


@pytest.mark.parametrize("text,kind,want", [
    ("제1조(시행일) 이 고시는 고시한 날부터 시행한다.", "확정", ("2026-06-29", False)),
    ("제1조(시행일) 이 고시는 고시 후 3개월이 경과한 날부터 시행한다. 다만, 별표 4는 고시한 날부터 시행한다.", "확정", ("2026-09-29", True)),
    ("제1조(시행일) 이 고시는 2027년 1월 1일부터 시행한다.", "확정", ("2027-01-01", False)),
    ("제1조(시행일) 이 고시는 고시한 날부터 시행한다.", "행정예고", (None, False)),
    ("시행일 언급 없음", "확정", (None, False)),
])
def test_effective(text, kind, want):
    assert kp.effective(text, kind, kp.issued_date("고시(2026.6.29.)", "2026-06-30")) == want


def test_whole_text_only_for_the_pharmacopoeia_itself():
    assert kp.whole_text("「대한민국약전」 전부개정고시 (제2026-44호)", "확정")
    assert not kp.whole_text("「대한민국약전외한약(생약)규격집」 전부개정고시", "확정")
    assert not kp.whole_text("「대한민국약전」 일부개정고시", "확정")


def test_validate_drops_ungrounded_names_and_rejects_made_up_numbers():
    src = "2026.12.8. 제2026-81호\n" + "\n".join(LINES)
    items = [{"name_ko": "가나다정", "name_en": "Made Up Tablets", "change": "정량법"}, {"name_ko": "없는정", "name_en": None, "change": ""}]
    d = summarize.validate(answer(items=items), src)
    assert d["items"] == [["", "가나다정", "정량법"]] and d["gen"] == ["엔도톡신시험법 (제3법 신설)"]
    assert d["eff"] == "2026-12-08"
    assert summarize.validate(answer(eff="2027-03-01"), src)["eff"] is None
    assert summarize.validate(answer(sum="모두 10개 품목이 바뀝니다."), src + "\n내소산 등 10품목의 정량법")
    gen = summarize.validate(answer(gen=[{"name": "별표 6 일반시험법 엔도톡신시험법", "change": ""}]), src)["gen"]
    assert gen == ["엔도톡신시험법"]
    for bad in (answer(sum="모두 81개 품목이 바뀝니다."), answer(sum="2027년 5월 1일에 시행됩니다."), answer(sum="한도가 0.35%로 바뀝니다."), "{}", "not json", answer(items="x")):
        with pytest.raises(summarize.Invalid):
            summarize.validate(bad, src)


@pytest.fixture
def data(tmp_path, monkeypatch):
    src = {"id": "kp_final", "ph": "KP", "name": "고시", "url": "u", "mode": "auto", "last_attempt": None, "last_success": None, "error": None}
    for n, v in (("notices", []), ("seen", {}), ("status", {"sources": [src, {"id": "usp", "mode": "manual"}], "summary": {}})):
        (tmp_path / f"{n}.json").write_text(json.dumps(v), encoding="utf-8")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(main, "SOURCES", {"kp_final": types.SimpleNamespace(
        fetch=lambda s: kp.fetch(s, get=fake_get), source_text=lambda e, n: kp.source_text(e, n, get=fake_get), dates=kp.dates)})
    return tmp_path


def fake_api(monkeypatch, replies):
    """replies의 값이 정수면 그 상태 코드의 API 오류를 낸다."""
    calls = []

    def create(**kw):
        calls.append(kw)
        reply = replies[min(len(calls), len(replies)) - 1]
        if isinstance(reply, int):
            e = summarize.APIError("오류", None, body=None)
            e.status_code = reply
            raise e
        return types.SimpleNamespace(status="completed", output_text=reply, usage=None)
    monkeypatch.setattr(summarize.genai, "Client", lambda **_: types.SimpleNamespace(interactions=types.SimpleNamespace(create=create)))
    return calls


CFG = {"summary_models": ["first", "second"], "summary_thinking": "medium", "summary_timeout": 0.5, "summary_max_tries": 3, "summary_max_per_run": 5, "source_max_chars": 1000}


def read(data, name):
    return json.loads((data / f"{name}.json").read_text(encoding="utf-8"))


def test_run_summarizes_once(data, monkeypatch):
    calls = fake_api(monkeypatch, [answer()])
    assert main.run(data, CFG) == 0 and main.run(data, CFG) == 0
    assert len(calls) == 1 and calls[0]["model"] == "first"
    n = read(data, "notices")[0]
    assert n["eff"] == "2026-12-08" and n["items"] == [["", "가나다정", "정량법"]] and n["sum"]
    assert read(data, "status")["sources"][0]["error"] is None


def test_invalid_summary_keeps_title_and_link_and_stops_after_max_tries(data, monkeypatch):
    calls = fake_api(monkeypatch, ["{}"])
    for _ in range(5):
        assert main.run(data, CFG) == 0
    n = read(data, "notices")[0]
    assert len(calls) == 6 and n["sum"] is None and n["title"].startswith("「가상제제") and n["url"]


def test_missing_key_is_reported_then_filled_in(data, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")
    assert main.run(data, CFG) == 1
    assert read(data, "notices")[0]["sum"] is None and read(data, "status")["summary"]["error"]
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    fake_api(monkeypatch, [answer()])
    assert main.run(data, CFG) == 0
    assert read(data, "notices")[0]["sum"] and read(data, "status")["summary"]["error"] is None


def test_source_failure_is_recorded_and_old_notices_stay(data, monkeypatch):
    fake_api(monkeypatch, [answer()])
    main.run(data, CFG)
    ok = read(data, "status")["sources"][0]["last_success"]

    def boom(_):
        raise TimeoutError("응답 없음")
    main.SOURCES["kp_final"].fetch = boom
    assert main.run(data, CFG) == 1
    s = read(data, "status")["sources"][0]
    assert "응답 없음" in s["error"] and s["last_success"] == ok and len(read(data, "notices")) == 1


def test_bad_attachment_still_lists_the_notice(data, monkeypatch):
    fake_api(monkeypatch, [answer()])
    main.SOURCES["kp_final"].source_text = lambda e, n: kp.source_text(e, n, get=lambda u: b"<html>error</html>")
    assert main.run(data, CFG) == 1
    assert read(data, "notices")[0]["sum"] is None and "첨부" in read(data, "status")["sources"][0]["error"]


def test_second_model_is_used_when_the_first_is_over_quota(data, monkeypatch):
    calls = fake_api(monkeypatch, [429, answer()])
    assert main.run(data, CFG) == 0
    assert [c["model"] for c in calls] == ["first", "second"] and read(data, "notices")[0]["sum"]


def test_busy_server_waits_quietly_then_reports_after_a_day(data, monkeypatch):
    fake_api(monkeypatch, [429])
    assert main.run(data, CFG) == 0
    assert read(data, "status")["summary"] == {"model": "first", "pending": 1, "error": None}
    seen = read(data, "seen")
    assert seen["kp_data0008_1"]["tries"] == 0
    seen["kp_data0008_1"]["since"] = "2020-01-01T00:00:00+09:00"
    (data / "seen.json").write_text(json.dumps(seen), encoding="utf-8")
    assert main.run(data, CFG) == 1
    assert "한도" in read(data, "status")["summary"]["error"]
    fake_api(monkeypatch, [answer()])
    assert main.run(data, CFG) == 0 and read(data, "status")["summary"]["pending"] == 0


def test_wrong_key_is_reported_at_once(data, monkeypatch):
    fake_api(monkeypatch, [403])
    assert main.run(data, CFG) == 1


def test_hanging_server_does_not_block_the_run(data, monkeypatch):
    fake_api(monkeypatch, [answer()])
    monkeypatch.setattr(summarize, "genai", types.SimpleNamespace(Client=lambda **_: types.SimpleNamespace(
        interactions=types.SimpleNamespace(create=lambda **_: time.sleep(30)))))
    start = time.monotonic()
    assert main.run(data, CFG) == 0 and time.monotonic() - start < 10


def test_old_summary_stays_while_the_same_notice_is_redone(data, monkeypatch):
    fake_api(monkeypatch, [answer()])
    main.run(data, CFG)
    (data / "seen.json").write_text("{}", encoding="utf-8")
    fake_api(monkeypatch, [503])
    main.run(data, CFG)
    n = read(data, "notices")[0]
    assert n["sum"] and n["items"] and read(data, "seen")["kp_data0008_1"]["state"] == "pending"


def test_compare_table_keeps_which_side_each_cell_is_on():
    ns = 'xmlns:hp="urn:p" xmlns:hs="urn:s"'
    p = lambda t: f"<hp:p><hp:run><hp:t>{t}</hp:t></hp:run></hp:p>"
    row = lambda a, b: f"<hp:tr><hp:tc>{p(a)}</hp:tc><hp:tc>{p(b)}</hp:tc></hp:tr>"
    xml = f"<hs:sec {ns}>{p('앞')}<hp:p><hp:run><hp:tbl>{row('현   행', '개 정 안')}{row('참게', '투구게')}</hp:tbl></hp:run></hp:p>{p('뒤')}</hs:sec>"
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("Contents/section0.xml", xml)
    assert hwpx.text(b.getvalue()) == "앞\n[현행] 참게\n[개정안] 투구게\n뒤"


def test_changes_are_checked_against_the_source():
    src = "2026.12.8. 제2026-81호\n" + "\n".join(LINES)
    t = {"QC": "5회 반복 시험", "QA": "변경관리", "DI": None}
    rows = [{"name": "엔도톡신시험법", "before": None, "after": "제3법 신설", "todo": t}, {"name": "정량법", "before": "0.5 mL", "after": "1.5 mL", "todo": t}]
    d = summarize.validate(answer(chg=rows, head="한도가 99%로 바뀝니다", todo=t, topic="없는그림"), src)
    assert d["chg"] == [{"k": "엔도톡신시험법", "a": None, "b": "제3법 신설", "todo": {"QA": "변경관리"}}]
    assert d["head"] is None and d["topic"] is None and d["todo"] == {"QA": "변경관리"}
    with pytest.raises(summarize.Invalid):
        summarize.validate(answer(chg=[{"name": "엔도톡신시험법"}]), src)


def test_guides_are_filtered_by_title_and_date():
    item = lambda t, d: f"<item><title>{t}</title><link>https://www.mfds.go.kr/brd/m_1060/view.do?seq=1</link><pubDate>{d} 00:00:00 GMT</pubDate><guid>{t}</guid></item>"
    new, old = "Tue, 01 Dec 2026", "Tue, 01 Sep 2026"
    rss = "<rss><channel>" + item("의약품 제조방법 변경관리", new) + item("인공지능을 활용한 의약품 개발", new) + item("화장품 품질 안내", new) + item("의약품 품질 안내", old) + "</channel></rss>"
    total, found = mfds_guide.fetch("guide_public", get=lambda u: rss.encode() if "rss" in u else b"", today=main.dt.date(2026, 12, 11))
    assert total == 4 and [(f["title"], f["cat"]) for f in found] == [("의약품 제조방법 변경관리", "품질·GMP"), ("인공지능을 활용한 의약품 개발", "DI")]


def test_mhra_blog_picks_gmp_posts():
    post = lambda n, t, tag: f'<entry><title>{t}</title><link rel="alternate" href="https://mhrainspectorate.blog.gov.uk/2026/11/0{n}/x/"/><published>2026-11-0{n}T00:00:00Z</published><category term="{tag}"/><content type="html">&lt;p&gt;One&lt;/p&gt;&lt;p&gt;Two&lt;/p&gt;</content></entry>'
    xml = '<feed xmlns="http://www.w3.org/2005/Atom">' + post(1, "Packaging", "GMP") + post(2, "Trials", "Clinical Trials") + post(3, "Use of AI", "GxP") + "</feed>"
    total, found = mhra.fetch("mhra", get=lambda u: xml.encode(), today=main.dt.date(2026, 12, 11))
    assert total == 3 and [(f["title"], f["cat"]) for f in found] == [("Packaging", "품질·GMP"), ("Use of AI", "DI")]
    assert found[0]["body"].split() == ["One", "Two"]


def test_new_format_redoes_old_summaries_and_the_per_run_cap_defers(data, monkeypatch):
    fake_api(monkeypatch, [answer()])
    main.run(data, CFG)
    seen = read(data, "seen")
    seen["kp_data0008_1"].pop("ver")
    (data / "seen.json").write_text(json.dumps(seen), encoding="utf-8")
    calls = fake_api(monkeypatch, [answer(head="새 배너 문구입니다")])
    assert main.run(data, {**CFG, "summary_max_per_run": 0}) == 0 and not calls
    assert read(data, "notices")[0]["head"] == "엔도톡신시험에 제3법이 생겼습니다" and read(data, "status")["summary"]["pending"] == 1
    assert main.run(data, CFG) == 0 and read(data, "notices")[0]["head"] == "새 배너 문구입니다"


def test_english_month_names_count_as_numbers_in_the_source():
    d = summarize.validate(answer(sum="2026년 10월 28일 시행된 해설서입니다.", todo={"QC": None, "QA": "해설서를 확인하십시오.", "DI": None}), "제2026-81호 entered into force on 28 October 2026")
    assert "10월" in d["sum"] and d["todo"] == {"QA": "해설서를 확인합니다."}
    with pytest.raises(summarize.Invalid):
        summarize.validate(answer(sum="2026년 11월 28일 시행된 해설서입니다."), "제2026-81호 entered into force on 28 October 2026")


def test_names_the_model_left_out_are_filled_from_the_source():
    text = """별표 4 아이비엽30%에탄올건조엑스 정의 정량법 중 “이 약을”을 “이 약 20 정을”로 한다.
[현행] 사향 / (麝香) / Moschus
[개정안] 사향 / (麝香) / Moschus
[현행] 성분 채혈 혈소판 / Platelets, Pheresis / 1. (생략)
[개정안] 성분 채혈 혈소판-백혈구 / Platelets-Leukocytes, Pheresis / 1. (생략)
[현행] [별표 1]Ⅰ. 통칙 / 1. (생략)
[현행] 엔도톡신시험법 / (1) 이 약은"""
    n = {"source": "kp_final", "items": [["", "아이비엽30%에탄올건조엑스", "정량법"], ["", "성분 채혈 혈소판", "무균시험"]], "gen": ["엔도톡신시험법 (제3법 신설)"]}
    main.fill_names(n, text)
    assert "source" not in n
    assert [i[1] for i in n["items"]] == ["아이비엽30%에탄올건조엑스 정", "성분 채혈 혈소판", "사향", "성분 채혈 혈소판-백혈구"]
    assert n["items"][1] == ["Platelets, Pheresis", "성분 채혈 혈소판", "무균시험"]
    assert n["gen"] == ["엔도톡신시험법 (제3법 신설)", f"통칙 ({main.NAMED})"]
