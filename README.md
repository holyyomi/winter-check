# winter-check

내 겨울 난방비·집콕 불편 10초 자가진단. 3문항을 고르면 상황에 맞는 절약 포인트(kWh)와 해결템 1·2순위를 보여주는 정적 웹앱입니다.

- https://holyyomi.github.io/winter-check/
- 외부 리소스 없이 단일 `index.html`로 동작합니다.
- 결과 화면의 상품 링크는 **쿠팡 파트너스** 상품 링크이며, 해당 영역 상단에 공식 대가성 문구(`이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.`)를 표기합니다.
- 2026-12-12 20:00 전면 교체: 10만 원을 넘던 제습기(37.1만)·욕실온풍기(15.9만)·신발건조기(9.5만)를 빼고 **1~3만 원대 로켓배송 저관여템**(물먹는하마 제습제 300g×16 23,500원 · 탐사 3중 단열뽁뽁이 2개 18,770원 · 소싱 제로 신발 건조기 23,220원)으로 바꿨습니다. 3만 원대 이하로 유지하던 온열방석·미니온풍기·찜질기·손난로와 동파 대비 블록(동파방지 열선 53,500원)은 지시대로 유지했습니다.
- 욕실 결과는 `miniheater`(듀플렉스 미니온풍기 1,500W) + `insul`(창문 단열뽁뽁이) 조합으로 바뀌어, 결과 화면의 1.5kWh→0.75kWh 계산 로직과 그대로 맞습니다.

## GA4 계측 (측정 ID `G-S65TFCQT4G`)

- `living-check`와 같은 속성 `HolyTem Insight`(564786185) / 스트림 `holyyomi 웹앱`(16526867642)을 씁니다.
- `?src=` 또는 `?utm_source=`로 들어오면 `sessionStorage.cta_src`에 저장해 세션 동안 유지합니다(기본 `direct`).
- CTA 클릭은 `cta_click` 이벤트로 전송합니다: `src`, `intent`, `app`, `focus`, `cta_text`.
- intent 값: `product_dehum`·`product_insul`·`product_seatpad`·`product_heatpad`·`product_handwarmer`·`product_shoedry`·`product_miniheater`·`product_freezecable`·`share`.
