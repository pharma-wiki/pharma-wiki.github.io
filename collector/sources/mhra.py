"""영국 MHRA 실사관 블로그(공개 Atom)에서 GMP와 데이터 완전성 글을 모은다."""
import datetime as dt
import hashlib
import html
import re
import xml.etree.ElementTree as ET

from collector import web
from collector.sources.kp import KST

URL = "https://mhrainspectorate.blog.gov.uk/feed/"
A = "{http://www.w3.org/2005/Atom}"
WANTED = re.compile(r"\bGMP\b|good manufacturing practice|\bGxP\b|data integrity|aseptic", re.I)
DI = re.compile(r"data integrity|\bALCOA|\bAI\b|artificial intelligence|computeri[sz]ed", re.I)
DAYS = 240


def plain(s):
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"(?i)</(p|li|h\d|div|tr)>|<br\s*/?>", "\n", s)
    return re.sub(r"[ \t\xa0]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def fetch(_source_id, get=web.get, today=None):
    entries = list(ET.fromstring(get(URL).strip()).iter(A + "entry"))
    if not entries:
        raise ValueError("블로그에서 글을 하나도 찾지 못했습니다")
    since = ((today or dt.datetime.now(KST).date()) - dt.timedelta(days=DAYS)).isoformat()
    found = []
    for e in entries:
        title = " ".join((e.findtext(A + "title") or "").split())
        link = next((x.get("href") for x in e.iter(A + "link") if x.get("rel", "alternate") == "alternate"), "")
        posted = (e.findtext(A + "published") or "")[:10]
        if not title or not link.startswith("https://mhrainspectorate.blog.gov.uk/") or len(posted) != 10:
            raise ValueError("블로그 형식이 바뀌었습니다")
        tags = " ".join(c.get("term") or "" for c in e.iter(A + "category"))
        if posted < since or not WANTED.search(f"{title} {tags}"):
            continue
        body = plain(e.findtext(A + "content") or "")
        found.append({
            "id": "mhra_" + re.sub(r"\W+", "-", link.split(".gov.uk/")[1]).strip("-")[:80], "ph": "MHRA",
            "cat": "DI" if DI.search(title) else "품질·GMP", "kind": "실사관 글", "title": title, "short": title,
            "url": link, "posted": posted, "body": body, "files": [], "all": None,
            "hash": hashlib.sha256(f"{title}\n{body}".encode()).hexdigest(),
        })
    return len(entries), found


def source_text(entry, max_chars, get=web.get):
    return entry["body"][:max_chars], len(entry["body"]) > max_chars


def dates(entry, text):
    return None, False, entry["posted"]
