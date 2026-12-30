"""세모판 v47 — 딥 네이비 · 로열 골드 톤 교체 검수 (Playwright 390×844).

확인하는 것
- 메인(홈·목록·검색·상세) .v44-aura-home / .v44-aura-sheet: 회전 애니메이션 완전 정지(animationName 'none', 1.5초 각도 변화 0)
  · 은은한 정지 워터마크 opacity 0.05~0.08 · pointer-events none · z-index 0 · 본문 z-index 1
- 표지(#splash): v44 회전 아우라 유지(v44Spin 22s · v44SpinR 30s) · judge_verdict_ko.mp3 HTTP 200 · 재생 시도
- 딥 네이비·로열 골드 톤(배경·카드·시트 전부 B>R 네이비, 갈색 0) · 명암비 ≥ 9:1 (홈·상세) · 가림 0
- 회귀: 124,862건 · 목록 24장 · 「사기」 검색 최상위 랭킹(제목에 사기) · 만화·내용 일치(curated 614389 양쪽 대화) · 콘솔 에러 0 · 가로 넘침 0
- 캡처: downloads/semopan_v47_navy_main_390.png (메인) · semopan_v47_navy_sheet_390.png (상세) · semopan_v47_navy_cover_390.png (표지)

실행: LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 tools/test_v47_static.py [BASE]
"""
import json
import os
import socket
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

PORT = 8787
ROOT = "/workspace/panrye"
BASE = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{PORT}/"
LIVE = "127.0.0.1" not in BASE
SHOT = "/workspace/downloads"
MAIN_SHOT = os.path.join(SHOT, "semopan_v47_navy_main_390.png")
SHEET_SHOT = os.path.join(SHOT, "semopan_v47_navy_sheet_390.png")
COVER_SHOT = os.path.join(SHOT, "semopan_v47_navy_cover_390.png")
SAGI_SHOT = os.path.join(SHOT, "semopan_v47_navy_sagi_390.png")
OUT_JSON = os.path.join(SHOT, ("semopan_v47_navy_live_qa.json" if LIVE else "semopan_v47_navy_qa.json"))

SKIP_SPLASH = "try{sessionStorage.setItem('semopan_opening_v5','1')}catch(e){}"
PLAY_HOOK = """(() => {
  window.__playCalls = [];
  const _p = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function () {
    try { window.__playCalls.push({ src: (this.currentSrc || this.src || '').split('/').pop(), tag: this.tagName }); } catch (e) {}
    return _p.apply(this, arguments);
  };
})();"""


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


ANGLE_JS = """(sel) => {
  const e = document.querySelector(sel); if (!e) return null;
  const m = getComputedStyle(e).transform;
  if (!m || m === 'none') return { angle: 0, m };
  const v = m.match(/matrix\\(([^)]+)\\)/);
  if (!v) return { angle: null, m };
  const p = v[1].split(',').map(Number);
  return { angle: Math.atan2(p[1], p[0]) * 180 / Math.PI, m };
}"""

CONTRAST_JS = """() => {
  const parse = (s) => { const m = s.match(/rgba?\\(([^)]+)\\)/); if (!m) return null; const p = m[1].split(',').map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const blend = (fg, bg) => ({ r: fg.r * fg.a + bg.r * (1 - fg.a), g: fg.g * fg.a + bg.g * (1 - fg.a), b: fg.b * fg.a + bg.b * (1 - fg.a), a: 1 });
  const bgOf = (el) => {
    let cur = el, layers = [];
    while (cur && cur.nodeType === 1) {
      const cs = getComputedStyle(cur);
      const img = cs.backgroundImage || '';
      if (img && img.includes('gradient')) {
        const cols = img.match(/rgba?\\([^)]+\\)|#[0-9a-fA-F]{6}/g) || [];
        let rep = null;
        for (const c of cols) { const p = c[0] === '#' ? { r: parseInt(c.slice(1,3),16), g: parseInt(c.slice(3,5),16), b: parseInt(c.slice(5,7),16), a: 1 } : parse(c); if (p && p.a > 0.85) { rep = p; break; } }
        if (rep) return rep;
      }
      const c = parse(cs.backgroundColor);
      if (c && c.a > 0.85) return c;
      if (c && c.a > 0) layers.push(c);
      cur = cur.parentElement;
    }
    let base = parse(getComputedStyle(document.body).backgroundColor) || { r: 13, g: 21, b: 38, a: 1 };
    for (let i = layers.length - 1; i >= 0; i--) base = blend(layers[i], base);
    return base;
  };
  const ratio = (el) => {
    const cs = getComputedStyle(el);
    const fg = parse(cs.color); const bg = bgOf(el);
    const f = fg.a < 1 ? blend(fg, bg) : fg;
    const a = lum(f), b = lum(bg);
    const hi = Math.max(a, b), lo = Math.min(a, b);
    return { ratio: Math.round((hi + 0.05) / (lo + 0.05) * 100) / 100, color: cs.color, bg: 'rgb(' + Math.round(bg.r) + ',' + Math.round(bg.g) + ',' + Math.round(bg.b) + ')' };
  };
  const q = (s) => document.querySelector(s);
  const out = {};
  out.body = ratio(document.body);
  out.cardTitle = q('#list .card h3') ? ratio(q('#list .card h3')) : null;
  out.cardSnip = q('#list .card .snip') ? ratio(q('#list .card .snip')) : null;
  out.cardMeta = q('#list .card .meta') ? ratio(q('#list .card .meta')) : null;
  out.sectTitle = q('#view-feed .sect h2') ? ratio(q('#view-feed .sect h2')) : null;
  out.bannerTitle = q('.fb-title') ? ratio(q('.fb-title')) : null;
  out.searchInput = q('#q') ? ratio(q('#q')) : null;
  out.sheetTitle = q('#modal .mhead h2') ? ratio(q('#modal .mhead h2')) : null;
  out.sheetBody = q('#modal .bigv .o') ? ratio(q('#modal .bigv .o')) : null;
  out.sheetStep = q('#modal .steps li span') ? ratio(q('#modal .steps li span')) : null;
  out.sheetMuted = q('#modal .mhead .meta') ? ratio(q('#modal .mhead .meta')) : null;
  out.sheetKp = q('#modal .kp') ? ratio(q('#modal .kp')) : null;
  out.bub = q('#modal .bub') ? ratio(q('#modal .bub')) : null;
  return out;
}"""

POINTS_JS = """(sels) => {
  const out = [];
  for (const s of sels) {
    const el = document.querySelector(s);
    if (!el) { out.push({ sel: s, missing: true }); continue; }
    let r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) { out.push({ sel: s, missing: true }); continue; }
    if (r.top < 2 || r.bottom > innerHeight - 2) { el.scrollIntoView({ block: 'center' }); r = el.getBoundingClientRect(); }
    const x = Math.min(innerWidth - 2, Math.max(2, r.left + r.width / 2));
    const y = Math.min(innerHeight - 2, Math.max(2, r.top + r.height / 2));
    const hit = document.elementFromPoint(x, y);
    const aura = !!(hit && hit.closest && hit.closest('.v44-aura'));
    const ok = !!hit && !aura && (el === hit || el.contains(hit) || hit.contains(el));
    out.push({ sel: s, ok, hit: hit ? (hit.tagName + (hit.id ? '#' + hit.id : '') + (hit.className && typeof hit.className === 'string' ? '.' + hit.className.split(' ')[0] : '')) : null, aura });
  }
  return out;
}"""


def dtheta(x, y):
    d = (y - x + 540) % 360 - 180
    return round(d, 2)


R = {}
srv = None if LIVE else serve()
try:
    with sync_playwright() as p:
        br = p.chromium.launch()

        # ── 1) 모바일 390×844 — 메인 정지 워터마크 · 명암비 · 가림 0 · 검색 · 상세 ──
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx.add_init_script(SKIP_SPLASH)
        ctx.add_init_script(PLAY_HOOK)
        pg = ctx.new_page()
        errs, fails = [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}")
              if "abacus" not in r.url and "favicon" not in r.url and "ERR_ABORTED" not in str(r.failure) else None)
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=20000)
        pg.wait_for_timeout(900)

        R["version"] = pg.evaluate("""() => ({
          sw: (document.querySelector('link[rel=stylesheet]')||{}).href || '',
          app: [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src')) })""")

        R["aura_state"] = pg.evaluate("window.SemoV44 && window.SemoV44.state()")
        R["aura_home_present"] = bool(R["aura_state"] and R["aura_state"]["home"] and R["aura_state"]["outer"] and R["aura_state"]["inner"])
        R["home_anim"] = [R["aura_state"]["outer"]["anim"], R["aura_state"]["inner"]["anim"]]
        R["home_dur"] = [R["aura_state"]["outer"]["dur"], R["aura_state"]["inner"]["dur"]]
        R["home_anim_none"] = R["home_anim"] == ["none", "none"] and R["home_dur"] == ["0s", "0s"]

        R["aura_css"] = pg.evaluate("""() => {
          const a = document.getElementById('v44Aura'); const cs = getComputedStyle(a);
          const top = getComputedStyle(document.querySelector('.top'));
          const feed = getComputedStyle(document.querySelector('#view-feed'));
          return { pe: cs.pointerEvents, pos: cs.position, z: cs.zIndex, opacity: parseFloat(cs.opacity),
                   topZ: top.zIndex, feedZ: feed.zIndex };
        }""")
        R["home_opacity_ok"] = 0.05 <= R["aura_css"]["opacity"] <= 0.08
        R["aura_bg_ok"] = (R["aura_css"]["pe"] == "none" and R["aura_css"]["pos"] == "fixed" and R["aura_css"]["z"] == "0"
                           and R["aura_css"]["topZ"] == "1" and R["aura_css"]["feedZ"] == "1")

        # 회전 실측 — 1.5초 간격 각도 변화 0 (정지)
        a0 = pg.evaluate(ANGLE_JS, "#v44Aura .v44-rot-a"); b0 = pg.evaluate(ANGLE_JS, "#v44Aura .v44-rot-b")
        pg.wait_for_timeout(1500)
        a1 = pg.evaluate(ANGLE_JS, "#v44Aura .v44-rot-a"); b1 = pg.evaluate(ANGLE_JS, "#v44Aura .v44-rot-b")
        da, db = dtheta(a0["angle"], a1["angle"]), dtheta(b0["angle"], b1["angle"])
        R["rot_measured_home"] = {"outer_deg_1_5s": da, "inner_deg_1_5s": db, "angle_a": round(a0["angle"], 2), "angle_b": round(b0["angle"], 2)}
        R["home_static_ok"] = abs(da) < 0.01 and abs(db) < 0.01

        # 명암비 — 홈
        pg.evaluate("window.scrollTo(0,0)")
        R["contrast_home"] = pg.evaluate(CONTRAST_JS)
        R["contrast_home_ok"] = all(v["ratio"] >= 9.0 for v in R["contrast_home"].values() if v)

        # 가림 0 — 홈 요소 위 elementFromPoint
        R["hit_home"] = pg.evaluate(POINTS_JS, ["#q", "#qGo", "#catChips .chip:nth-child(2)", "#fbanner .fb-slide[data-fb='search']",
                                               "#rail .comiccard:first-child", "#list .card:first-child", "#list .card:first-child h3",
                                               ".tabbar button[data-view='feed']", ".brand"])
        R["hit_home_ok"] = all(x.get("ok") for x in R["hit_home"])

        # v47 팔레트 — 배경·카드·검색창·탭바·배너 전부 딥 네이비(B > R), 갈색 0
        R["palette_home"] = pg.evaluate("""() => {
          const rgb = (s) => { const m = String(s).match(/rgba?\\(([^)]+)\\)/); if (!m) return null; const p = m[1].split(',').map(Number); return p.slice(0,3); };
          const gradFirst = (s) => { const m = String(s).match(/rgba?\\([^)]+\\)|#[0-9a-fA-F]{6}/g); if (!m) return null; for (const c of m) { if (c[0] === '#') return [parseInt(c.slice(1,3),16), parseInt(c.slice(3,5),16), parseInt(c.slice(5,7),16)]; const p = c.match(/rgba?\\(([^)]+)\\)/)[1].split(',').map(Number); if ((p[3] === undefined ? 1 : p[3]) > 0.8) return p.slice(0,3); } return null; };
          const q = (s) => document.querySelector(s);
          const bg = (s, grad) => { const e = q(s); if (!e) return null; const cs = getComputedStyle(e); return grad ? (gradFirst(cs.backgroundImage) || rgb(cs.backgroundColor)) : rgb(cs.backgroundColor); };
          return { body: rgb(getComputedStyle(document.body).backgroundColor), card: gradFirst(getComputedStyle(q('#list .card')).backgroundImage),
                   comic: gradFirst(getComputedStyle(q('#rail .comiccard')).backgroundImage), search: rgb(getComputedStyle(q('.searchbar')).backgroundColor),
                   chip: rgb(getComputedStyle(q('#catChips .chip:nth-child(2)')).backgroundColor), tabbar: rgb(getComputedStyle(q('.tabbar')).backgroundColor),
                   banner: gradFirst(getComputedStyle(q('.fbanner')).backgroundImage), title: rgb(getComputedStyle(q('#list .card h3')).color),
                   meta: rgb(getComputedStyle(q('#list .card .meta')).color), gold: gradFirst(getComputedStyle(q('#qGo')).backgroundImage) };
        }""")
        ph = R["palette_home"]
        surf = ["body", "card", "comic", "search", "chip", "tabbar", "banner"]
        R["palette_navy_ok"] = all(ph.get(k) and ph[k][2] > ph[k][0] + 8 for k in surf)
        R["palette_gold_ok"] = bool(ph.get("gold") and ph["gold"][0] > 200 and ph["gold"][1] > 140 and ph["gold"][2] < 140 and ph["gold"][0] > ph["gold"][2] + 100)

        R["total_data"] = pg.evaluate("window.SEMOTOTAL || 0")
        R["count_text"] = pg.inner_text("#count")[:40].replace("\n", " ")
        R["cards_n"] = pg.evaluate("document.querySelectorAll('#list .card').length")
        R["total_ok"] = R["total_data"] == 124862 and "124,862" in R["count_text"] and R["cards_n"] == 24
        R["rail_ok"] = pg.evaluate("document.querySelectorAll('#rail .comiccard.ready').length") >= 3
        R["banner_slides"] = pg.evaluate("document.querySelectorAll('.fb-slide').length")
        R["h_overflow"] = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        R["no_hscroll"] = R["h_overflow"] <= 0

        # 메인 캡처 — 도는 효과 0, 깔끔한 다크 법전 톤
        pg.evaluate("window.scrollTo(0,0)")
        pg.wait_for_timeout(400)
        pg.screenshot(path=MAIN_SHOT)

        # 검색 「사기」 — 최우선 랭킹 + 토스트
        pg.fill("#q", "사기"); pg.press("#q", "Enter"); pg.wait_for_timeout(900)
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
        R["sagi_toast_ok"] = R["sagi_ui"]["toastOn"] and "검색되었습니다" in R["sagi_ui"]["toast"]
        pg.evaluate("window.scrollTo(0, document.querySelector('#count').getBoundingClientRect().top + window.scrollY - 150)")
        pg.wait_for_timeout(300)
        pg.screenshot(path=SAGI_SHOT)

        # 검색 결과 첫 카드 → 상세 모달: 정지 아우라·명암비·가림 0·만화 일치
        pg.fill("#q", "사기"); pg.press("#q", "Enter"); pg.wait_for_timeout(800)
        first = pg.evaluate("() => { const c = document.querySelector('#list .card'); return { id: c.dataset.id, name: c.querySelector('h3').textContent }; }")
        pg.click("#list .card")
        pg.wait_for_selector("#modal.on", timeout=5000)
        pg.wait_for_function("document.querySelector('#sumBlk .steps li span') && !/불러오는 중/.test(document.querySelector('#sumBlk').textContent)", timeout=8000)
        pg.wait_for_timeout(700)

        R["sheet_state"] = pg.evaluate("window.SemoV44.state()")
        R["sheet_aura_ok"] = bool(R["sheet_state"]["sheet"])
        R["sheet_info"] = pg.evaluate("""() => { const a = document.querySelector('#modal .v44-aura-sheet'); const cs = getComputedStyle(a);
          const rot = getComputedStyle(a.querySelector('.v44-rot-a')); const rotb = getComputedStyle(a.querySelector('.v44-rot-b'));
          const m = document.querySelector('#modal');
          const bb = m.querySelector('#bubB');
          return { pe: cs.pointerEvents, z: cs.zIndex, pos: cs.position, opacity: parseFloat(cs.opacity),
                   anim: rot.animationName, dur: rot.animationDuration, animB: rotb.animationName, durB: rotb.animationDuration,
                   title: (m.querySelector('.mhead h2')||{}).textContent||'', steps: m.querySelectorAll('#sumBlk .steps li').length,
                   kp: m.querySelectorAll('#kpBox').length, rsec: m.querySelectorAll('#rawBox .rsec').length, hl: m.querySelectorAll('#rawBox strong.hl').length,
                   ai: (m.querySelector('#bubA')||{}).textContent||'', bi: bb ? bb.textContent : '',
                   bShown: bb ? getComputedStyle(bb).display !== 'none' : false,
                   stepTexts: [...m.querySelectorAll('#sumBlk .steps li span')].map(s => s.textContent).join(' | ') }; }""")
        R["sheet_static_ok"] = (R["sheet_info"]["anim"] == "none" and R["sheet_info"]["animB"] == "none"
                                and R["sheet_info"]["dur"] == "0s" and R["sheet_info"]["durB"] == "0s")
        R["sheet_opacity_ok"] = 0.05 <= R["sheet_info"]["opacity"] <= 0.08
        R["sheet_ok"] = (R["sheet_info"]["steps"] == 3 and R["sheet_info"]["rsec"] >= 1 and R["sheet_info"]["hl"] >= 1
                         and R["sheet_info"]["pe"] == "none" and R["sheet_info"]["z"] == "0")
        c = R["sheet_info"]
        R["comic_grounded"] = bool(c["ai"]) and (any(c["ai"].replace("쟁점: ", "")[:30] in s or s[:30] in c["ai"] for s in c["stepTexts"].split(" | ")))
        R["contrast_sheet"] = pg.evaluate(CONTRAST_JS)
        R["contrast_sheet_ok"] = all(v and v["ratio"] >= 9.0 for k, v in R["contrast_sheet"].items() if v and k in ("sheetTitle", "sheetBody", "sheetStep", "sheetMuted", "sheetKp", "bub"))
        R["hit_sheet"] = pg.evaluate(POINTS_JS, ["#modal .mhead h2", "#sumBlk .steps li:first-child", "#modal .bigv .o", "#modal .x"])
        R["hit_sheet_ok"] = all(x.get("ok") for x in R["hit_sheet"])
        R["palette_sheet"] = pg.evaluate("""() => {
          const rgb = (s) => { const m = String(s).match(/rgba?\\(([^)]+)\\)/); if (!m) return null; return m[1].split(',').map(Number).slice(0,3); };
          const gradFirst = (s) => { const m = String(s).match(/rgba?\\([^)]+\\)|#[0-9a-fA-F]{6}/g); if (!m) return null; for (const c of m) { if (c[0] === '#') return [parseInt(c.slice(1,3),16), parseInt(c.slice(3,5),16), parseInt(c.slice(5,7),16)]; const p = c.match(/rgba?\\(([^)]+)\\)/)[1].split(',').map(Number); if ((p[3] === undefined ? 1 : p[3]) > 0.8) return p.slice(0,3); } return null; };
          const sh = document.querySelector('#modal .sheet'); const cs = getComputedStyle(sh);
          return { sheet: gradFirst(cs.backgroundImage), title: rgb(getComputedStyle(document.querySelector('#modal .mhead h2')).color),
                   step: rgb(getComputedStyle(document.querySelector('#modal .steps li')).backgroundColor) };
        }""")
        R["palette_sheet_ok"] = bool(R["palette_sheet"]["sheet"] and R["palette_sheet"]["sheet"][2] > R["palette_sheet"]["sheet"][0] + 8)

        # 회전 실측(상세) — 1초 각도 변화 0
        s0 = pg.evaluate(ANGLE_JS, "#modal .v44-aura-sheet .v44-rot-a")
        pg.wait_for_timeout(1000)
        s1 = pg.evaluate(ANGLE_JS, "#modal .v44-aura-sheet .v44-rot-a")
        R["sheet_rot_deg_1s"] = dtheta(s0["angle"], s1["angle"])
        R["sheet_static_measured_ok"] = abs(R["sheet_rot_deg_1s"]) < 0.01

        pg.evaluate("document.querySelector('#modal').scrollTop = 0")
        pg.wait_for_timeout(250)
        pg.screenshot(path=SHEET_SHOT)
        pg.locator("#modal .x").tap(); pg.wait_for_timeout(350)
        R["modal_closed"] = pg.evaluate("!document.querySelector('#modal').classList.contains('on')")

        # curated 대표 만화(빈대 고시텔 614389) — 양쪽 대화 보존 (v45 회귀)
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
                   steps: [...m.querySelectorAll('#sumBlk .steps li span')].map(s => s.textContent).join(' ') }; }""")
        R["curated_both_ok"] = bool(R["curated_case"]["ai"] and R["curated_case"]["bi"] and R["curated_case"]["bShown"]
                                     and "빈대" in R["curated_case"]["ai"] and "빈대" in R["curated_case"]["steps"])
        pg.evaluate("document.querySelector('#modal .x').click()")
        pg.wait_for_timeout(300)

        R["console_errors"] = errs[:]
        R["request_fails"] = fails[:]
        R["errors_zero"] = len(errs) == 0 and len(fails) == 0
        ctx.close()

        # ── 2) 첫 진입 — 오프닝 표지(영상) + 표지 회전 아우라 유지 + 여판사 선고 음성 ──
        audio_status = []
        ctx2 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx2.add_init_script(PLAY_HOOK)
        pg2 = ctx2.new_page()
        e2 = []
        pg2.on("console", lambda m: e2.append(m.text) if m.type == "error" else None)
        pg2.on("pageerror", lambda e: e2.append("pageerror: " + str(e)))
        pg2.on("response", lambda r: audio_status.append({"status": r.status, "url": r.url.split("/")[-1]}) if "judge_verdict" in r.url else None)
        pg2.goto(BASE, wait_until="domcontentloaded")
        pg2.wait_for_selector("#splash", state="visible", timeout=8000)
        pg2.wait_for_function("document.querySelector('#splashVideo') && document.querySelector('#splashVideo').readyState >= 2", timeout=10000)
        R["splash_video"] = pg2.evaluate("(() => { const v = document.querySelector('#splashVideo'); return { w: v.videoWidth, h: v.videoHeight, dur: +v.duration.toFixed(1) }; })()")
        R["splash_aura_state"] = pg2.evaluate("window.SemoV44 && window.SemoV44.state()")
        R["splash_aura_present"] = bool(R["splash_aura_state"] and R["splash_aura_state"]["splash"])
        R["splash_rot_anim"] = [R["splash_aura_state"]["outer"]["anim"], R["splash_aura_state"]["inner"]["anim"]] if R["splash_aura_state"] else None
        pg2.wait_for_function("document.querySelector('#splash').classList.contains('show-title')", timeout=9000)
        pg2.wait_for_timeout(900)
        R["splash_aura_css"] = pg2.evaluate("""() => { const a = document.querySelector('#splash .v44-aura-splash'); const cs = getComputedStyle(a);
          const rot = getComputedStyle(a.querySelector('.v44-rot-a')); const rotb = getComputedStyle(a.querySelector('.v44-rot-b'));
          const v = document.querySelector('#splashVideo'); const title = document.querySelector('#splashVTitle');
          return { opacity: cs.opacity, z: cs.zIndex, pe: cs.pointerEvents, animA: rot.animationName + ' ' + rot.animationDuration, animB: rotb.animationName + ' ' + rotb.animationDuration,
                   titleZ: getComputedStyle(title).zIndex, ct: +v.currentTime.toFixed(2), showTitle: document.querySelector('#splash').classList.contains('show-title') }; }""")
        R["splash_rot_ok"] = (R["splash_aura_css"]["animA"] == "v44Spin 22s" and R["splash_aura_css"]["animB"] == "v44SpinR 30s")
        R["splash_aura_ok2"] = (float(R["splash_aura_css"]["opacity"]) >= 0.95 and R["splash_aura_css"]["pe"] == "none"
                                and int(R["splash_aura_css"]["z"]) == 2 and int(R["splash_aura_css"]["titleZ"]) == 3
                                and R["splash_rot_ok"])
        # 표지 회전 실측 — 0.8초
        sp0 = pg2.evaluate(ANGLE_JS, "#splash .v44-aura-splash .v44-rot-a")
        pg2.wait_for_timeout(800)
        sp1 = pg2.evaluate(ANGLE_JS, "#splash .v44-aura-splash .v44-rot-a")
        R["splash_rot_deg_0_8s"] = dtheta(sp0["angle"], sp1["angle"])
        R["splash_rot_measured_ok"] = 8 <= R["splash_rot_deg_0_8s"] <= 20
        pg2.screenshot(path=COVER_SHOT)
        R["audio_responses"] = audio_status[:]
        R["audio_http200"] = any(200 <= x["status"] < 300 and x["url"].startswith("judge_verdict_ko.mp3") for x in audio_status)
        R["play_calls_splash"] = pg2.evaluate("window.__playCalls || []")
        R["audio_play_attempted"] = any("judge_verdict_ko.mp3" in (c.get("src") or "") for c in R["play_calls_splash"])
        R["splash_errors_zero"] = len(e2) == 0
        ctx2.close()

        # ── 2b) 첫 진입 → 건너뛰기 탭: 제스처 안에서 선고 음성 재생 + 홈 정상(정지 아우라) ──
        ctx2b = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                               is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx2b.add_init_script(PLAY_HOOK)
        pg2b = ctx2b.new_page()
        e2b = []
        pg2b.on("console", lambda m: e2b.append(m.text) if m.type == "error" else None)
        pg2b.on("pageerror", lambda e: e2b.append("pageerror: " + str(e)))
        pg2b.goto(BASE, wait_until="domcontentloaded")
        pg2b.wait_for_selector("#splash", state="visible", timeout=8000)
        pg2b.wait_for_timeout(1200)
        pg2b.locator("#splashSkip").tap()
        pg2b.wait_for_function("!document.getElementById('splash')", timeout=5000)
        pg2b.wait_for_selector("#list .card", timeout=20000)
        pg2b.wait_for_timeout(600)
        R["play_calls_skip"] = pg2b.evaluate("window.__playCalls || []")
        R["audio_played_on_tap"] = any("judge_verdict_ko.mp3" in (c.get("src") or "") for c in R["play_calls_skip"])
        R["after_skip_home_ok"] = pg2b.evaluate("""() => { const a = document.querySelector('#v44Aura .v44-rot-a');
          return !!document.getElementById('v44Aura') && getComputedStyle(a).animationName === 'none'
            && document.querySelectorAll('#list .card').length === 24 && document.querySelectorAll('#fbanner .fb-slide').length === 4; }""")
        R["skip_errors_zero"] = len(e2b) == 0
        ctx2b.close()

        # ── 3) prefers-reduced-motion — 메인 정지 유지 ──
        ctx3 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="reduce")
        ctx3.add_init_script(SKIP_SPLASH)
        pg3 = ctx3.new_page()
        e3 = []
        pg3.on("console", lambda m: e3.append(m.text) if m.type == "error" else None)
        pg3.on("pageerror", lambda e: e3.append("pageerror: " + str(e)))
        pg3.goto(BASE, wait_until="domcontentloaded")
        pg3.wait_for_selector("#list .card", timeout=20000)
        pg3.wait_for_timeout(600)
        R["reduced_state"] = pg3.evaluate("window.SemoV44.state()")
        R["reduced_ok"] = (R["reduced_state"]["outer"]["anim"] == "none" and R["reduced_state"]["inner"]["anim"] == "none"
                           and R["reduced_state"]["home"] and R["reduced_state"]["reduce"])
        R["reduced_errors_zero"] = len(e3) == 0
        ctx3.close()

        # ── 4) 데스크톱 1280 — 가로 넘침 0 · 정지 워터마크 유지 ──
        ctx4 = br.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR")
        ctx4.add_init_script(SKIP_SPLASH)
        pg4 = ctx4.new_page()
        pg4.goto(BASE, wait_until="domcontentloaded")
        pg4.wait_for_selector("#list .card", timeout=20000)
        pg4.wait_for_timeout(500)
        R["desktop"] = pg4.evaluate("""() => ({ overflow: document.documentElement.scrollWidth - window.innerWidth,
          aura: !!document.getElementById('v44Aura'), opacity: parseFloat(getComputedStyle(document.getElementById('v44Aura')).opacity),
          anim: getComputedStyle(document.querySelector('#v44Aura .v44-rot-a')).animationName })""")
        R["desktop_ok"] = R["desktop"]["overflow"] <= 0 and R["desktop"]["aura"] and R["desktop"]["anim"] == "none"
        ctx4.close()
        br.close()
finally:
    if srv:
        srv.terminate()

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(R, f, ensure_ascii=False, indent=1)

print(json.dumps(R, ensure_ascii=False, indent=1)[:8000])
print("\n== 요약 ==")
checks = ["aura_home_present", "home_anim_none", "home_opacity_ok", "aura_bg_ok", "home_static_ok",
          "contrast_home_ok", "hit_home_ok", "palette_navy_ok", "palette_gold_ok", "palette_sheet_ok", "total_ok", "rail_ok", "no_hscroll",
          "sagi_top_ok", "sagi_toast_ok", "sheet_aura_ok", "sheet_static_ok", "sheet_opacity_ok", "sheet_ok",
          "comic_grounded", "contrast_sheet_ok", "hit_sheet_ok", "sheet_static_measured_ok", "modal_closed",
          "curated_both_ok", "errors_zero",
          "splash_aura_present", "splash_rot_ok", "splash_rot_measured_ok", "splash_aura_ok2",
          "audio_http200", "audio_play_attempted", "splash_errors_zero",
          "audio_played_on_tap", "after_skip_home_ok", "skip_errors_zero",
          "reduced_ok", "reduced_errors_zero", "desktop_ok"]
for c in checks:
    print(("PASS " if R.get(c) else "FAIL ") + c, "" if R.get(c) else R.get(c))
print("SHOT:", MAIN_SHOT, SHEET_SHOT, COVER_SHOT, SAGI_SHOT)
print("JSON:", OUT_JSON)
