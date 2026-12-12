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


def source_text(entry, max_chars, get=None):
    """요약 재료: 고른 행을 표 모양 글자로. 사전에 영문명이 있으면 괄호로 붙인다."""
    y, mo = entry["as_of"].split("-")
    lines = [f"{entry['label']} {y}年{int(mo)}月現在", "分類 | 新/既 | 項目名 | 意見募集 | 変更項目 | 備考"]
    for r in entry["rows"]:
        en = NAMES.get(key(r["name"]))
        lines.append(" | ".join([r["cat"], "新" if r["new"] else "既", r["name"] + (f" ({en})" if en else ""), r["month_text"], r["change"], r["note"]]))
    text = "\n".join(lines)
    return text[:max_chars], len(text) > max_chars


def dates(entry, text):
    """의견모집에는 시행일이 없다. (시행일, 추정 여부, 기준일)"""
    return None, False, entry["posted"]


ITEM = {"医薬品各条", "(生薬等)", "生薬等"}
CAT_KO = {"生薬総則": "생약총칙", "製剤総則": "제제총칙", "通則": "통칙", "参考情報": "참고정보",
          "IRスペクトル": "적외 참조 스펙트럼", "UVスペクトル": "자외가시 참조 스펙트럼", "一般試験法": ""}
LONG = 80  # 이보다 긴 변경항목(시약 목록 등)은 옮기지 않고 원문 확인으로 둔다
MANY = "여러 항목, 원문 확인"


def _groups(rows):
    out = {}
    for r in rows:
        out.setdefault((key(r["cat"]) in ITEM, r["name"]), []).append(r)
    return out.items()


def _terms(rows):
    terms = set()
    for (item, name), rs in _groups(rows):
        if not (item and key(name) in NAMES) and key(name) != key(rs[0]["cat"]):
            terms.add(name)
        terms.update(r["change"] for r in rs if r["change"] and len(r["change"]) <= LONG)
    return sorted(terms)


def finish(n, entry, translate):
    """품목과 일반시험법 목록을 PDF 표에서 바로 만든다. AI 요약의 items는 일본어 이름을 검증할 수 없어 쓰지 않는다.

    translate(용어 목록) -> {일본어: {"en", "ko"}}. 옮기지 못한 말은 일본어 그대로 둔다.
    """
    terms = _terms(entry["rows"])
    t = translate(terms) if terms else {}
    ko = lambda s: (t.get(s) or {}).get("ko")

    def change(rs, new, gone):
        if len(rs) > 1:
            return MANY
        c = rs[0]["change"]
        said = (ko(c) if len(c) <= LONG else None) or "세부 내용은 원문 확인" if c else ""
        return ", ".join(x for x in (new, gone, said) if x)

    n["items"], n["gen"] = [], []
    for (item, name), rs in _groups(entry["rows"]):
        r = rs[0]
        if item:
            ai_en = (t.get(name) or {}).get("en")
            en = NAMES.get(key(name)) or (f"{ai_en} (AI 번역)" if ai_en else name)
            n["items"].append([en, "", change(rs, "신규 수재" if r["new"] else "", "삭제" if r["deleted"] else "")])
        else:
            label = CAT_KO.get(key(r["cat"]), r["cat"])
            shown = label if key(name) == key(r["cat"]) else f"{label} {ko(name) or name}".strip()
            gone = r["no"].startswith("削") or "削除" in r["month_text"]
            c = change(rs, "신규" if r["new"] else "", "삭제" if gone else "")
            n["gen"].append(f"{shown} ({c})" if c else shown)
