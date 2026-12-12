"""JP: PMDA 「日本薬局方原案意見募集状況」 PDF에서 그달에 새로 의견모집한 행을 모은다.

PDF는 3, 6, 9, 12월 초에 바뀌고 머리에 "YYYY年M月現在"가 적힌다. 행마다 의견모집한 달이 있어,
머리의 달과 같은 달의 행만 새 소식으로 본다. 표는 칸 선을 읽는 pdfplumber로 읽는다.
"""
import hashlib
import html
import io
import json
import pathlib
import re
import unicodedata

from collector import web

BASE = "https://www.pmda.go.jp"
PAGE = BASE + "/rs-std-jp/standards-development/jp/0003.html"
MONTH = re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月")


def key(s):
    """사전 찾기용 이름. 전각과 반각, 공백 차이를 없앤다."""
    return "".join(unicodedata.normalize("NFKC", s).split())


_NAMES_FILE = pathlib.Path(__file__).resolve().parent.parent / "jp_names.json"
NAMES = json.loads(_NAMES_FILE.read_text(encoding="utf-8")) if _NAMES_FILE.exists() else {}


def find_pdfs(page):
    """0003.html에서 의견모집 현황 PDF를 찾는다. 파일 번호가 바뀌어도 링크 글자로 찾는다."""
    out = []
    for href, text in re.findall(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', page, re.S):
        label = re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", text)))
        m = re.search(r"意見募集状況.*?日局(\d+)-(\d+)", label)
        if m:
            out.append({"url": href if href.startswith("http") else BASE + href, "label": re.sub(r"\[[^\]]*\]$", "", label),
                        "part": f"{m[1]}-{m[2]}"})
    if not out:
        raise ValueError("의견모집 현황 PDF 링크를 찾지 못했습니다")
    return out


def _extract(data):
    """(첫 쪽 글자, 모든 쪽의 표 행). 머리행은 뺀다."""
    import pdfplumber
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        head = pdf.pages[0].extract_text() or "" if pdf.pages else ""
        rows = [r for p in pdf.pages for t in p.extract_tables() for r in t if r and (r[0] or "").strip() != "No."]
    return head, rows


def _months(s):
    return [f"{y}-{int(m):02d}" for y, m in MONTH.findall(s)]


def parse(text, raw):
    """(현재 달 "YYYY-MM", 행 목록). 번호 칸이 빈 행은 앞 행의 품목을 물려받는다."""
    m = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*現在", text)
    if not m:
        raise ValueError("PDF에서 '現在' 날짜를 찾지 못했습니다")
    as_of = f"{m[1]}-{int(m[2]):02d}"
    rows, last = [], None
    for r in raw:
        c = [re.sub(r"\s*\n\s*", "", x or "").strip() for x in (list(r) + [""] * 7)[:7]]
        if c[0]:
            last = {"no": c[0], "cat": c[1], "new": c[2] == "新", "name": c[3]}
        elif not last:
            continue
        rows.append({**last, "months": _months(c[4]), "month_text": c[4], "change": c[5], "note": c[6],
                     "deleted": last["no"].startswith("削") or "削除" in c[4] or c[5].lstrip("（(").startswith("削除")})
    if not rows:
        raise ValueError("PDF 표에서 행을 하나도 읽지 못했습니다")
    return as_of, rows


def pick(as_of, rows):
    return [r for r in rows if as_of in r["months"]]


def fetch(source_id, get=web.get):
    total, found = 0, []
    for p in find_pdfs(get(PAGE).decode("utf-8", "replace")):
        as_of, rows = parse(*_extract(get(p["url"])))
        total += len(rows)
        new = pick(as_of, rows)
        if not new:
            continue
        y, mo = as_of.split("-")
        found.append({
            "id": f"jp_{p['part']}_{as_of}", "ph": "JP", "cat": "공정서", "kind": "의견모집",
            "title": f"일본약국방 JP{p['part']} 원안 의견모집 ({y}년 {int(mo)}월)", "short": f"JP{p['part']} {y}년 {int(mo)}월 의견모집",
            "url": p["url"], "posted": f"{as_of}-01", "postedNote": f"{y}년 {int(mo)}월 의견모집",
            "body": "", "files": [], "all": None, "rows": new, "label": p["label"], "as_of": as_of,
            "hash": hashlib.sha256(json.dumps(new, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
        })
    return total, found
