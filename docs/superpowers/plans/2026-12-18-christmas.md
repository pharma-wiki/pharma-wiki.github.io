# 연말 크리스마스 장식 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 2026-12-18~12-31(한국 시간)에만 사이트에 은은한 크리스마스 장식을 켠다.

**Architecture:** 새 파일 `site/xmas.js`가 날짜를 보고 `<html>`에 `xmas` 클래스를 붙이고, 날짜 옆 문구·눈·눈 끄기 버튼을 만든다. 모양은 `site/app.css`의 '연말 장식' 묶음에서 `.xmas` 아래에만 둔다.

**Tech Stack:** 순수 JS, CSS, `node --test`.

**Spec:** `docs/superpowers/specs/2026-12-18-christmas-design.md`

## Global Constraints
- 외부 그림, 글꼴, 요청 없음(CSP `script-src 'self'`, `img-src 'self' data:`).
- 공정서 색, 경고 띠, mail.html, guide.html은 바꾸지 않는다.
- 눈은 `pointer-events:none`, 움직임 줄이기 설정이면 만들지 않는다.

## Review Focus
- 기간 경계(12-17 23:59 KST, 12-18 00:00 KST, 12-31 23:59 KST, 2027-01-01 00:00 KST): 이용자 컴퓨터 시간대가 한국이 아니어도 한국 날짜로 판단.
- 휴대폰 폭: 날짜 줄이 넘치지 않는다.
- 눈 끄기를 누른 뒤 새로고침해도 꺼져 있다.
- 다른 연도(2027-12-20)에는 켜지지 않는다.

---

### Task 1: 날짜 판단과 장식 (`site/xmas.js`, `tools/xmas.test.mjs`)

**Interfaces:**
- Produces: `xmasLabel(d: Date) -> string|null`. 기간 밖 null, 12-18~24 `크리스마스까지 N일`, 12-25 `메리 크리스마스`, 12-26~31 `새해까지 N일`.

- [ ] 실패하는 시험 작성: 위 경계 네 개, 12-18 → `크리스마스까지 7일`, 12-24 → `크리스마스까지 1일`, 12-25, 12-26 → `새해까지 6일`, 12-31 → `새해까지 1일`, 2027-12-20 → null
- [ ] `node --test tools/xmas.test.mjs` 실패 확인
- [ ] `xmasLabel`와 장식 함수 작성, `index.html`에 스크립트 추가
- [ ] 시험 통과 확인

### Task 2: 모양 (`site/app.css`) 과 버전

- [ ] 산타 모자, 전구 줄, 날짜 옆 문구, 눈, 바닥글 인사와 눈 끄기 버튼 CSS
- [ ] 로컬에서 화면 보기(넓은 화면, 휴대폰 폭), 콘솔 오류 없음
- [ ] `site/versions.json` 1.3.2
