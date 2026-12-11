"""식약처 RSS(공무원지침서, 민원인안내서)에서 의약품 품질과 데이터 완전성 글을 모은다."""
import datetime as dt
import hashlib
import re

from collector import pdf, web
from collector.sources import kp

FEEDS = {
    "guide_officer": {"brd": "data0010", "kind": "공무원지침서"},
    "guide_public": {"brd": "data0011", "kind": "민원인안내서"},
}
# 품질 부서와 관련된 말이 있고, 다른 분야의 말은 없는 제목만 고른다
WANTED = re.compile(r"GMP|제조\s*및\s*품질관리|제조\s*방법|품질|CTD|밸리데이션|데이터\s*완전성|자료\s*완전성|의약품\s*개발|무균|회수|생균|안정성|불순물|출하승인", re.I)
OTHER = re.compile(r"의료기기|화장품|식품(?!의약품)|의약외품|위생용품|합성수지|연구개발비|동물용|코로나")
DI = re.compile(r"데이터\s*완전성|자료\s*완전성|전자\s*기록|컴퓨터|인공지능|\bAI\b|data\s*integrity", re.I)
DAYS = 60


def fetch(source_id, get=web.get, today=None):
    feed = FEEDS[source_id]
    rows = kp.parse_feed(get(f"{kp.BASE}/www/rss/brd.do?brdId={feed['brd']}"))
    since = ((today or dt.datetime.now(kp.KST).date()) - dt.timedelta(days=DAYS)).isoformat()
    found = []
    for r in rows:
        if r["posted"] < since or not WANTED.search(r["title"]) or OTHER.search(r["title"]):
            continue
        r["files"] = kp.parse_files(get(r["url"]).decode("utf-8", "replace"), r["url"])
        key = "\n".join([r["title"], r["body"], *(f["name"] for f in r["files"])])
        found.append({
            **r, "id": "gd_" + r["guid"], "ph": "식약처", "cat": "DI" if DI.search(r["title"]) else "품질·GMP",
            "kind": feed["kind"], "short": r["title"], "all": None, "hash": hashlib.sha256(key.encode()).hexdigest(),
        })
    return len(rows), found


def source_text(entry, max_chars, get=web.get):
    parts, partial = [entry["body"]], False
    for f in entry["files"]:
        if f["name"].lower().endswith(".pdf"):
            t, cut = pdf.text(get(f["url"]), max_chars)
            parts.append(f"[첨부] {f['name']}\n{t}")
            partial = partial or cut
            break  # 같은 글의 PDF는 대개 하나이고, 여럿이면 첫 파일이 본문이다
    return "\n\n".join(parts), partial


def dates(entry, text):
    return None, False, entry["posted"]
