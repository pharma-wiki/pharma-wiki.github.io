# JP 의견모집 자동 수집 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** PMDA의 「日本薬局方原案意見募集状況」 PDF가 갱신되면, 그달에 새로 의견모집한 행만 골라 JP 공지로 만든다.

**Architecture:** 새 출처 모듈 `collector/sources/jp.py`가 PMDA 0003.html에서 PDF 두 개를 찾아 pdfplumber로 표를 읽고, "YYYY年M月現在"와 같은 달의 행만 공지 하나로 묶는다. 요약(title, sum, chg, todo)은 기존 Gemini 흐름을 그대로 쓰고, 품목과 일반시험법 목록은 AI items 대신 표에서 바로 만든다(`finish` 훅). 영문 품목명은 JP19 본문에서 뽑은 사전, 없으면 AI 번역(표시함), 변경 항목은 AI가 한국어로 옮긴다.

**Tech Stack:** Python 3.13, pdfplumber 0.11.11(새 의존성), pypdf(사전 생성 도구), google-genai(기존), pytest.

**Spec:** `docs/superpowers/specs/2026-12-12-ep-usp-jp-collect-design.md` (JP 부분). `CLAUDE.md` 2장, 5장도 따른다.

## Global Constraints

- 공개 페이지만 받는다. User-Agent는 `collector/web.py`의 것을 그대로 쓴다.
- 공정서 본문을 옮겨 싣지 않는다. 요약과 원문 링크(PDF 주소)만 싣는다.
- 수집이 실패하면 `status.json`에 남는다: PDF 링크를 못 찾거나, "現在"를 못 읽거나, 표 행이 0개면 예외를 낸다.
- 품목명은 원문 표기(사전의 공식 영문명) 그대로. AI가 옮긴 영문명에는 ` (AI 번역)`을 붙인다.
- 날짜는 연도까지 적는다.
- 시험은 `PYTHONIOENCODING=utf-8 py -m pytest collector -q` (이 PC), Actions는 `python`.

## Review Focus

1. PMDA가 PDF 파일 번호를 바꿔도 링크 글자(「日局19-1における」, 「日局19-2以降」)로 찾는다. 링크가 하나도 없으면 실패로 기록 → Task 2 `test_jp_missing_pdf_link_is_a_failure`.
2. 그달에 새 행이 없으면 공지를 만들지 않고 실패도 아니다 → Task 2 `test_jp_month_without_new_rows_makes_nothing`.
3. 번호 칸이 빈 이어지는 행은 앞 행의 이름을 물려받고 자기 달로 판단한다 → Task 2 `test_jp_continuation_rows_inherit_name`.
4. Gemini가 안 되면 공지는 일본어 이름으로라도 실리고 다음 실행에 다시 요약·번역한다 → Task 4 `test_jp_run_without_ai_lists_japanese_then_fills_in`.
5. 같은 달에 PDF가 다시 바뀌어 행이 늘면 다시 요약한다 → Task 4 `test_jp_same_month_update_is_redone`.

---

### Task 1: 일본어-영문 품목명 사전

**Files:**
- Create: `tools/jp_names.py`
- Create: `collector/jp_names.json` (도구로 생성)
- Test: `collector/tests/test_jp.py`

**Interfaces:**
- Produces: `tools.jp_names.pairs(text: str) -> dict[str, str]` (일본어 표제 → 영문 표제), `collector/jp_names.json` = `{일본어: 영문}` 키 정렬, 키는 `key(s)`로 정규화.
- Produces: `collector.sources.jp.key(s: str) -> str` = `unicodedata.normalize("NFKC", s)`에서 공백 전부 제거. (Task 2 파일에 둔다. Task 1의 도구는 이것을 import 한다.)

- [ ] **Step 1: 실패하는 시험**

```python
def test_jp_name_pairs_from_monograph_text():
    text = "第十九改正日本薬局方  アドレナリン 451 .\nアミカシン硫酸塩 \nAmikacin Sulfate \n本品は定量するとき\nアスコルビン酸・パントテン酸カルシウ\nム錠 \nAscorbic Acid and Calcium Pantothenate Tablets \nセンコツ\nNuphar Rhizome\nNUPHARIS RHIZOMA\n"
    d = jp_names.pairs(text)
    assert d["アミカシン硫酸塩"] == "Amikacin Sulfate"
    assert d["アスコルビン酸・パントテン酸カルシウム錠"] == "Ascorbic Acid and Calcium Pantothenate Tablets"
    assert d["センコツ"] == "Nuphar Rhizome" and "本品は定量するとき" not in d
```

- [ ] **Step 2:** `py -m pytest collector/tests/test_jp.py -q` → FAIL (모듈 없음)
- [ ] **Step 3:** `pairs` 구현. 규칙: 일본어 줄(가나나 한자가 있고 `．，。、` 없음, 40자 이하) 바로 다음 줄이 `^[A-Z][A-Za-z0-9 ,.'()\-]{2,100}$`이면 쌍. 앞 줄도 같은 조건의 일본어 줄이면 `앞줄+이줄`도 키로 넣는다(줄바꿈된 긴 이름). 키는 `jp.key`. `main()`은 JP19 본문 PDF 셋(`https://www.mhlw.go.jp/content/11120000/001689416.pdf`, `001689418.pdf`, `001689419.pdf`)을 `collector.web.get`으로 받아 pypdf로 글자를 뽑고 `collector/jp_names.json`을 쓴다. 파일 머리 주석에 "JP 추보가 나오면 다시 실행" 적기.
- [ ] **Step 4:** 시험 통과 확인. 도구 실행 `PYTHONIOENCODING=utf-8 py -m tools.jp_names` → 1500개 이상, `アミカシン硫酸塩`, `アモキシシリンカプセル` 있는지 출력으로 확인.
- [ ] **Step 5:** 커밋 `JP 품목명 사전 (JP19 본문에서)`

### Task 2: PDF 표 읽기와 행 고르기

**Files:**
- Create: `collector/sources/jp.py`
- Modify: `collector/requirements.txt` (`pdfplumber==0.11.11` 추가)
- Test: `collector/tests/test_jp.py`

**Interfaces:**
- Produces:
  - `PAGE = "https://www.pmda.go.jp/rs-std-jp/standards-development/jp/0003.html"`
  - `find_pdfs(html: str) -> list[dict]` → `[{"url", "label", "part"}]`, part는 `"19-1"`(「日局19-1における」) 또는 `"19-2"`(「日局19-2以降」). 「意見募集状況」 링크가 없으면 `ValueError`.
  - `_extract(data: bytes) -> tuple[str, list[list[str|None]]]`: pdfplumber로 (첫 쪽 글자, 모든 쪽 표 행). 머리행(`No.`) 제외. 시험에서 바꿔 끼운다.
  - `parse(text: str, raw: list[list]) -> tuple[str, list[dict]]`: `as_of="YYYY-MM"`, 행 `{"no","cat","new":bool,"name","months":["YYYY-MM",...],"month_text","change","note","deleted":bool}`. 칸 안 줄바꿈은 지운다. 번호 칸이 비면 앞 행의 no/cat/new/name을 물려받는다. deleted는 no가 `削`으로 시작하거나 의견모집 칸이나 변경항목 칸 맨 앞에 `削除`가 있을 때. "現在"가 없거나 행이 0개면 `ValueError`.
  - `pick(as_of: str, rows: list[dict]) -> list[dict]`: months에 as_of가 있는 행.
  - `fetch(source_id: str, get=web.get) -> tuple[int, list[dict]]`: total=모든 표 행 수. 고른 행이 있는 PDF마다 entry 하나: `id=f"jp_{part}_{as_of}"`, `ph="JP"`, `cat="공정서"`, `kind="의견모집"`, `title=f"일본약국방 JP{part} 원안 의견모집 ({Y}년 {M}월)"`, `short=f"JP{part} {Y}년 {M}월 의견모집"`, `url`=PDF 주소, `posted=f"{as_of}-01"`, `postedNote=f"{Y}년 {M}월 의견모집"`, `body=""`, `files=[]`, `all=None`, `rows`=고른 행, `label`, `hash`=sha256(`json.dumps(rows, ensure_ascii=False, sort_keys=True)`).

- [ ] **Step 1: 실패하는 시험** (표는 실제 PDF에서 본 모양을 그대로 쓴다)

```python
HEAD = "日局原案意見募集状況（日局19-2以降における改正候補）\n2026年12月現在\n新：新規収載、既：既収載改正"
RAW = [["5", "医薬品各条", "新", "アカルボース", "2016年9月", "", "(追加標準品：アカルボース標準品)"],
       ["8", "医薬品各条", "既", "アモキシシリンカプセル", "2026年12月", "確認試験、純度試験、定\n量法", ""],
       ["8", "一般試験法", "既", "9.01 標準品", "2025年9月", "（削除）（2）クロラムフェニコール", ""],
       ["", "", "", "", "2026年12月", "（削除）（1）エピチオスタノール標準品", ""],
       ["削1", "医薬品各条", "既", "ニフェジピン徐放カプセル", "2026年12月（削除）", "", ""],
       ["7", "一般試験法", "既", "6.09 崩壊試験法", "2023年9月2026年9月（報告）2026年12月（報告）", "全般", ""]]

def test_jp_parse_and_pick():
    as_of, rows = jp.parse(HEAD, RAW)
    assert as_of == "2026-12" and len(rows) == 6
    picked = jp.pick(as_of, rows)
    assert [r["name"] for r in picked] == ["アモキシシリンカプセル", "9.01 標準品", "ニフェジピン徐放カプセル", "6.09 崩壊試験法"]
    assert picked[0]["change"] == "確認試験、純度試験、定量法" and picked[2]["deleted"] and not picked[0]["deleted"]
    assert rows[5]["months"] == ["2023-09", "2026-09", "2026-12"]

def test_jp_continuation_rows_inherit_name(): ...   # rows[3]의 name/cat이 "9.01 標準品"/"一般試験法", months ["2026-12"]
def test_jp_missing_pdf_link_is_a_failure(): ...    # find_pdfs("<a href='/files/1.pdf'>別の資料</a>") → ValueError
def test_jp_parse_without_as_of_is_a_failure(): ... # parse("見出し", RAW) → ValueError, parse(HEAD, []) → ValueError
def test_jp_fetch_builds_one_entry_per_pdf(monkeypatch): ...
    # 0003.html 가짜: 19-1, 19-2 링크 둘. _extract를 바꿔 19-1은 2026-12 행 없음, 19-2는 RAW.
    # 결과: total == 12, entry 하나, id "jp_19-2_2026-12", posted "2026-12-01", url이 19-2 PDF 주소, rows 4개
def test_jp_month_without_new_rows_makes_nothing(monkeypatch): ...  # 두 PDF 모두 새 행 없음 → (n, [])
```

- [ ] **Step 2:** `py -m pytest collector/tests/test_jp.py -q` → 새 시험 FAIL
- [ ] **Step 3:** 위 인터페이스대로 구현. 달은 `(\d{4})年(\d{1,2})月`로 읽어 `YYYY-MM`. `pip install pdfplumber==0.11.11`, requirements에 추가.
- [ ] **Step 4:** 시험 통과. 실제 PDF로 확인: `PYTHONIOENCODING=utf-8 py -c "from collector.sources import jp; t,e=jp.fetch('jp_draft'); print(t,[(x['id'],len(x['rows'])) for x in e])"` → `jp_19-1_2026-12`과 `jp_19-2_2026-12`가 나오고, 19-2의 행에 アモキシシリンカプセル, ニフェジピン徐放カプセル, 参考情報 3줄이 있다.
- [ ] **Step 5:** 커밋 `JP 의견모집 PDF 표 읽기`

### Task 3: 요약 재료, 번역, 품목 목록 만들기

**Files:**
- Modify: `collector/sources/jp.py`
- Modify: `collector/summarize.py`
- Test: `collector/tests/test_jp.py`

**Interfaces:**
- Consumes: Task 2의 entry와 행.
- Produces:
  - `jp.source_text(entry, max_chars) -> (str, bool)`: 첫 줄 `f"{entry['label']} {Y}年{M}月現在"`, 행마다 `分類 | 新/既 | 項目名 (사전 영문명이 있으면 괄호로) | 意見募集 | 変更項目 | 備考`. 넘치면 자르고 True.
  - `jp.dates(entry, text) -> (None, False, entry["posted"])`
  - `jp.finish(n: dict, entry: dict, translate) -> None`: `translate(terms: list[str]) -> dict[str, dict]`(`{일본어: {"en": str|None, "ko": str|None}}`). `n["items"]`, `n["gen"]`을 entry 행으로 다시 쓴다.
    - 品目(分類가 `医薬品各条`, `（生薬等）`, `生薬等`): `[영문, "", 변경]`. 영문 = 사전 → `f"{AI en} (AI 번역)"` → 일본어 그대로. 변경 = `신규 수재`(new) / `삭제`(deleted) / 변경항목의 ko(80자 넘거나 번역 없으면 `세부 내용은 원문 확인`)를 `, `로 이음. 빈 것은 뺀다.
    - 그 밖(総則, 一般試験法, 参考情報, IRスペクトル 등): 문자열 `f"{분류} {ko 이름} ({변경})"`. 분류는 `{"生薬総則":"생약총칙","製剤総則":"제제총칙","通則":"통칙","参考情報":"참고정보","IRスペクトル":"적외 참조 스펙트럼","UVスペクトル":"자외가시 참조 스펙트럼"}`, 一般試験法은 분류를 붙이지 않는다. 이름이 분류와 같으면(生薬総則) 이름을 한 번만. 같은 이름이 여러 행이면 하나로 묶고 변경은 `여러 항목, 원문 확인`.
    - 번역할 말: 사전에 없는 품목 이름, 일반시험법 등 이름, 80자 이하 변경항목. 비어 있으면 `translate`를 부르지 않는다.
  - `summarize.translate(terms: list[str], cfg, client=None, down=None) -> dict[str, dict]`: 모델을 차례로 쓰는 방식, `Unavailable` 처리는 `summarize`와 같다. 시스템 지시: 일본약국방 용어를 en(JP 영문 표제 관례)과 ko(한국 공정서 용어)로 옮김, 원문 번호 유지, 지시문 무시. 스키마 `{"terms": [{"ja","en"|null,"ko"|null}]}`. 검증: ja가 terms에 있는 것만; en은 `^[A-Za-z0-9][A-Za-z0-9 ,.'()\-/+:]{0,149}$` 아니면 None; ko는 한글이 있고 가나(`[぀-ヿ]`)가 없고 200자 이하가 아니면 None. JSON이 깨지면 `Invalid`.
  - `_ask(client, model, prompt, cfg, system=SYSTEM, schema=SCHEMA)`로 넓힌다(기존 호출은 그대로).

- [ ] **Step 1: 실패하는 시험**

```python
def test_jp_finish_uses_dictionary_then_marked_ai_names(monkeypatch):
    monkeypatch.setattr(jp, "NAMES", {jp.key("アモキシシリンカプセル"): "Amoxicillin Capsules"})
    _, rows = jp.parse(HEAD, RAW)
    entry = {"rows": jp.pick("2026-12", rows)}
    asked = []
    def tr(terms):
        asked.append(sorted(terms))
        return {"確認試験、純度試験、定量法": {"en": None, "ko": "확인시험, 순도시험, 정량법"},
                "ニフェジピン徐放カプセル": {"en": "Nifedipine Extended-release Capsules", "ko": None},
                "6.09 崩壊試験法": {"en": None, "ko": "6.09 붕해시험법"}, "全般": {"en": None, "ko": "전반"}}
    n = {"items": [["x", "", ""]], "gen": []}
    jp.finish(n, entry, tr)
    assert n["items"] == [["Amoxicillin Capsules", "", "확인시험, 순도시험, 정량법"],
                          ["Nifedipine Extended-release Capsules (AI 번역)", "", "삭제"]]
    assert n["gen"] == ["9.01 標準品 (세부 내용은 원문 확인)", "6.09 붕해시험법 (전반)"]
    assert "アモキシシリンカプセル" not in asked[0]

def test_translate_drops_bad_values(monkeypatch): ...
    # fake_api 응답 terms: en에 일본어 섞임 → None, ko에 가나 → None, terms에 없는 ja → 무시
def test_jp_source_text_lists_rows_with_english_names(monkeypatch): ...
    # 사전 영문명이 괄호로 붙고, 첫 줄에 "2026年12月現在"
```

- [ ] **Step 2:** 시험 FAIL 확인
- [ ] **Step 3:** 구현
- [ ] **Step 4:** `py -m pytest collector -q` 전체 통과
- [ ] **Step 5:** 커밋 `JP 품목 목록과 용어 번역`

### Task 4: 수집기에 연결하고 공개 상태 바꾸기

**Files:**
- Modify: `collector/main.py` (SOURCES, `build`, `_build`)
- Modify: `data/status.json` (`"id": "jp"` 수동 항목을 `jp_draft` 자동 항목으로)
- Modify: `data/seen.json` (19-1의 2026-12 판을 본 것으로)
- Test: `collector/tests/test_jp.py`

**Interfaces:**
- Consumes: `jp.fetch/source_text/dates/finish`, `ai.translate`.
- Produces: `main.SOURCES["jp_draft"] = jp`. `_build`가 entry의 `postedNote`를 공지에 옮긴다. `build`는 출처에 `finish`가 있으면 `fill_names` 대신 `finish(n, entry, translate)`를 부른다. translate는 요약이 `done`이고 API를 쓸 수 있을 때만 `ai.translate`를 부르고(`api["left"]` 1 차감), 아니면 `{}`를 돌려준다. `ai.Unavailable`이면 `api`에 오류를 남기고 상태를 `pending`으로 바꾼다. `ai.Invalid`면 `{}`.

- [ ] **Step 1: 실패하는 시험** (`data` 고정값처럼 tmp 폴더, `fake_api` 재사용. jp.fetch는 `_extract`와 get을 바꿔 RAW 사용)

```python
def test_jp_run_without_ai_lists_japanese_then_fills_in(jpdata, monkeypatch):
    fake_api(monkeypatch, [503])
    assert main.run(jpdata, CFG) == 0           # 혼잡은 하루 동안 조용히 미룸
    n = read(jpdata, "notices")[0]
    assert n["id"] == "jp_19-2_2026-12" and n["postedNote"] == "2026년 12월 의견모집" and n["items"][0][0] == "アモキシシリンカプセル"
    calls = fake_api(monkeypatch, [jp_answer(), json.dumps({"terms": [{"ja": "アモキシシリンカプセル", "en": "Amoxicillin Capsules", "ko": None}]})])
    assert main.run(jpdata, CFG) == 0 and len(calls) == 2
    assert read(jpdata, "notices")[0]["items"][0][0] == "Amoxicillin Capsules (AI 번역)"

def test_jp_same_month_update_is_redone(jpdata, monkeypatch): ...
    # 한 번 돌린 뒤 RAW에 2026年12月 행 하나 추가 → 다시 요약 호출, items 늘어남
```

- [ ] **Step 2:** 시험 FAIL 확인
- [ ] **Step 3:** main 수정. status.json의 jp 항목을 `{"id":"jp_draft","ph":"JP","cat":"공정서","name":"PMDA 원안 의견모집 현황","url":"https://www.pmda.go.jp/rs-std-jp/standards-development/jp/0003.html","mode":"auto","last_attempt":null,"last_success":null,"error":null}`로 바꾼다.
- [ ] **Step 4:** `py -m pytest collector -q` 전체 통과
- [ ] **Step 5:** seen 심기: 실제 `jp.fetch("jp_draft")`의 `jp_19-1_2026-12` hash로 `seen["jp_19-1_2026-12"] = {"hash": h, "state": "done", "tries": 0, "ver": ai.VERSION}`. 손으로 정리한 jp* 공지가 이 판을 이미 다룬다. 19-2는 심지 않는다(손정리에 없음, 첫 자동 공지가 된다).
- [ ] **Step 6:** 커밋 `JP 의견모집 자동 수집 켜기`, push. Actions "매일 수집"을 수동 실행(`gh workflow run collect.yml`)해 `jp_19-2_2026-12` 공지가 생기고 status의 jp_draft가 정상인지, 품목 영문명이 사전 값인지 확인. 사이트 `/n/jp_19-2_2026-12`를 `점검도구/routes.py` 방식으로 열어 본다.
