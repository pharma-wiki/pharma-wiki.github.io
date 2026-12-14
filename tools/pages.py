"""배포할 때 화면 주소마다 index.html 사본을 만든다.

사이트는 한 페이지짜리지만 주소는 /pharm, /n/<id>처럼 진짜 경로를 쓴다.
GitHub Pages는 없는 경로에 404를 돌려주므로, 알려진 주소마다 폴더를 만들어 두면
새로고침이나 공유한 링크로 바로 들어와도 정상(200)으로 열린다. 소식 페이지는 제목과 요약을
미리보기 정보에 넣어, 메신저로 공유했을 때 어떤 소식인지 보이게 한다.
목록에 없는 주소는 404.html(같은 화면)이 받아 화면 안에서 "찾는 화면이 없습니다"를 보여 준다.

실행: python tools/pages.py _site   (_site에 site/와 data/를 합친 뒤)
"""
import html
import json
import re
import sys
from pathlib import Path

ROUTES = ["pharm", "gmp", "di", "changes", "mine", "status", "weekly", "weekly/privacy", "sources", "help"]
CATS = {"pharm": "공정서", "gmp": "품질·GMP", "di": "DI"}
SAFE = re.compile(r"^[A-Za-z0-9_-]+$")  # 폴더 이름으로 그대로 쓸 수 있는 것만 만든다
SLUG = {"식약처": "MFDS", "PIC/S": "PICS"}  # 기관 거르기 주소. site/app.js의 SLUG와 같게


def meta(page, title, desc):
    e = lambda s: html.escape(s, quote=True)
    out, n = re.subn(r"<title>[^<]*</title>", f"<title>{e(title)} | 파마위키</title>", page, count=1)
    for pat, val in ((r'(<meta name="description" content=")[^"]*', desc), (r'(<meta property="og:title" content=")[^"]*', title),
                     (r'(<meta property="og:description" content=")[^"]*', desc)):
        out, k = re.subn(pat, lambda m: m.group(1) + e(val), out, count=1)
        n += k
    assert n == 4, "index.html의 제목이나 미리보기 태그를 찾지 못했습니다"
    return out


def main(root):
    root = Path(root)
    page = (root / "index.html").read_text(encoding="utf-8")
    notices = json.loads((root / "data" / "notices.json").read_text(encoding="utf-8"))
    pages = {r: page for r in ROUTES}
    for key, cat in CATS.items():
        for ph in {SLUG.get(n["ph"], n["ph"]) for n in notices if n.get("cat", "공정서") == cat}:
            if SAFE.match(ph):
                pages[f"{key}/{ph}"] = page
            else:
                print(f"경고: {key}/{ph} 주소를 만들지 못했습니다. tools/pages.py와 site/app.js의 SLUG에 영문 주소를 더하세요")
    for n in notices:
        if not SAFE.match(n["id"]):
            continue
        desc = (n.get("sum") or n["title"])[:150]
        pages[f"n/{n['id']}"] = meta(page, n["title"], desc)
        if n.get("chg") or n.get("items") or n.get("gen"):
            pages[f"changes/{n['id']}"] = meta(page, f"변경대비표: {n.get('short') or n['title']}", desc)
    for path, text in pages.items():
        d = root / path
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(text, encoding="utf-8")
    (root / "404.html").write_text(page, encoding="utf-8")
    print(f"주소 {len(pages)}개와 404.html을 만들었습니다")


if __name__ == "__main__":
    main(sys.argv[1])
