"""세모판 오프닝(법원 문 열림 → 법정 입장) 로컬/라이브 검수 (Playwright 390×844).

확인하는 것
- 첫 진입: 법원 문(양개 3D) · 금빛 틈새 · 박공/기둥 · 법정 홀 · 건너뛰기 버튼이 뜨고 수록 건수가 `124,862건`
- 타임라인: 문 열림(semopan:doors-open) ≈0.56초, 자동 닫힘(제거) ≈2.36초 (2.2~2.8초 범위)
- 오프닝 음성: 문 열림 이벤트에서 Audio.play() 1회 시도 · 🔇(localStorage semopan_sound=0)면 재생 안 함
- 스킵: 「건너뛰기」 버튼·화면 탭 모두 즉시 닫힘
- 세션 1회: 새로고침하면 안 뜸
- prefers-reduced-motion: 3D 없이 짧게 닫힘
- 메인 화면: 124,862건 유지 · 가로 오버플로 0 · 콘솔 오류 0
- 스크린샷 3장 저장(① 문 닫힘+금빛 틈새 ② 문 절반 열림 3D 입장 ③ 메인 진입)

실행: LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 tools/test_splash.py [BASE] [SHOT_DIR]
"""
import json
import os
import socket
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

PORT = 8776
ROOT = "/workspace/panrye"
BASE = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{PORT}/"
SHOT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/semopan"
LIVE = "127.0.0.1" not in BASE
os.makedirs(SHOT, exist_ok=True)

EVENTS = """
(function(){
  window.__ev = [];
  ['semopan:doors-open','semopan:splash-closed'].forEach(n => window.addEventListener(n, e => {
    window.__ev.push({name:n, t:Math.round(performance.now()), tap:!!(e.detail&&e.detail.tap)});
  }));
  window.__removedAt = null;
  document.addEventListener('DOMContentLoaded', () => {
    window.__dcl = Math.round(performance.now());
    try {
      new MutationObserver(() => {
        if (!document.getElementById('splash') && window.__removedAt === null) window.__removedAt = Math.round(performance.now());
      }).observe(document.body, {childList:true});
    } catch(e) {}
  });
  window.__plays = [];
  const _play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function(){
    window.__plays.push({src:this.src.split('/').pop(), t:Math.round(performance.now())});
    try { return Promise.resolve(); } catch(e) { return _play.call(this); }
  };
})();
"""
HOLD_TIMERS = """
(function(){
  window.setTimeout = function(fn, ms){ (window.__held = window.__held || []).push(ms); return 0; };
})();
"""
SCRUB = """
async (t) => {
  const anims = document.getAnimations();
  anims.forEach(a => { try { a.pause(); } catch(e){} });
  await Promise.all(anims.map(a => a.ready.catch(()=>{})));
  anims.forEach(a => { try { a.currentTime = t; } catch(e){} });
  return anims.map(a => a.animationName);
}
"""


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

        # ── 1) 모바일 390×844: 실시간 타임라인·음성·메인 화면 ──
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx.add_init_script(EVENTS)
        pg = ctx.new_page()
        errs, fails = [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}")
              if "abacus" not in r.url and "favicon" not in r.url and "ERR_ABORTED" not in str(r.failure) else None)

        pg.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg.wait_for_selector("#splash", state="visible", timeout=8000)
        R["splash_visible_first_visit"] = True
        R["splash_parts"] = pg.evaluate("""() => ({
          doors: document.querySelectorAll('#splash .door').length,
          doors3d: getComputedStyle(document.querySelector('#splash .gate-doors')).perspective,
          seam: !!document.querySelector('#splash .gate-seam'),
          pediment: !!document.querySelector('#splash .pediment'),
          hall: !!document.querySelector('#splash .court-hall'),
          skip: (document.querySelector('#splashSkip')||{}).innerText,
          z: getComputedStyle(document.querySelector('#splash')).zIndex,
          locked: getComputedStyle(document.body).overflow
        })""")
        pg.wait_for_function("document.querySelector('#splashCount') && document.querySelector('#splashCount').textContent.includes('건')", timeout=5000)
        R["splash_count"] = pg.inner_text("#splashCount").strip()

        t0 = time.time()
        pg.wait_for_selector("#splash", state="detached", timeout=7000)
        R["auto_closed_ms"] = int((time.time() - t0) * 1000)
        ev = pg.evaluate("window.__ev")
        R["events"] = ev
        opens = [e for e in ev if e["name"] == "semopan:doors-open"]
        closed = [e for e in ev if e["name"] == "semopan:splash-closed"]
        R["door_open_event_tap"] = opens[0]["tap"] if opens else None
        R["splash_closed_event_tap"] = closed[0]["tap"] if closed else None
        R["door_open_before_close"] = bool(opens and closed and opens[0]["t"] < closed[0]["t"])
        R["door_open_at_ms_from_nav"] = opens[0]["t"] if opens else None
        R["splash_closed_event_at_ms_from_nav"] = closed[0]["t"] if closed else None
        R["splash_removed_at_ms_from_nav"] = pg.evaluate("window.__removedAt")
        R["opening_span_open_to_close_ms"] = (closed[0]["t"] - opens[0]["t"]) if (opens and closed) else None
        R["plays"] = pg.evaluate("window.__plays")
        R["audio_played_once_on_open"] = len(R["plays"]) == 1 and R["plays"][0]["src"].startswith("intro_ko.mp3")

        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(400)
        R["count_total"] = pg.inner_text("#count b").strip()
        R["cards_rendered"] = pg.eval_on_selector_all("#list .card", "e=>e.length")
        R["overflow_x"] = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        R["scroll_unlocked"] = pg.evaluate("getComputedStyle(document.body).overflow")
        R["console_errors"] = errs
        R["request_failures"] = fails

        # 세션 1회 — 같은 세션에서 다시 열면 안 뜸(?opening=1 없는 주소)
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_timeout(500)
        R["hidden_on_same_session_revisit"] = pg.evaluate("!document.querySelector('#splash')")
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_timeout(500)
        R["hidden_after_reload_same_session"] = pg.evaluate("!document.querySelector('#splash')")
        pg.wait_for_selector("#list .card", timeout=30000)

        # ?q= 프리필 회귀 (기존 로직 보존)
        pg.goto(BASE + "?q=" + __import__("urllib.parse").parse.quote("전세사기"), wait_until="domcontentloaded")
        pg.wait_for_function("document.querySelector('#q') && document.querySelector('#q').value === '전세사기'", timeout=8000)
        pg.wait_for_timeout(600)
        R["q_prefill_value"] = pg.input_value("#q")
        R["q_prefill_cards"] = pg.eval_on_selector_all("#list .card", "e=>e.length")
        ctx.close()

        # ── 2) 🔇 OFF: 문이 열려도 음성 재생 시도 안 함 ──
        ctx2 = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx2.add_init_script("localStorage.setItem('semopan_sound','0');")
        ctx2.add_init_script(EVENTS)
        pg2 = ctx2.new_page()
        pg2.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg2.wait_for_selector("#splash", state="visible", timeout=8000)
        pg2.wait_for_selector("#splash", state="detached", timeout=7000)
        R["plays_when_sound_off"] = pg2.evaluate("window.__plays")
        R["audio_off_respected"] = len(R["plays_when_sound_off"]) == 0
        ctx2.close()

        # ── 3) 건너뛰기 버튼: 즉시 닫힘 ──
        ctx3 = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx3.add_init_script(EVENTS)
        pg3 = ctx3.new_page()
        pg3.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg3.wait_for_selector("#splashSkip", state="visible", timeout=8000)
        t1 = time.time()
        pg3.click("#splashSkip")
        pg3.wait_for_selector("#splash", state="detached", timeout=2000)
        R["closed_by_skip_btn_ms"] = int((time.time() - t1) * 1000)
        ev3 = pg3.evaluate("window.__ev")
        R["skip_events"] = ev3
        R["skip_plays"] = pg3.evaluate("window.__plays")
        R["skip_tap_flag"] = next((e["tap"] for e in ev3 if e["name"] == "semopan:doors-open"), None)
        ctx3.close()

        # ── 4) 화면 탭: 즉시 닫힘 ──
        ctx4 = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        pg4 = ctx4.new_page()
        pg4.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg4.wait_for_selector("#splash", state="visible", timeout=8000)
        t2 = time.time()
        pg4.mouse.click(195, 500)
        pg4.wait_for_selector("#splash", state="detached", timeout=2000)
        R["closed_by_tap_ms"] = int((time.time() - t2) * 1000)
        ctx4.close()

        # ── 5) prefers-reduced-motion: 3D 없이 짧게 ──
        ctx5 = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                              locale="ko-KR", reduced_motion="reduce")
        pg5 = ctx5.new_page()
        pg5.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg5.wait_for_selector("#splash", state="visible", timeout=8000)
        pg5.wait_for_timeout(120)
        R["reduced_motion_door_anims"] = pg5.evaluate("document.getAnimations().filter(a=>a.animationName && a.animationName.startsWith('doorOpen')).length")
        t3 = time.time()
        pg5.wait_for_selector("#splash", state="detached", timeout=4000)
        R["reduced_motion_closed_ms"] = int((time.time() - t3) * 1000)
        ctx5.close()

        # ── 6) 스크린샷 3장 (실제 페이지의 CSS 애니메이션을 시점 고정해 캡처) ──
        ctx6 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx6.add_init_script(HOLD_TIMERS)
        pg6 = ctx6.new_page()
        pg6.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg6.wait_for_selector("#splash", state="visible", timeout=8000)
        pg6.wait_for_timeout(300)
        pg6.evaluate(SCRUB, 300)
        shot1 = os.path.join(SHOT, "오프닝-1-문-닫힘-금빛틈새.png")
        pg6.screenshot(path=shot1)
        pg6.evaluate("() => document.querySelector('#splash').classList.add('is-open')")
        pg6.evaluate(SCRUB, 600)   # 문이 절반쯤 열린 3D 입장 순간
        shot2 = os.path.join(SHOT, "오프닝-2-문-절반-3D입장.png")
        pg6.screenshot(path=shot2)
        # 완전히 열려 메인으로 진입한 화면 — 실제 타임라인대로 닫은 뒤 촬영
        pg6.evaluate("() => { document.querySelector('#splash')?.remove(); document.documentElement.classList.remove('splash-lock'); }")
        pg6.wait_for_selector("#list .card", timeout=30000)
        pg6.wait_for_timeout(500)
        shot3 = os.path.join(SHOT, "오프닝-3-메인-진입.png")
        pg6.screenshot(path=shot3)
        ctx6.close()

        br.close()
        R["shots"] = [shot1, shot2, shot3]
finally:
    if srv:
        srv.terminate()

print(json.dumps(R, ensure_ascii=False, indent=2))
