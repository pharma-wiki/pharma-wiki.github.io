# ICH, EMA, PIC/S 자동 수집 설계 (2026-12-13)

## 왜
파마위키의 품질·GMP 메뉴는 지금 식약처와 MHRA만 자동으로 채워진다. QC, QA, DI 담당자가 가장 자주 확인하는 국제 기준(ICH 품질 가이드라인, EU GMP, PIC/S GMP Guide)의 변화를 한국어 요약으로 놓치지 않게 한다. ICH 소식은 지금 손으로 넣은 1건뿐이다.

## 목표와 비목표
- 목표: 세 기관의 공개 RSS에서 품질·GMP·DI에 해당하는 새 글만 골라 요약해 `품질·GMP` 또는 `DI` 메뉴에 싣는다.
- 비목표: 임상(E), 비임상(S), MedDRA, 동물약, 회의록, 회원 가입 소식. 가이드라인 본문 전재(원칙 3).
- 실패로 보는 것: 품질과 무관한 글이 쏟아지는 것, 옛 글이 한꺼번에 올라오는 것, 사이트 형식이 바뀌었는데 조용히 0건이 되는 것.

## 확인한 사실 (2026-12-13)
세 곳 모두 일반 요청을 막지 않고 RSS를 준다.

| 기관 | 주소 | 내용 |
|---|---|---|
| ICH | https://ich.org/feed/ | 뉴스 10건, `content:encoded`에 본문 전체 |
| EMA | https://www.ema.europa.eu/en/scientific-guidelines.xml, /en/inspections.xml, /en/public-consultations.xml | 각 6~14건, 링크는 대개 PDF |
| PIC/S | https://picscheme.org/rss/general_en.rss | 뉴스 112건, `description`에 본문 전체 |

## 방식
방법은 RSS 하나뿐이라 다른 안은 따로 두지 않았다. HTML 목록을 읽으면 같은 내용을 더 불안정하게 얻을 뿐이다. 사용자가 거르는 기준을 2026-12-13에 승인했다.

- 출처 모듈 `collector/sources/intl.py` 하나에 세 출처(`ich`, `ema`, `pics`)를 둔다. 기존 `mhra.py`, `mfds_guide.py`와 같은 인터페이스를 쓴다(fetch, source_text, dates).
- 고르는 기준(제목, ICH는 제목+본문 첫 부분):
  - ICH: Q 가이드라인(Q1~Q14 등), M4Q, M7, Quality, 총회 결과(Assembly). 빼는 것: E·S만, MedDRA, MOU, Training.
  - EMA: GMP, GDP, good manufacturing/distribution practice, Annex, quality, ICH Q, manufacture, data integrity, nitrosamine, impurit, sterile, validation, stability, excipient. 빼는 것: veterinary, clinical, Inspectors Working Group(GCP, 약물감시), agendas/minutes. 세 피드에 같은 글이 겹치면 링크로 하나만 둔다.
  - PIC/S: GMP Guide, PE 009, PI 0, Recommendation, Annex, concept paper, guidance, data integrity. 빼는 것: applies, joins, membership, accession, seminar, chairperson.
- 분류: 제목에 data integrity, computeri[sz]ed, AI 같은 말이 있으면 `DI`, 아니면 `품질·GMP`.
- 처음 켤 때 옛 글 쏟아짐 방지: 2026-11-01 이전 글과, 오늘부터 90일보다 오래된 글은 고르지 않는다.
- 요약 재료: ICH, PIC/S는 RSS 본문, EMA는 링크가 PDF면 PDF 본문(기존 `collector/pdf.py`), 아니면 RSS 설명.
- 날짜: 게시일만 넣고 시행일은 요약이 찾지 않는다(cat이 공정서가 아니므로 기존 규칙상 eff는 비운다).
- ph: `ICH`, `EMA`, `PIC/S`. `kind`: ICH 뉴스, EMA는 의견수렴 피드에서 온 글이면 `의견수렴`, 아니면 `가이드라인`, PIC/S 소식.
- 피드에서 글을 하나도 못 찾거나 형식이 바뀌면 실패로 기록한다(원칙 6).
- 상태: `data/status.json`의 수동 `ich` 항목을 자동 `ich`로 바꾸고 `ema`, `pics`를 더한다. 손으로 넣은 `ichq1`과 같은 ICH 글은 seen에 미리 넣어 중복을 막는다.
- 화면: `ORG`에 `EMA: 유럽의약품청`을 더한다. 메일 프로그램 ORG에는 없어도 이름이 그대로 나온다.
- 버전 1.5로 올리고 이력에 적는다.

## 빌더에게 남긴 것
정확한 정규식 낱말, 함수 나눔, 테스트 데이터 모양.

## 알려진 작은 문제
`/gmp/PIC%2FS` 주소는 폴더를 만들 수 없어 404.html이 받는다. 화면은 정상으로 보이지만 응답 코드가 404다. 나중에 고친다.
