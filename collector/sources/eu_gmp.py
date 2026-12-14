"""EU GMP 가이드(EudraLex Volume 4)의 장(Chapter)과 부속서(Annex) 개정을 모은다.

유럽연합 집행위원회 페이지에 RSS가 없어, 사람용 GMP 문서 목록(동물약 부분 앞까지)을 읽어 처음 보는 문서 파일이 생기면 소식으로 만든다.
개정본은 새 파일 이름으로 올라온다(예: Annex 19 2005_12_14_annex19_en.pdf 옆에 c2026-4135_en_act_en.pdf).
게시일은 PDF 첫머리의 집행위원회 결정 날짜(Brussels, 23.6.2026), 없으면 처음 찾은 날이다.
켤 때(2026-12-14) 있던 문서는 eu_gmp_base.json에 적어 두어 옛 문서가 한꺼번에 소식이 되지 않게 한다.
요약 형식이 바뀌어 다시 요약할 때도 기준 문서는 건너뛴다. 동물약 GMP 문서는 고르지 않는다.
"""
import datetime as dt
import hashlib
import json
import pathlib
import re
import urllib.parse

from collector import pdf, web
from collector.sources.intl import DI
from collector.sources.kp import KST
from collector.sources.mhra import plain

URL = "https://health.ec.europa.eu/medicinal-products/eudralex/eudralex-volume-4_en"
SITE = "https://health.ec.europa.eu"
VET = "GMP requirements applicable to veterinary medicinal products"
MAX_NEW = 5  # 이보다 많이 한꺼번에 새로 보이면 개정이 아니라 페이지가 바뀐 것으로 보고 실패로 알린다
BASE = set(json.loads((pathlib.Path(__file__).resolve().parent.parent / "eu_gmp_base.json").read_text(encoding="utf-8")))
LINK = re.compile(r'<a\s[^>]*href="([^"]*/document/download/[^"]*)"[^>]*>(.*?)</a>', re.S | re.I)
MONTHS = {m: i for i, m in enumerate("January February March April May June July August September October November December".split(), 1)}
BRUSSELS = re.compile(r"Brussels,\s*(\d{1,2})\.(\d{1,2})\.(20\d\d)")
APPLY = re.compile(r"applicable\s+(?:as\s+(?:of|from)|since|from)\s+(\d{1,2})\s+([A-Z][a-z]+)\s+(\d{4})")


def _text(s):
    return " ".join(plain(s).split())


def file_name(href):
    q = urllib.parse.parse_qs(urllib.parse.urlparse(href).query).get("filename")
    return q[0] if q else href.rstrip("/").rsplit("/", 1)[-1]


def documents(page):
    """(파일 이름, 표제, 그 줄 전체 글자, 주소) 목록. 사람용 GMP 부분만 본다."""
    end = page.find(VET)
    part = page[:end if end > 0 else len(page)]
    out = []
    for m in LINK.finditer(part):
        href, name = m.group(1), _text(m.group(2))
        if not name:
            continue
        # 이 링크가 든 표 줄이나 목록 줄: 부속서는 첫 칸에 'Annex 11'이 있고, 뒤에 시행일 같은 설명이 붙는다
        lo = max(part.rfind("<tr", 0, m.start()), part.rfind("<li", 0, m.start()))
        hi = min(x for x in (part.find("</tr>", m.end()), part.find("</li>", m.end()), len(part)) if x >= 0)
        row = _text(part[lo:hi]) if lo >= 0 else name
        label = re.match(r"(Annex\s+\d+[a-z]?)\b", row)
        title = f"EU GMP {label.group(1)}: {name}" if label else f"EU GMP {name}"
        out.append((file_name(href), title, row, urllib.parse.urljoin(SITE, href)))
    return out


def issued(get, link, today):
    """집행위원회 결정 PDF 첫머리의 'Brussels, 23.6.2026'을 게시일로 쓴다. 없거나 못 읽으면 None."""
    try:
        data = get(link)
        if data[:5] != b"%PDF-":
            return None
        m = BRUSSELS.search(pdf.text(data, 3000)[0])
    except Exception:  # 게시일을 못 읽어도 수집은 계속한다(처음 찾은 날을 쓴다)
        return None
    d = m and f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return d if d and d <= today else None


def fetch(source_id, get=web.get, today=None, base=None):
    base = BASE if base is None else base
    today = (today or dt.datetime.now(KST).date()).isoformat()
    docs = documents(get(URL).decode("utf-8", "replace"))
    if not docs:
        raise ValueError("EU GMP 문서 목록을 하나도 찾지 못했습니다")
    new = [d for d in docs if d[0] not in base]
    if len(new) > MAX_NEW:
        raise ValueError(f"처음 보는 문서가 {len(new)}개라 페이지 구조가 바뀐 것 같습니다. eu_gmp_base.json을 확인하세요")
    found = []
    for name, title, row, link in new:
        stem = re.sub(r"\.(pdf|docx?)$", "", name, flags=re.I)
        found.append({
            "id": "eugmp_" + re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-")[:80], "ph": "EU",
            "cat": "DI" if DI.search(title) else "품질·GMP", "kind": "GMP 가이드 개정",
            "title": title, "short": title, "url": link, "posted": issued(get, link, today) or today, "body": row, "files": [], "all": None,
            # 표제나 설명 글자만 고쳐도 다시 요약하지 않도록 파일 이름으로만 해시를 만든다
            "hash": hashlib.sha256(name.encode()).hexdigest(),
        })
    return len(docs), found


def source_text(entry, max_chars, get=web.get):
    data = get(entry["url"])
    if data[:5] == b"%PDF-":
        t, cut = pdf.text(data, max_chars)
        return f"{entry['body']}\n\n[원문 PDF]\n{t}", cut
    return entry["body"][:max_chars], len(entry["body"]) > max_chars  # 워드 파일 등은 목록의 설명만 쓴다


def dates(entry, text):
    m = APPLY.search(entry["body"])
    eff = f"{m.group(3)}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}" if m and m.group(2) in MONTHS else None
    return eff, False, entry["posted"]
