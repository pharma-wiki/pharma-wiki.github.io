import json
import types
import pytest

from collector.sources import jp
from tools import jp_names


def test_jp_name_pairs_from_monograph_text():
    text = ("第十九改正日本薬局方  アドレナリン 451 .\nアミカシン硫酸塩 \nAmikacin Sulfate \n本品は定量するとき\n"
            "アスコルビン酸・パントテン酸カルシウ\nム錠 \nAscorbic Acid and Calcium Pantothenate Tablets \n"
            "センコツ\nNuphar Rhizome\nNUPHARIS RHIZOMA\n"
            "ピオグリタゾン塩酸塩・メトホルミン塩酸塩錠\nPioglitazone Hydrochloride and Metformin Hydrochloride\nTablets\n本品は\n"
            "塩化タリウム(201Tl)注射液\nThallium (\n201Tl) Chloride Injection\n本品は\n")
    d = jp_names.pairs(text)
    assert d["アミカシン硫酸塩"] == "Amikacin Sulfate"
    assert d["アスコルビン酸・パントテン酸カルシウム錠"] == "Ascorbic Acid and Calcium Pantothenate Tablets"
    assert d["センコツ"] == "Nuphar Rhizome" and "本品は定量するとき" not in d
    assert d["ピオグリタゾン塩酸塩・メトホルミン塩酸塩錠"] == "Pioglitazone Hydrochloride and Metformin Hydrochloride Tablets"
    assert d[jp.key("塩化タリウム(201Tl)注射液")] == "Thallium (201Tl) Chloride Injection"


def test_jp_name_pairs_full_width_percent_and_slash():
    # JP19 본문은 ％와 ／를 전각으로 쓴다. 영문 표제가 숫자로 시작하지는 않지만 ％, ／가 들어간다
    d = jp_names.pairs("70％一硝酸イソソルビド乳糖末 \nIsosorbide Mononitrate 70％／Lactose 30％ \nO\nO\n")
    assert d[jp.key("70％一硝酸イソソルビド乳糖末")] == "Isosorbide Mononitrate 70%/Lactose 30%"


HEAD = "日局原案意見募集状況（日局19-2以降における改正候補）\n2026年12月現在\n新：新規収載、既：既収載改正"
RAW = [["5", "医薬品各条", "新", "アカルボース", "2016年9月", "", "(追加標準品：アカルボース標準品)"],
       ["8", "医薬品各条", "既", "アモキシシリンカプセル", "2026年12月", "確認試験、純度試験、定\n量法", ""],
       ["8", "一般試験法", "既", "9.01 標準品", "2025年9月", "（削除）（2）クロラムフェニコール", ""],
       ["", "", "", "", "2026年12月", "（削除）（1）エピチオスタノール標準品", ""],
       ["削1", "医薬品各条", "既", "ニフェジピン徐放カプセル", "2026年12月（削除）", "", ""],
       ["7", "一般試験法", "既", "6.09 崩壊試験法", "2023年9月2026年9月（報告）2026年12月（報告）", "全般", None]]
OLD = [["3", "医薬品各条", "既", "カオリン", "2026年9月", "純度試験", ""]]
PAGE = ('<a href="/files/000283747.pdf">日本薬局方原案意見募集状況（日局19-1における改正候補）[267KB]</a>'
        '<a href="/files/000283748.pdf">日本薬局方原案意見募集状況（日局19-2以降における改正候補）[101KB]</a>')


def test_jp_parse_and_pick():
    as_of, rows = jp.parse(HEAD, RAW)
    assert as_of == "2026-12" and len(rows) == 6
    picked = jp.pick(as_of, rows)
    assert [r["name"] for r in picked] == ["アモキシシリンカプセル", "9.01 標準品", "ニフェジピン徐放カプセル", "6.09 崩壊試験法"]
    assert picked[0]["change"] == "確認試験、純度試験、定量法" and picked[2]["deleted"] and not picked[0]["deleted"]
    assert rows[5]["months"] == ["2023-09", "2026-09", "2026-12"] and rows[0]["new"] and not rows[1]["new"]


def test_jp_continuation_rows_inherit_name():
    _, rows = jp.parse(HEAD, RAW)
    assert (rows[3]["no"], rows[3]["cat"], rows[3]["name"], rows[3]["months"]) == ("8", "一般試験法", "9.01 標準品", ["2026-12"])
    assert rows[3]["change"] == "（削除）（1）エピチオスタノール標準品"


def test_jp_missing_pdf_link_is_a_failure():
    with pytest.raises(ValueError):
        jp.find_pdfs("<a href='/files/1.pdf'>別の資料</a>")
    assert [(p["part"], p["url"]) for p in jp.find_pdfs(PAGE)] == [
        ("19-1", "https://www.pmda.go.jp/files/000283747.pdf"), ("19-2", "https://www.pmda.go.jp/files/000283748.pdf")]


def test_jp_parse_without_as_of_is_a_failure():
    with pytest.raises(ValueError):
        jp.parse("見出し", RAW)
    with pytest.raises(ValueError):
        jp.parse(HEAD, [])


def fake_pdfs(monkeypatch, tables):
    """tables: PDF 주소 끝 → 표 행. 첫 쪽 글자는 HEAD를 쓴다."""
    monkeypatch.setattr(jp, "_extract", lambda data: (HEAD, tables[data.decode()]))
    return lambda url, **_: PAGE.encode() if url == jp.PAGE else url.rsplit("/", 1)[1].encode()


def test_jp_fetch_builds_one_entry_per_pdf(monkeypatch):
    get = fake_pdfs(monkeypatch, {"000283747.pdf": OLD, "000283748.pdf": RAW})
    total, found = jp.fetch("jp_draft", get=get)
    assert total == 7 and len(found) == 1
    e = found[0]
    assert (e["id"], e["posted"], e["postedNote"], e["url"]) == (
        "jp_19-2_2026-12", "2026-12-01", "2026년 12월 의견모집", "https://www.pmda.go.jp/files/000283748.pdf")
    assert (e["ph"], e["cat"], e["kind"], len(e["rows"])) == ("JP", "공정서", "의견모집", 4)
    assert e["title"] == "일본약국방 JP19-2 원안 의견모집 (2026년 12월)" and e["hash"]


def test_jp_month_without_new_rows_makes_nothing(monkeypatch):
    get = fake_pdfs(monkeypatch, {"000283747.pdf": OLD, "000283748.pdf": OLD})
    assert jp.fetch("jp_draft", get=get) == (2, [])


def test_jp_finish_uses_dictionary_then_marked_ai_names(monkeypatch):
    monkeypatch.setattr(jp, "NAMES", {jp.key("アモキシシリンカプセル"): "Amoxicillin Capsules"})
    _, rows = jp.parse(HEAD, RAW)
    entry = {"rows": jp.pick("2026-12", rows)}
    asked = []

    def tr(terms):
        asked.append(sorted(terms))
        return {"確認試験、純度試験、定量法": {"en": None, "ko": "확인시험, 순도시험, 정량법"},
                "ニフェジピン徐放カプセル": {"en": "Nifedipine Extended-release Capsules", "ko": None},
                "6.09 崩壊試験法": {"en": None, "ko": "6.09 붕해시험법"}, "全般": {"en": None, "ko": "전반"}}
    n = {"items": [["x", "", ""]], "gen": []}
    jp.finish(n, entry, tr)
    assert n["items"] == [["Amoxicillin Capsules", "", "확인시험, 순도시험, 정량법"],
                          ["Nifedipine Extended-release Capsules (AI 번역)", "", "삭제"]]
    assert n["gen"] == ["9.01 標準品 (세부 내용은 원문 확인)", "6.09 붕해시험법 (전반)"]
    assert len(asked) == 1 and "アモキシシリンカプセル" not in asked[0] and "ニフェジピン徐放カプセル" in asked[0]


def test_jp_finish_groups_rows_and_labels_categories():
    rows = [{"no": "9", "cat": "一般試験法", "new": False, "name": "9.41 試薬・試液", "months": ["2026-12"], "month_text": "2026年12月", "change": "前文", "note": "", "deleted": False},
            {"no": "9", "cat": "一般試験法", "new": False, "name": "9.41 試薬・試液", "months": ["2026-12"], "month_text": "2026年12月", "change": "（改正）安息香酸", "note": "", "deleted": False},
            {"no": "1", "cat": "生薬総則", "new": False, "name": "生薬総則", "months": ["2026-12"], "month_text": "2026年12月", "change": "", "note": "", "deleted": False},
            {"no": "25", "cat": "参考情報", "new": True, "name": "はかりについて", "months": ["2026-12"], "month_text": "2026年12月", "change": "", "note": "", "deleted": False}]
    n = {"items": [], "gen": []}
    jp.finish(n, {"rows": rows}, lambda terms: {"はかりについて": {"en": None, "ko": "저울에 대하여"}})
    assert n["gen"] == ["9.41 試薬・試液 (여러 항목, 원문 확인)", "생약총칙", "참고정보 저울에 대하여 (신규)"]
    assert n["items"] == []


def test_jp_finish_without_translation_keeps_japanese(monkeypatch):
    monkeypatch.setattr(jp, "NAMES", {})
    _, rows = jp.parse(HEAD, RAW)
    n = {"items": [], "gen": []}
    jp.finish(n, {"rows": jp.pick("2026-12", rows)}, lambda terms: {})
    assert n["items"] == [["アモキシシリンカプセル", "", "세부 내용은 원문 확인"], ["ニフェジピン徐放カプセル", "", "삭제"]]


def test_jp_source_text_lists_rows_with_english_names(monkeypatch):
    monkeypatch.setattr(jp, "NAMES", {jp.key("アモキシシリンカプセル"): "Amoxicillin Capsules"})
    _, rows = jp.parse(HEAD, RAW)
    entry = {"label": "日本薬局方原案意見募集状況（日局19-2以降における改正候補）", "as_of": "2026-12", "rows": jp.pick("2026-12", rows)}
    text, partial = jp.source_text(entry, 10_000)
    lines = text.splitlines()
    assert lines[0].endswith("2026年12月現在") and not partial
    assert "アモキシシリンカプセル (Amoxicillin Capsules)" in lines[2] and "確認試験、純度試験、定量法" in lines[2]
    assert jp.source_text(entry, 50)[1] is True
    assert jp.dates({"posted": "2026-12-01"}, text) == (None, False, "2026-12-01")


def test_translate_drops_bad_values(monkeypatch):
    from collector import summarize
    from collector.tests.test_collector import CFG, fake_api
    reply = {"terms": [{"ja": "ニフェジピン徐放カプセル", "en": "Nifedipine Extended-release Capsules", "ko": "니페디핀서방캡슐"},
                       {"ja": "全般", "en": "全般", "ko": "전반"},
                       {"ja": "前文", "en": None, "ko": "前文 부분"},
                       {"ja": "頼んでいない", "en": "Extra", "ko": "추가"}]}
    calls = fake_api(monkeypatch, [json.dumps(reply, ensure_ascii=False)])
    got = summarize.translate(["ニフェジピン徐放カプセル", "全般", "前文"], CFG)
    assert got == {"ニフェジピン徐放カプセル": {"en": "Nifedipine Extended-release Capsules", "ko": "니페디핀서방캡슐"},
                   "全般": {"en": None, "ko": "전반"}, "前文": {"en": None, "ko": None}}
    assert len(calls) == 1 and "ニフェジピン徐放カプセル" in calls[0]["input"]
    fake_api(monkeypatch, ["{망가진"] * 2)
    with pytest.raises(summarize.Invalid):
        summarize.translate(["全般"], CFG)


@pytest.fixture
def jpdata(tmp_path, monkeypatch):
    from collector import main
    src = {"id": "jp_draft", "ph": "JP", "name": "PMDA", "url": "u", "mode": "auto", "last_attempt": None, "last_success": None, "error": None}
    for name, v in (("notices", []), ("seen", {}), ("status", {"sources": [src], "summary": {}})):
        (tmp_path / f"{name}.json").write_text(json.dumps(v), encoding="utf-8")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(jp, "NAMES", {})
    tables = {"000283747.pdf": OLD, "000283748.pdf": list(RAW)}
    get = fake_pdfs(monkeypatch, tables)
    monkeypatch.setattr(main, "SOURCES", {"jp_draft": types.SimpleNamespace(
        fetch=lambda s: jp.fetch(s, get=get), source_text=jp.source_text, dates=jp.dates, finish=jp.finish)})
    return tmp_path, tables


def jp_answer():
    return json.dumps({"title": "일본약국방 원안 의견모집", "head": "JP 개정 후보가 새로 나왔습니다", "topic": "books",
                       "sum": "아목시실린캡슐 등의 개정 후보가 공개되었습니다. 해당 품목은 원안을 확인해야 합니다.",
                       "items": [], "gen": [], "chg": [], "todo": {"QC": "원안의 시험법을 확인합니다.", "QA": None, "DI": None}, "eff": None},
                      ensure_ascii=False)


def terms(**pairs):
    return json.dumps({"terms": [{"ja": k, "en": v, "ko": None} for k, v in pairs.items()]}, ensure_ascii=False)


def test_jp_run_without_ai_lists_japanese_then_fills_in(jpdata, monkeypatch):
    from collector import main
    from collector.tests.test_collector import CFG, fake_api, read
    data, _ = jpdata
    fake_api(monkeypatch, [503])
    assert main.run(data, CFG) == 0  # 혼잡은 하루 동안 조용히 미룬다
    n = read(data, "notices")[0]
    assert n["id"] == "jp_19-2_2026-12" and n["postedNote"] == "2026년 12월 의견모집" and n["items"][0][0] == "アモキシシリンカプセル"
    assert n["src"] == "auto" and "source" not in n and read(data, "seen")["jp_19-2_2026-12"]["state"] == "pending"
    calls = fake_api(monkeypatch, [jp_answer(), terms(アモキシシリンカプセル="Amoxicillin Capsules")])
    assert main.run(data, CFG) == 0 and len(calls) == 2
    n = read(data, "notices")[0]
    assert n["items"][0][0] == "Amoxicillin Capsules (AI 번역)" and n["sum"] and read(data, "seen")["jp_19-2_2026-12"]["state"] == "done"
    assert main.run(data, CFG) == 0 and len(calls) == 2


def test_jp_translation_outage_retries_next_run(jpdata, monkeypatch):
    from collector import main
    from collector.tests.test_collector import CFG, fake_api, read
    data, _ = jpdata
    fake_api(monkeypatch, [jp_answer(), 429])
    main.run(data, CFG)
    assert read(data, "seen")["jp_19-2_2026-12"]["state"] == "pending" and read(data, "notices")[0]["sum"]


def test_jp_same_month_update_is_redone(jpdata, monkeypatch):
    from collector import main
    from collector.tests.test_collector import CFG, fake_api, read
    data, tables = jpdata
    fake_api(monkeypatch, [jp_answer(), terms()])
    main.run(data, CFG)
    assert len(read(data, "notices")[0]["items"]) == 2
    tables["000283748.pdf"].append(["30", "医薬品各条", "既", "リドカイン", "2026年12月", "融点", ""])
    calls = fake_api(monkeypatch, [jp_answer(), terms()])
    assert main.run(data, CFG) == 0 and len(calls) == 2
    assert [i[0] for i in read(data, "notices")[0]["items"]] == ["アモキシシリンカプセル", "ニフェジピン徐放カプセル", "リドカイン"]


def test_revision_word_is_not_read_as_a_count():
    from collector import summarize
    from collector.tests.test_collector import answer
    src = "日本薬局方原案意見募集状況（日局19-2以降における改正候補）"
    d = summarize.validate(answer(title="일본약국방 원안 의견모집", sum="JP19-2 개정 후보가 공개되었습니다. 2 개선 사항도 있습니다.", items=[], gen=[], eff=None), src)
    assert d["sum"].startswith("JP19-2")
    with pytest.raises(summarize.Invalid):
        summarize.validate(answer(title="일본약국방 원안 의견모집", sum="JP19-2 개정 후보 19개가 공개되었습니다.", items=[], gen=[], eff=None), src)
