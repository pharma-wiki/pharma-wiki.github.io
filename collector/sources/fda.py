"""FDA 의약품 품질·CGMP 가이던스와 규정을 미국 관보(Federal Register) 공개 API로 모은다.

fda.gov는 수집기 접속을 막는다(2026-12-14 확인, 홈과 robots.txt까지 'abuse detection' 화면). 막힌 곳은 우회하지 않는다.
FDA는 가이던스를 내거나 규정을 고칠 때마다 관보에 공고(Notice of Availability, Rule)를 싣고,
관보는 누구나 쓰는 공개 API를 준다. 공고문에 가이던스의 내용과 의견 마감일이 적혀 있어 요약에 충분하다.
의료기기, 동물약, 식품, 담배, 임상, 혈액, 조제(compounding), 서류 수집 공고는 고르지 않는다.
"""
import datetime as dt
import hashlib
import json
import re
import urllib.parse

from collector import web
from collector.sources.intl import DI
from collector.sources.kp import KST
from collector.sources.mhra import plain

API = "https://www.federalregister.gov/api/v1/documents.json"
DAYS = 90
FIELDS = ("document_number", "title", "type", "publication_date", "html_url", "abstract", "raw_text_url", "comments_close_on")
GUIDE = re.compile(r"\bguidances?\b", re.I)
CGMP = re.compile(r"current\s+good\s+manufacturing\s+practice|\bCGMP\b", re.I)
WANTED = re.compile(
    r"manufactur|\bCGMP\b|good\s+manufacturing|pharmaceutical\s+quality|quality\s+(system|agreement|risk|metric)|\bCMC\b|"
    r"container\s+closure|stabilit|steril|aseptic|process\s+validation|data\s+integrity|impurit|nitrosamine|specification|"
    r"analytical\s+(procedure|method)|dissolution|drug\s+master\s+file|excipient|post-?approval\s+change|compendial|pharmacop|potency", re.I)
SKIP = re.compile(
    r"\bdevices?\b|510\(k\)|diagnostic|animal|veterinar|tobacco|\bfood|dietary|cosmetic|infant\s+formula|color\s+additive|"
    r"clinical\s+(trial|investigation)|information\s+collection|advisory\s+committee|user\s+fee|\bblood\b|tissue|radiolog|surgical|"
    r"compounding|product-specific\s+guidances", re.I)
KIND = {"Rule": "규정 개정", "Proposed Rule": "규정안"}


def url(since):
    q = [("per_page", "1000"), ("order", "newest"), ("conditions[agencies][]", "food-and-drug-administration"),
         ("conditions[type][]", "NOTICE"), ("conditions[type][]", "RULE"), ("conditions[type][]", "PRORULE"),
         ("conditions[publication_date][gte]", since)] + [("fields[]", f) for f in FIELDS]
    return API + "?" + urllib.parse.urlencode(q)


def fetch(source_id, get=web.get, today=None):
    today = today or dt.datetime.now(KST).date()
    since = (today - dt.timedelta(days=DAYS)).isoformat()
    try:
        docs = json.loads(get(url(since)))["results"]
    except (ValueError, KeyError, TypeError) as e:
        raise ValueError(f"관보 API 응답 형식이 바뀌었습니다: {e}") from e
    if not docs:
        raise ValueError("관보에서 FDA 문서를 하나도 찾지 못했습니다")
    found = []
    for d in docs:
        title, kind = " ".join((d.get("title") or "").split()), d.get("type")
        if not title or not d.get("document_number") or not re.match(r"https://www\.federalregister\.gov/", d.get("html_url") or ""):
            raise ValueError("관보 API 응답 형식이 바뀌었습니다")
        rule = kind in KIND
        if d["publication_date"] < since or SKIP.search(title) or not WANTED.search(title):
            continue
        if not (CGMP.search(title) if rule else GUIDE.search(title)):
            continue
        close = d.get("comments_close_on")
        body = "\n".join(x for x in (title, d.get("abstract") or "", f"의견 마감일: {close}" if close else "") if x)
        found.append({
            "id": f"fda_{d['document_number']}", "ph": "FDA", "cat": "DI" if DI.search(title) else "품질·GMP",
            "kind": KIND.get(kind) or ("의견수렴" if re.search(r"\bdraft\b", title, re.I) else "가이던스"),
            "title": title, "short": title, "url": d["html_url"], "posted": d["publication_date"], "body": body,
            "text_url": d.get("raw_text_url"), "files": [], "all": None,
            "hash": hashlib.sha256(f"{title}\n{d.get('abstract') or ''}".encode()).hexdigest(),
        })
    return len(docs), found


def source_text(entry, max_chars, get=web.get):
    text = entry["body"]
    if entry.get("text_url"):
        text = f"{text}\n\n[관보 공고 전문]\n{plain(get(entry['text_url']).decode('utf-8', 'replace'))}"
    return text[:max_chars], len(text) > max_chars


def dates(entry, text):
    return None, False, entry["posted"]
