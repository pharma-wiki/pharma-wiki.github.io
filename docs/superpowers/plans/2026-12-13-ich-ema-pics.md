# ICH, EMA, PIC/S 자동 수집 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** ICH, EMA, PIC/S의 공개 RSS에서 품질·GMP·DI 글만 골라 요약해 사이트에 싣는다.

**Architecture:** 새 출처 모듈 `collector/sources/intl.py`가 세 출처 id(`ich`, `ema`, `pics`)를 맡는다. `collector/main.py`의 `SOURCES`에 등록하고 `data/status.json`에 자동 항목을 넣으면 기존 수집, 요약, 배포 흐름을 그대로 탄다.

**Tech Stack:** Python 3.13, xml.etree, 기존 `collector.web`, `collector.pdf`, pytest.

**Spec:** docs/superpowers/specs/2026-12-13-ich-ema-pics-design.md

## Global Constraints
- 공개 페이지만 읽는다. 접속 차단을 우회하지 않는다.
- 본문을 옮겨 싣지 않는다. 요약과 원문 링크만.
- 피드에서 글을 하나도 못 찾거나 형식이 바뀌면 ValueError(실패 기록).
- 고르는 날짜: `posted >= max("2026-11-01", today - 90일)`.
- ph 값: `ICH`, `EMA`, `PIC/S`. cat: `DI` 또는 `품질·GMP`.
- 파일은 LF 줄바꿈으로 쓴다.

## Review Focus
1. EMA 세 피드에 같은 글(같은 link)이 겹침 → 한 번만 나온다. (Task 1 테스트)
2. 피드가 HTML 오류 페이지를 돌려줌(파싱 실패) → ValueError. (Task 1 테스트)
3. EMA 링크가 PDF가 아닌 웹 페이지 → RSS 설명만으로 요약, 실패하지 않음. (Task 1 테스트)
4. pubDate가 없거나 형식이 다른 글 → 형식이 바뀐 것으로 보고 ValueError. (Task 1 테스트)
5. 손으로 넣은 `ichq1`과 같은 ICH Q1 글이 또 올라옴 → seen에 미리 넣어 막는다. (Task 2 확인)

---

### Task 1: 출처 모듈 `intl.py`

**Files:**
- Create: `collector/sources/intl.py`
- Create: `collector/tests/test_intl.py`

**Interfaces:**
- Produces: `fetch(source_id, get=web.get, today=None) -> (total:int, entries:list[dict])`, `source_text(entry, max_chars, get=web.get) -> (text, partial)`, `dates(entry, text) -> (None, False, posted)`.
- entry 칸: `id, ph, cat, kind, title, short, url, posted, body, files, all(None), hash`, EMA만 `pdf`(bool).
- id: `ich_<link 경로 slug>`, `ema_<pdf 파일명 또는 경로 끝 slug>`, `pics_<news 번호>` (예 `pics_149`). `[A-Za-z0-9_-]`만, 80자 이내.

- [ ] **Step 1: 테스트 작성** — 작은 RSS 문자열 고정 데이터로:
  - `test_ich_picks_quality_news`: Q1 발행 글, Assembly 결과 글은 고르고, MedDRA, E14/S7B Q&A, MOU, Training 글은 고르지 않는다. kind `ICH 뉴스`, cat `품질·GMP`, body에 content:encoded 글자(태그 없음).
  - `test_ema_merges_feeds_and_filters`: scientific-guidelines와 public-consultations에 같은 GMP Annex 14 글 → 한 번, kind `의견수렴`; veterinary, GCP Inspectors Working Group 글은 빠짐; ICH Q3C step 2b 글은 고름; `pdf` True.
  - `test_pics_picks_gmp_guide_and_skips_membership`: PE 009-18 개정, PI 006-4 고름 / "Uzbekistan applies for PIC/S membership", "Seminar" 빠짐; id `pics_149`; 데이터 완전성 제목은 cat `DI`.
  - `test_old_posts_are_skipped`: today=2026-12-13에서 2026-10-31 글은 빠지고 2026-11-01 글은 남는다.
  - `test_broken_feed_is_a_failure`: HTML 문자열, item 0개, pubDate 없는 item → 각각 ValueError.
  - `test_ema_source_text_reads_pdf_or_description`: pdf True면 `pdf.text` 결과를 붙이고, 아니면 body만.
- [ ] **Step 2: 실행해 실패 확인** — `PYTHONIOENCODING=utf-8 py -m pytest collector/tests/test_intl.py -q` → ImportError.
- [ ] **Step 3: 구현** — `FEEDS` 사전(id → 피드 주소 목록, ph, WANTED, SKIP 정규식, kind 규칙). 거르기 낱말은 설계 문서 그대로. ICH는 제목+본문 앞 600자에 거르기를 적용하되 SKIP은 제목에만. 본문은 `mhra.plain`을 다시 쓴다. pubDate는 `email.utils.parsedate_to_datetime` → KST 날짜.
- [ ] **Step 4: 통과 확인** — 같은 명령, 모두 PASS, `py -m pytest collector -q` 전체 PASS.
- [ ] **Step 5: 실제 피드로 확인** — 스크립트로 세 출처 `fetch` 결과 제목을 찍어 거르기가 설계와 맞는지 본다(빠진 것, 잘못 들어온 것 고치기).
- [ ] **Step 6: Commit** `ICH, EMA, PIC/S 공개 RSS 수집기`

### Task 2: 켜기

**Files:**
- Modify: `collector/main.py` (SOURCES에 `"ich": intl, "ema": intl, "pics": intl`)
- Modify: `data/status.json` (수동 `ich` → 자동 `ich` "ICH 뉴스", `ema` "EMA 품질 가이드라인·GMP", `pics` "PIC/S 소식" 추가, url은 각 사람이 보는 목록 페이지)
- Modify: `data/seen.json` (실제 ICH Q1 발행 글 id를 현재 hash, state done으로 미리 넣음)
- Modify: `site/app.js` ORG에 `EMA:['유럽의약품청']`
- Modify: `site/versions.json` 1.5 추가
- Modify: `collector/tests/test_collector.py`에 SOURCES 등록 확인이 있으면 맞춘다

- [ ] **Step 1:** 위 변경. 전체 테스트 PASS, `bash 점검도구/build.sh` 후 `py 점검도구/routes.py` "오류 없음".
- [ ] **Step 2: Commit, push, 수집 실행** — `gh workflow run collect.yml -R pharma-wiki/pharma-wiki.github.io`, 끝난 뒤 status에서 세 출처 error 없음, notices에 새 글과 한국어 요약 확인.
- [ ] **Step 3:** 요약 몇 건을 원문과 대조. 이어서하기.md, 메모리 갱신.
