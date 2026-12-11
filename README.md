# winter-check

내 겨울 난방비·집콕 불편 10초 자가진단. 3문항을 고르면 상황에 맞는 절약 포인트(kWh)와 해결템 1·2순위를 보여주는 정적 웹앱입니다.

- https://holyyomi.github.io/winter-check/
- 외부 리소스 없이 단일 `index.html`로 동작합니다.
- 결과 화면의 상품 링크는 네이버 쇼핑 커넥트 활동 링크이며, 해당 영역 상단에 대가성 문구를 표기합니다.

## GA4 계측 (측정 ID `G-S65TFCQT4G`)

- `living-check`와 같은 속성 `HolyTem Insight`(564786185) / 스트림 `holyyomi 웹앱`(16526867642)을 씁니다.
- `?src=` 또는 `?utm_source=`로 들어오면 `sessionStorage.cta_src`에 저장해 세션 동안 유지합니다(기본 `direct`).
- CTA 클릭은 `cta_click` 이벤트로 전송합니다: `src`, `intent`, `app`, `focus`, `cta_text`.
- intent 값: `product_purepot`·`product_iriver`·`product_hani`·`product_hottehat`·`product_duplex`·`shop_all`·`share`.
