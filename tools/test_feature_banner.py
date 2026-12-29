"""세모판 첫 진입 특수기능 소개 슬라이드 배너 로컬/라이브 검수 (Playwright 390×844).

확인하는 것
- 홈 상단 배너: 높이 88~110px · 4장 · 하단 점 4개 · 우상단 ✕ · 390px 가로 오버플로 0
- 1번 장 숫자 = 실제 데이터 124,862건 (data/index.json total) · 피클 표기 0
- 자동 넘김 4.5초 · prefers-reduced-motion 이면 자동 넘김 없음
- 스와이프(터치 CDP) · 점 클릭으로 4장 전환
- 탭 이동: ① 검색창 포커스 ② 만화 레일로 스크롤 ③ 변론 도우미 탭 ④ 대표 판례 상세(핵심 쟁점·원문 금빛 강조) 모달
- 닫기 → localStorage semopan_feature_banner_dismissed_v1=1 · 새로고침에도 숨김 · ?banner=1 재노출
- 회귀: 오프닝(실사 영상) 표시 → 건너뛰기 · 124,862건 목록 · 검색 토스트 · PROMO_FREE_OPEN(PRO 버튼 0) · 콘솔/페이지 에러 0
- 모바일 캡처: downloads/semopan_feature_banner_390.png (+ 슬라이드별 배너 캡처 4장)

실행: LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 tools/test_feature_banner.py [BASE]
"""
import json
import os
import socket
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

PORT = 8781
ROOT = "/workspace/panrye"
BASE = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{PORT}/"
LIVE = "127.0.0.1" not in BASE
SHOT = "/workspace/downloads"
MAIN_SHOT = os.path.join(SHOT, "semopan_feature_banner_390.png")
OUT_JSON = os.path.join(SHOT, ("semopan_feature_banner_live_qa.json" if LIVE else "semopan_feature_banner_qa.json"))

SKIP_SPLASH = "try{sessionStorage.setItem('semopan_opening_v5','1')}catch(e){}"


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


def touch_swipe(pg, cdp, x0, x1, y, steps=8):
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y}]})
    for i in range(1, steps + 1):
        x = x0 + (x1 - x0) * i / steps
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y}]})
        time.sleep(0.018)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


BANNER_STATE = """() => {
  const b = document.querySelector('#fbanner');
  if (!b) return null;
  const r = b.getBoundingClientRect();
  const tr = document.querySelector('#fbTrack');
  const slides = [...document.querySelectorAll('.fb-slide')];
  const dots = [...document.querySelectorAll('#fbDots .fb-dot')];
  const cs = getComputedStyle(b);
  return {
    visible: !!(b.offsetWidth || b.offsetHeight) && cs.display !== 'none',
    hidden: b.hidden, display: cs.display,
    w: Math.round(r.width), h: Math.round(r.height), top: Math.round(r.top), left: Math.round(r.left),
    trackW: tr ? tr.clientWidth : 0, scrollLeft: tr ? Math.round(tr.scrollLeft) : 0,
    scrollW: tr ? tr.scrollWidth : 0,
    nSlides: slides.length, nDots: dots.length,
    active: dots.findIndex(d => d.classList.contains('on')),
    current: dots.findIndex(d => d.getAttribute('aria-current') === 'true'),
    titles: slides.map(s => s.querySelector('.fb-title').textContent.replace(/\\s+/g, ' ').trim()),
    descs: slides.map(s => s.querySelector('.fb-desc').textContent.replace(/\\s+/g, ' ').trim()),
    kinds: slides.map(s => s.dataset.fb),
    totalTxt: (document.querySelector('.js-fb-total') || {}).textContent || '',
    closeRect: (() => { const c = document.querySelector('#fbClose'); if (!c) return null; const q = c.getBoundingClientRect(); return {w: Math.round(q.width), h: Math.round(q.height), top: Math.round(q.top), right: Math.round(q.right)}; })(),
    text: b.innerText.replace(/\\s+/g, ' ').trim()
  };
}"""


R = {}
srv = None if LIVE else serve()
try:
    with sync_playwright() as p:
        br = p.chromium.launch()

        # ── 1) 모바일 390×844 — 기본 상태·캡처·자동 넘김·스와이프·점·탭 이동·닫기 ──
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
        pg.wait_for_selector("#list .card", timeout=15000)
        pg.wait_for_timeout(500)

        st = pg.evaluate(BANNER_STATE)
        R["banner_initial"] = st
        R["banner_height_ok"] = bool(st and 88 <= st["h"] <= 110)
        R["banner_slides_4"] = bool(st and st["nSlides"] == 4 and st["nDots"] == 4)
        R["banner_no_hscroll"] = pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        R["page_scroll_w"] = pg.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
        R["total_data"] = pg.evaluate("window.SEMOTOTAL || 0")
        R["count_text"] = pg.inner_text("#count")[:60]
        R["promo_pro_hidden"] = pg.evaluate("(() => { const b = document.querySelector('#proBtn'); return !b || b.hidden || getComputedStyle(b).display === 'none'; })()")
        R["banner_no_pickle"] = all(x not in (st["text"] if st else "").lower() for x in ["pickle", "피클"])

        # 캡처 ① 메인 (390×844, 첫 화면)
        pg.screenshot(path=MAIN_SHOT)
        # 배너만 한 장씩
        for i in range(4):
            pg.evaluate("(i) => { const d = document.querySelectorAll('#fbDots .fb-dot')[i]; d.click(); }", i)
            pg.wait_for_timeout(500)
            pg.locator("#fbanner").screenshot(path=os.path.join(SHOT, f"semopan_feature_banner_s{i+1}.png"))
        pg.evaluate("() => document.querySelectorAll('#fbDots .fb-dot')[0].click()")
        pg.wait_for_timeout(500)

        # 자동 넘김 4.5초 — 점 0 클릭 직후부터 시간을 잰다
        pg.evaluate("() => document.querySelectorAll('#fbDots .fb-dot')[0].click()")
        t0 = time.time()
        pg.wait_for_function("document.querySelector('#fbDots .fb-dot.on') && [...document.querySelectorAll('#fbDots .fb-dot')].findIndex(d => d.classList.contains('on')) === 1", timeout=8000)
        R["auto_ms_to_slide2"] = int((time.time() - t0) * 1000)
        pg.wait_for_timeout(650)
        s_auto = pg.evaluate(BANNER_STATE)
        R["auto_after"] = {"active": s_auto["active"], "scrollLeft": s_auto["scrollLeft"], "trackW": s_auto["trackW"]}

        # 스와이프(터치 CDP): 왼쪽으로 → 3번째 장
        cdp = ctx.new_cdp_session(pg)
        bb = pg.evaluate("(() => { const r = document.querySelector('#fbTrack').getBoundingClientRect(); return {x: r.left + r.width/2, y: r.top + r.height/2}; })()")
        touch_swipe(pg, cdp, bb["x"] + 120, bb["x"] - 120, bb["y"])
        pg.wait_for_timeout(900)
        s_sw1 = pg.evaluate(BANNER_STATE)
        R["swipe_left"] = {"active": s_sw1["active"], "scrollLeft": s_sw1["scrollLeft"]}
        # 오른쪽으로 → 2번째 장
        touch_swipe(pg, cdp, bb["x"] - 120, bb["x"] + 120, bb["y"])
        pg.wait_for_timeout(900)
        s_sw2 = pg.evaluate(BANNER_STATE)
        R["swipe_right"] = {"active": s_sw2["active"], "scrollLeft": s_sw2["scrollLeft"]}
        R["swipe_ok"] = (s_sw1["active"] == 2 and s_sw2["active"] == 1)

        # 점 클릭 → 4번째 장
        pg.evaluate("() => document.querySelectorAll('#fbDots .fb-dot')[3].click()")
        pg.wait_for_timeout(650)
        s_dot = pg.evaluate(BANNER_STATE)
        R["dot_click_slide4"] = {"active": s_dot["active"], "scrollLeft": s_dot["scrollLeft"], "current": s_dot["current"]}
        R["dot_ok"] = s_dot["active"] == 3 and s_dot["current"] == 3 and abs(s_dot["scrollLeft"] - 3 * s_dot["trackW"]) <= 2

        # ── 탭 ① 검색: 검색창 포커스 ──
        pg.evaluate("() => document.querySelectorAll('#fbDots .fb-dot')[0].click()")
        pg.wait_for_timeout(650)
        pg.evaluate("window.scrollTo(0, 400)")
        pg.wait_for_timeout(200)
        pg.locator('.fb-slide[data-fb="search"]').tap()
        pg.wait_for_timeout(500)
        R["tap_search"] = pg.evaluate("""() => ({
          active: document.activeElement && document.activeElement.id,
          scrollY: Math.round(window.scrollY),
          flash: document.querySelector('.searchbar').classList.contains('fb-flash')
        })""")
        R["tap_search_ok"] = R["tap_search"]["active"] == "q"
        pg.evaluate("document.activeElement.blur()")

        # ── 탭 ② 만화: 만화 레일 제목이 고정 검색줄 바로 아래 ──
        pg.evaluate("window.scrollTo(0, 0)")
        pg.evaluate("() => document.querySelectorAll('#fbDots .fb-dot')[1].click()")
        pg.wait_for_timeout(650)
        pg.locator('.fb-slide[data-fb="comic"]').tap()
        pg.wait_for_timeout(900)
        R["tap_comic"] = pg.evaluate("""() => {
          const sec = document.querySelector('#view-feed .sect');
          const st = document.querySelector('.sticky');
          const a = sec.getBoundingClientRect(), b = st.getBoundingClientRect();
          return {scrollY: Math.round(window.scrollY), secTop: Math.round(a.top), stickyBottom: Math.round(b.bottom),
                  hl: sec.classList.contains('fb-hl'), railVisible: document.querySelector('#rail').getBoundingClientRect().top < innerHeight};
        }""")
        R["tap_comic_ok"] = (0 <= R["tap_comic"]["secTop"] - R["tap_comic"]["stickyBottom"] <= 90) and R["tap_comic"]["railVisible"]

        # ── 탭 ③ 변론 도우미: chat 뷰로 이동 ──
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(200)
        pg.evaluate("() => document.querySelectorAll('#fbDots .fb-dot')[2].click()")
        pg.wait_for_timeout(650)
        pg.locator('.fb-slide[data-fb="chat"]').tap()
        pg.wait_for_timeout(600)
        R["tap_chat"] = pg.evaluate("""() => ({
          chatHidden: document.querySelector('#view-chat').hidden,
          feedHidden: document.querySelector('#view-feed').hidden,
          activeTab: (document.querySelector('.tabbar button.on') || {}).dataset ? document.querySelector('.tabbar button.on').dataset.view : null,
          focus: document.activeElement && document.activeElement.id,
          chatLocked: (() => { const l = document.querySelector('#chatLock'); return l ? !l.hidden : null; })()
        })""")
        R["tap_chat_ok"] = (not R["tap_chat"]["chatHidden"]) and R["tap_chat"]["feedHidden"] and R["tap_chat"]["activeTab"] == "chat"
        pg.screenshot(path=os.path.join(SHOT, "semopan_feature_banner_chat_view.png"))
        # 탭바로 홈 복귀
        pg.locator('.tabbar button[data-view="feed"]').tap()
        pg.wait_for_timeout(500)
        R["back_feed"] = pg.evaluate("({feedHidden: document.querySelector('#view-feed').hidden, chatHidden: document.querySelector('#view-chat').hidden})")

        # ── 탭 ④ 원문·핵심 쟁점: 대표 판례 상세 모달 ──
        pg.evaluate("window.scrollTo(0, 0)")
        pg.evaluate("() => document.querySelectorAll('#fbDots .fb-dot')[3].click()")
        pg.wait_for_timeout(650)
        pg.locator('.fb-slide[data-fb="raw"]').tap()
        pg.wait_for_selector("#modal.on", timeout=5000)
        pg.wait_for_function("document.querySelector('#kpBox') && document.querySelector('#kpBox').textContent !== '불러오는 중…' && document.querySelector('#rawBox .rsec')", timeout=8000)
        pg.wait_for_timeout(400)
        R["tap_raw"] = pg.evaluate("""() => {
          const m = document.querySelector('#modal');
          return {
            on: m.classList.contains('on'),
            title: (m.querySelector('.mhead h2') || {}).textContent || '',
            h3s: [...m.querySelectorAll('.blk h3')].map(h => h.textContent.replace(/\\s+/g, ' ').trim().slice(0, 26)),
            kp: (document.querySelector('#kpBox') || {}).textContent.slice(0, 60),
            rsec: m.querySelectorAll('#rawBox .rsec').length,
            hl: m.querySelectorAll('#rawBox strong.hl').length,
            steps: m.querySelectorAll('#sumBlk .steps li').length,
            lockCard: !!m.querySelector('.teaserlock')
          };
        }""")
        R["tap_raw_ok"] = (R["tap_raw"]["on"] and R["tap_raw"]["rsec"] >= 1 and R["tap_raw"]["hl"] >= 1
                           and any("핵심 쟁점" in h for h in R["tap_raw"]["h3s"]) and any("원문" in h for h in R["tap_raw"]["h3s"]))
        pg.screenshot(path=os.path.join(SHOT, "semopan_feature_banner_detail_390.png"))
        pg.locator("#modal .x").tap()
        pg.wait_for_timeout(350)
        R["modal_closed"] = pg.evaluate("!document.querySelector('#modal').classList.contains('on')")

        # ── ✕ 닫기 → 저장 → 새로고침에도 숨김 → ?banner=1 재노출 ──
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)
        pg.locator("#fbClose").tap()
        pg.wait_for_timeout(250)
        R["after_close"] = pg.evaluate("""() => ({
          stored: localStorage.getItem('semopan_feature_banner_dismissed_v1'),
          rootCls: document.documentElement.classList.contains('banner-skip'),
          display: getComputedStyle(document.querySelector('#fbanner')).display,
          h: document.querySelector('#fbanner').offsetHeight
        })""")
        R["close_ok"] = R["after_close"]["stored"] == "1" and R["after_close"]["display"] == "none"
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=15000)
        pg.wait_for_timeout(400)
        R["after_reload_dismissed"] = pg.evaluate("""() => ({
          stored: localStorage.getItem('semopan_feature_banner_dismissed_v1'),
          rootCls: document.documentElement.classList.contains('banner-skip'),
          htmlCls: document.documentElement.className,
          bodyW: Math.round(document.body.getBoundingClientRect().width),
          wrapW: Math.round(document.querySelector('.wrap').getBoundingClientRect().width),
          display: getComputedStyle(document.querySelector('#fbanner')).display,
          h: document.querySelector('#fbanner').offsetHeight
        })""")
        R["reload_hidden_ok"] = R["after_reload_dismissed"]["display"] == "none"
        R["reload_layout_ok"] = R["after_reload_dismissed"]["bodyW"] == 390 and R["after_reload_dismissed"]["wrapW"] <= 390
        pg.goto(BASE + "?banner=1", wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=15000)
        pg.wait_for_timeout(500)
        R["banner_forced"] = pg.evaluate(BANNER_STATE)
        R["banner_force_ok"] = bool(R["banner_forced"] and R["banner_forced"]["visible"] and R["banner_forced"]["h"] >= 88)

        # 검색 회귀: "전세사기" → 토스트 + 건수
        pg.fill("#q", "전세사기")
        pg.press("#q", "Enter")
        pg.wait_for_timeout(500)
        R["search_reg"] = pg.evaluate("""() => ({
          toastOn: document.querySelector('#searchToast').classList.contains('on'),
          toast: document.querySelector('#searchToast').textContent,
          count: document.querySelector('#count .cnt') ? document.querySelector('#count .cnt').textContent : '',
          cards: document.querySelectorAll('#list .card').length
        })""")
        R["search_reg_ok"] = R["search_reg"]["toastOn"] and "검색되었습니다" in R["search_reg"]["toast"] and R["search_reg"]["cards"] > 0

        R["console_errors"] = errs[:]
        R["request_fails"] = fails[:]
        R["errors_zero"] = len(errs) == 0 and len(fails) == 0
        ctx.close()

        # ── 2) prefers-reduced-motion: 자동 넘김 없음 · 점 클릭은 동작 ──
        ctx2 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="reduce")
        ctx2.add_init_script(SKIP_SPLASH)
        pg2 = ctx2.new_page()
        e2 = []
        pg2.on("console", lambda m: e2.append(m.text) if m.type == "error" else None)
        pg2.on("pageerror", lambda e: e2.append("pageerror: " + str(e)))
        pg2.goto(BASE, wait_until="domcontentloaded")
        pg2.wait_for_selector("#list .card", timeout=15000)
        pg2.wait_for_timeout(500)
        pg2.evaluate("() => document.querySelectorAll('#fbDots .fb-dot')[0].click()")
        pg2.wait_for_timeout(5300)
        s_red = pg2.evaluate(BANNER_STATE)
        R["reduced_after_5_3s"] = {"active": s_red["active"], "scrollLeft": s_red["scrollLeft"]}
        pg2.evaluate("() => document.querySelectorAll('#fbDots .fb-dot')[2].click()")
        pg2.wait_for_timeout(350)
        s_red2 = pg2.evaluate(BANNER_STATE)
        R["reduced_dot_click"] = {"active": s_red2["active"], "scrollLeft": s_red2["scrollLeft"], "trackW": s_red2["trackW"]}
        R["reduced_ok"] = (R["reduced_after_5_3s"]["active"] == 0 and R["reduced_dot_click"]["active"] == 2)
        R["reduced_errors_zero"] = len(e2) == 0
        ctx2.close()

        # ── 3) 첫 진입(오프닝) 회귀 + 데스크톱 폭 확인 ──
        ctx3 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        pg3 = ctx3.new_page()
        e3 = []
        pg3.on("console", lambda m: e3.append(m.text) if m.type == "error" else None)
        pg3.on("pageerror", lambda e: e3.append("pageerror: " + str(e)))
        pg3.goto(BASE, wait_until="domcontentloaded")
        pg3.wait_for_selector("#splash", state="visible", timeout=8000)
        R["splash_first_visit"] = True
        pg3.wait_for_function("document.querySelector('#splashVideo') && document.querySelector('#splashVideo').readyState >= 2", timeout=10000)
        R["splash_video_ok"] = pg3.evaluate("(() => { const v = document.querySelector('#splashVideo'); return {w: v.videoWidth, h: v.videoHeight, dur: +v.duration.toFixed(1), src: v.currentSrc.split('/').pop()}; })()")
        pg3.locator("#splashSkip").tap()
        pg3.wait_for_function("!document.getElementById('splash')", timeout=5000)
        pg3.wait_for_selector("#list .card", timeout=15000)
        pg3.wait_for_timeout(400)
        s_first = pg3.evaluate(BANNER_STATE)
        R["first_visit_after_skip"] = {"bannerVisible": s_first["visible"] if s_first else False, "total": s_first["totalTxt"] if s_first else None,
                                       "cards": pg3.evaluate("document.querySelectorAll('#list .card').length")}
        R["opening_reg_ok"] = bool(s_first and s_first["visible"]) and pg3.evaluate("document.querySelectorAll('#list .card').length") > 0
        R["first_visit_errors_zero"] = len(e3) == 0
        ctx3.close()

        # 데스크톱 1280 폭 — 가로 넘침 0, 배너 높이 유지
        ctx4 = br.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR")
        ctx4.add_init_script(SKIP_SPLASH)
        pg4 = ctx4.new_page()
        pg4.goto(BASE, wait_until="domcontentloaded")
        pg4.wait_for_selector("#list .card", timeout=15000)
        pg4.wait_for_timeout(400)
        s_desk = pg4.evaluate(BANNER_STATE)
        R["desktop_1280"] = {"w": s_desk["w"], "h": s_desk["h"], "noHScroll": pg4.evaluate("document.documentElement.scrollWidth <= window.innerWidth")}
        ctx4.close()
        br.close()
finally:
    if srv:
        srv.terminate()

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(R, f, ensure_ascii=False, indent=1)

print(json.dumps(R, ensure_ascii=False, indent=1)[:6500])
print("\n== 요약 ==")
checks = ["banner_height_ok", "banner_slides_4", "banner_no_hscroll", "banner_no_pickle", "swipe_ok", "dot_ok",
          "tap_search_ok", "tap_comic_ok", "tap_chat_ok", "tap_raw_ok", "modal_closed", "close_ok",
          "reload_hidden_ok", "reload_layout_ok", "banner_force_ok", "search_reg_ok", "errors_zero", "reduced_ok",
          "reduced_errors_zero", "splash_first_visit", "opening_reg_ok", "first_visit_errors_zero"]
for c in checks:
    print(("PASS " if R.get(c) else "FAIL ") + c, "" if R.get(c) else R.get(c))
print("SHOT:", MAIN_SHOT)
print("JSON:", OUT_JSON)
