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
