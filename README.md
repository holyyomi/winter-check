# winter-check

내 겨울 난방비·집콕 불편 10초 자가진단. 3문항을 고르면 상황에 맞는 절약 포인트(kWh)와 해결템 1·2순위를 보여주는 정적 웹앱입니다.

- https://holyyomi.github.io/winter-check/
- 외부 리소스 없이 단일 `index.html`로 동작합니다.
- 결과 화면의 상품 링크는 **쿠팡 파트너스** 상품 링크이며, 해당 영역 상단에 공식 대가성 문구(`이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.`)를 표기합니다.
- 2026-12-12 20:00 전면 교체: 10만 원을 넘던 제습기(37.1만)·욕실온풍기(15.9만)·신발건조기(9.5만)를 빼고 **1~3만 원대 로켓배송 저관여템**(물먹는하마 제습제 300g×16 23,500원 · 탐사 3중 단열뽁뽁이 2개 18,770원 · 소싱 제로 신발 건조기 23,220원)으로 바꿨습니다. 3만 원대 이하로 유지하던 온열방석·미니온풍기·찜질기·손난로와 동파 대비 블록(동파방지 열선 53,500원)은 지시대로 유지했습니다.
- 욕실 결과는 `miniheater`(듀플렉스 미니온풍기 1,500W) + `insul`(창문 단열뽁뽁이) 조합으로 바뀌어, 결과 화면의 1.5kWh→0.75kWh 계산 로직과 그대로 맞습니다.

## 한파·결로 5종 세트 A · 하단 골드박스/검색 (2026-12-14)

- 결과 화면 '해결템' 블록 아래에 **세트 A(문풍지 11,650 + 단열뽁뽁이 18,770 + 암막커튼 35,900 + 제습제 23,500 + 곰팡이젤 14,850 = 104,670원)** 카드를 넣었습니다. `SET_A` 객체만 고치면 목록·합계가 바뀝니다.
- 맨 아래 '오늘의 특가 · 찾는 물건' 블록에 **쿠팡 공식 골드박스 간편링크**(`https://link.coupang.com/a/jsSY4jBEv6`, 302 `lptag=AF2753763&pageType=GOLDBOX`)와 **쿠팡 검색 폼**(`https://link.coupang.com/re/AFFSRP?pageKey=…&lptag=AF2753763`)을 넣었습니다. 검색은 공식 위젯이 실제로 여는 URL이고, 위젯 iframe은 DPR 2~3 모바일에서 내부 레이아웃이 잘려 보여서 폼으로 대체했습니다.
- 대가성 문구는 해결템 블록 상단 · 세트 A 블록 상단 · 골드박스/검색 블록 상단 · 페이지 하단(foot)까지 유지합니다.
- GA4 이벤트 추가: `set_view`(결과 렌더 시) · `goldbox_click` · `coupang_search`. `data-ev` 속성이 붙은 요소는 그 이름으로 이벤트를 보냅니다.

## GA4 계측 (측정 ID `G-S65TFCQT4G`)

- `living-check`와 같은 속성 `HolyTem Insight`(564786185) / 스트림 `holyyomi 웹앱`(16526867642)을 씁니다.
- `?src=` 또는 `?utm_source=`로 들어오면 `sessionStorage.cta_src`에 저장해 세션 동안 유지합니다(기본 `direct`).
- CTA 클릭은 `cta_click` 이벤트로 전송합니다: `src`, `intent`, `app`, `focus`, `cta_text`.
- intent 값: `product_dehum`·`product_insul`·`product_seatpad`·`product_heatpad`·`product_handwarmer`·`product_shoedry`·`product_miniheater`·`product_freezecable`·`share`.


## 2026-12-19 · 1탭 직링크·첫 화면 CTA·subId 추적

- **가격 표기 제거(12/19 사용자 원칙)**: 해결템·세트 A 카드에서 원 단위 가격과 '최저가·1등·역대최저' 표현을 모두 뺐습니다. 가격·할인은 쿠팡 상품 페이지에서 확인하도록 안내 문구만 남겼습니다.
- **결과 첫 화면**: `res-head` 아래에 1순위 추천 카드(`.top-pick`, 공식 대가성 문구 포함)와 고정 하단 CTA바(`.sticky-cta`, `data-intent="sticky_1"`)를 배치했습니다.
- **subId**: 모든 상품 링크 `?subId=wc` · 골드박스 `?subId=goldbox-wc` · 검색폼 hidden `subId=search-wc`.
- **GA4**: `cta_click`에 `partner`·`sub_id`를 싣고, `data-ev`가 붙은 요소는 `cta_click`을 함께 보내지 않습니다(중복 발화 제거). 쿠팡 링크 클릭은 전용 `coupang_click`(`partner`·`sub_id`·`src`·`intent`)으로도 보냅니다. 검색폼은 submit에서 `coupang_search` + `coupang_click`을 보냅니다.

## 2026-12-20 · 검색 스니펫·질문 화면 1탭 직링크

- **검색 스니펫**: `<title>`을 `겨울 난방비·결로 10초 자가진단, 전기요금 줄이는 순서`로, description을 상황 예시+혜택형으로 교체. canonical(`https://holyyomi.github.io/winter-check/`)·og:url 추가.
- **질문 화면 1탭 직링크**: Q1~Q3 하단에 `.qpick` 카드(dehum·insul·seatpad, `data-intent="qpick_*"`, `data-partner="coupang"`, subId=wc, 공식 대가성 문구 포함) 추가. 클릭 시 `cta_click` + `coupang_click`.

## 2026-12-27 · `pet-winter-check.html` 특수동물 겨울 안전·히터 계산기 (펫살림노트 퍼널)

- 라이브: https://holyyomi.github.io/winter-check/pet-winter-check.html (기존 `index.html`은 무수정)
- 동물 탭 4종: 햄스터(방 온도 → 18~21℃ 권장, 10℃ 이하 위험) · 관상어(어종·용량 → 0.7~1.3W/L 히터 와트 계산, 20L 25W·40L 50W·60L 75W·100W) · 앵무새(성조 20~25℃ / 새끼·노령·병든 새 26~32℃, 10℃ 아래 위험) · 파충류(UVB 5.0/10.0·23~30cm·9~12개월 교체 예비 안내)
- 결과: 오늘 밤 안전 등급(안전/주의/위험) + 먼저 할 일 3줄 + 체크리스트 + 응급 박스(병원 먼저) + `결과 복사` 버튼(해시 딥링크 `#hamster`·`#fish`·`#bird`·`#reptile`)
- 제휴: 쿠팡 파트너스 **`sseolpickpet` 채널 발급 단축 링크 8개**(펫살림노트 11~13호와 동일 링크, `lptag=AF2753763`·`subid=sseolpickpet`), 전부 `target="_blank" rel="sponsored nofollow noopener"`, 원 단위 가격 0, 대가성 문구는 페이지 상단 1곳 확정형.
- GA4: 기존 `G-S65TFCQT4G` / `window.__CTA_APP = "pet-winter-check"`, `cta_click`·`coupang_click`(animal·intent 포함)·`share_copy`.
- **12/28 공개 후 할 일**: 각 탭의 `a.read-item` `data-article` 값(11호 `…/entry/햄스터-가짜-동면-구분`, 12호 `…/entry/겨울-어항-히터-25w-온도`, 13호 `…/entry/앵무새-겨울-보온등-코팅`)을 `href`로 옮긴다. 공개 전에는 404를 피하려 펫살림노트 홈(`https://sseolpick.tistory.com`)으로 연결해 두었음.

## 2026-12-30 · `pet-winter-check.html` 6종 확장(강아지·고양이) + `pet-links.html` v3 통일

- **탭 6종**: `강아지 · 고양이 · 햄스터 · 관상어 · 앵무새 · 파충류` (기본 탭 `dog`, 해시 `#dog`·`#cat`·`#hamster`·`#fish`·`#bird`·`#reptile`). 모바일 720px 이하에서는 3열×2행 그리드, 1440px에서는 6열 1행.
- **강아지 탭**: 체급(초소형·소형·중형·대형) × 피모(단모·중장모·추위 취약) × 기온(-20~20℃) → Tufts TACC·AVMA 기준을 체급·피모별로 보정한 안전/주의/위험 등급, 등급별 권장 산책 시간, 발바닥·체온 체크 팁 3개, 결과 복사.
- **고양이 탭**: 체중(2~9kg) × 실내 온도(10~28℃) × 습도(15~70%) × 급여 방식(건식만·습식 1회 이상) × 지금 하루 음수량(0~400mL, 기본 120) → 하루 수분 50~60ml/kg 기준 물그릇 목표와 부족분 안내, 겨울 실내 권장 20~24℃ / 40~60% 등급, 팁 3개, 결과 복사.
- **신규 제휴 6종(`sseolpickpet`, `curl -sI` 302 검증)**: 강아지 — 자유펫 레드허니밤 `215888823`(jTU7eOKxC8) · 바사바사 발열 패딩 조끼 `7756492836`(jTU9GCJWAm) · 탐사 노워시 풋 버블 클렌저 `6346404020`(jTVbzx3xv2) / 고양이 — oneisall 스테인리스 급수기 `8880019852`(jTVdsDAG72) · 아이리버 ITH-100 `9642046260`(jTVfhTfZJY) · 펫츠몬 극세사 숨숨집 `7885601149`(jTVg85cD36). 기존 4종의 쿠팡 8링크·티스토리 13곳·이미지 8장·로직은 무수정.
- **이미지**: `assets/products/09-dog-paw-balm.webp` ~ `14-cat-hideout.webp` 6장 추가(1024×640, v4와 같은 쿨그레이 스튜디오 실사). 총 14장.
- **`pet-links.html` v3**: `#F2F4F6` 캔버스 + `#FFFFFF`(`1px #E2E6EC` + 미세 그림자) 카드 + `#F7F8FA` 인셋 박스 3단 레이어. 피처 카드 `6종 동물 겨울 케어 계산기`로 최신화, 기존 앵커 13개·로고 C·GA4 `hub_click` 유지.

## 2027-01-01 · 모바일 쿠팡 MLP 이탈 방지 안내 + 링크 허브 틱톡 채널

- **`pet-winter-check.html`**: 쿠팡 제휴 CTA 14개 전체(`link.coupang.com/a/…`, `href`·`data-intent`·`subid` 무수정) 바로 아래 `.prod-foot` 안에 한 줄 안내 `.mlp-note`를 넣었습니다.
  `※ 쿠팡에서 ‘선택한 상품’ 표시가 붙은 카드를 한 번 더 눌러 주세요.`
  모바일 쿠팡 앱이 `link.coupang.com/a/…` 클릭 시 `선택한 상품` 배지가 붙은 카드 목록을 먼저 띄워 이탈하는 것을 막기 위한 문구입니다. 12.5px·600·`var(--ink-2)`·가운데 정렬·`word-break:keep-all`·`text-wrap:balance`, 390px에서 2줄·1440px 3열에서 1~2줄, 가로 넘침 0.
  링크별 분포: 강아지 3 · 고양이 3 · 햄스터 3 · 관상어 3 · 앵무새 2 = 14.
- **`pet-links.html`**: 채널 목록에 **틱톡 `@milo.daily365`**(`https://www.tiktok.com/@milo.daily365`)를 추가해 6채널 체제로 맞췄고(`data-sec="channel" data-target="tiktok"`), meta·og:description에도 틱톡을 넣었습니다. 쿠팡 직링크는 없어(대가성 문구만 유지) MLP 안내는 넣지 않았습니다.
- **검증**: 외부 링크 전수 `curl -sIL` 200(깨진 링크 0, 틱톡 200·`uniqueId:milo.daily365`·`nickname:펫살림노트` 확인), Playwright 390/1440 라이브 — 가로 넘침 0, 콘솔 에러 0, 쿠팡 링크 14/14 보존.

## 2027-01-01 · `pet-links.html` 프로필 링크 3번 「강아지 겨울 신발 기준표」 카드

- IG 릴스·틱톡 3호(`1/3 08:47`, 「강아지 겨울 신발, 사이즈표만 보고 사면 안 됩니다」)의 `프로필 링크 [3번]` CTA 착지용 카드를 마스트헤드 바로 아래 상단에 추가했습니다.
- 카드 구성: `3번` 배지 · `강아지 겨울 신발 기준표` 제목 · 3기준(01 발 폭 실측 / 02 홈 있는 밑창 / 03 벨크로 고정) · 귀가 후 발가락 사이 확인 1줄 · 참고 링크 2개 · 쿠팡 MLP 안내 1줄.
- 참고 링크: 핀 112호 착지 상품 `https://link.coupang.com/a/jXyCmpzB9M`(`target="_blank" rel="sponsored nofollow noopener"`, `data-sec="standard" data-target="pin112"`, 값 무수정) · 블로그스팟 2호 `https://petsalimnote.blogspot.com/2026/12/dog-winter-coat-sizing.html`.
- 쿠팡 링크 1곳이 새로 들어가 카드 하단에 `※ 쿠팡에서 ‘선택한 상품’ 표시가 붙은 카드를 한 번 더 눌러 주세요.` 안내를 함께 넣었습니다(푸터 대가성 문구 유지).
- 클린 화이트 3단 레이어 유지(새 색상 0), 가격 숫자·과장 0, 기존 가이드 5개·채널 6개 무손상. 390·360·1440px 가로 넘침 0, 콘솔 에러 0.

## 2027-01-02 · `pet-links.html` 「겨울 관리표」 고양이 겨울 관리 주기 6단계 카드

- 인스타 7장 캐러셀(`assets/2027-01-02/carousel-cat-cycle/`, 1/4 08:43 KST 예약) 캡션의 `프로필 링크 [겨울 관리표]` CTA 착지용 카드를 `3번` 카드 바로 아래에 추가했습니다.
- 카드 구성: `겨울 관리표` 배지 · `고양이 겨울 관리 주기 6단계` 제목 · 6행 요약(매일 습도 40~60%·물그릇·화장실 / 매주 귀·발바닥·빗질 / 2주마다 정수기 필터·모래 전체 갈이 / 매월 발톱·가습기 수조 세척 / 분기 스크래처·담요·온열매트 / 6개월+ 정기검진·체중·구강) · `안 하면` 1줄 · 참고 링크 4개.
- 참고 링크: `pet-winter-check.html#cat`(고양이 탭) · 티스토리 `고양이-겨울-물-섭취` · 블로그스팟 `cat-litter-dust-winter` · 쿠팡 파트너스 고양이 스테인리스 급수기 `https://link.coupang.com/a/jTVdsDAG72`(`target="_blank" rel="sponsored nofollow noopener"`, `data-sec="cycle"`).
- 쿠팡 링크 1곳이 새로 들어 카드 하단에 `※ 쿠팡에서 ‘선택한 상품’ 표시가 붙은 카드를 한 번 더 눌러 주세요.` 안내를 함께 넣었습니다(푸터 대가성 문구 유지).
- 클린 화이트 3단 레이어 유지(새 색상 0), 가격 숫자·과장 0, 기존 `3번` 카드·가이드 5개·채널 6개·핵심 도구 카드 무손상. PC 1440·모바일 390·360px 가로 넘침 0, 콘솔 에러 0.
- PC 그리드에 `cycle` 영역을 추가해 `3번` 카드 아래 전체 폭으로 배치하고, 6행은 3열×2행으로 정렬됩니다.
