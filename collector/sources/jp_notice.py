"""JP: 확정 단계. PMDA 「第N改正 作成基本方針・施行通知・正誤表」 페이지에서 시행통지와 정오표를 모은다.

의견모집(jp.py)은 바뀔 후보이고, 여기서 모으는 것은 후생노동성이 고시해 효력이 생긴 개정과 그 정오표다.
PMDA 일본약국방 페이지(0001.html)의 메뉴에서 이 페이지들을 찾으므로 새 개정판(第二十改正 등)이 생겨도 따라간다.
페이지마다 표가 세 개(作成基本方針, 局方施行通知, 日本薬局方正誤表)이고 행마다 날짜, 발행처, PDF 링크가 있다.
처음 켤 때 옛 통지가 한꺼번에 올라오지 않게 START 이전 행은 고르지 않는다(제19개정 제정 고시는 2026-04-10).
"""
import hashlib
import html
import re
import unicodedata

from collector import pdf, web
from collector.sources.jp import NAMES, key

BASE = "https://www.pmda.go.jp"
INDEX = BASE + "/rs-std-jp/standards-development/jp/0001.html"
START = "2026-04-01"
EDITIONS = 2  # 메뉴에서 가장 새로운 개정판 페이지 몇 개를 읽을지
SECTIONS = {"作成基本方針": "공지", "局方施行通知": "확정", "日本薬局方正誤表": "정오표"}
# 판 전체를 새로 정하거나 추보를 더하는 통지는 바뀌는 품목이 수백 개라 별지 목록을 다 옮길 수 없다
WHOLE = re.compile(r"(?<!「)第[一-龥]+改正日本薬局方(?:第[一二三四五]追補)?の制定等について")
ALL = "판 전체나 추보를 새로 정하는 고시라 바뀌는 품목이 많습니다. JP를 적용하는 품목은 원문 별지의 신규, 개정, 삭제 목록과 모두 대조하세요."
ERA = {"令和": 2018, "平成": 1988}
# 같은 원문이라도 요약 규칙을 바꾸면 올린다. 해시에 들어가 이 출처의 소식만 다시 요약한다
REV = 2
HINT = ("이 공지의 원문은 일본어입니다. items의 name_ko에는 한국어로 옮기지 말고 원문에 적힌 일본어 품목명(의약품각조 표제)을 글자 그대로 씁니다. "
        "gen의 name도 원문의 일본어 표기 그대로 씁니다. 원문에 품목이 나열되어 있으면 빠뜨리지 않습니다. "
        "일본어를 그대로 두는 곳은 이 두 칸뿐입니다. title, head, sum, todo와 chg의 name, before, after는 모두 한국어로 쓰고 가나와 한자를 남기지 않습니다. "
        "품목명은 한국어로 읽은 이름(예: シンバスタチン → 심바스타틴, プランルカストカプセル → 프란루카스트 캡슐), "
        "시험법과 총칙은 대한민국약전 용어(예: 溶出試験法 → 용출시험법, 通則 → 통칙)로 옮기고, 〈6.10〉 같은 번호는 그대로 둡니다.")
KANJI_NO = dict(zip("一二三四五六七八九", range(1, 10)))
KANJI = re.compile(r"[぀-ヿ一-鿿]")


def _text(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def find_pages(page):
    """PMDA 메뉴에서 개정판별 시행통지 페이지 주소를 새것부터 찾는다."""
    out = []
    for href, label in re.findall(r'<a[^>]+href="([^"]+\.html)"[^>]*>(.*?)</a>', page, re.S):
        t = _text(label).replace(" ", "").replace("　", "")
        m = re.fullmatch(r"(第[一-龥]+改正)作成基本方針・施行通知・正誤表", t)
        url = href if href.startswith("http") else BASE + href
        if m and url not in [u for u, _ in out]:
            out.append((url, m[1]))
    if not out:
        raise ValueError("일본약국방 시행통지 페이지 링크를 찾지 못했습니다")
    return out[:EDITIONS]


def parse(page):
    """표의 행을 [{section, kind, posted, issuer, title, url, note}]로 바꾼다. 머리행은 뺀다."""
    rows = []
    parts = re.split(r"<h3[^>]*>(.*?)</h3>", page, flags=re.S)
    for head, body in zip(parts[1::2], parts[2::2]):
        section = _text(head)
        if section not in SECTIONS:
            continue
        table = re.search(r"<table.*?</table>", body, re.S)
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", table.group(0) if table else "", re.S):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if len(tds) < 2 or not "".join(_text(td) for td in tds):
                continue  # 머리행과, 아직 통지가 없는 표의 빈 행
            link = re.search(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', tds[1], re.S)
            cell = _text(tds[0])
            # 2026年（令和8年）4月10日
            date = re.search(r"(\d{4})\s*年\s*(?:[（(][^）)]*[）)])?\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", cell)
            if not link or not date:
                raise ValueError(f"일본약국방 시행통지 표의 형식이 바뀌었습니다: {_text(tr)[:60]}")
            rows.append({
                "section": section, "kind": SECTIONS[section],
                "posted": f"{date[1]}-{int(date[2]):02d}-{int(date[3]):02d}",
                "issuer": cell[date.end():].strip(),
                "title": re.sub(r"\s*\[[^\]]*\]$", "", _text(link[2])),
                "url": link[1] if link[1].startswith("http") else BASE + link[1],
                "note": _text(tds[2]) if len(tds) > 2 else "",
            })
    if not rows:
        raise ValueError("일본약국방 시행통지 표에서 행을 하나도 읽지 못했습니다")
    return rows


def _short(title, edition):
    t = title.replace("日本薬局方", "")
    if "正誤表" in t:
        m = re.search(r"その(\d+)", unicodedata.normalize("NFKC", t))
        sup = re.search(r"第([一二三四五])追補", t)
        return f"JP {edition} {'추보 ' if sup else ''}정오표" + (f" {m[1]}" if m else "")
    if "作成基本方針" in t:
        return f"JP {edition} 작성기본방침"
    if "訂正" in t:
        return f"JP {edition} 시행통지 정정"
    if WHOLE.search(title):
        sup = re.search(r"第([一二三四五])追補", t)
        return f"JP {edition} " + (f"제{'一二三四五'.index(sup[1]) + 1}추보 고시" if sup else "제정 고시")
    return f"JP {edition} 시행통지"


EDITION_NO = {"十五": 15, "十六": 16, "十七": 17, "十八": 18, "十九": 19, "二十": 20, "二十一": 21, "二十二": 22}


def fetch(source_id, get=web.get):
    total, found = 0, []
    for url, label in find_pages(get(INDEX).decode("utf-8", "replace")):
        no = EDITION_NO.get(label.removeprefix("第").removesuffix("改正"))
        edition = f"제{no}개정" if no else label
        rows = parse(get(url).decode("utf-8", "replace"))
        total += len(rows)
        for r in rows:
            if r["posted"] < START:
                continue
            stem = r["url"].rsplit("/", 1)[-1].removesuffix(".pdf")
            found.append({
                "id": f"jp_notice_{re.sub(r'[^A-Za-z0-9_-]', '', stem)}", "ph": "JP", "cat": "공정서", "kind": r["kind"],
                "title": r["title"], "short": _short(r["title"], edition), "url": r["url"], "posted": r["posted"],
                "body": "\n".join(x for x in (r["section"], r["issuer"], r["note"]) if x), "files": [],
                "all": ALL if r["section"] == "局方施行通知" and WHOLE.search(r["title"]) else None,
                "hint": HINT,
                "hash": hashlib.sha256(f"{REV}\n{r['title']}\n{r['posted']}\n{r['url']}\n{r['note']}".encode()).hexdigest(),
            })
    return total, found


def kanji_number(s):
    """一から九十九まで. 十九 → 19, 二十 → 20, 二十一 → 21."""
    if "十" not in s:
        return KANJI_NO.get(s)
    tens, _, ones = s.partition("十")
    return (KANJI_NO.get(tens, 1) if tens else 1) * 10 + (KANJI_NO.get(ones, 0) if ones else 0)


def western(text):
    """요약 검사가 원문에서 숫자를 찾을 수 있게 바꾼다. 전각 숫자는 반각으로, 令和/平成 연도 옆에는 서기 연도를,
    第十九改正, 第一追補 같은 한자 숫자 옆에는 아라비아 숫자를 붙인다(요약은 '제19개정'처럼 쓴다)."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"第([一二三四五六七八九十]{1,4})(改正|追補)",
                  lambda m: f"{m[0]}(第{kanji_number(m[1])}{m[2]})" if kanji_number(m[1]) else m[0], text)
    return re.sub(r"(?<!年\()(令和|平成)\s*(元|\d{1,2})\s*年",  # 이미 2026年(令和8年)처럼 적힌 것은 그대로
                  lambda m: f"{ERA[m[1]] + (1 if m[2] == '元' else int(m[2]))}年({m[1]}{m[2]}年)", text)


def source_text(entry, max_chars, get=web.get):
    body, cut = pdf.text(get(entry["url"]), max_chars)
    text = western(f"{entry['title']}\n{entry['body']}\n\n{body}")
    return text[:max_chars], cut or len(text) > max_chars


def dates(entry, text):
    """(시행일, 추정 여부, 기준일). 시행통지가 '同日から施行'(고시한 날부터 시행)이라고 적은 때만 게시일을 시행일로 본다."""
    # PDF 글자는 줄 끝에서 낱말이 끊기므로 공백을 모두 지우고 찾는다
    if entry["kind"] == "확정" and re.search(r"(本日|同日|告示の日)から施行", re.sub(r"\s+", "", text)):
        return entry["posted"], False, entry["posted"]
    return None, False, entry["posted"]


def _split(g):
    """'崩壊試験法 (오탈자 정정)' → ('崩壊試験法', ' (오탈자 정정)'). 괄호 안에 한글이 있을 때만 나눈다."""
    m = re.fullmatch(r"(.*?)(\s*\([^()]*[가-힣][^()]*\))", g)
    return (m[1], m[2]) if m else (g, "")


def finish(n, entry, translate):
    """AI 요약은 일본어 원문의 품목명을 그대로 적는다. 사전(jp_names.json)이나 AI 번역으로 영문 표제를 붙인다.

    번역을 못 한 이름은 일본어 그대로 두고, AI 번역이면 그렇다고 적는다(jp.py와 같은 방식).
    """
    names = [i[0] or i[1] for i in n["items"]]
    gens = [_split(g) for g in n["gen"]]
    # 변경대비표 이름도 AI가 일본어로 남기는 일이 있어 한국어로 옮긴다(2026-12 화면에 일본어로 보였다)
    rows = [_split(c["k"]) for c in n.get("chg", [])]
    terms = sorted({s for s in names if KANJI.search(s) and key(s) not in NAMES}
                   | {g for g, _ in gens if KANJI.search(g)} | {k for k, _ in rows if KANJI.search(k)})
    t = translate(terms) if terms else {}
    items = []
    for name, (_, _, change) in zip(names, n["items"]):
        if KANJI.search(name):
            ai_en = (t.get(name) or {}).get("en")
            name = NAMES.get(key(name)) or (f"{ai_en} (AI 번역)" if ai_en else name)
        items.append([name, "", change])
    n["items"] = items
    n["gen"] = [((t.get(g) or {}).get("ko") or g) + rest for g, rest in gens]
    for c, (k, rest) in zip(n.get("chg", []), rows):
        c["k"] = ((t.get(k) or {}).get("ko") or k) + rest
    left = [s for s in [n.get("sum") or ""] + [c.get(f) or "" for c in n.get("chg", []) for f in ("k", "a", "b")] if re.search(r"[぀-ヿ]", s)]
    if left:
        print(f"::warning::{entry.get('id', '')} 요약에 일본어가 남았습니다: {left[0][:80]}")
