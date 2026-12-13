import json

import pytest

from collector import summarize
from collector.sources import mail
from collector.tests.test_collector import answer

CFG = {"mail_feed_url": "https://script.google.com/macros/s/x/exec", "mail_start": "2026-12-12"}
TODAY = mail.dt.date(2026, 12, 20)


def m(id, frm, subject, text, date="2026-12-15T00:30:00.000Z", links=()):
    return {"id": id, "from": frm, "subject": subject, "date": date, "text": text, "links": list(links)}


INBOX = [
    m("a1", "newsletter@edqm.eu", "EDQM Newsletter – December 2026",
      "European Pharmacopoeia Issue 13.4 is now available. Implementation on 1 July 2027.",
      links=[{"text": "Issue 13.4", "url": "https://www.edqm.eu/en/news/134"}]),
    m("a2", "newsletter@edqm.eu", "Please confirm your subscription", "Confirm your subscription to EDQM news"),
    m("a3", "news@edqm.eu", "Blood transfusion guide", "New guide on blood components"),
    m("b1", "usp@mail.usp.org", "Revision Bulletin: Metformin Hydrochloride Tablets",
      "A Revision Bulletin for Metformin Hydrochloride Tablets has been posted. Official date: April 1, 2027.", date="2026-12-16T23:30:00.000Z"),
    m("b2", "events@usp.org", "Join our webinar", "Register for the webinar on lab skills"),
]


def post(inbox=INBOX, ok=True, sent=None):
    def fn(url, data):
        if sent is not None:
            sent.append((url, data))
        return json.dumps({"ok": True, "mails": inbox} if ok else {"ok": False, "msg": "권한이 없습니다."}).encode()
    return fn


def test_mail_picks_pharmacopoeia_news_per_agency(monkeypatch):
    monkeypatch.setenv("MAIL_FEED_KEY", "k1")
    sent = []
    total, found = mail.fetch("ep_mail", post=post(sent=sent), today=TODAY, cfg=CFG)
    assert sent == [(CFG["mail_feed_url"], {"act": "feed", "key": "k1"})]
    assert total == 3 and [f["id"] for f in found] == ["ep_mail_a1"]
    e = found[0]
    assert (e["ph"], e["cat"], e["kind"], e["posted"], e["url"]) == ("EP", "공정서", "소식 메일", "2026-12-15", "https://www.edqm.eu/en/news/134")
    assert e["title"] == "EDQM Newsletter – December 2026" and "Issue 13.4" in e["body"] and "https://" not in e["body"]
    total, found = mail.fetch("usp_mail", post=post(), today=TODAY, cfg=CFG)
    assert total == 2 and [(f["id"], f["posted"], f["url"]) for f in found] == [("usp_mail_b1", "2026-12-17", "https://www.uspnf.com/notices")]


def test_mail_without_key_or_refused_is_a_failure(monkeypatch):
    monkeypatch.delenv("MAIL_FEED_KEY", raising=False)
    with pytest.raises(ValueError, match="MAIL_FEED_KEY"):
        mail.fetch("ep_mail", post=post(), today=TODAY, cfg=CFG)
    monkeypatch.setenv("MAIL_FEED_KEY", "k1")
    with pytest.raises(ValueError, match="권한이 없습니다"):
        mail.fetch("ep_mail", post=post(ok=False), today=TODAY, cfg=CFG)


def test_mail_silence_is_a_failure(monkeypatch):
    monkeypatch.setenv("MAIL_FEED_KEY", "k1")
    usp = [INBOX[3]]  # 2026-12-17에 온 메일 하나
    assert mail.fetch("usp_mail", post=post(usp), today=mail.dt.date(2027, 2, 15), cfg=CFG)[0] == 1
    with pytest.raises(ValueError, match="USP 소식 메일이 61일째"):
        mail.fetch("usp_mail", post=post(usp), today=mail.dt.date(2027, 2, 16), cfg=CFG)
    with pytest.raises(ValueError, match="EDQM 소식 메일이 121일째"):
        mail.fetch("ep_mail", post=post(INBOX[:1]), today=mail.dt.date(2027, 4, 15), cfg=CFG)


def test_first_mail_must_come_within_30_days(monkeypatch):
    # 구독이 접수되지 않았으면 메일이 한 통도 오지 않으니, 평소 경고 기간보다 일찍 알린다
    monkeypatch.setenv("MAIL_FEED_KEY", "k1")
    assert mail.fetch("ep_mail", post=post([]), today=mail.dt.date(2027, 1, 11), cfg=CFG) == (0, [])
    with pytest.raises(ValueError, match="구독한 지 31일이 지나도 EDQM 소식 메일이 한 통도 오지 않았습니다"):
        mail.fetch("ep_mail", post=post([]), today=mail.dt.date(2027, 1, 12), cfg=CFG)
    assert mail.fetch("ep_mail", post=post(INBOX[2:3]), today=mail.dt.date(2027, 1, 12), cfg=CFG) == (1, [])  # 공정서 소식이 아니어도 구독은 된 것


def test_mail_source_text_and_dates():
    e = {"body": "x" * 30, "posted": "2026-12-15"}
    assert mail.source_text(e, 100) == ("x" * 30, False) and mail.source_text(e, 10) == ("x" * 10, True)
    assert mail.dates(e, "") == (None, False, "2026-12-15")


def test_english_item_names_and_dates_are_kept_when_in_the_source():
    src = "A Revision Bulletin for Metformin Hydrochloride Tablets has been posted. Official date: April 1, 2027."
    d = summarize.validate(answer(title="미국약전 신속 개정", sum="메트포르민정의 신속 개정이 게시되었습니다.", gen=[], chg=[],
                                  items=[{"name_ko": "Metformin Hydrochloride Tablets", "name_en": None, "change": "신속 개정"},
                                         {"name_ko": "", "name_en": "Metformin Hydrochloride Tablets", "change": "신속 개정"},
                                         {"name_ko": "메트포르민정", "name_en": "Metformin Tablets", "change": "x"}],
                                  eff="2027-04-01"), src)
    assert d["items"] == [["Metformin Hydrochloride Tablets", "", "신속 개정"], ["Metformin Hydrochloride Tablets", "", "신속 개정"]]
    assert d["eff"] == "2027-04-01"
    d = summarize.validate(answer(title="유럽약전 소식", sum="유럽약전 소식입니다.", items=[], gen=[], chg=[], eff="2027-07-01"),
                           "Implementation on 1 July 2027.")
    assert d["eff"] == "2027-07-01"
    d = summarize.validate(answer(title="유럽약전 소식", sum="유럽약전 소식입니다.", items=[], gen=[], chg=[], eff="2027-07-01"),
                           "Implementation on 1 June 2027 and 2027 July plan.")
    assert d["eff"] is None
