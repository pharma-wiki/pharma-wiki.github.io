"""JP19 본문 PDF에서 의약품각조의 일본어 표제와 영문 표제를 뽑아 collector/jp_names.json을 만든다.

실행: python -m tools.jp_names
JP 추보가 새로 나오면 아래 FILES에 추보 PDF를 더하고 다시 실행한다.
"""
import io
import json
import pathlib
import re
import unicodedata

from collector import web
from collector.sources.jp import key

FILES = [  # 후생노동성 「第十九改正日本薬局方」 의약품각조 ア～チ, ツ～ワ, 생약
    "https://www.mhlw.go.jp/content/11120000/001689416.pdf",
    "https://www.mhlw.go.jp/content/11120000/001689418.pdf",
    "https://www.mhlw.go.jp/content/11120000/001689419.pdf",
]
OUT = pathlib.Path(__file__).resolve().parent.parent / "collector" / "jp_names.json"
JA = re.compile(r"[぀-ヿ一-鿿]")
EN = re.compile(r"[A-Z][A-Za-z0-9 ,.'()%/\-]{2,100}")
MORE = re.compile(r"[A-Za-z0-9(][A-Za-z0-9 ,.'()%/\-]{0,100}")
# 영문 표제가 두 줄로 나뉠 때 다음 줄 첫 단어로 자주 오는 말
FORMS = set("Tablets Capsules Injection Injectable Granules Powder Powders Syrup Ointment Ophthalmic Solution Extended-release "
            "Delayed-release Orally Suspension Lotion Cream Tape Patch Suppositories Elixir Fine Aqueous Oral Nasal Inhalation "
            "Liquid for Extract Tincture Pills and Sodium Hydrochloride Hydrate".split())


def _title(line):
    return bool(JA.search(line)) and not re.search(r"[．，。、]", line) and len(line) <= 40


def pairs(text):
    """표제 줄 바로 다음 줄이 영문 표제면 짝으로 본다. 줄바꿈된 긴 이름은 앞 줄과 이은 것도 넣는다."""
    lines = [x.strip() for x in text.splitlines()]
    # 영문 줄만 반각으로 바꾼다(본문은 ％, ／를 전각으로 씀). 일본어 줄은 전각 문장부호로 본문을 가려내므로 그대로 둔다
    half = [unicodedata.normalize("NFKC", x) for x in lines]
    out = {}
    for i in range(len(lines) - 1):
        ja, en = lines[i], half[i + 1]
        if not _title(ja) or not EN.fullmatch(en):
            continue
        for nxt in half[i + 2:i + 5]:
            # 괄호가 덜 닫혔거나 제형 이름이 다음 줄로 넘어간 경우만 잇는다. 생약의 라틴명(대문자)은 잇지 않는다
            if not MORE.fullmatch(nxt) or nxt.isupper() or not (en.count("(") > en.count(")") or nxt.split()[0] in FORMS):
                break
            en = re.sub(r"\(\s+", "(", f"{en} {nxt}")
        out[key(ja)] = en
        if i and _title(lines[i - 1]):
            out[key(lines[i - 1] + ja)] = en
    return out


def main():
    from pypdf import PdfReader
    names = {}
    for url in FILES:
        reader = PdfReader(io.BytesIO(web.get(url, timeout=300)))
        names.update(pairs("\n".join(p.extract_text() or "" for p in reader.pages)))
        print(url, len(names))
    OUT.write_text(json.dumps(dict(sorted(names.items())), ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(names)}개를 {OUT.name}에 썼습니다")


if __name__ == "__main__":
    main()
