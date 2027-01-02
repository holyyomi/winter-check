#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
publish_preflight.py — 「펫살림노트」 발행 전 프리플라이트 검사기 (2027-01-02 · 주간 레이더 1회차 이식)

목적
  · 티스토리(B1~B6, .ps-article) / 블로그스팟(.psn) 본문 HTML과 SNS 평문 캡션을
    "게시 버튼을 누르기 전에" 같은 기준으로 매번 검사한다.
  · 규칙의 출처: docs/master-publish-checklist.md(특히 13·20·21·25·29·30번),
    docs/petsalim-editorial-rules.md(§2·§4·§7), docs/blog-v2-style-rotation.md.
  · 순수 Python 표준 라이브러리만 사용한다(dependency 0, 네트워크 호출 0, 파일 읽기만).
    저장소·외부 패키지·바이너리를 일절 실행하지 않는다.

설계 참고(코드 복사 아님)
  · html-validate(MIT)의 "규칙 id + PASS/FAIL + 위치 보고" 방식을 참고해 규칙마다 C01… 번호를 붙였다.
  · lychee(Apache-2.0)의 "링크별 상태 요약" 표기 방식을 참고했다.
  두 도구 모두 설치하지 않았고, 규칙 내용은 우리 편집 규칙에서만 가져왔다.

사용법
  python3 tools/publish_preflight.py work/prep-0102/tistory-23ho/23ho-v1.html
  python3 tools/publish_preflight.py --stage final work/prep-0102/blogspot-6ho/6ho-final-oneline.txt
  python3 tools/publish_preflight.py --json reports/evidence/preflight.json work/prep-0102/*/*.html
  python3 tools/publish_preflight.py work/prep-0102/threads-30ho/body.txt      # 평문 캡션 모드
  python3 tools/publish_preflight.py --profile site pet-winter-check.html pet-links.html   # 라이브 배포 HTML
  python3 tools/publish_preflight.py --selftest                                 # 검사기 자체 점검

프로파일
  auto(기본) · tistory · blogspot · text  → 글(티스토리·블로그스팟)·SNS 캡션
  site                                    → 배포 중인 정적 사이트 HTML(winter-check 등).
                                            글 전용 규칙(래퍼·분량·카드 수·H2 수)은 적용하지 않고
                                            금지 문자·가격·과장어·대가성·제휴 링크 rel·MLP·내부 링크만 본다.

종료 코드: 0 = FAIL 0(경고 이하) · 1 = FAIL 있음 · 2 = 사용법/파일 오류
"""
from __future__ import annotations

import argparse
import datetime as _dt
import html as _html
import json
import os
import re
import sys
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

TOOL_VERSION = "1.1.0 (2027-01-02 · site 프로파일 추가)"

# ── 규칙 상수(편집 규칙 문서에서 그대로 옮김) ────────────────────────────────
OWN_HOSTS = {"sseolpick.tistory.com", "petsalimnote.blogspot.com"}
AFFILIATE_HOST = "link.coupang.com"
DISCLOSURE_CORE = "쿠팡 파트너스 활동의 일환"
DISCLOSURE_TAIL = "이에 따른 일정액의 수수료를 제공받습니다"
MLP_MARK = "선택한 상품"
FORBIDDEN_CHARS = {"—": "em dash", "–": "en dash", "|": "파이프"}
CLAIM_WORDS = ["최저가", "1등", "무조건", "최고", "역대급", "인생템", "할인", "직접 써"]
BANNED_PHRASES = ["쿠팡에서 확인하기", "#광고", "저장해 두고", "PENDING"]
FORBIDDEN_TOPICS = ["seoulovation", "holyyomi", "링크프라이스", "오늘의집", "검은망고", "페이스북", "네이버"]
TOKEN_RE = re.compile(r"__[A-Z][A-Z0-9_]*__|\{\{[A-Z0-9_]+\}\}")
PRICE_RE = re.compile(r"\d[\d,]*\s*원(?!\s*꼴)")
STYLE_RE = re.compile(r"<style[\s\S]*?</style>", re.I)
SCRIPT_RE = re.compile(r"<script[\s\S]*?</script>", re.I)
TAG_RE = re.compile(r"<[^>]+>")
TEXT_BOUNDS = (1500, 2500)      # 「펫살림노트」 공백 제외 1,500~2,500자
CARD_BOUNDS = (1, 3)            # 글당 쿠팡 제품 1~3개
H2_BOUNDS = (4, 7)              # 01~06 섹션
IMG_ALT_MIN = 8
DISCLOSURE_TOP_IDX = 200        # 최상단 첫 줄 판정: 본문 앞 200자 안

STATUS_ORDER = {"FAIL": 0, "WARN": 1, "PASS": 2, "SKIP": 3, "INFO": 4}


# ── HTML 스캔 ────────────────────────────────────────────────────────────────
class DocScan(HTMLParser):
    """태그 구조만 수집한다(텍스트 검사는 visible_text()의 평탄화 결과 사용)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: list[dict] = []
        self.imgs: list[dict] = []
        self.class_tokens: list[str] = []
        self.style_count = 0
        self.script_count = 0
        self.iframe_count = 0
        self.event_attrs: list[str] = []
        self.h2_count = 0
        self.raw_tags: dict[str, int] = {}
        self.ids: set[str] = set()
        self._in_a: dict | None = None
        self._a_text: list[str] = []

    def handle_starttag(self, tag, attrs):
        d = {k.lower(): (v if v is not None else "") for k, v in attrs}
        self.raw_tags[tag] = self.raw_tags.get(tag, 0) + 1
        if d.get("id"):
            self.ids.add(d["id"])
        if tag == "a" and d.get("name"):
            self.ids.add(d["name"])
        if tag == "style":
            self.style_count += 1
        elif tag == "script":
            self.script_count += 1
        elif tag == "iframe":
            self.iframe_count += 1
        elif tag == "h2":
            self.h2_count += 1
        for k in d:
            if k.startswith("on"):
                self.event_attrs.append(f"<{tag} {k}>")
        for tok in d.get("class", "").split():
            self.class_tokens.append(tok)
        if tag == "a":
            self._in_a = d
            self._a_text = []
        elif tag == "img":
            self.imgs.append(d)

    def handle_data(self, data):
        if self._in_a is not None:
            self._a_text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._in_a is not None:
            a = dict(self._in_a)
            a["_text"] = re.sub(r"\s+", " ", "".join(self._a_text)).strip()
            self.anchors.append(a)
            self._in_a = None
            self._a_text = []


def visible_text(src: str) -> str:
    """<style>/<script> 제거 → 태그 제거 → 엔티티 복원 → 공백 1칸으로 평탄화.
    기존 빌더(build_23ho.py 등)의 글자 수 계산과 같은 방식이다."""
    s = SCRIPT_RE.sub("", STYLE_RE.sub("", src))
    t = _html.unescape(TAG_RE.sub("", s))
    return re.sub(r"\s+", " ", t).strip()


def _chk(cid: str, name: str, status: str, detail: str) -> dict:
    return {"id": cid, "name": name, "status": status, "detail": detail}


def _hits(text: str, words: list[str]) -> list[str]:
    return [w for w in words if w in text]


def _host(href: str) -> str:
    try:
        return (urlsplit(href).hostname or "").lower()
    except ValueError:
        return ""


def detect_profile(path: str, src: str, forced: str) -> str:
    if forced != "auto":
        return forced
    head = src[:4000]
    if "ps-article" in head or 'class="ps-article"' in src:
        return "tistory"
    if 'class="psn"' in src or 'class="psn ' in src or re.search(r'class="psn[ -]', src):
        return "blogspot"
    if re.search(r"<(div|p|table|h2|a|img|span)\b", src):
        return "blogspot"  # HTML이지만 래퍼 판별 불가 → C01에서 FAIL로 잡힌다
    return "text"


# ── HTML 검사 ────────────────────────────────────────────────────────────────
def check_html(src: str, profile: str, stage: str) -> list[dict]:
    flat = visible_text(src)
    nospace = flat.replace(" ", "")
    scan = DocScan()
    try:
        scan.feed(src)
        scan.close()
    except Exception as exc:  # noqa: BLE001 — 파서가 멈추면 그 자체가 FAIL
        return [_chk("C00", "HTML 파싱", "FAIL", f"파서 오류: {exc}")]

    out: list[dict] = []
    classes = set(scan.class_tokens)

    # C01 래퍼
    root_tok = "ps-article" if profile == "tistory" else "psn"
    if root_tok in classes:
        out.append(_chk("C01", f"본문 래퍼 .{root_tok}", "PASS", f'class="{root_tok}" 확인'))
    else:
        out.append(_chk("C01", f"본문 래퍼 .{root_tok}", "FAIL", f'class="{root_tok}" 없음 — 템플릿 래퍼 확인'))

    # C02 <style> 1개 · 본문 맨 끝(블로그스팟은 래퍼 </div>가 그 뒤에 닫힌다)
    lower = src.lower()
    cut = lower.rfind("</style>")
    tail = src[cut + len("</style>"):] if cut >= 0 else None
    ends_style = tail is not None and re.fullmatch(r"\s*(?:</[a-zA-Z0-9]+\s*>\s*)*", tail) is not None
    if scan.style_count == 1 and ends_style:
        out.append(_chk("C02", "<style> 1개 · 본문 맨 끝", "PASS", "style 1개, 마지막 스타일 뒤에는 닫는 태그만"))
    else:
        out.append(_chk("C02", "<style> 1개 · 본문 맨 끝", "FAIL",
                        f"style {scan.style_count}개, style 뒤에 본문 잔존={not ends_style}"))

    # C03 금지 문자 — – |
    chars = {ch: flat.count(ch) for ch in FORBIDDEN_CHARS if flat.count(ch)}
    if not chars:
        out.append(_chk("C03", "짝대기(—/–)·파이프(|) 0", "PASS", "0건"))
    else:
        samples = []
        for ch in chars:
            i = flat.find(ch)
            samples.append(f"‘{flat[max(0, i - 12):i + 12].strip()}’")
        out.append(_chk("C03", "짝대기(—/–)·파이프(|) 0", "FAIL",
                        " / ".join(f"{c} {n}건" for c, n in chars.items()) + " · 예: " + " · ".join(samples)))

    # C04 원 단위 가격(단위가 '원꼴'은 예외)
    won = sorted(set(m.strip() for m in PRICE_RE.findall(flat)))
    if not won:
        out.append(_chk("C04", "원 단위 가격 0 ('원꼴' 단위가는 예외)", "PASS", "0건"))
    else:
        out.append(_chk("C04", "원 단위 가격 0 ('원꼴' 단위가는 예외)", "FAIL",
                        f"{len(won)}건: " + ", ".join(won[:6])))

    # C05 과장·허위 체험 표현
    claims = _hits(flat, CLAIM_WORDS)
    if not claims:
        out.append(_chk("C05", "과장·허위 체험 표현 0", "PASS", "0건"))
    else:
        out.append(_chk("C05", "과장·허위 체험 표현 0", "FAIL", ", ".join(claims)))

    # C06 미치환 템플릿 토큰
    tokens = sorted(set(TOKEN_RE.findall(src)))
    if not tokens:
        out.append(_chk("C06", "미치환 토큰", "PASS", "0개"))
    elif stage == "final":
        out.append(_chk("C06", "미치환 토큰", "FAIL", f"final 단계인데 토큰 {len(tokens)}개 남음: " + ", ".join(tokens[:6])))
    else:
        out.append(_chk("C06", "미치환 토큰", "WARN",
                        f"초안 토큰 {len(tokens)}개(정상): " + ", ".join(tokens[:6]) + " → finalize 후 --stage final로 재검사"))

    # C07 대가성 문구 — 최상단 정확히 1곳 + 확정형 전문
    n_disc = flat.count(DISCLOSURE_CORE)
    has_tail = DISCLOSURE_TAIL in flat
    pos = flat.find(DISCLOSURE_CORE)
    n_aff_anchor = sum(1 for a in scan.anchors if AFFILIATE_HOST in a.get("href", ""))
    if n_disc == 1 and has_tail and 0 <= pos < DISCLOSURE_TOP_IDX:
        out.append(_chk("C07", "대가성 문구 최상단 1곳·확정형", "PASS", f"1곳, 본문 {pos}자 위치"))
    elif n_disc == 0 and n_aff_anchor == 0:
        out.append(_chk("C07", "대가성 문구 최상단 1곳·확정형", "SKIP", "제휴 링크 없음(비제휴 본문)"))
    else:
        why = []
        if n_disc != 1:
            why.append(f"문구 {n_disc}곳(1곳이어야 함)")
        if not has_tail:
            why.append("확정형 문장 끝(‘…제공받습니다’) 누락")
        if n_disc and not (0 <= pos < DISCLOSURE_TOP_IDX):
            why.append(f"본문 {pos}자 위치(앞 {DISCLOSURE_TOP_IDX}자 안이어야 함)")
        out.append(_chk("C07", "대가성 문구 최상단 1곳·확정형", "FAIL", " · ".join(why)))

    # C08 쿠팡 MLP 1줄 안내 (상품 종류 수 이상)
    aff_hrefs = [a.get("href", "") for a in scan.anchors if AFFILIATE_HOST in a.get("href", "")]
    codes = []
    for h in aff_hrefs:
        code = urlsplit(h).path.rstrip("/").split("/")[-1]
        if code not in codes:
            codes.append(code)
    n_mlp = flat.count(MLP_MARK)
    if not codes:
        out.append(_chk("C08", "쿠팡 MLP 1줄 안내", "SKIP", "제휴 링크 없음"))
    elif n_mlp >= len(codes):
        out.append(_chk("C08", "쿠팡 MLP 1줄 안내", "PASS", f"안내 {n_mlp}곳 / 상품 {len(codes)}종"))
    else:
        out.append(_chk("C08", "쿠팡 MLP 1줄 안내", "FAIL",
                        f"안내 {n_mlp}곳 < 상품 {len(codes)}종 — 상품마다 CTA 아래 1줄 필요"))

    # C09 제휴 <a> rel·target
    bad = []
    for i, a in enumerate(scan.anchors, 1):
        if AFFILIATE_HOST not in a.get("href", ""):
            continue
        rel = set(a.get("rel", "").split())
        miss = [r for r in ("sponsored", "nofollow", "noopener") if r not in rel]
        if miss or a.get("target") != "_blank":
            bad.append(f"#{i}({'/'.join(miss) or 'rel ok'}, target={a.get('target') or '없음'})")
    if not aff_hrefs:
        out.append(_chk("C09", "제휴 <a> target=_blank · rel=sponsored nofollow noopener", "SKIP", "제휴 링크 없음"))
    elif not bad:
        out.append(_chk("C09", "제휴 <a> target=_blank · rel=sponsored nofollow noopener", "PASS",
                        f"{len(aff_hrefs)}개 전부 통과(사진·버튼 포함)"))
    else:
        out.append(_chk("C09", "제휴 <a> target=_blank · rel=sponsored nofollow noopener", "FAIL",
                        f"{len(bad)}개 누락: " + ", ".join(bad[:6])))

    # C10 링크에 임의 subId 부착 금지
    subids = [h for h in aff_hrefs if re.search(r"[?&](subid|subId|sub_id)=", h)]
    if not subids:
        out.append(_chk("C10", "쿠팡 링크 임의 subId 0", "PASS", "0건(채널 ID는 링크 자체에 내장)"))
    else:
        out.append(_chk("C10", "쿠팡 링크 임의 subId 0", "FAIL", f"{len(subids)}건: " + ", ".join(subids[:3])))

    # C11 그 밖의 외부 링크 rel
    ext_bad = []
    ext_n = 0
    for i, a in enumerate(scan.anchors, 1):
        h = a.get("href", "")
        if not re.match(r"https?://", h):
            continue
        host = _host(h)
        if host == AFFILIATE_HOST or host in OWN_HOSTS:
            continue
        ext_n += 1
        rel = set(a.get("rel", "").split())
        if "nofollow" not in rel or a.get("target") != "_blank":
            ext_bad.append(f"#{i} {host}({a.get('_text', '')[:14]})")
    if ext_n == 0:
        out.append(_chk("C11", "그 밖의 외부 링크 rel·target", "PASS", "해당 없음(내부·자사 도메인 링크만 존재)"))
    elif not ext_bad:
        out.append(_chk("C11", "그 밖의 외부 링크 rel·target", "PASS", f"외부 {ext_n}개 모두 nofollow+_blank"))
    else:
        out.append(_chk("C11", "그 밖의 외부 링크 rel·target", "WARN",
                        f"외부 {ext_n}개 중 {len(ext_bad)}개 rel 없음: " + ", ".join(ext_bad[:5])))

    # C12 이미지 src·alt
    img_bad = []
    for i, im in enumerate(scan.imgs, 1):
        srcv = (im.get("src") or "").strip()
        alt = (im.get("alt") or "").strip()
        probs = []
        if not srcv:
            probs.append("src 없음")
        if not alt:
            probs.append("alt 없음")
        elif len(alt) < IMG_ALT_MIN:
            probs.append(f"alt {len(alt)}자")
        if probs:
            img_bad.append(f"#{i}({'/'.join(probs)})")
    if not scan.imgs:
        out.append(_chk("C12", "이미지 src·alt", "FAIL", "<img> 0개 — 펫살림 이미지 3장+제품 실사 필요"))
    elif not img_bad:
        out.append(_chk("C12", "이미지 src·alt", "PASS", f"<img> {len(scan.imgs)}개 전부 src·alt(≥{IMG_ALT_MIN}자) 충족"))
    else:
        out.append(_chk("C12", "이미지 src·alt", "FAIL", f"{len(img_bad)}개 문제: " + ", ".join(img_bad[:6])))

    # C13 금지 문구
    banned = _hits(flat, BANNED_PHRASES)
    if not banned:
        out.append(_chk("C13", "금지 문구(상투 CTA·#광고·미완성) 0", "PASS", "0건"))
    else:
        out.append(_chk("C13", "금지 문구(상투 CTA·#광고·미완성) 0", "FAIL", ", ".join(banned)))

    # C14 절대 불간섭 주제 언급 0
    low = flat.lower()
    topics = [t for t in FORBIDDEN_TOPICS if t.lower() in low]
    if not topics:
        out.append(_chk("C14", "불간섭 채널·주제 언급 0", "PASS", "0건"))
    else:
        out.append(_chk("C14", "불간섭 채널·주제 언급 0", "FAIL", ", ".join(topics)))

    # C15 실행 코드·이벤트 핸들러
    unsafe = []
    if scan.script_count:
        unsafe.append(f"<script> {scan.script_count}개")
    if scan.iframe_count:
        unsafe.append(f"<iframe> {scan.iframe_count}개")
    if re.search(r"javascript\s*:", src, re.I):
        unsafe.append("javascript: URL")
    if scan.event_attrs:
        unsafe.append("on* 속성 " + ", ".join(scan.event_attrs[:4]))
    if not unsafe:
        out.append(_chk("C15", "실행 코드(<script>/<iframe>/on*/javascript:) 0", "PASS", "0건"))
    else:
        out.append(_chk("C15", "실행 코드(<script>/<iframe>/on*/javascript:) 0", "FAIL", " · ".join(unsafe)))

    # C16 글자 수(공백 제외)
    lo, hi = TEXT_BOUNDS
    n_ns = len(nospace)
    if lo <= n_ns <= hi:
        out.append(_chk("C16", f"글자 수 공백 제외 {lo:,}~{hi:,}자", "PASS", f"{n_ns:,}자(공백 포함 {len(flat):,}자)"))
    else:
        out.append(_chk("C16", f"글자 수 공백 제외 {lo:,}~{hi:,}자", "FAIL",
                        f"{n_ns:,}자(공백 포함 {len(flat):,}자) — 구간 밖"))

    # C17 제품 카드 수
    card_tok = "ps-card" if profile == "tistory" else "psn-card"
    n_cards = sum(1 for c in scan.class_tokens if c == card_tok)
    c_lo, c_hi = CARD_BOUNDS
    if c_lo <= n_cards <= c_hi:
        out.append(_chk("C17", f"제품 카드 {c_lo}~{c_hi}개", "PASS", f".{card_tok} {n_cards}개"))
    else:
        out.append(_chk("C17", f"제품 카드 {c_lo}~{c_hi}개", "FAIL", f".{card_tok} {n_cards}개"))

    # C18 H2 섹션 수
    h_lo, h_hi = H2_BOUNDS
    if h_lo <= scan.h2_count <= h_hi:
        out.append(_chk("C18", f"H2 섹션 {h_lo}~{h_hi}개", "PASS", f"{scan.h2_count}개"))
    else:
        out.append(_chk("C18", f"H2 섹션 {h_lo}~{h_hi}개", "WARN", f"{scan.h2_count}개"))

    # C19 같은 제품 링크 = 사진 + 버튼 2곳 쌍
    if codes:
        pair_bad = []
        for c in codes:
            n = sum(1 for h in aff_hrefs if h.rstrip("/").endswith("/" + c))
            if n != 2:
                pair_bad.append(f"{c} {n}곳")
        if not pair_bad:
            out.append(_chk("C19", "제품 링크 쌍(사진+버튼)", "PASS", f"{len(codes)}종 × 2곳 = {len(aff_hrefs)}개"))
        else:
            out.append(_chk("C19", "제품 링크 쌍(사진+버튼)", "WARN", ", ".join(pair_bad)))
    else:
        out.append(_chk("C19", "제품 링크 쌍(사진+버튼)", "SKIP", "제휴 링크 없음"))

    # C20 '쿠팡 파트너스' 언급이 대가성 1곳 외에 또 나오는지
    n_mention = flat.count("쿠팡 파트너스")
    if n_mention <= 1:
        out.append(_chk("C20", "대가성 문구 중복 도배 0", "PASS", f"'쿠팡 파트너스' {n_mention}회"))
    else:
        out.append(_chk("C20", "대가성 문구 중복 도배 0", "WARN", f"'쿠팡 파트너스' {n_mention}회 — 고지 1곳 외 추가 언급 확인"))

    return out


# ── 평문(캡션) 검사 ──────────────────────────────────────────────────────────
def check_text(src: str, stage: str) -> list[dict]:
    flat = re.sub(r"\s+", " ", src).strip()
    out: list[dict] = []

    chars = {ch: flat.count(ch) for ch in FORBIDDEN_CHARS if flat.count(ch)}
    if not chars:
        out.append(_chk("T01", "짝대기(—/–)·파이프(|) 0", "PASS", "0건"))
    else:
        out.append(_chk("T01", "짝대기(—/–)·파이프(|) 0", "FAIL",
                        " / ".join(f"{c} {n}건" for c, n in chars.items())))

    won = sorted(set(m.strip() for m in PRICE_RE.findall(flat)))
    if not won:
        out.append(_chk("T02", "원 단위 가격 0", "PASS", "0건"))
    else:
        out.append(_chk("T02", "원 단위 가격 0", "FAIL", ", ".join(won[:6])))

    claims = _hits(flat, CLAIM_WORDS)
    out.append(_chk("T03", "과장·허위 체험 표현 0", "PASS" if not claims else "FAIL", ", ".join(claims) or "0건"))

    tokens = sorted(set(TOKEN_RE.findall(src))) + [b for b in BANNED_PHRASES if b in flat]
    if not tokens:
        out.append(_chk("T04", "미치환 토큰·금지 문구 0", "PASS", "0건"))
    else:
        out.append(_chk("T04", "미치환 토큰·금지 문구 0", "FAIL" if stage == "final" else "WARN", ", ".join(tokens[:6])))

    n_disc = flat.count(DISCLOSURE_CORE)
    if n_disc == 0:
        out.append(_chk("T05", "대가성 문구", "PASS", "0곳(비제휴 캡션)"))
    elif n_disc == 1 and flat.find(DISCLOSURE_CORE) < 120:
        out.append(_chk("T05", "대가성 문구", "PASS", "1곳, 앞부분"))
    else:
        out.append(_chk("T05", "대가성 문구", "FAIL", f"{n_disc}곳 · 위치 {flat.find(DISCLOSURE_CORE)}자"))

    low = flat.lower()
    topics = [t for t in FORBIDDEN_TOPICS if t.lower() in low]
    out.append(_chk("T06", "불간섭 채널·주제 언급 0", "PASS" if not topics else "FAIL", ", ".join(topics) or "0건"))

    lines = [ln for ln in src.splitlines()]
    out.append(_chk("T07", "분량", "INFO",
                    f"공백 제외 {len(flat.replace(' ', '')):,}자 · 줄 {len(lines)} · 글자 {len(flat):,}"))
    return out


# ── 배포 사이트 HTML 검사(site 프로파일) ─────────────────────────────────────
# 글(티스토리·블로그스팟) 전용 규칙(래퍼·분량·카드 수·H2 수·script 금지)은 적용하지 않는다.
DISCLOSURE_FULL = "쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다"
DISCLOSURE_UNCERTAIN = ["제공받을 수 있습니다", "제공받을 수도 있습니다", "제공받을 수도"]
SITE_OWN_HOSTS = OWN_HOSTS | {"holyyomi.github.io"}
SITE_ROOT_PATH = "/winter-check/"     # holyyomi.github.io/winter-check/<path> → 저장소 상대 경로


def check_site(src: str, path: str) -> list[dict]:
    """배포 중인 정적 HTML(pet-winter-check.html · pet-links.html · index.html 등)용 규칙."""
    flat = visible_text(src)
    scan = DocScan()
    try:
        scan.feed(src)
        scan.close()
    except Exception as exc:  # noqa: BLE001 — 파서가 멈추면 그 자체가 FAIL
        return [_chk("S00", "HTML 파싱", "FAIL", f"파서 오류: {exc}")]

    out: list[dict] = []
    page_dir = os.path.dirname(os.path.abspath(path))
    page_name = os.path.basename(path)

    # S01 문서 기본 구조
    metas = re.findall(r"<meta\b[^>]*>", src, re.I)
    missing = []
    if not re.search(r"<!doctype\s+html", src[:2000], re.I):
        missing.append("<!DOCTYPE html>")
    if not re.search(r"<html[^>]*\slang\s*=\s*[\"']ko[\"']", src, re.I):
        missing.append('<html lang="ko">')
    if not re.search(r"<title>\s*[^<\s][^<]*</title>", src, re.I):
        missing.append("<title>")
    if not any(re.search(r'name\s*=\s*["\']description["\']', m, re.I)
               and re.search(r'content\s*=\s*["\'][^"\']{10,}', m, re.I) for m in metas):
        missing.append("meta description")
    if not any(re.search(r'name\s*=\s*["\']viewport["\']', m, re.I) for m in metas):
        missing.append("meta viewport")
    out.append(_chk("S01", "문서 기본 구조(DOCTYPE·lang·title·description·viewport)",
                    "PASS" if not missing else "FAIL",
                    "5종 확인" if not missing else "누락: " + ", ".join(missing)))

    # S02 금지 문자 — 가시 텍스트 기준
    chars = {ch: flat.count(ch) for ch in FORBIDDEN_CHARS if flat.count(ch)}
    if not chars:
        out.append(_chk("S02", "짝대기(—/–)·파이프(|) 0", "PASS", "0건"))
    else:
        samples = []
        for ch in chars:
            i = flat.find(ch)
            samples.append(f"‘{flat[max(0, i - 12):i + 12].strip()}’")
        out.append(_chk("S02", "짝대기(—/–)·파이프(|) 0", "FAIL",
                        " / ".join(f"{c} {n}건" for c, n in chars.items()) + " · 예: " + " · ".join(samples)))

    # S03 원 단위 가격
    won = sorted(set(m.strip() for m in PRICE_RE.findall(flat)))
    out.append(_chk("S03", "원 단위 가격 0 ('원꼴' 단위가는 예외)", "PASS" if not won else "FAIL",
                    "0건" if not won else f"{len(won)}건: " + ", ".join(won[:6])))

    # S04 과장·허위 체험 표현
    claims = _hits(flat, CLAIM_WORDS)
    out.append(_chk("S04", "과장·허위 체험 표현 0", "PASS" if not claims else "FAIL",
                    ", ".join(claims) or "0건"))

    # S05 미치환 토큰
    tokens = sorted(set(TOKEN_RE.findall(src)))
    out.append(_chk("S05", "미치환 토큰", "PASS" if not tokens else "FAIL",
                    "0개" if not tokens else ", ".join(tokens[:6])))

    # S06 대가성 문구 — 확정형 전문 존재 + 비확정 표현 0 (페이지 안 블록별 배치는 설계대로 허용)
    aff_hrefs = [a.get("href", "") for a in scan.anchors if AFFILIATE_HOST in a.get("href", "")]
    raw_aff = len(re.findall(r"link\.coupang\.com", src))
    n_full = src.count(DISCLOSURE_FULL)
    n_core = src.count(DISCLOSURE_CORE)
    uncertain = [w for w in DISCLOSURE_UNCERTAIN if w in src]
    if not aff_hrefs and raw_aff == 0:
        out.append(_chk("S06", "대가성 문구 확정형 전문", "SKIP", "쿠팡 파트너스 링크 없음(비제휴 페이지)"))
    elif n_full >= 1 and not uncertain:
        out.append(_chk("S06", "대가성 문구 확정형 전문", "PASS",
                        f"확정형 전문 {n_full}곳(페이지 블록 배치는 설계대로 허용)"))
    else:
        why = []
        if n_full < 1:
            why.append("확정형 전문 0곳")
        if uncertain:
            why.append("비확정 표현: " + ", ".join(uncertain))
        out.append(_chk("S06", "대가성 문구 확정형 전문", "FAIL", " · ".join(why)))

    # S06b 대가성 문구 변형(확정형이 아닌 문장) — 경고
    variant = n_core - n_full
    if n_core == 0:
        out.append(_chk("S06b", "대가성 문구 확정형 통일", "SKIP", "언급 없음"))
    elif variant > 0:
        out.append(_chk("S06b", "대가성 문구 확정형 통일", "WARN",
                        f"확정형이 아닌 변형 {variant}곳 — '{DISCLOSURE_FULL}'로 통일 권장"))
    else:
        out.append(_chk("S06b", "대가성 문구 확정형 통일", "PASS", f"언급 {n_core}곳 전부 확정형"))

    # S07 제휴 <a> rel·target
    bad = []
    for i, a in enumerate(scan.anchors, 1):
        if AFFILIATE_HOST not in a.get("href", ""):
            continue
        rel = set(a.get("rel", "").split())
        miss = [r for r in ("sponsored", "nofollow", "noopener") if r not in rel]
        if miss or a.get("target") != "_blank":
            bad.append(f"#{i}({'/'.join(miss) or 'rel ok'}, target={a.get('target') or '없음'})")
    if not aff_hrefs:
        out.append(_chk("S07", "제휴 <a> target=_blank · rel=sponsored nofollow noopener", "SKIP",
                        "정적 제휴 링크 없음" + ("(스크립트 생성 링크)" if raw_aff else "")))
    elif not bad:
        out.append(_chk("S07", "제휴 <a> target=_blank · rel=sponsored nofollow noopener", "PASS",
                        f"{len(aff_hrefs)}개 전부 통과"))
    else:
        out.append(_chk("S07", "제휴 <a> target=_blank · rel=sponsored nofollow noopener", "FAIL",
                        f"{len(bad)}개 누락: " + ", ".join(bad[:6])))

    # S08 쿠팡 MLP 1줄 안내
    codes = []
    for h in aff_hrefs:
        code = urlsplit(h).path.rstrip("/").split("/")[-1]
        if code not in codes:
            codes.append(code)
    n_mlp = flat.count(MLP_MARK)
    if not codes:
        out.append(_chk("S08", "쿠팡 MLP 1줄 안내", "SKIP", "정적 제휴 링크 없음"))
    elif n_mlp >= len(codes):
        out.append(_chk("S08", "쿠팡 MLP 1줄 안내", "PASS", f"안내 {n_mlp}곳 / 상품 {len(codes)}종"))
    else:
        out.append(_chk("S08", "쿠팡 MLP 1줄 안내", "FAIL",
                        f"안내 {n_mlp}곳 < 상품 {len(codes)}종 — 상품마다 CTA 아래 1줄 필요"))

    # S09 내부 링크·앵커 유효성(상대 경로 · 같은 사이트 절대 URL)
    link_probs: list[str] = []
    link_n = 0
    self_abs = os.path.abspath(path)
    for a in scan.anchors:
        href = (a.get("href") or "").strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "data:")):
            continue
        frag = ""
        if href.startswith("#"):
            frag = href[1:]
            rel_target = page_name
            target = self_abs
        elif re.match(r"https?://", href):
            u = urlsplit(href)
            if (u.hostname or "").lower() != "holyyomi.github.io" or not u.path.startswith(SITE_ROOT_PATH):
                continue
            rel_target = unquote(u.path[len(SITE_ROOT_PATH):]) or "index.html"
            frag = u.fragment
            target = os.path.normpath(os.path.join(page_dir, rel_target))
        else:
            u = urlsplit(href)
            rel_target = unquote(u.path) or page_name
            frag = u.fragment
            target = os.path.normpath(os.path.join(page_dir, rel_target))
        link_n += 1
        if not os.path.isfile(target):
            link_probs.append(f"{href[:48]} → 파일 없음({rel_target})")
            continue
        if frag:
            if os.path.abspath(target) == self_abs:
                tsrc = src
            else:
                with open(target, "r", encoding="utf-8", errors="replace") as fh:
                    tsrc = fh.read()
            tids = set(re.findall(r'\bid\s*=\s*["\']([^"\']+)["\']', tsrc)) | \
                set(re.findall(r'\bname\s*=\s*["\']([^"\']+)["\']', tsrc))
            if frag not in tids and not re.search(r"['\"]" + re.escape(frag) + r"['\"]", tsrc):
                link_probs.append(f"{href[:48]} → #{frag} 대상 없음")
    if link_n == 0:
        out.append(_chk("S09", "내부 링크·앵커 유효", "PASS", "정적 내부 링크 없음"))
    elif not link_probs:
        out.append(_chk("S09", "내부 링크·앵커 유효", "PASS", f"{link_n}개 전부 파일·앵커 확인"))
    else:
        out.append(_chk("S09", "내부 링크·앵커 유효", "FAIL",
                        f"{len(link_probs)}개 문제: " + ", ".join(link_probs[:5])))

    # S10 외부(비제휴·비자사) 링크 rel·target — 경고
    ext_n = 0
    ext_bad = []
    for a in scan.anchors:
        h = a.get("href", "")
        if not re.match(r"https?://", h):
            continue
        host = _host(h)
        if host == AFFILIATE_HOST or host in SITE_OWN_HOSTS:
            continue
        ext_n += 1
        rel = set(a.get("rel", "").split())
        tgt = a.get("target") or ""
        if tgt == "_blank" and "noopener" not in rel:
            ext_bad.append(f"{host}(target=_blank, noopener 없음)")
        elif tgt and tgt not in ("_self", "_blank"):
            ext_bad.append(f"{host}(target={tgt})")
    if ext_n == 0:
        out.append(_chk("S10", "외부 링크 rel·target", "PASS", "해당 없음(자사·제휴 도메인 링크만 존재)"))
    elif ext_bad:
        out.append(_chk("S10", "외부 링크 rel·target", "WARN",
                        f"외부 {ext_n}개 중 {len(ext_bad)}개 rel 누락: " + ", ".join(ext_bad[:5])))
    else:
        out.append(_chk("S10", "외부 링크 rel·target", "PASS",
                        f"외부 {ext_n}개 — 새 탭 링크에 rel=noopener 확인"))

    # S11 이미지 alt 속성 — 경고(alt="" 장식은 정상)
    no_alt_attr = sum(1 for im in scan.imgs if "alt" not in im)
    deco = sum(1 for im in scan.imgs if (im.get("alt") or "").strip() == "")
    if not scan.imgs:
        out.append(_chk("S11", "이미지 alt 속성", "SKIP", "<img> 없음"))
    elif no_alt_attr:
        out.append(_chk("S11", "이미지 alt 속성", "WARN",
                        f"alt 속성 없는 <img> {no_alt_attr}/{len(scan.imgs)}개"))
    else:
        out.append(_chk("S11", "이미지 alt 속성", "PASS",
                        f"<img> {len(scan.imgs)}개 전부 alt 보유(장식 alt=\"\" {deco}개)"))

    # S12 금지 문구
    banned = _hits(flat, BANNED_PHRASES)
    out.append(_chk("S12", "금지 문구(상투 CTA·#광고·미완성) 0", "PASS" if not banned else "FAIL",
                    ", ".join(banned) or "0건"))

    # S13 불간섭 채널·주제 언급 0
    low = flat.lower()
    topics = [t for t in FORBIDDEN_TOPICS if t.lower() in low]
    out.append(_chk("S13", "불간섭 채널·주제 언급 0", "PASS" if not topics else "FAIL",
                    ", ".join(topics) or "0건"))

    # S14 검사 범위 안내
    out.append(_chk("S14", "검사 범위", "INFO",
                    f"정적 HTML 가시 텍스트 {len(flat):,}자 · <script> {scan.script_count}개 내부 문자열 제외 · "
                    f"<a> {len(scan.anchors)}개 · <img> {len(scan.imgs)}개"))
    return out


# ── 자체 점검(--selftest) ─────────────────────────────────────────────────────
_ST_FULL = (
    '<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">'
    '<meta name="description" content="winter-check 프리플라이트 자체 점검용 문서입니다.">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    '<title>자체 점검</title></head><body>'
    '<p>이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</p>'
    '<a href="https://link.coupang.com/a/jTU7eOKxC8" target="_blank" rel="sponsored nofollow noopener">상품 보기</a>'
    '<p>※ 쿠팡에서 ‘선택한 상품’ 표시가 붙은 카드를 한 번 더 눌러 주세요.</p>'
    '<a href="https://www.instagram.com/pet_salimnote/" target="_blank" rel="noopener nofollow">인스타그램</a>'
    '<img src="assets/petsalimnote-logo-lux-c.png" alt="">'
    '</body></html>'
)
_ST_DIRTY = _ST_FULL.replace(
    '<p>이 포스팅은', '<p>최저가 12,000원 — 지금 확인 {{TITLE}}</p><p>이 포스팅은', 1)
_ST_DIRTY = _ST_DIRTY.replace(' target="_blank" rel="sponsored nofollow noopener"', '', 1)
_ST_EXPECT = ["S02", "S03", "S04", "S05", "S07"]


def selftest() -> int:
    """검사기가 살아 있는지(정상 픽스처 통과 · 오류 주입 픽스처 검출) 확인한다."""
    ok = True
    clean = check_site(_ST_FULL, "(selftest)/clean.html")
    clean_fail = [c["id"] for c in clean if c["status"] == "FAIL"]
    dirty = check_site(_ST_DIRTY, "(selftest)/dirty.html")
    dirty_fail = sorted({c["id"] for c in dirty if c["status"] == "FAIL"})
    miss = [i for i in _ST_EXPECT if i not in dirty_fail]
    print(f"■ selftest 1: 정상 site 픽스처 → FAIL {', '.join(clean_fail) or '0건'}")
    print(f"■ selftest 2: 오류 주입 픽스처 → FAIL {', '.join(dirty_fail) or '0건'} (기대 {', '.join(_ST_EXPECT)})")
    if clean_fail or miss:
        ok = False
        print(f"  ❌ 실패 — 정상 픽스처 FAIL {clean_fail} · 누락 규칙 {miss}")
    blog = check_html(_ST_FULL, "blogspot", "final")
    c01 = any(c["id"] == "C01" and c["status"] == "FAIL" for c in blog)
    print(f"■ selftest 3: 래퍼 없는 HTML을 blogspot 프로파일로 → C01 FAIL {'확인' if c01 else '누락'}")
    if not c01:
        ok = False
    print(f"\n== selftest {'통과' if ok else '실패'}")
    return 0 if ok else 1


# ── 출력 ─────────────────────────────────────────────────────────────────────
ICON = {"PASS": "✅", "FAIL": "❌", "WARN": "⚠️ ", "SKIP": "➖", "INFO": "ℹ️ "}


def run_one(path: str, profile: str, stage: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        src = fh.read()
    prof = detect_profile(path, src, profile)
    if prof == "site":
        checks = check_site(src, path)
    elif prof == "text":
        checks = check_text(src, stage)
    else:
        checks = check_html(src, prof, stage)
    counts = {k: sum(1 for c in checks if c["status"] == k) for k in ("PASS", "FAIL", "WARN", "SKIP", "INFO")}
    verdict = "FAIL" if counts["FAIL"] else "PASS"
    return {
        "file": path,
        "profile": prof,
        "stage": stage,
        "bytes": len(src.encode("utf-8")),
        "verdict": verdict,
        "counts": counts,
        "checks": checks,
    }


def print_report(res: dict, quiet: bool = False) -> None:
    c = res["counts"]
    print(f"\n■ {res['file']}")
    print(f"  profile={res['profile']} · stage={res['stage']} · {res['bytes']:,} bytes")
    for chk in res["checks"]:
        if quiet and chk["status"] in ("PASS", "SKIP"):
            continue
        print(f"  {ICON[chk['status']]} {chk['id']} {chk['name']} — {chk['detail']}")
    verdict = "통과" if res["verdict"] == "PASS" else "보류(FAIL)"
    print(f"  ▶ 판정: {verdict} · PASS {c['PASS']} · FAIL {c['FAIL']} · WARN {c['WARN']} · SKIP {c['SKIP']} · INFO {c['INFO']}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description="펫살림노트 발행 전 프리플라이트 검사기(순수 표준 라이브러리, 네트워크 0)")
    ap.add_argument("paths", nargs="*", help="검사할 HTML 또는 평문 파일")
    ap.add_argument("--profile", choices=["auto", "tistory", "blogspot", "text", "site"], default="auto",
                    help="site=배포 중인 정적 사이트 HTML(래퍼·분량·카드 수 규칙 제외)")
    ap.add_argument("--stage", choices=["draft", "final"], default="draft",
                    help="draft=템플릿 토큰 허용(경고) · final=토큰 남으면 FAIL")
    ap.add_argument("--json", dest="json_out", default="", help="결과 JSON 저장 경로")
    ap.add_argument("--quiet", action="store_true", help="PASS/SKIP 줄은 숨김")
    ap.add_argument("--selftest", action="store_true", help="검사기 자체 점검(정상·오류 픽스처)만 실행")
    ap.add_argument("--version", action="version", version=TOOL_VERSION)
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.paths:
        ap.error("검사할 파일 경로를 주세요(또는 --selftest)")

    results = []
    rc = 0
    for p in args.paths:
        if not os.path.isfile(p):
            print(f"[오류] 파일 없음: {p}", file=sys.stderr)
            rc = 2
            continue
        res = run_one(p, args.profile, args.stage)
        results.append(res)
        print_report(res, quiet=args.quiet)
        if res["verdict"] == "FAIL":
            rc = 1

    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({
                "tool": "publish_preflight.py",
                "version": TOOL_VERSION,
                "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
                "results": results,
            }, fh, ensure_ascii=False, indent=1)
        print(f"\nJSON 저장: {args.json_out}")

    if len(results) > 1:
        print(f"\n== 전체 요약: {sum(1 for r in results if r['verdict'] == 'PASS')}/{len(results)} 통과")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
