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
