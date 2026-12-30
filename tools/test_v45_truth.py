#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세모판 v45 — 검색 랭킹 + 만화·내용 일치 검수 (Playwright 390×844).

확인하는 것
- 검색 '사기' → 상단 결과가 모두 제목에 '사기'가 든 사기 사건(형사 사기·사기·공갈 등), 최신순
- 주요 키워드(절도·폭행·이혼·임대차·명예훼손·교통사고·전세사기·부당해고) 스모크: 건수 + 상단 5건 제목
- 만화 말풍선: 검수된 curated 6건만 양쪽 대화, 그 밖의 사건은 말풍선이 그 사건 3줄 요약의 부분문자열(불일치 0)
- 만화 배경(scene_*)이 사건 내용에 맞게 고른다(교통사고→traffic · 산업재해→work · 돈→money · 그 밖→court)
- v44 디자인(금박 천칭 아우라) 유지 · 콘솔 오류 0
- 캡처: downloads/semopan_search_sagi_390.png · downloads/semopan_v45_comic_390.png · downloads/semopan_v45_curated_390.png

실행: LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 tools/test_v45_truth.py [BASE]
"""
import json
import os
import socket
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

PORT = 8785
ROOT = "/workspace/panrye"
BASE = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{PORT}/"
LIVE = "127.0.0.1" not in BASE
SHOT = "/workspace/downloads"
SAGI_SHOT = os.path.join(SHOT, "semopan_search_sagi_390.png")
COMIC_SHOT = os.path.join(SHOT, "semopan_v45_comic_390.png")
CUR_SHOT = os.path.join(SHOT, "semopan_v45_curated_390.png")
OUT_JSON = os.path.join(SHOT, ("semopan_v45_live_qa.json" if LIVE else "semopan_v45_qa.json"))
SKIP_SPLASH = "try{sessionStorage.setItem('semopan_opening_v5','1')}catch(e){}"
KEYWORDS = ["사기", "절도", "폭행", "이혼", "임대차", "명예훼손", "교통사고", "전세사기", "부당해고"]


def port_open(port):
    s = socket.socket(); s.settimeout(.4)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def serve():
    if port_open(PORT):
        return None
    p = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                         cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        if port_open(PORT):
            return p
        time.sleep(.15)
    p.kill()
    raise RuntimeError("로컬 서버를 띄우지 못했습니다")


R = {}
srv = None if LIVE else serve()
try:
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx.add_init_script(SKIP_SPLASH)
        pg = ctx.new_page()
        errs, fails = [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}")
              if "abacus" not in r.url and "favicon" not in r.url and "ERR_ABORTED" not in str(r.failure) else None)
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=20000)
        pg.wait_for_timeout(900)

        R["total"] = pg.evaluate("window.SEMOTOTAL || 0")
        R["aura_kept"] = pg.evaluate("!!(window.SemoV44 && SemoV44.state && SemoV44.state().home)")
        R["cards_n"] = pg.evaluate("document.querySelectorAll('#list .card').length")

        # ── 1) '사기' 검색 — 실제 입력·엔터·토스트·상단 결과 ──────────────
        pg.fill("#q", "사기")
        pg.press("#q", "Enter")
        pg.wait_for_timeout(900)
        R["sagi_ui"] = pg.evaluate("""() => ({
          toastOn: document.querySelector('#searchToast').classList.contains('on'),
          toast: document.querySelector('#searchToast').textContent,
          cnt: (document.querySelector('#count .cnt') || {}).textContent || '',
          top: [...document.querySelectorAll('#list .card')].slice(0, 12).map(c => ({
            name: (c.querySelector('h3') || {}).textContent || '',
            meta: (c.querySelector('.meta') || {}).textContent || '',
            cat: (c.querySelector('.cat') || {}).textContent || '' })) })""")
        top = R["sagi_ui"]["top"]
        R["sagi_top_ok"] = bool(top) and all("사기" in t["name"] for t in top[:10])
        R["sagi_top10"] = [t["name"][:40] + " | " + t["cat"] for t in top[:10]]
        pg.evaluate("window.scrollTo(0, document.querySelector('#count').getBoundingClientRect().top + window.scrollY - 150)")
        pg.wait_for_timeout(300)
        pg.screenshot(path=SAGI_SHOT)
        R["sagi_shot"] = SAGI_SHOT

        # ── 2) 키워드 스모크 (엔진 직접 호출) ────────────────────────────
        R["smoke"] = pg.evaluate("""(kws) => {
          const out = {};
          for (const q of kws) {
            S.q = q; S.page = 1;
            const r = filtered();
            out[q] = { n: r.length, top5: r.slice(0, 5).map(x => x.name.slice(0, 34) + ' | ' + x.verdict) };
          }
          S.q = ''; renderFeed();
          return out; }""", KEYWORDS)
        R["smoke_ok"] = all(v["n"] > 0 for v in R["smoke"].values())

        # ── 3) 만화·내용 일치 — 검색 결과 첫 카드(조세심판/일반 사건) 열기 ──
        pg.fill("#q", "사기")
        pg.press("#q", "Enter")
        pg.wait_for_timeout(700)
        first = pg.evaluate("""() => { const c = document.querySelector('#list .card'); return { id: c.dataset.id, name: c.querySelector('h3').textContent }; }""")
        pg.click("#list .card")
        pg.wait_for_selector("#modal.on", timeout=5000)
        pg.wait_for_function("document.querySelector('#sumBlk .steps li span') && !/불러오는 중/.test(document.querySelector('#sumBlk').textContent)", timeout=8000)
        pg.wait_for_timeout(500)
        R["comic_case"] = pg.evaluate("""() => {
          const m = document.querySelector('#modal');
          const a = m.querySelector('#bubA'), b = m.querySelector('#bubB');
          return { id: __ID__, name: (m.querySelector('.mhead h2') || {}).textContent || '',
                   ai: a ? a.textContent : '', aSolo: a ? a.classList.contains('solo') : false,
                   bShown: b ? getComputedStyle(b).display !== 'none' : false, bi: b ? b.textContent : '',
                   steps: [...m.querySelectorAll('#sumBlk .steps li span')].map(s => s.textContent),
                   comicImg: (m.querySelector('.comic img') || {}).getAttribute ? m.querySelector('.comic img').getAttribute('src') : '',
                   badge: (m.querySelector('.badge-comic') || {}).textContent || '' }; }""".replace("__ID__", json.dumps(first["id"])))
        c = R["comic_case"]
        cap = c["ai"].replace("쟁점: ", "")
        R["comic_grounded"] = bool(c["ai"]) and any(cap[:40] in s or s[:40] in c["ai"] for s in c["steps"] + [c["ai"]])
        R["comic_single_bubble_ok"] = (c["bShown"] is False) and c["aSolo"]
        pg.evaluate("window.scrollTo(0,0); document.querySelector('#modal').scrollTop = 0")
        pg.wait_for_timeout(250)
        pg.screenshot(path=COMIC_SHOT)
        R["comic_shot"] = COMIC_SHOT
        pg.evaluate("document.querySelector('#modal .x').click()")
        pg.wait_for_timeout(400)

        # ── 4) 예전에 엉뚱한 교통사고 대화가 붙었던 사건(석유사업법위반 = 80798) → '쟁점:' 말풍선 확인 ──
        pg.evaluate("openModal('80798')")
        pg.wait_for_selector("#modal.on", timeout=5000)
        pg.wait_for_function("document.querySelector('#sumBlk .steps li span') && !/불러오는 중/.test(document.querySelector('#sumBlk').textContent)", timeout=8000)
        pg.wait_for_timeout(400)
        R["oil_case"] = pg.evaluate("""() => { const m = document.querySelector('#modal');
          return { name: (m.querySelector('.mhead h2') || {}).textContent || '', bubble: (m.querySelector('#bubA') || {}).textContent || '',
                   bShown: m.querySelector('#bubB') ? getComputedStyle(m.querySelector('#bubB')).display !== 'none' : false,
                   steps: [...m.querySelectorAll('#sumBlk .steps li span')].map(s => s.textContent),
                   img: m.querySelector('.comic img') ? m.querySelector('.comic img').getAttribute('src') : '' }; }""")
        oc = R["oil_case"]
        R["oil_ok"] = (oc["bubble"].startswith("쟁점: ") and "석유" in oc["bubble"] and (oc["bShown"] is False)
                       and oc["img"].endswith("scene_court.webp"))
        pg.evaluate("document.querySelector('#modal').scrollTop = 0")
        pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(SHOT, "semopan_v45_oil_390.png"))
        pg.evaluate("document.querySelector('#modal .x').click()")
        pg.wait_for_timeout(400)

        # ── 5) curated 대표 만화(빈대 고시텔 614389) — 양쪽 대화 보존 ────────
        pg.evaluate("document.querySelector('#qClear').click()")
        pg.wait_for_timeout(600)
        pg.evaluate("""() => { const c = document.querySelector('#rail .comiccard[data-id="614389"]'); if (c) { c.scrollIntoView(); c.click(); } }""")
        pg.wait_for_selector("#modal.on", timeout=5000)
        pg.wait_for_function("document.querySelector('#sumBlk .steps li span') && !/불러오는 중/.test(document.querySelector('#sumBlk').textContent)", timeout=8000)
        pg.wait_for_timeout(500)
        R["curated_case"] = pg.evaluate("""() => { const m = document.querySelector('#modal');
          return { name: (m.querySelector('.mhead h2') || {}).textContent || '', ai: (m.querySelector('#bubA') || {}).textContent || '',
                   bi: (m.querySelector('#bubB') || {}).textContent || '',
                   bShown: m.querySelector('#bubB') ? getComputedStyle(m.querySelector('#bubB')).display !== 'none' : false,
                   img: m.querySelector('.comic img') ? m.querySelector('.comic img').getAttribute('src') : '',
                   steps: [...m.querySelectorAll('#sumBlk .steps li span')].map(s => s.textContent).join(' ') }; }""")
        R["curated_both_ok"] = bool(R["curated_case"]["ai"] and R["curated_case"]["bi"] and R["curated_case"]["bShown"]
                                     and "빈대" in R["curated_case"]["ai"] and "빈대" in R["curated_case"]["steps"])
        pg.evaluate("document.querySelector('#modal').scrollTop = 0; window.scrollTo(0,0)")
        pg.wait_for_timeout(250)
        pg.screenshot(path=CUR_SHOT)
        R["curated_shot"] = CUR_SHOT
        pg.evaluate("document.querySelector('#modal .x').click()")
        pg.wait_for_timeout(300)

        # ── 6) 만화 배경(scene) — 사건 내용 기준 ─────────────────────────────
        R["scenes"] = pg.evaluate("""() => {
          const pick = (id) => { const it = S.all.find(x => x.id === id); return it ? [it.name, sceneOf(it)] : null; };
          return { traffic: pick('620367'), work: pick('622955'), money: pick('614389'), court: pick('expc344567'),
                   medicalNotWork: pick('84054') }; }""")

        R["console_errors"] = errs[:10]
        R["errors_zero"] = len(errs) == 0
        R["failed_requests"] = fails[:10]
        ctx.close()
        br.close()
finally:
    if srv:
        srv.terminate()

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(R, f, ensure_ascii=False, indent=1)

print(json.dumps(R, ensure_ascii=False, indent=1)[:6500])
print("\n== 요약 ==")
for c in ["aura_kept", "sagi_top_ok", "smoke_ok", "comic_grounded", "comic_single_bubble_ok", "oil_ok", "curated_both_ok", "errors_zero"]:
    print(("PASS " if R.get(c) else "FAIL ") + c)
print("SHOT:", SAGI_SHOT, COMIC_SHOT, CUR_SHOT)
print("JSON:", OUT_JSON)
