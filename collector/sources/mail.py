"""EP, USP: EDQM과 USP가 pharmawiki.news로 보낸 소식 메일을 메일 프로그램(mailer/Code.gs의 feed_)에서 받아 온다.

두 기관 사이트는 프로그램 접속을 막아 두어 직접 읽지 않는다(우회하지 않는다). 그래서 메일에 적힌 만큼만 알 수 있다.
메일이 너무 오래 오지 않으면 구독이 끊긴 것일 수 있어 실패로 알린다. 구독 뒤 첫 메일은 30일 안에 와야 한다.
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import re

from collector import web
from collector.sources.kp import KST

CONFIG = pathlib.Path(__file__).resolve().parent.parent / "config.json"
FEEDS = {
    "ep_mail": {"ph": "EP", "name": "EDQM", "from": ("edqm.eu",), "default": "https://www.edqm.eu/en/newsroom-pheur", "quiet": 120,
                "wanted": re.compile(r"Ph\.?\s*Eur|European\s+Pharmacopoeia|Pharmeuropa|monograph|\bCEPs?\b|Certification\s+of\s+Suitability|general\s+chapter", re.I)},
    "usp_mail": {"ph": "USP", "name": "USP", "from": ("usp.org", "uspnf.com"), "default": "https://www.uspnf.com/notices", "quiet": 60,
                 "wanted": re.compile(r"Revision\s+Bulletin|Interim\s+Revision|\bIRAs?\b|Errat|Notice\s+of\s+Intent|Compendial\s+Notice|"
                                      r"Pharmacopeial\s+Forum|monograph|USP\s*[–-]?\s*NF|General\s+Chapter|official\s+date", re.I)},
}
FIRST = 30  # 구독 뒤 이 날 수 안에 메일이 한 통도 없으면 구독이 접수되지 않은 것으로 본다
# 새 판이나 개정을 알리는 메일. 이런 메일에 품목 목록이 없으면 내 품목 대조에서 조용히 빠지지 않게 전체 점검으로 표시한다
REVISION = {
    "EP": re.compile(r"\bIssue\s*1\d\.\d|Supplement\s*1\d\.\d|Ph\.?\s*Eur\.?\s*1\d(?:\.\d)?\b|\b1\dth\s+Edition|new\s+edition|"
                     r"implementation\s+date|(?:revised|new)\s+(?:texts?|monographs?)", re.I),
    "USP": re.compile(r"USP\s*[–-]?\s*NF\s*20\d\d|\bIssue\s*[1-3]\b|Revision\s+Bulletin|Interim\s+Revision|\bIRAs?\b|Errat|"
                      r"official\s+date|becomes?\s+official", re.I),
}
ALL = "메일에 바뀌는 품목 목록이 없습니다. {ph}를 적용하는 품목은 원문의 개정 목록과 모두 대조하세요."
SKIP = re.compile(r"confirm\s+your|verify\s+your|welcome\s+to|thank\s+you\s+for\s+(?:subscribing|signing)", re.I)


def _day(iso):
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(KST).date().isoformat()


def _sent_by(frm, domains):
    return any(frm.endswith("@" + d) or frm.endswith("." + d) for d in domains)


def fetch(source_id, post=None, today=None, cfg=None):
    feed = FEEDS[source_id]
    cfg = cfg or json.loads(CONFIG.read_text(encoding="utf-8"))
    key = os.environ.get("MAIL_FEED_KEY")
    if not key:
        raise ValueError("메일 열쇠(MAIL_FEED_KEY)가 등록되지 않았습니다")
    r = json.loads((post or web.post_json)(cfg["mail_feed_url"], {"act": "feed", "key": key}))
    if not r.get("ok"):
        raise ValueError(f"메일 프로그램이 거절했습니다: {r.get('msg')}")
    mine = [m for m in r["mails"] if _sent_by(m["from"].lower(), feed["from"])]
    days = [_day(m["date"]) for m in mine]
    today = today or dt.datetime.now(KST).date()
    since = (today - dt.date.fromisoformat(cfg["mail_start"])).days
    if not days and since > FIRST:
        raise ValueError(f"구독한 지 {since}일이 지나도 {feed['name']} 소식 메일이 한 통도 오지 않았습니다. 구독이 접수되었는지 확인해 주세요")
    quiet = (today - dt.date.fromisoformat(max(days + [cfg["mail_start"]]))).days
    if quiet > feed["quiet"]:
        raise ValueError(f"{feed['name']} 소식 메일이 {quiet}일째 오지 않았습니다. 구독이 끊겼는지 확인해 주세요")
    found = []
    for m, day in zip(mine, days):
        if SKIP.search(m["subject"]) or not feed["wanted"].search(f"{m['subject']}\n{m['text']}"):
            continue
        links = m.get("links") or []
        # 링크 주소의 숫자가 요약 검사에서 근거로 쓰이지 않게, 요약 재료에는 링크 글자만 넣는다
        body = m["text"] + ("\n\n[메일 속 링크]\n" + "\n".join(x["text"] for x in links) if links else "")
        found.append({
            "id": f"{source_id}_{m['id']}", "ph": feed["ph"], "cat": "공정서", "kind": "소식 메일",
            "title": m["subject"], "short": m["subject"][:40], "url": links[0]["url"] if links else feed["default"],
            "posted": day, "body": body, "files": [], "all": None,
            "hash": hashlib.sha256(f"{m['subject']}\n{m['text']}".encode()).hexdigest(),
        })
    return len(mine), found


def source_text(entry, max_chars, get=None):
    return entry["body"][:max_chars], len(entry["body"]) > max_chars


def dates(entry, text):
    return None, False, entry["posted"]


def finish(n, entry, translate=None):
    """요약에 품목이 하나도 없는 개정 소식은 전체 점검으로 둔다. 요약이 실패해도(품목이 비어도) 같다."""
    if not n["items"] and REVISION[entry["ph"]].search(f"{entry['title']}\n{entry['body']}"):
        n["all"] = ALL.format(ph=entry["ph"])
    else:
        n.pop("all", None)
