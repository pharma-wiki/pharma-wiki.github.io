import pytest

from collector.sources import intl

TODAY = intl.dt.date(2026, 12, 13)


def rss(*items):
    return ('<?xml version="1.0" encoding="utf-8"?><rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">'
            f'<channel><title>x</title>{"".join(items)}</channel></rss>').encode()


def item(title, link, date="Fri, 27 Nov 2026 10:00:00 +0000", desc="", content=""):
    c = f"<content:encoded><![CDATA[{content}]]></content:encoded>" if content else ""
    d = f"<pubDate>{date}</pubDate>" if date else ""
    return f"<item><title>{title}</title><link>{link}</link>{d}<description><![CDATA[{desc}]]></description>{c}</item>"


def getter(pages):
    def get(url):
        return pages[url]
    return get


ICH = rss(
    item("ICH Publishes New Q1 Guideline on Stability Testing of Medicines", "https://ich.org/ich-publishes-new-q1-guideline/",
         content="<p>The ICH Q1 Guideline was adopted on 17 November 2026.</p>"),
    item("Key Outcomes of ICH 53 Assembly in Prague", "https://ich.org/key-outcomes-of-ich-53-assembly-in-prague/", "Thu, 19 Nov 2026 08:00:00 +0000",
         content="<p>The Assembly adopted Q1 and endorsed Q3E for Step 2.</p>"),
    item("MedDRA Version 29.1 Released in English", "https://ich.org/meddra-291/", "Tue, 01 Dec 2026 08:00:00 +0000", content="<p>MedDRA</p>"),
    item("Revised Q&amp;As for ICH E14 and ICH S7B Provide Updated Implementation Support", "https://ich.org/e14-s7b/", content="<p>QT</p>"),
    item("ICH and ISoP Sign MOU to Advance Quality of Pharmacovigilance", "https://ich.org/mou/", content="<p>MOU</p>"),
    item("ICH Training Library Sees Addition of New Materials on Q8", "https://ich.org/training/", content="<p>training</p>"),
)

EMA_SG = rss(
    item("Concept paper on revision of the guidelines on good manufacturing Practice for medicinal products – Annex 14",
         "https://www.ema.europa.eu/en/documents/scientific-guideline/concept-paper-annex-14_en.pdf", "Fri, 11 Dec 2026 12:00:00 +0100", desc="Annex 14"),
    item("ICH Q3C(R10) Guideline on residual solvents - Step 2b", "https://www.ema.europa.eu/en/documents/scientific-guideline/ich-q3c-r10-step-2b_en.pdf",
         "Fri, 11 Dec 2026 12:00:00 +0100", desc="Q3C"),
    item("Draft guideline on dossier requirements for anticancer veterinary medicinal products",
         "https://www.ema.europa.eu/en/documents/scientific-guideline/vet_en.pdf", "Fri, 11 Dec 2026 12:00:00 +0100"),
)
EMA_INS = rss(
    item("Concept paper on revision of the guidelines on good manufacturing Practice for medicinal products – Annex 14",
         "https://www.ema.europa.eu/en/documents/other/concept-paper-annex-14_-adpt-124_iwg_en.pdf", "Fri, 11 Dec 2026 12:00:00 +0100", desc="Annex 14"),
    item("Good Clinical Practice Inspectors Working Group", "https://www.ema.europa.eu/en/human-regulatory-overview/gcp-iwg", "Mon, 07 Dec 2026 12:00:00 +0100"),
    item("Questions and answers on data integrity in GMP", "https://www.ema.europa.eu/en/human-regulatory-overview/gmp-data-integrity-qa",
         "Mon, 07 Dec 2026 12:00:00 +0100", desc="<p>Data integrity Q&amp;A</p>"),
)
EMA_PC = rss(
    item("Concept paper on revision of the guidelines on good manufacturing Practice for medicinal products – Annex 14",
         "https://www.ema.europa.eu/en/documents/scientific-guideline/concept-paper-annex-14_en.pdf", "Fri, 11 Dec 2026 12:00:00 +0100", desc="Annex 14"),
)

PICS = rss(
    item("Revision of PIC/S GMP Guide (PE 009-18)", "http://www.picscheme.org/en/news/149/revision-of-pics-gmp-guide-pe-009-18",
         "Wed, 25 Nov 2026 09:00:00 +0100", desc="<p>The PIC/S Committee adopted PE 009-18.</p>"),
    item("Revision of PIC/S Recommendations on Qualification and Validation (PI 006-4)", "http://www.picscheme.org/en/news/147/revision-pi-006-4",
         "Thu, 26 Nov 2026 09:00:00 +0100", desc="<p>PI 006-4</p>"),
    item("Uzbekistan applies for PIC/S membership", "http://www.picscheme.org/en/news/144/uzbekistan", "Thu, 26 Nov 2026 09:00:00 +0100", desc="x"),
    item("2026 PIC/S Seminar on GMP inspections", "http://www.picscheme.org/en/news/146/seminar", "Thu, 26 Nov 2026 09:00:00 +0100", desc="x"),
    item("New PIC/S guidance on data integrity for computerised systems", "http://www.picscheme.org/en/news/153/di", "Fri, 27 Nov 2026 09:00:00 +0100", desc="<p>DI</p>"),
)


def pages():
    return {intl.FEEDS["ich"]["urls"][0]: ICH, intl.FEEDS["pics"]["urls"][0]: PICS,
            **dict(zip(intl.FEEDS["ema"]["urls"], [EMA_SG, EMA_INS, EMA_PC]))}


def test_ich_picks_quality_news():
    total, found = intl.fetch("ich", get=getter(pages()), today=TODAY)
    assert total == 6
    assert [f["title"] for f in found] == ["ICH Publishes New Q1 Guideline on Stability Testing of Medicines", "Key Outcomes of ICH 53 Assembly in Prague"]
    e = found[0]
    assert (e["ph"], e["cat"], e["kind"], e["posted"], e["url"]) == ("ICH", "품질·GMP", "ICH 뉴스", "2026-11-27", "https://ich.org/ich-publishes-new-q1-guideline/")
    assert e["id"] == "ich_ich-publishes-new-q1-guideline" and "adopted on 17 November 2026" in e["body"] and "<p>" not in e["body"]
    assert e["all"] is None and e["files"] == [] and len(e["hash"]) == 64


def test_ema_merges_feeds_and_filters():
    total, found = intl.fetch("ema", get=getter(pages()), today=TODAY)
    assert total == 7
    by = {f["id"]: f for f in found}
    assert sorted(by) == ["ema_concept-paper-annex-14_en", "ema_gmp-data-integrity-qa", "ema_ich-q3c-r10-step-2b_en"]
    a14 = by["ema_concept-paper-annex-14_en"]
    assert (a14["ph"], a14["cat"], a14["kind"], a14["posted"], a14["pdf"]) == ("EMA", "품질·GMP", "의견수렴", "2026-12-11", True)
    assert by["ema_ich-q3c-r10-step-2b_en"]["kind"] == "가이드라인"
    di = by["ema_gmp-data-integrity-qa"]
    assert (di["cat"], di["pdf"]) == ("DI", False)


def test_pics_picks_gmp_guide_and_skips_membership():
    total, found = intl.fetch("pics", get=getter(pages()), today=TODAY)
    assert total == 5
    assert [f["id"] for f in found] == ["pics_149", "pics_147", "pics_153"]
    assert found[0]["ph"] == "PIC/S" and found[0]["kind"] == "PIC/S 소식" and found[0]["cat"] == "품질·GMP"
    assert found[2]["cat"] == "DI" and found[0]["url"] == "https://www.picscheme.org/en/news/149/revision-of-pics-gmp-guide-pe-009-18"


def test_ich_and_ema_skip_posts_before_start_but_pics_looks_back_90_days():
    old = "Wed, 23 Sep 2026 09:00:00 +0100"
    p = {**pages(), intl.FEEDS["pics"]["urls"][0]: rss(item("Revision of PIC/S GMP Guide (PE 009-18)", "http://www.picscheme.org/en/news/149/a", old)),
         intl.FEEDS["ich"]["urls"][0]: rss(item("ICH Q2(R2) published", "https://ich.org/q2/", old, content="<p>Q2</p>"))}
    assert [f["id"] for f in intl.fetch("pics", get=getter(p), today=TODAY)[1]] == ["pics_149"]
    assert intl.fetch("ich", get=getter(p), today=TODAY)[1] == []


def test_old_posts_are_skipped():
    feed = rss(item("Revision of PIC/S GMP Guide (PE 009-17)", "http://www.picscheme.org/en/news/100/a", "Sat, 31 Oct 2026 09:00:00 +0100"),
               item("Revision of PIC/S GMP Guide (PE 009-18)", "http://www.picscheme.org/en/news/101/b", "Sun, 01 Nov 2026 09:00:00 +0100"))
    p = {**pages(), intl.FEEDS["pics"]["urls"][0]: feed}
    assert [f["id"] for f in intl.fetch("pics", get=getter(p), today=intl.dt.date(2027, 1, 30))[1]] == ["pics_101"]
    # 90일보다 오래된 글은 고르지 않는다
    assert intl.fetch("pics", get=getter(p), today=intl.dt.date(2027, 2, 1))[1] == []


@pytest.mark.parametrize("body", [b"<!DOCTYPE html><html><body>error</body></html>", rss(),
                                  rss(item("Revision of PIC/S GMP Guide", "http://www.picscheme.org/en/news/1/a", date=""))])
def test_broken_feed_is_a_failure(body):
    p = {**pages(), intl.FEEDS["pics"]["urls"][0]: body}
    with pytest.raises(ValueError):
        intl.fetch("pics", get=getter(p), today=TODAY)


def test_ema_source_text_reads_pdf_or_description(monkeypatch):
    monkeypatch.setattr(intl.pdf, "text", lambda data, n: (f"PDF {len(data)}", False))
    e = {"body": "Annex 14", "url": "https://x/a.pdf", "pdf": True}
    assert intl.source_text(e, 1000, get=lambda u: b"12345") == ("Annex 14\n\n[원문 PDF]\nPDF 5", False)
    assert intl.source_text({"body": "Q&A", "url": "https://x/p", "pdf": False}, 1000, get=None) == ("Q&A", False)
    assert intl.source_text({"body": "abcdef"}, 3) == ("abc", True)
    assert intl.dates({"posted": "2026-12-11"}, "") == (None, False, "2026-12-11")
