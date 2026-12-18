import pytest

from collector.sources import jp_notice as jn
from collector.sources import mail

INDEX = ('<li><a href="/rs-std-jp/standards-development/jp/0262.html"><span>第二十改正　作成基本方針・施行通知・正誤表</span></a></li>'
         '<li><a href="/rs-std-jp/standards-development/jp/0258.html"><span>第十九改正　作成基本方針・施行通知・正誤表</span></a></li>'
         '<li><a href="/rs-std-jp/standards-development/jp/0259.html"><span>第十八改正　作成基本方針・施行通知・正誤表</span></a></li>'
         '<a href="/rs-std-jp/standards-development/jp/0258.html">第十九改正 作成基本方針・施行通知・正誤表</a>')

HEAD = '<tr><th scope="col">通知番号等</th><th scope="col">通知名称</th><th scope="col">備考</th></tr>'
EMPTY = '<tr><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td></tr>'


def table(*rows):
    return f'<table class="normal-table"><tbody>{HEAD}{"".join(rows)}</tbody></table>'


def tr(date, issuer, href, title, note="&nbsp;"):
    return f'<tr><td>{date}<br />\n{issuer}</td><td><a href="{href}">{title}[259KB]</a></td><td>{note}</td></tr>'


JP19 = ("<h3>作成基本方針</h3>" + table(tr("2021年（令和3年）10月25日", "事務連絡", "/files/000243384.pdf", "第十九改正日本薬局方作成基本方針について"))
        + "<h3>局方施行通知</h3>" + table(
            tr("2026年（令和8年）4月30日", "厚生労働省医薬局医薬品審査管理課<br />事務連絡", "/files/000280500.pdf",
               "「第十九改正日本薬局方の制定等について」の訂正について"),
            tr("2026年（令和8年）4月10日", "厚生労働省医薬局長通知<br />医薬発0410第1号", "/files/000280166.pdf",
               "第十九改正日本薬局方の制定等について", "2026年（令和8年）厚生労働省告示第193号"))
        + "<p>（注1）<a href='/files/1.pdf'>参考</a></p>"
        + "<h3>日本薬局方正誤表</h3>" + table(
            tr("2026年（令和8年）9月30日", "事務連絡", "/files/000283043.pdf", "第十九改正日本薬局方正誤表の送付について（その2）")))
JP20 = ("<h3>作成基本方針</h3>" + table(tr("2026年（令和8年）10月9日", "事務連絡", "/files/000283200.pdf", "第二十改正日本薬局方作成基本方針について"))
        + "<h3>局方施行通知</h3>" + table(EMPTY) + "<h3>日本薬局方正誤表</h3>" + table(EMPTY))


def get_for(pages):
    return lambda url: pages[url.rsplit("/", 1)[-1]].encode()


def test_find_pages_takes_newest_editions_once():
    assert jn.find_pages(INDEX) == [(jn.BASE + "/rs-std-jp/standards-development/jp/0262.html", "第二十改正"),
                                    (jn.BASE + "/rs-std-jp/standards-development/jp/0258.html", "第十九改正")]
    with pytest.raises(ValueError):
        jn.find_pages("<a href='/x.html'>日本薬局方</a>")


def test_parse_rows_skips_header_and_empty_rows():
    rows = jn.parse(JP19)
    assert [(r["kind"], r["posted"]) for r in rows] == [("공지", "2021-10-25"), ("확정", "2026-04-30"), ("확정", "2026-04-10"), ("정오표", "2026-09-30")]
    assert rows[2]["title"] == "第十九改正日本薬局方の制定等について" and rows[2]["url"] == jn.BASE + "/files/000280166.pdf"
    assert rows[2]["issuer"] == "厚生労働省医薬局長通知 医薬発0410第1号" and "告示第193号" in rows[2]["note"]
    assert jn.parse(JP20)[0]["posted"] == "2026-10-09"


def test_parse_changed_table_is_a_failure():
    with pytest.raises(ValueError):
        jn.parse("<h3>局方施行通知</h3>" + table("<tr><td>近日公開</td><td>準備中</td><td></td></tr>"))
    with pytest.raises(ValueError):
        jn.parse("<h3>別の見出し</h3>" + table(EMPTY))


def test_fetch_picks_recent_rows_and_marks_whole_revision():
    total, found = jn.fetch("jp_notice", get=get_for({"0001.html": INDEX, "0262.html": JP20, "0258.html": JP19}))
    assert total == 5
    by = {e["id"]: e for e in found}
    assert sorted(by) == ["jp_notice_000280166", "jp_notice_000280500", "jp_notice_000283043", "jp_notice_000283200"]  # 2021년 방침은 뺀다
    assert by["jp_notice_000280166"]["all"] and by["jp_notice_000280166"]["short"] == "JP 제19개정 제정 고시"
    assert by["jp_notice_000280500"]["all"] is None and by["jp_notice_000280500"]["short"] == "JP 제19개정 시행통지 정정"  # 「…制定等について」の訂正
    assert by["jp_notice_000283043"]["short"] == "JP 제19개정 정오표 2" and by["jp_notice_000283043"]["kind"] == "정오표"
    assert by["jp_notice_000283200"]["short"] == "JP 제20개정 작성기본방침"


def test_supplement_notice_is_whole_revision():
    assert jn.WHOLE.search("第十九改正日本薬局方第一追補の制定等について")
    assert jn._short("第十九改正日本薬局方第一追補の制定等について", "제19개정") == "JP 제19개정 제1추보 고시"
    assert not jn.WHOLE.search("第十九改正日本薬局方の制定に伴う医薬品製造販売承認申請等の取扱いについて")


def test_western_years_and_effective_date():
    t = jn.western("令和８年４月10日\n2026年（令和8年）告示\n令和元年")
    assert t.startswith("2026年(令和8年)4月10日") and "2026年(令和8年)告示" in t and "2019年(令和元年)" in t
    e = {"kind": "확정", "posted": "2026-04-10"}
    assert jn.dates(e, "本日告示され、同日から施\n行されることとなりました") == ("2026-04-10", False, "2026-04-10")
    assert jn.dates(e, "令和9年4月1日から施行する") == (None, False, "2026-04-10")
    assert jn.dates({**e, "kind": "정오표"}, "同日から施行") == (None, False, "2026-04-10")


def test_finish_gives_english_titles():
    n = {"items": [["アミカシン硫酸塩", "", "純度試験"], ["新しい薬錠", "", "정량법"], ["Aspirin", "", "확인시험"]],
         "gen": ["崩壊試験法 (오탈자 정정)", "9.41 試薬・試液"]}
    asked = []

    def translate(terms):
        asked.extend(terms)
        return {"新しい薬錠": {"en": "New Drug Tablets", "ko": "새약 정"}, "崩壊試験法": {"en": None, "ko": "붕해시험법"}}
    jn.NAMES.setdefault(jn.key("アミカシン硫酸塩"), "Amikacin Sulfate")
    jn.finish(n, {}, translate)
    assert "アミカシン硫酸塩" not in asked and "Aspirin" not in asked
    assert n["items"] == [["Amikacin Sulfate", "", "純度試験"], ["New Drug Tablets (AI 번역)", "", "정량법"], ["Aspirin", "", "확인시험"]]
    assert n["gen"] == ["붕해시험법 (오탈자 정정)", "9.41 試薬・試液"]


def test_finish_puts_change_table_names_in_korean():
    n = {"items": [], "gen": [], "chg": [{"k": "シンバスタチン", "a": None, "b": "정정"}, {"k": "通則 8の条 (원자량표)", "a": None, "b": "개정"},
                                         {"k": "未知の試験法", "a": None, "b": "신설"}, {"k": "정량법", "a": None, "b": "정정"}]}
    asked = []

    def translate(terms):
        asked.extend(terms)
        return {"シンバスタチン": {"en": "Simvastatin", "ko": "심바스타틴"}, "通則 8の条": {"en": None, "ko": "통칙 제8조"}}
    jn.finish(n, {}, translate)
    assert "정량법" not in asked and "通則 8の条" in asked
    # 옮기지 못한 이름은 일본어 그대로 둔다
    assert [c["k"] for c in n["chg"]] == ["심바스타틴", "통칙 제8조 (원자량표)", "未知の試験法", "정량법"]


def test_hint_asks_for_korean_outside_item_names():
    assert "chg" in jn.HINT and "한국어" in jn.HINT


def mail_entry(ph, title, body=""):
    return {"ph": ph, "title": title, "body": body}


def test_mail_revision_without_items_is_full_check():
    n = {"items": []}
    mail.finish(n, mail_entry("EP", "Ph. Eur. Issue 13.2 is now available"))
    assert "EP를 적용하는 품목" in n["all"]
    n = {"items": [["Baclofen", "", "Assay"]], "all": "old"}
    mail.finish(n, mail_entry("USP", "Revision Bulletin: Baclofen"))
    assert "all" not in n
    n = {"items": []}
    mail.finish(n, mail_entry("USP", "Join our webinar on nitrosamines"))
    assert "all" not in n
    n = {"items": []}
    mail.finish(n, mail_entry("USP", "Compendial notice", "USP–NF 2027 Issue 1 becomes official on May 1"))
    assert "USP" in n["all"]


def test_kanji_edition_numbers_get_arabic_digits():
    assert [jn.kanji_number(s) for s in ("十九", "二十", "二十一", "一", "十")] == [19, 20, 21, 1, 10]
    t = jn.western("第十九改正日本薬局方第一追補の制定等について 第二十改正")
    assert "第十九改正(第19改正)" in t and "第一追補(第1追補)" in t and "第二十改正(第20改正)" in t


def test_japanese_names_survive_validation():
    from collector import summarize as ai
    assert ai._flat("プランルカスト カプセル") == ai._flat("プランルカストカプセル") != ""
    raw = ('{"title":"제19개정 정오표","head":"정오표가 나왔습니다","topic":"books","sum":"제19개정 일본약국방 정오표입니다.",'
           '"items":[{"name_ko":"プランルカストカプセル","name_en":null,"change":"정량법"}],'
           '"gen":[{"name":"凝固点測定法","change":"오탈자"}],"chg":[],"todo":{"QC":null,"QA":null,"DI":null},"eff":null}')
    src = jn.western("第十九改正日本薬局方正誤表\n３．医薬品各条\nプランルカスト\nカプセル 定量法\n2.42 凝固点測定法")
    out = ai.validate(raw, src)
    assert out["items"] == [["プランルカストカプセル", "", "정량법"]] and out["gen"] == ["凝固点測定法 (오탈자)"]


def test_jp_notice_entries_carry_hint_outside_source():
    from collector import summarize as ai
    seen = {}

    class Client:
        class models:
            pass
    _, found = jn.fetch("jp_notice", get=get_for({"0001.html": INDEX, "0262.html": JP20, "0258.html": JP19}))
    assert all(e["hint"] == jn.HINT for e in found)

    def ask(client, model, prompt, cfg, **kw):
        seen["prompt"] = prompt
        raise ai.Unavailable("테스트")
    old, ai._ask = ai._ask, ask
    try:
        with pytest.raises(ai.Unavailable):
            ai.summarize(found[0], "본문", {"summary_models": ["m"]}, client=Client())
    finally:
        ai._ask = old
    assert seen["prompt"].index("</공지>") < seen["prompt"].index(jn.HINT)
