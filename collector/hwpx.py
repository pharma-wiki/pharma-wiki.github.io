"""HWPX(한글 문서) 본문을 글자만 뽑는다. HWPX는 XML을 묶은 zip이라 표준 라이브러리로 충분하다."""
import io
import re
import xml.etree.ElementTree as ET
import zipfile

MAX_XML = 100_000_000


def _tag(e):
    return e.tag.rsplit("}", 1)[-1]


def _own(p):
    """이 문단에 직접 속한 글자만 모은다. 문단 안에 든 표의 글자는 표의 문단이 따로 갖는다."""
    return "".join("".join(t.itertext()) for run in p if _tag(run) == "run" for t in run if _tag(t) == "t").strip()


def _compare_rows(tbl):
    """신구대비표면 [(현행, 개정안), ...]을, 다른 표면 None을 돌려준다."""
    rows = []
    for tr in tbl:
        if _tag(tr) == "tr":
            rows.append([" / ".join(filter(None, (_own(p) for p in tc.iter() if _tag(p) == "p"))) for tc in tr if _tag(tc) == "tc"])
    head = [re.sub(r"\s", "", c) for c in rows[0]] if rows else []
    if len(head) != 2 or not head[0].startswith("현행") or not head[1].startswith("개정"):
        return None
    return [r for r in rows[1:] if len(r) == 2]


def text(data):
    """본문을 줄 단위로 돌려준다. 신구대비표는 어느 칸의 글인지 알 수 있게 [현행], [개정안]을 붙인다."""
    lines = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [n for n in z.namelist() if re.fullmatch(r"Contents/section\d+\.xml", n)]
        if not names:
            raise ValueError("HWPX에서 본문을 찾지 못했습니다")
        for n in sorted(names, key=lambda s: int(re.search(r"\d+", s).group())):
            if z.getinfo(n).file_size > MAX_XML:
                raise ValueError("HWPX 본문이 너무 큽니다")
            done = set()
            for e in ET.fromstring(z.read(n)).iter():
                if _tag(e) == "tbl" and id(e) not in done:
                    rows = _compare_rows(e)
                    if rows is not None:
                        done.update(id(x) for x in e.iter())
                        for old, new in rows:
                            lines += [f"[현행] {old}", f"[개정안] {new}"]
                elif _tag(e) == "p" and id(e) not in done:
                    s = _own(e)
                    if s:
                        lines.append(s)
    return "\n".join(lines)
