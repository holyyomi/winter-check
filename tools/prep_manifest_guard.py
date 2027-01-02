#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
prep_manifest_guard.py — 사전 제작 폴더(work/prep-YYYY-MM-DD/*) 무결성 가드 (2027-01-02)

무엇을 하나
  · manifest.json이 약속한 값(sha256·글자 수·상품 링크·이미지·토큰)과 실제 파일이
    한 치라도 다른지 대조한다. "빌드 후 파일을 손으로 고쳐 manifest가 낡은" 사고를 막는다.
  · 발행 단계 직전에 돌린다:  python3 tools/prep_manifest_guard.py work/prep-0102
  · 순수 표준 라이브러리(+ 있으면 Pillow로 이미지 규격 확인). 네트워크 호출 0, 읽기 전용.

검사 항목(규칙 id)
  G01 manifest 필수 키
  G02 html 존재 + sha256 일치
  G03 글자 수(공백 제외·포함) 일치
  G04 이미지 파일 존재 + 규격(가로×세로)
  G05 토큰(urls-manifest) ↔ html ↔ 파일 1:1
  G06 상품 1~3개 · 링크가 html에 정확히 2곳(사진+버튼) · 상품마다 다른 코드
  G07 대가성 문구 1곳 · MLP 안내 = 상품 수
  G08 초안 사본(draft_copy) 존재 + 원본과 sha 동일
  G09 상태 문자열이 '미발행'인지(중복 발행 예방)
  G10 제목에 짝대기(—/–/|) 없음 · title_len이 있으면 길이 일치

종료 코드: 0 = FAIL 0 · 1 = FAIL 있음 · 2 = 경로 오류
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish_preflight import (  # noqa: E402  (같은 tools/ 폴더의 순수 헬퍼 재사용)
    DISCLOSURE_CORE,
    DISCLOSURE_TAIL,
    MLP_MARK,
    TOKEN_RE,
    visible_text,
)

REQUIRED_KEYS = ["ho", "kind", "html", "sha256", "text_with_spaces", "text_no_spaces",
                 "images", "products", "status"]

try:  # 규격 확인용(없어도 글자·해시 검사는 그대로 동작)
    from PIL import Image  # type: ignore
except Exception:  # noqa: BLE001
    Image = None


def _chk(cid, name, status, detail):
    return {"id": cid, "name": name, "status": status, "detail": detail}


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_json(path: str):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def guard_manifest(manifest_path: str) -> dict:
    folder = os.path.dirname(manifest_path)
    m = _load_json(manifest_path)
    checks: list[dict] = []

    # G00 기사형 manifest인지 — 핀·스레드 배치 manifest는 스키마가 달라 대상 외로 표시한다
    if "html" not in m and ("pins" in m or "body" in m or "batch" in m):
        checks.append(_chk("G00", "가드 대상", "SKIP",
                           "기사형 manifest 아님(핀·스레드 배치) — HTML 발행 가드 대상 외 · 이미지 규격은 image_spec_check.py로"))
        return _pack(manifest_path, m, checks)

    # G01 필수 키
    missing = [k for k in REQUIRED_KEYS if k not in m]
    checks.append(_chk("G01", "manifest 필수 키", "PASS" if not missing else "FAIL",
                       "전부 존재" if not missing else "누락: " + ", ".join(missing)))
    if missing:
        return _pack(manifest_path, m, checks)

    html_path = m["html"] if os.path.isabs(m["html"]) else os.path.join(".", m["html"])
    if not os.path.exists(html_path):  # workspace 루트가 아닌 곳에서 실행한 경우 폴더 기준으로 재시도
        alt = os.path.join(folder, os.path.basename(m["html"]))
        if os.path.exists(alt):
            html_path = alt
    if not os.path.exists(html_path):
        checks.append(_chk("G02", "html 존재 + sha256", "FAIL", f"파일 없음: {m['html']}"))
        return _pack(manifest_path, m, checks)
    src = open(html_path, "r", encoding="utf-8").read()

    # G02 sha256
    actual_sha = _sha256(html_path)
    checks.append(_chk("G02", "html sha256 일치", "PASS" if actual_sha == m["sha256"] else "FAIL",
                       f"{actual_sha[:12]}… {'==' if actual_sha == m['sha256'] else '!='} manifest {str(m['sha256'])[:12]}…"))

    # G03 글자 수
    flat = visible_text(src)
    ns = len(flat.replace(" ", ""))
    ok_ns = ns == m["text_no_spaces"]
    ok_ws = len(flat) == m["text_with_spaces"]
    if ok_ns and ok_ws:
        st, det = "PASS", f"공백 제외 {ns:,} · 포함 {len(flat):,}"
    elif ok_ns:
        st, det = "WARN", f"공백 제외 {ns:,}=일치 · 포함 {len(flat):,} vs manifest {m['text_with_spaces']:,}(줄바꿈 차이 가능)"
    else:
        st, det = "FAIL", f"공백 제외 {ns:,} vs manifest {m['text_no_spaces']:,} · 포함 {len(flat):,} vs {m['text_with_spaces']:,}"
    checks.append(_chk("G03", "글자 수 일치", st, det))

    # G04 이미지 파일·규격
    imgs = []
    for grp in ("ai", "prod"):
        imgs += [(grp, p) for p in m["images"].get(grp, [])]
    missing_img, dims, bad_dim = [], [], []
    for grp, rel in imgs:
        p = os.path.join(folder, rel) if not os.path.isabs(rel) else rel
        if not os.path.exists(p):
            p2 = os.path.join(folder, os.path.basename(rel))
            p = p2 if os.path.exists(p2) else p
        if not os.path.exists(p):
            missing_img.append(rel)
            continue
        if Image is not None:
            try:
                with Image.open(p) as im:
                    dims.append(f"{os.path.basename(rel)} {im.size[0]}×{im.size[1]}")
                    if grp == "prod" and im.size[0] != im.size[1]:
                        bad_dim.append(f"{os.path.basename(rel)} {im.size[0]}×{im.size[1]}(정사각 아님)")
                    if grp == "ai" and im.size[0] < 800:
                        bad_dim.append(f"{os.path.basename(rel)} 폭 {im.size[0]}px(<800)")
            except Exception as exc:  # noqa: BLE001
                bad_dim.append(f"{os.path.basename(rel)} 열기 실패:{exc}")
    if missing_img:
        checks.append(_chk("G04", "이미지 파일 존재·규격", "FAIL", "없음: " + ", ".join(missing_img)))
    elif bad_dim:
        checks.append(_chk("G04", "이미지 파일 존재·규격", "WARN", " · ".join(bad_dim)))
    else:
        checks.append(_chk("G04", "이미지 파일 존재·규격", "PASS",
                           f"{len(imgs)}장 존재" + (f" ({dims[0]} …)" if dims else "")))

    # G05 토큰 ↔ html ↔ 파일
    um_path = os.path.join(folder, "urls-manifest.json")
    html_tokens = sorted(set(TOKEN_RE.findall(src)))
    if os.path.exists(um_path):
        um = _load_json(um_path)
        toks = um.get("tokens", [])
        um_html = um.get("html", "")
        bad = []
        if um_html and os.path.basename(um_html.rstrip("/")) not in m["html"] and m["html"] not in um_html:
            bad.append(f"urls-manifest html({um_html}) ≠ manifest html({m['html']})")
        for t in toks:
            tok = t.get("token", "")
            if tok and tok not in src:
                bad.append(f"{tok} html에 없음")
            f = t.get("file", "")
            if f and not os.path.exists(os.path.join(folder, f)):
                bad.append(f"{tok} 파일 없음({f})")
        um_tokens = sorted(t.get("token", "") for t in toks if t.get("token"))
        if um_tokens != html_tokens:
            bad.append(f"html 토큰 {html_tokens} ≠ urls-manifest {um_tokens}")
        checks.append(_chk("G05", "토큰 ↔ html ↔ 파일 1:1", "PASS" if not bad else "FAIL",
                           f"토큰 {len(html_tokens)}개 일치, 파일 존재" if not bad else " · ".join(bad[:4])))
    else:
        checks.append(_chk("G05", "토큰 ↔ html ↔ 파일 1:1", "WARN",
                           f"urls-manifest.json 없음 · html 토큰 {len(html_tokens)}개"))

    # G06 상품 링크
    prods = m["products"]
    links = [p.get("link", "") for p in prods]
    codes = [l.rstrip("/").split("/")[-1] for l in links if l]
    probs = []
    if not (1 <= len(prods) <= 3):
        probs.append(f"상품 {len(prods)}개(1~3개)")
    if len(set(codes)) != len(codes):
        probs.append("상품 코드 중복")
    for p, l in zip(prods, links):
        n = src.count(l) if l else 0
        if n != 2:
            probs.append(f"{l or '(링크 없음)'} {n}곳(2곳이어야 함)")
        if l and "link.coupang.com/a/" not in l:
            probs.append(f"정식 단축링크 형식 아님: {l}")
        if not (p.get("pageKey") and p.get("itemId")):
            probs.append(f"{p.get('name', '?')[:12]} pageKey/itemId 누락")
    checks.append(_chk("G06", "상품 1~3개 · 링크 2곳씩 · 코드 고유", "PASS" if not probs else "FAIL",
                       f"{len(prods)}개 상품 × 2곳 = {sum(src.count(l) for l in links)}곳" if not probs else " · ".join(probs[:5])))

    # G07 대가성·MLP
    n_disc = flat.count(DISCLOSURE_CORE)
    tail_ok = DISCLOSURE_TAIL in flat
    n_mlp = flat.count(MLP_MARK)
    probs = []
    if n_disc != 1:
        probs.append(f"대가성 {n_disc}곳")
    if not tail_ok:
        probs.append("확정형 꼬리 누락")
    if n_mlp != len(prods):
        probs.append(f"MLP 안내 {n_mlp}곳 ≠ 상품 {len(prods)}개")
    checks.append(_chk("G07", "대가성 1곳 · MLP=상품 수", "PASS" if not probs else "FAIL",
                       f"대가성 1곳 · MLP {n_mlp}곳" if not probs else " · ".join(probs)))

    # G08 초안 사본 sha
    dc = m.get("draft_copy")
    if dc:
        dcp = dc if os.path.isabs(dc) else dc
        if not os.path.exists(dcp):
            alt = os.path.join(".", dc)
            dcp = alt if os.path.exists(alt) else dcp
        if not os.path.exists(dcp):
            checks.append(_chk("G08", "초안 사본 동일", "WARN", f"draft_copy 없음: {dc}"))
        else:
            s2 = _sha256(dcp)
            checks.append(_chk("G08", "초안 사본 동일", "PASS" if s2 == actual_sha else "WARN",
                               "sha 동일" if s2 == actual_sha else f"draft sha {s2[:12]} ≠ html {actual_sha[:12]}(구버전 사본)"))
    else:
        checks.append(_chk("G08", "초안 사본 동일", "SKIP", "draft_copy 미기재"))

    # G09 상태
    stt = str(m.get("status", ""))
    if "미발행" in stt:
        checks.append(_chk("G09", "미발행 상태", "PASS", stt[:40]))
    elif "발행" in stt:
        checks.append(_chk("G09", "미발행 상태", "WARN", f"발행 표시 포함: {stt[:40]} — 중복 발행 주의"))
    else:
        checks.append(_chk("G09", "미발행 상태", "WARN", stt[:40] or "(빈 값)"))

    # G10 제목
    title = str(m.get("title", ""))
    bad_ch = [c for c in ("—", "–", "|") if c in title]
    probs = []
    if bad_ch:
        probs.append("제목 금지 문자 " + ",".join(bad_ch))
    if "title_len" in m and int(m["title_len"]) != len(title):
        probs.append(f"title_len {m['title_len']} ≠ {len(title)}")
    if m.get("kind") == "blogspot":
        for k in ("slug", "description"):
            if not m.get(k):
                probs.append(f"{k} 누락")
        if "description_len" in m and int(m["description_len"]) != len(str(m.get("description", ""))):
            probs.append(f"description_len {m['description_len']} ≠ {len(str(m.get('description', '')))}")
    checks.append(_chk("G10", "제목·슬러그·설명 길이", "PASS" if not probs else "WARN",
                       f"제목 {len(title)}자" + (f" · {m.get('slug')}" if m.get("slug") else "") if not probs else " · ".join(probs)))

    return _pack(manifest_path, m, checks)


def _pack(manifest_path: str, m: dict, checks: list[dict]) -> dict:
    counts = {k: sum(1 for c in checks if c["status"] == k) for k in ("PASS", "FAIL", "WARN", "SKIP", "INFO")}
    return {"manifest": manifest_path, "ho": m.get("ho"), "kind": m.get("kind"),
            "verdict": "FAIL" if counts["FAIL"] else "PASS", "counts": counts, "checks": checks}


ICON = {"PASS": "✅", "FAIL": "❌", "WARN": "⚠️ ", "SKIP": "➖", "INFO": "ℹ️ "}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="사전 제작 폴더 manifest ↔ 실제 파일 무결성 가드")
    ap.add_argument("paths", nargs="+", help="prep 폴더 또는 manifest.json 경로")
    ap.add_argument("--json", dest="json_out", default="")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    manifests: list[str] = []
    for p in args.paths:
        if os.path.isdir(p):
            for name in sorted(os.listdir(p)):
                mp = os.path.join(p, name, "manifest.json")
                if os.path.isfile(mp):
                    manifests.append(mp)
        elif os.path.isfile(p):
            manifests.append(p)
        else:
            print(f"[오류] 경로 없음: {p}", file=sys.stderr)
            return 2
    if not manifests:
        print("[오류] manifest.json을 찾지 못함", file=sys.stderr)
        return 2

    out, rc = [], 0
    for mp in manifests:
        res = guard_manifest(mp)
        out.append(res)
        c = res["counts"]
        print(f"\n■ {mp}  ({res.get('kind') or '?'} · {res.get('ho') or '?'})")
        for chk in res["checks"]:
            if args.quiet and chk["status"] in ("PASS", "SKIP"):
                continue
            print(f"  {ICON[chk['status']]} {chk['id']} {chk['name']} — {chk['detail']}")
        if all(chk["status"] in ("SKIP", "INFO") for chk in res["checks"]):
            vtxt = "대상 외(SKIP)"
        else:
            vtxt = "통과" if res["verdict"] == "PASS" else "보류(FAIL)"
        print(f"  ▶ 판정: {vtxt} · PASS {c['PASS']} · FAIL {c['FAIL']} · WARN {c['WARN']}")
        if res["verdict"] == "FAIL":
            rc = 1

    n_skip = sum(1 for r in out if all(c["status"] in ("SKIP", "INFO") for c in r["checks"]))
    n_pass = sum(1 for r in out if r["verdict"] == "PASS") - n_skip
    print(f"\n== 전체: 통과 {n_pass} · 보류(FAIL) {len(out) - n_pass - n_skip} · 대상 외 {n_skip} (총 {len(out)})")
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"tool": "prep_manifest_guard.py",
                       "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
                       "results": out}, fh, ensure_ascii=False, indent=1)
        print(f"JSON 저장: {args.json_out}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
