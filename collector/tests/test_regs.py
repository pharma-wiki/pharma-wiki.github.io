import json

import pytest

from collector.sources import eu_gmp, fda

TODAY = fda.dt.date(2026, 12, 14)


def fr(*docs):
    return json.dumps({"count": len(docs), "results": [
        {"document_number": n, "title": t, "type": ty, "publication_date": d, "abstract": f"abstract {n}",
         "html_url": f"https://www.federalregister.gov/documents/x/{n}/slug", "raw_text_url": f"https://www.federalregister.gov/documents/full_text/text/x/{n}.txt",
         "comments_close_on": c}
        for n, t, ty, d, c in docs]}).encode()


FR = fr(
    ("2026-1", "Postapproval Manufacturing Changes to Biosimilar Products: Questions and Answers; Guidance for Industry; Availability", "Notice", "2026-10-13", None),
    ("2026-2", "Container Closure Systems for Human Drugs and Biological Products; Draft Guidance for Industry; Availability", "Notice", "2026-11-14", "2027-01-13"),
    ("2026-3", "Potency Assurance for Cellular and Gene Therapy Products; Guidance for Industry; Availability", "Notice", "2026-11-03", None),
    ("2026-4", "Data Integrity and Compliance With Drug CGMP: Questions and Answers; Guidance for Industry; Availability", "Notice", "2026-12-01", None),
    ("2026-5", "Current Good Manufacturing Practice for Finished Pharmaceuticals; Proposed Rule", "Proposed Rule", "2026-12-02", "2027-03-01"),
    ("2026-6", "Color Additive Petition From the International Association of Color Manufacturers", "Rule", "2026-11-10", None),
    ("2026-7", "Validation of Certain In Vitro Diagnostic Devices; Guidance for Industry; Availability", "Notice", "2026-11-10", None),
    ("2026-8", "Agency Information Collection Activities; Current Good Manufacturing Practice for Blood Components", "Notice", "2026-11-30", None),
    ("2026-9", "Compounding Animal Drugs Under CGMP; Draft Guidance for Industry; Availability", "Notice", "2026-11-25", None),
    ("2026-10", "Product-Specific Guidances; Draft and Revised Draft Guidances for Industry; Availability", "Notice", "2026-11-20", None),
    ("2026-11", "Process Validation: General Principles and Practices; Guidance for Industry; Availability", "Notice", "2026-08-01", None),
)


def test_fda_picks_drug_quality_guidance_and_cgmp_rules():
    seen = []
    total, got = fda.fetch("fda_guide", get=lambda u: seen.append(u) or FR, today=TODAY)
    assert total == 11
    assert "food-and-drug-administration" in seen[0] and "2026-09-15" in seen[0]  # 90일 창
    by = {e["id"]: e for e in got}
    assert set(by) == {"fda_2026-1", "fda_2026-2", "fda_2026-3", "fda_2026-4", "fda_2026-5"}
    assert by["fda_2026-2"]["kind"] == "의견수렴" and by["fda_2026-1"]["kind"] == "가이던스" and by["fda_2026-5"]["kind"] == "규정안"
    assert by["fda_2026-4"]["cat"] == "DI" and by["fda_2026-1"]["cat"] == "품질·GMP"
    e = by["fda_2026-2"]
    assert e["ph"] == "FDA" and e["posted"] == "2026-11-14" and e["url"].startswith("https://www.federalregister.gov/documents/")
    assert "2027-01-13" in e["body"]  # 의견 마감일은 요약에 쓰도록 본문에 넣는다


def test_fda_empty_or_changed_api_is_an_error():
    with pytest.raises(ValueError):
        fda.fetch("fda_guide", get=lambda u: b'{"count": 0, "results": []}', today=TODAY)
    with pytest.raises(ValueError):
        fda.fetch("fda_guide", get=lambda u: b"<html>", today=TODAY)


def test_fda_source_text_reads_full_text():
    _, got = fda.fetch("fda_guide", get=lambda u: FR, today=TODAY)
    e = next(x for x in got if x["id"] == "fda_2026-2")
    page = b"<html><body><pre>[Federal Register]\nContainer closure &amp; stuff\n<a href='x'>gpo</a></pre></body></html>"
    text, cut = fda.source_text(e, 5000, get=lambda u: page)
    assert "Container closure & stuff" in text and "<" not in text and cut is False


PAGE = """<h2>Introduction</h2><ul><li><a href="/document/download/aaa_en?filename=2011_intro_en.pdf">Introduction</a></li></ul>
<h2>GMP requirements applicable to medicinal products for human use</h2>
<h3>Part I - Basic Requirements for Medicinal Products</h3>
<ul><li><a href="/document/download/bbb_en?filename=vol4-chap1_2013-01_en.pdf">Chapter 1 - Pharmaceutical Quality System</a></li>
<li><a href="/document/download/ccc_en?filename=chapter4_2027-01_en.pdf">Chapter 4 - Documentation</a> (revised, applicable as of 1 July 2027)</li></ul>
<h3>Annexes</h3><table><tr><td>Annex 1</td><td><a href="/document/download/ddd_en?filename=20220825_gmp-an1_en_0.pdf">Manufacture of Sterile Medicinal Products</a> (fully applicable since 25 August 2024)</td></tr>
<tr><td>Annex 11</td><td><a href="/document/download/eee_en?filename=annex11_2027_en.pdf">Computerised Systems</a> (applicable as of 1 July 2027)</td></tr>
<tr><td>Annex 21</td><td><a href="https://ec.europa.eu/health/document/download/e2ddfe65-7b4e-4765_en">Importation of medicinal products</a></td></tr></table>
<h2>GMP requirements applicable to veterinary medicinal products</h2>
<ul><li><a href="/document/download/fff_en?filename=vet.pdf">Vet</a></li></ul>"""
BASE = {"2011_intro_en.pdf", "vol4-chap1_2013-01_en.pdf", "20220825_gmp-an1_en_0.pdf", "e2ddfe65-7b4e-4765_en"}


def test_eu_gmp_new_documents_only():
    total, got = eu_gmp.fetch("eu_gmp", get=lambda u: PAGE.encode(), today=TODAY, base=BASE)
    assert total == 6  # 동물약 문서는 세지 않는다
    by = {e["id"]: e for e in got}
    assert set(by) == {"eugmp_chapter4_2027-01_en", "eugmp_annex11_2027_en"}
    a = by["eugmp_annex11_2027_en"]
    assert a["title"] == "EU GMP Annex 11: Computerised Systems" and a["cat"] == "DI" and a["ph"] == "EU"
    assert a["url"] == "https://health.ec.europa.eu/document/download/eee_en?filename=annex11_2027_en.pdf"
    assert a["posted"] == "2026-12-14" and "applicable as of 1 July 2027" in a["body"]
    c = by["eugmp_chapter4_2027-01_en"]
    assert c["title"] == "EU GMP Chapter 4 - Documentation" and c["cat"] == "품질·GMP"
    assert eu_gmp.dates(c, "") == ("2027-07-01", False, "2026-12-14")


def test_eu_gmp_hash_ignores_link_text_changes():
    one = eu_gmp.fetch("eu_gmp", get=lambda u: PAGE.encode(), today=TODAY, base=BASE)[1]
    two = eu_gmp.fetch("eu_gmp", get=lambda u: PAGE.replace("Computerised Systems", "Computerised systems").encode(), today=TODAY, base=BASE)[1]
    assert {e["id"]: e["hash"] for e in one} == {e["id"]: e["hash"] for e in two}


def test_eu_gmp_page_change_is_an_error_not_a_flood():
    with pytest.raises(ValueError):  # 문서를 하나도 못 찾음
        eu_gmp.fetch("eu_gmp", get=lambda u: b"<h2>GMP requirements applicable to medicinal products for human use</h2>", today=TODAY, base=BASE)
    with pytest.raises(ValueError):  # 한꺼번에 너무 많이 새로 보이면 페이지가 바뀐 것으로 본다
        eu_gmp.fetch("eu_gmp", get=lambda u: PAGE.encode(), today=TODAY, base=set())


def test_eu_gmp_base_file_matches_live_page_shape():
    assert len(eu_gmp.BASE) >= 30 and "20220825_gmp-an1_en_0.pdf" in eu_gmp.BASE


def test_eu_gmp_posted_from_commission_date_in_pdf(monkeypatch):
    pages = {eu_gmp.URL: PAGE.encode(), "https://health.ec.europa.eu/document/download/eee_en?filename=annex11_2027_en.pdf": b"%PDF-1.7 a11",
             "https://health.ec.europa.eu/document/download/ccc_en?filename=chapter4_2027-01_en.pdf": b"%PDF-1.7 c4"}
    texts = {b"%PDF-1.7 a11": "EUROPEAN COMMISSION\nBrussels, 23.6.2026\nC(2026) 4135 final", b"%PDF-1.7 c4": "no date here"}
    monkeypatch.setattr(eu_gmp.pdf, "text", lambda data, n: (texts[data], False))
    by = {e["id"]: e for e in eu_gmp.fetch("eu_gmp", get=pages.__getitem__, today=TODAY, base=BASE)[1]}
    assert by["eugmp_annex11_2027_en"]["posted"] == "2026-06-23"
    assert by["eugmp_chapter4_2027-01_en"]["posted"] == "2026-12-14"  # 날짜가 없으면 처음 찾은 날
