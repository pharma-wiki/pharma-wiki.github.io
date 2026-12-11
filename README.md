# 파마위키

국내외 공정서 개정과 제약 품질(GMP, 데이터 완전성) 소식을 한국어 요약과 변경대비표로 모은 포털입니다.

**사이트:** https://pharma-wiki.github.io

- 공정서(USP, EP, BP, KP, JP), 품질·GMP, DI 소식을 나눠 보여 줍니다.
- 무엇이 어떻게 바뀌는지 기존과 변경을 나란히 두고, QC, QA, DI가 확인할 일을 함께 정리합니다.
- 품목 엑셀을 올리면 걸리는 개정만 골라 줍니다. 파일은 브라우저 안에서만 읽고 어떤 서버로도 보내지 않습니다.
- 공개 페이지만 수집하며, 공정서 본문은 싣지 않고 짧은 요약과 원문 링크만 싣습니다.
- 요약과 변경대비표는 AI 요약이며 판단은 원문 기준입니다.

## 구조

| 경로 | 내용 |
|---|---|
| `site/` | 화면. `app.js` 화면 동작, `match.js` 엑셀 해석과 대조, `app.css` 디자인 |
| `data/notices.json` | 화면이 읽는 소식 |
| `data/status.json` | 출처별 마지막 수집 시각과 오류 |
| `data/seen.json` | 이미 처리한 공지와 본문 해시 |
| `collector/` | 파이썬 수집기. 출처마다 `collector/sources/`에 파일 하나 |
| `collector/config.json` | 요약 모델 등 설정값 |

식약처(고시, 행정예고, 지침서, 안내서)와 MHRA 실사관 블로그는 GitHub Actions가 하루 네 번 모읍니다. USP, EP, BP, JP, ICH는 아직 손으로 정리한 내용입니다.

첫 화면 배너는 공정서마다 60일 안에 시행되는 개정, 30일 안에 올라온 개정, 가장 최근 개정 순으로 저절로 골라집니다.

## 내 컴퓨터에서 보기

```bash
cp -r site _site && cp -r data _site/data
python -m http.server -d _site
```

## 수집기 실행

```bash
pip install -r collector/requirements.txt pytest
python -m pytest collector
python -m collector.main   # GEMINI_API_KEY 환경변수가 있어야 요약까지 됩니다
```

요약 모델은 `collector/config.json`의 `summary_models`에서 바꿉니다. 앞 모델이 한도에 걸리거나 검증에 실패하면 다음 모델을 씁니다.

## 주간 메일

`mailer/Code.gs`는 파마위키 전용 구글 계정의 Apps Script에서 돕니다. 월요일 아침에 그 주 새 소식을 보내고, 하루 한도(100명)를 넘으면 다음 날 이어 보냅니다. 신청 화면은 `site/mail.html`입니다. 신청자 명단은 그 계정의 비공개 시트에만 있고 이 저장소에는 없습니다.

1. [script.new](https://script.new)에 `mailer/Code.gs` 내용을 붙여 넣고 `setup`을 한 번 실행합니다.
2. 웹 앱으로 배포합니다. 실행 계정은 본인, 접근 권한은 모든 사용자입니다.
3. 배포 주소(`/exec`로 끝남)를 `site/mail.js`의 `API`에 넣습니다.

코드를 고치면 `node --test mailer/test.mjs`로 확인하고, 배포 관리에서 같은 배포를 새 버전으로 바꿉니다. 새 배포를 따로 만들면 주소가 바뀝니다.

## 사용한 것

- [SheetJS CE](https://sheetjs.com) 0.20.3 (Apache-2.0), `site/vendor/`
- [Pretendard](https://github.com/orioncactus/pretendard) 1.3.9 (SIL OFL 1.1), `site/font/`
- 그림은 Blender로 직접 만들었습니다.
