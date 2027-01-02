# tools/ — 발행 전 프리플라이트 검사기

`publish_preflight.py` · `prep_manifest_guard.py` (순수 Python 표준 라이브러리 · 네트워크 0 · 읽기 전용).
push / PR 때마다 `.github/workflows/preflight-check.yml` 이 자동 실행한다.

## 로컬 실행

```bash
# 라이브 배포 HTML (winter-check)
python3 tools/publish_preflight.py --profile site index.html pet-links.html pet-winter-check.html

# 검사기 자체 점검 (정상 픽스처 통과 · 오류 주입 픽스처 검출)
python3 tools/publish_preflight.py --selftest

# JSON 보고서 저장
python3 tools/publish_preflight.py --profile site --json preflight-report.json *.html
```

종료 코드: `0` = FAIL 0(경고 이하) · `1` = FAIL 있음 · `2` = 사용법/파일 오류.

## 프로파일

| 프로파일 | 대상 | 규칙 |
|---|---|---|
| `site` | 배포 중인 정적 HTML (winter-check) | S01~S14 — 문서 기본 구조 · 금지 문자(`—` `–` `\|`) · 원 단위 가격 · 과장어 · 미치환 토큰 · 대가성 확정형 전문 · 제휴 `<a>` rel/target · 쿠팡 MLP 안내 · 내부 링크/앵커 · 외부 링크 rel · 이미지 alt · 금지 문구 |
| `tistory` / `blogspot` | 「펫살림노트」 글 본문 HTML | C01~C20 — 래퍼 · `<style>` 위치 · 분량 1,500~2,500자 · 제품 카드 1~3개 · H2 4~7개 등 글 전용 규칙 |
| `text` / `auto` | SNS 평문 캡션 · 자동 판별 | T01~T07 |

`site` 프로파일은 글 전용 규칙(래퍼 `.psn` · 분량 · 카드 수 · H2 수 · `<script>` 금지)을 적용하지 않으므로
계산기 페이지(pet-winter-check.html)와 링크 허브(pet-links.html)가 정상 통과한다.
`FAIL` 이 아닌 `WARN`(예: 확정형이 아닌 대가성 문구 변형)은 검사를 깨뜨리지 않고 보고만 한다.

## 규칙 요약 (`site`)

- **FAIL**: S01 문서 기본 구조 · S02 금지 문자 · S03 원 단위 가격 · S04 과장·허위 체험 · S05 미치환 토큰 · S06 대가성 확정형 전문 · S07 제휴 링크 rel/target · S08 쿠팡 MLP 1줄 안내 · S09 내부 링크/앵커 · S12 금지 문구 · S13 불간섭 주제
- **WARN**: S06b 대가성 문구 변형 · S10 외부 링크 rel · S11 이미지 alt
- **SKIP/INFO**: 해당 없음 · 검사 범위 안내

## 사전 제작 manifest 가드

`prep/<건>/manifest.json` 이 저장소에 있을 때만 워크플로가 `prep_manifest_guard.py prep` 를 실행한다
(sha256 · 글자 수 · 상품 링크 2곳 · 대가성 1곳 · MLP = 상품 수 대조).
