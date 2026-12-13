"""ICH, EMA, PIC/S의 공개 RSS에서 품질·GMP와 데이터 완전성 글을 모은다.

세 곳 모두 일반 요청을 막지 않고 RSS를 준다(2026-12-13 확인). 임상, 비임상, 동물약, 회원 가입 같은 글은 고르지 않는다.
처음 켤 때 옛 글이 한꺼번에 올라오지 않게 90일보다 오래된 글은 고르지 않는다. ICH와 EMA는 글이 많아 2026-11-01 이전 글도 고르지 않는다.
PIC/S는 글이 드물어 90일만 본다.
"""
import datetime as dt
import hashlib
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

from collector import pdf, web
from collector.sources.kp import KST
from collector.sources.mhra import plain

START, DAYS = "2026-11-01", 90
CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"
DI = re.compile(r"data\s+integrity|computeri[sz]ed|\bALCOA|artificial\s+intelligence|\bAI\b", re.I)
EMA = "https://www.ema.europa.eu/en/"
FEEDS = {
    "ich": {
        "ph": "ICH", "start": START, "urls": ["https://ich.org/feed/"], "host": r"https://(www\.)?ich\.org/",
        "wanted": re.compile(r"\bQ\d{1,2}[A-F]?\b|\bM4Q|\bM7\b|\bquality\b|\bAssembly\b", re.I),
        "skip": re.compile(r"MedDRA|\bMOU\b|Memorandum|Training", re.I),
    },
    "ema": {
        "ph": "EMA", "start": START, "urls": [EMA + "scientific-guidelines.xml", EMA + "inspections.xml", EMA + "public-consultations.xml"],
        "host": r"https://www\.ema\.europa\.eu/",
        "wanted": re.compile(r"\bGMP\b|\bGDP\b|good\s+(manufacturing|distribution)\s+practice|\bAnnex\b|quality|ICH\s+Q|manufactur|"
                             r"data\s+integrity|nitrosamine|impurit|sterile|validation|stability|excipient", re.I),
        "skip": re.compile(r"veterinar|clinical|Inspectors\s+Working\s+Group|agenda|minutes", re.I),
    },
    "pics": {
        "ph": "PIC/S", "start": "", "urls": ["https://picscheme.org/rss/general_en.rss"], "host": r"https?://(www\.)?picscheme\.org/",
        "wanted": re.compile(r"\bGMP\b|PE\s*009|\bPI\s*\d|Recommendation|\bAnnex\b|concept\s+paper|guidance|data\s+integrity", re.I),
        "skip": re.compile(r"appl(y|ies)\s+for|\bjoins\b|membership|accession|seminar|chairperson", re.I),
    },
}


def _slug(s):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", s).strip("-")[:80]


def _items(xml):
    try:
        items = ET.fromstring(xml.strip()).findall(".//item")
    except ET.ParseError as e:
        raise ValueError(f"RSS를 읽지 못했습니다: {e}") from e
    if not items:
        raise ValueError("RSS에서 글을 하나도 찾지 못했습니다")
    return items


def _posted(i):
    try:
        return parsedate_to_datetime(i.findtext("pubDate")).astimezone(KST).date().isoformat()
    except (TypeError, ValueError) as e:
        raise ValueError("RSS의 게시일 형식이 바뀌었습니다") from e


def _id(source_id, url):
    path = url.split("?")[0].rstrip("/")
    if source_id == "pics":
        m = re.search(r"/news/(\d+)", path)
        if not m:
            raise ValueError("PIC/S 소식 주소 형식이 바뀌었습니다")
        return f"pics_{m.group(1)}"
    return f"{source_id}_" + _slug(re.sub(r"\.pdf$", "", path.rsplit("/", 1)[-1], flags=re.I))


def fetch(source_id, get=web.get, today=None):
    feed = FEEDS[source_id]
    today = today or dt.datetime.now(KST).date()
    since = max(feed["start"], (today - dt.timedelta(days=DAYS)).isoformat())
    total, found = 0, {}
    for url in feed["urls"]:
        items = _items(get(url))
        total += len(items)
        consult = url.endswith("public-consultations.xml")
        for i in items:
            title = " ".join((i.findtext("title") or "").split())
            link = (i.findtext("link") or "").strip()
            if not title or not re.match(feed["host"], link):
                raise ValueError("RSS 형식이 바뀌었습니다")
            link = re.sub(r"^http://", "https://", link)
            posted = _posted(i)
            body = plain(i.findtext(CONTENT) or i.findtext("description") or "")
            look = f"{title}\n{body[:600]}" if source_id == "ich" else title
            if posted < since or feed["skip"].search(title) or not feed["wanted"].search(look):
                continue
            key = _id(source_id, link)
            # EMA는 같은 글이 여러 피드에 실리고, 피드마다 파일 이름이 다르기도 해 제목으로도 합친다
            same = next((x for x in found.values() if x["id"] == key or x["title"].lower() == title.lower()), None)
            if same:
                if consult:
                    same["kind"] = "의견수렴"
                continue
            e = {
                "id": key, "ph": feed["ph"], "cat": "DI" if DI.search(title) else "품질·GMP",
                "kind": {"ich": "ICH 뉴스", "pics": "PIC/S 소식"}.get(source_id) or ("의견수렴" if consult else "가이드라인"),
                "title": title, "short": title, "url": link, "posted": posted, "body": body or title, "files": [], "all": None,
                "hash": hashlib.sha256(f"{title}\n{body}".encode()).hexdigest(),
            }
            if source_id == "ema":
                e["pdf"] = link.lower().endswith(".pdf")
            found[key] = e
    return total, list(found.values())


def source_text(entry, max_chars, get=web.get):
    if entry.get("pdf"):
        t, cut = pdf.text(get(entry["url"]), max_chars)
        return f"{entry['body']}\n\n[원문 PDF]\n{t}", cut
    return entry["body"][:max_chars], len(entry["body"]) > max_chars


def dates(entry, text):
    return None, False, entry["posted"]
