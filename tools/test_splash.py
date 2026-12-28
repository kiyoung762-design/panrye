"""세모판 오프닝(실사 법원 대문 10초 영상 → 법정 홀 → 금빛 타이틀) 로컬/라이브 검수 (Playwright 390×844).

확인하는 것
- 첫 진입: 실사 영상 <video> 로드(720×1280·10.0초·muted/playsinline/poster), 실제 재생 시간(currentTime) 진행
- 타임라인: 문 열림(semopan:doors-open)은 영상 ≈1.7초 부근 → 5.9초 금빛 타이틀 「세모판 · 세상의 모든 판례 · 124,862건」 페이드인 → ≈9.7~10.3초 자동 페이드아웃·제거
- 오프닝 음성: 문 열림 이벤트에서 intro_ko.mp3 play() 1회 · 🔇(localStorage semopan_sound=0)면 재생 안 함
- 건너뛰기 버튼·화면 탭 모두 즉시(≈0.2초) 닫힘
- 세션 1회: 새로고침하면 안 뜸 · ?opening=1로 다시 보기
- prefers-reduced-motion: 영상 재생 없이 포스터 정지 화면+타이틀만 짧게
- 영상 실패(요청 차단) 시 기존 CSS 3D 법원 문으로 안전 폴백(약 2.4초)
- 메인 화면: 124,862건 유지 · PROMO_FREE_OPEN(구독 안내 0) · 가로 오버플로 0 · 콘솔 오류 0
- 스크린샷 3장 저장(① 닫힌 실사 대문 첫 프레임 ② 문이 열리는 중간 프레임 ③ 법정 홀+금빛 타이틀 후반 프레임)

실행: LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 tools/test_splash.py [BASE] [SHOT_DIR]
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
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
    const v = document.getElementById('splashVideo');
    window.__ev.push({name:n, t:Math.round(performance.now()), tap:!!(e.detail&&e.detail.tap), vt:v ? +v.currentTime.toFixed(2) : null});
  }));
  window.__removedAt = null;
  document.addEventListener('DOMContentLoaded', () => {
    try {
      new MutationObserver(() => {
        if (!document.getElementById('splash') && window.__removedAt === null) window.__removedAt = Math.round(performance.now());
      }).observe(document.body, {childList:true});
    } catch(e) {}
  });
  window.__plays = [];
  const _play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function(){
    window.__plays.push({src:(this.currentSrc || this.src || '').split('/').pop().split('?')[0], t:Math.round(performance.now())});
    try { return _play.call(this); } catch(e) { return Promise.resolve(); }
  };
})();
"""
HOLD_TIMERS = """
(function(){
  window.setTimeout = function(fn, ms){ return 0; };
})();
"""
VIDEO_STATE = """() => {
  const v = document.getElementById('splashVideo');
  const sp = document.getElementById('splash');
  if (!v || !sp) return null;
  const cs = getComputedStyle(v), r = v.getBoundingClientRect();
  const t = document.querySelector('.splash-vtitle');
  return {
    readyState: v.readyState, currentTime: +v.currentTime.toFixed(2), duration: +v.duration.toFixed(2),
    paused: v.paused, muted: v.muted, autoplay: v.autoplay, loop: v.loop,
    videoWidth: v.videoWidth, videoHeight: v.videoHeight,
    poster: v.getAttribute('poster'), src: v.currentSrc.split('/').pop(),
    display: cs.display, objectFit: cs.objectFit,
    rect: {w: Math.round(r.width), h: Math.round(r.height)},
    cls: sp.className,
    titleOpacity: t ? +getComputedStyle(t).opacity : null,
    titleText: t ? t.innerText.replace(/\\s+/g,' ').trim() : null,
    countText: (document.querySelector('.splash-vtitle .js-splash-count') || {}).textContent || null
  };
}"""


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


def pause_at(pg, t):
    """영상이 t초에 도달하면 rAF 타이밍으로 즉시 일시정지하고 도달한 시각을 돌려준다(실시간 재생 캡처)."""
    return pg.evaluate("""(t) => new Promise(res => {
      const v = document.getElementById('splashVideo');
      const step = () => {
        if (v.ended || v.currentTime >= t) { v.pause(); res(+v.currentTime.toFixed(2)); return; }
        requestAnimationFrame(step);
      };
      const p = v.play();
      if (p && p.catch) p.catch(()=>{});
      requestAnimationFrame(step);
    })""", t)


R = {}
srv = None if LIVE else serve()
try:
    with sync_playwright() as p:
        br = p.chromium.launch()

        # ── 0) 영상·포스터 에셋 스펙 (HTTP) ──
        ctx0 = br.new_context()
        pg0 = ctx0.new_page()
        pg0.goto(BASE, wait_until="domcontentloaded")
        R["asset_video"] = pg0.evaluate("""async () => {
          const r = await fetch('assets/video/court-door.mp4', {method:'HEAD'});
          return {status:r.status, len:+(r.headers.get('content-length')||0)};
        }""")
        R["asset_poster"] = pg0.evaluate("""async () => {
          const r = await fetch('assets/video/court-door-poster.jpg', {method:'HEAD'});
          return {status:r.status, len:+(r.headers.get('content-length')||0)};
        }""")
        R["asset_video_mb"] = round(R["asset_video"]["len"] / 1048576, 2)
        ctx0.close()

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

        t_nav = time.time()
        pg.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg.wait_for_selector("#splash", state="visible", timeout=8000)
        R["splash_visible_first_visit"] = True
        pg.wait_for_function("document.querySelector('#splashVideo') && document.querySelector('#splashVideo').readyState >= 2", timeout=10000)
        R["video_loaded_ms_from_nav"] = int((time.time() - t_nav) * 1000)
        pg.wait_for_function("document.querySelector('#splashVideo').currentTime > 0.05", timeout=5000)
        s1 = pg.evaluate(VIDEO_STATE)
        pg.wait_for_timeout(900)
        s2 = pg.evaluate(VIDEO_STATE)
        R["video_state_early"] = s1
        R["video_advances"] = s2["currentTime"] > s1["currentTime"] + 0.4
        R["video_spec_ok"] = (s1["videoWidth"] == 720 and s1["videoHeight"] == 1280
                              and abs(s1["duration"] - 10.0) < 0.15 and s1["muted"] and s1["autoplay"]
                              and not s1["loop"] and (not s1["paused"] or s2["currentTime"] > s1["currentTime"]))
        R["video_poster_ok"] = "court-door-poster.jpg" in (s1["poster"] or "")
        R["video_covers_viewport"] = (s1["rect"]["w"] >= 389 and s1["rect"]["h"] >= 843 and s1["display"] != "none")
        R["before_title_hidden"] = (s1["titleOpacity"] is not None and s1["titleOpacity"] < 0.05) if "show-title" not in s1["cls"] else None

        pg.wait_for_function("document.querySelector('#splash') && document.querySelector('#splash').classList.contains('show-title')", timeout=9000)
        R["title_shown_at_s"] = round((time.time() - t_nav), 2)
        R["state_at_title_show"] = pg.evaluate(VIDEO_STATE)
        pg.wait_for_timeout(1100)
        R["state_with_title_visible"] = pg.evaluate(VIDEO_STATE)

        pg.wait_for_selector("#splash", state="detached", timeout=8000)
        R["auto_closed_ms_from_nav"] = int((time.time() - t_nav) * 1000)
        ev = pg.evaluate("window.__ev")
        R["events"] = ev
        opens = [e for e in ev if e["name"] == "semopan:doors-open"]
        closed = [e for e in ev if e["name"] == "semopan:splash-closed"]
        R["door_open_event_tap"] = opens[0]["tap"] if opens else None
        R["splash_closed_event_tap"] = closed[0]["tap"] if closed else None
        R["door_open_before_close"] = bool(opens and closed and opens[0]["t"] < closed[0]["t"])
        R["door_open_video_time_s"] = opens[0]["vt"] if opens else None
        R["splash_closed_video_time_s"] = closed[0]["vt"] if closed else None
        R["door_open_at_ms_from_nav"] = opens[0]["t"] if opens else None
        R["splash_removed_at_ms_from_nav"] = pg.evaluate("window.__removedAt")
        R["title_visible_span_ms"] = (closed[0]["t"] - opens[0]["t"]) if (opens and closed) else None
        plays = pg.evaluate("window.__plays")
        R["plays"] = plays
        intro_plays = [x for x in plays if x["src"].startswith("intro_ko.mp3")]
        R["audio_played_once_on_open"] = len(intro_plays) == 1
        R["audio_play_aligns_with_door_open"] = bool(intro_plays and opens and abs(intro_plays[0]["t"] - opens[0]["t"]) <= 300)

        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(500)
        R["count_total"] = pg.inner_text("#count b").strip()
        R["cards_rendered"] = pg.eval_on_selector_all("#list .card", "e=>e.length")
        R["overflow_x"] = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        R["scroll_unlocked"] = pg.evaluate("getComputedStyle(document.body).overflow")
        R["console_errors"] = errs
        R["request_failures"] = fails

        # PROMO_FREE_OPEN 유지 — 구독 안내 0
        body_txt = pg.inner_text("body")
        R["promo"] = pg.evaluate("""() => ({
          proBtnHidden: (() => { const b = document.querySelector('#proBtn'); return !b || b.hidden || getComputedStyle(b).display === 'none'; })(),
          teaserBarHidden: (() => { const b = document.querySelector('#teaserBar'); return !b || b.hidden || getComputedStyle(b).display === 'none'; })(),
          proModalCount: document.querySelectorAll('.spp-ov').length,
          promoSwitch: (window.SEMOPRO && window.SEMOPRO.CONFIG) ? window.SEMOPRO.CONFIG.PROMO_FREE_OPEN : null,
          teaserClockNotStarted: localStorage.getItem('semopan_teaser_v1') === null
        })""")
        R["promo_no_subs_word"] = ("구독" not in body_txt)
        R["promo_ok"] = (R["promo"]["proBtnHidden"] and R["promo"]["teaserBarHidden"]
                         and R["promo"]["proModalCount"] == 0 and R["promo_no_subs_word"]
                         and R["promo"]["teaserClockNotStarted"])

        # 세션 1회 — 같은 세션에서 다시 열면 안 뜸(?opening=1 없는 주소)
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_timeout(500)
        R["hidden_on_same_session_revisit"] = pg.evaluate("!document.querySelector('#splash')")
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_timeout(500)
        R["hidden_after_reload_same_session"] = pg.evaluate("!document.querySelector('#splash')")
        pg.wait_for_selector("#list .card", timeout=30000)

        # ?q= 프리필 회귀 (기존 로직 보존)
        pg.goto(BASE + "?q=" + urllib.parse.quote("전세사기"), wait_until="domcontentloaded")
        pg.wait_for_function("document.querySelector('#q') && document.querySelector('#q').value === '전세사기'", timeout=8000)
        pg.wait_for_timeout(600)
        R["q_prefill_value"] = pg.input_value("#q")
        R["q_prefill_cards"] = pg.eval_on_selector_all("#list .card", "e=>e.length")
        ctx.close()

        # ── 2) 🔇 OFF: 문이 열려도 오프닝 음성 재생 시도 안 함 ──
        ctx2 = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx2.add_init_script("localStorage.setItem('semopan_sound','0');")
        ctx2.add_init_script(EVENTS)
        pg2 = ctx2.new_page()
        pg2.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg2.wait_for_selector("#splash", state="visible", timeout=8000)
        pg2.wait_for_function("window.__ev.some(e => e.name === 'semopan:doors-open')", timeout=9000)
        pg2.wait_for_timeout(500)
        plays2 = pg2.evaluate("window.__plays")
        R["plays_when_sound_off"] = plays2
        R["audio_off_respected"] = len([x for x in plays2 if x["src"].startswith("intro_ko.mp3")]) == 0
        pg2.click("#splashSkip")
        pg2.wait_for_selector("#splash", state="detached", timeout=2000)
        ctx2.close()

        # ── 3) 건너뛰기 버튼: 즉시 닫힘 (~0.2초) ──
        ctx3 = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx3.add_init_script(EVENTS)
        pg3 = ctx3.new_page()
        pg3.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg3.wait_for_selector("#splashSkip", state="visible", timeout=8000)
        pg3.wait_for_timeout(300)
        t1 = time.time()
        pg3.click("#splashSkip")
        pg3.wait_for_selector("#splash", state="detached", timeout=2000)
        R["closed_by_skip_btn_ms"] = int((time.time() - t1) * 1000)
        ev3 = pg3.evaluate("window.__ev")
        R["skip_events"] = ev3
        R["skip_plays"] = pg3.evaluate("window.__plays")
        R["skip_tap_flag"] = next((e["tap"] for e in ev3 if e["name"] == "semopan:doors-open"), None)
        R["skip_closes_fast"] = R["closed_by_skip_btn_ms"] <= 700
        ctx3.close()

        # ── 4) 화면 탭: 즉시 닫힘 ──
        ctx4 = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        pg4 = ctx4.new_page()
        pg4.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg4.wait_for_selector("#splash", state="visible", timeout=8000)
        pg4.wait_for_timeout(300)
        t2 = time.time()
        pg4.mouse.click(195, 500)
        pg4.wait_for_selector("#splash", state="detached", timeout=2000)
        R["closed_by_tap_ms"] = int((time.time() - t2) * 1000)
        ctx4.close()

        # ── 5) prefers-reduced-motion: 영상 재생 없이 포스터+타이틀만 짧게 ──
        ctx5 = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                              locale="ko-KR", reduced_motion="reduce")
        ctx5.add_init_script(EVENTS)
        pg5 = ctx5.new_page()
        pg5.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg5.wait_for_selector("#splash", state="visible", timeout=8000)
        pg5.wait_for_timeout(150)
        R["reduced_state"] = pg5.evaluate("""() => {
          const sp = document.getElementById('splash'), v = document.getElementById('splashVideo');
          const t = document.querySelector('.splash-vtitle');
          return {
            cls: sp.className,
            videoDisplay: getComputedStyle(v).display,
            videoPaused: v.paused,
            videoTime: +v.currentTime.toFixed(2),
            bgImage: getComputedStyle(sp).backgroundImage.includes('court-door-poster.jpg'),
            titleOpacity: +getComputedStyle(t).opacity,
            titleText: t.innerText.replace(/\\s+/g,' ').trim(),
            skipVisible: !!document.querySelector('#splashSkip')
          };
        }""")
        t3 = time.time()
        pg5.wait_for_selector("#splash", state="detached", timeout=4000)
        R["reduced_motion_closed_ms"] = int((time.time() - t3) * 1000)
        R["reduced_plays"] = pg5.evaluate("window.__plays")
        ctx5.close()

        # ── 6) 영상 실패(요청 차단) → 기존 CSS 3D 법원 문 폴백 ──
        ctx7 = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx7.add_init_script(EVENTS)
        ctx7.route("**/assets/video/court-door.mp4*", lambda route: route.abort())
        pg7 = ctx7.new_page()
        pg7.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg7.wait_for_selector("#splash", state="visible", timeout=8000)
        pg7.wait_for_function("document.querySelector('#splash').classList.contains('is-fallback')", timeout=6000)
        R["fallback_state"] = pg7.evaluate("""() => {
          const sp = document.getElementById('splash'), v = document.getElementById('splashVideo');
          const sc = document.querySelector('#splash .splash-scene');
          return {
            cls: sp.className,
            videoDisplay: getComputedStyle(v).display,
            sceneDisplay: getComputedStyle(sc).display,
            sceneDoors: document.querySelectorAll('#splash .door').length,
            skipVisible: !!document.querySelector('#splashSkip')
          };
        }""")
        t4 = time.time()
        pg7.wait_for_selector("#splash", state="detached", timeout=5000)
        R["fallback_closed_ms"] = int((time.time() - t4) * 1000)
        R["fallback_events"] = pg7.evaluate("window.__ev")
        ctx7.close()

        # ── 7) 스크린샷 3장 (실제 재생 중 시점을 rAF로 고정해 캡처 — 로컬·라이브 동일) ──
        ctx6 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx6.add_init_script(HOLD_TIMERS)
        pg6 = ctx6.new_page()
        pg6.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg6.wait_for_selector("#splash", state="visible", timeout=8000)
        pg6.wait_for_function("document.querySelector('#splashVideo').readyState >= 2 && document.querySelector('#splashVideo').currentTime > 0.02", timeout=10000)

        # ① 닫힌 실사 대문 첫 프레임(문이 열리기 전 ≈0.2초에서 즉시 정지)
        R["shot1_video_time"] = pause_at(pg6, 0.15)
        pg6.evaluate("() => document.getElementById('splash').classList.remove('show-title')")
        pg6.wait_for_timeout(120)
        shot1 = os.path.join(SHOT, "오프닝-실사-1-닫힌-대문-첫프레임.png")
        R["shot_cls_at_shot1"] = pg6.evaluate("() => document.getElementById('splash').className")
        pg6.screenshot(path=shot1)

        # 두 문짝이 천천히 열리며 법정 홀이 드러나는 중간 프레임
        R["shot2_video_time"] = pause_at(pg6, 2.6)
        pg6.wait_for_timeout(120)
        shot2 = os.path.join(SHOT, "오프닝-실사-2-문-열리는-중.png")
        pg6.screenshot(path=shot2)

        # 법정 홀 깊숙이 들어가며 금빛 타이틀이 떠오른 후반 프레임
        R["shot3_video_time"] = pause_at(pg6, 8.4)
        pg6.evaluate("() => document.getElementById('splash').classList.add('show-title')")
        pg6.wait_for_timeout(1200)
        R["shot3_title_opacity"] = pg6.evaluate("() => +getComputedStyle(document.querySelector('.splash-vtitle')).opacity")
        shot3 = os.path.join(SHOT, "오프닝-실사-3-법정홀-금빛-타이틀.png")
        pg6.screenshot(path=shot3)
        ctx6.close()

        br.close()
        R["shots"] = [shot1, shot2, shot3]
finally:
    if srv:
        srv.terminate()

# ── 종합 판정 ──
checks = {
    "video_spec_ok": R.get("video_spec_ok"),
    "video_advances": R.get("video_advances"),
    "video_poster_ok": R.get("video_poster_ok"),
    "video_covers_viewport": R.get("video_covers_viewport"),
    "video_size_2_4mb": 2.0 <= R.get("asset_video_mb", 0) <= 4.0,
    "door_open_1.5_2.5s": R.get("door_open_video_time_s") is not None and 1.5 <= R["door_open_video_time_s"] <= 2.5,
    "title_shown_5.5_6.5s": R.get("state_at_title_show") is not None and 5.5 <= R["state_at_title_show"]["currentTime"] <= 6.6,
    "title_text_ok": bool(R.get("state_with_title_visible")) and all(k in R["state_with_title_visible"]["titleText"] for k in ["세모판", "세상의 모든 판례", "124,862건"]),
    "title_opacity_1": bool(R.get("state_with_title_visible")) and R["state_with_title_visible"]["titleOpacity"] >= 0.95,
    "auto_close_span_ok": 7300 <= ((R.get("splash_removed_at_ms_from_nav") or 0) - (R.get("door_open_at_ms_from_nav") or 0)) <= 9500,
    "close_video_time_ge_9.5": (R.get("splash_closed_video_time_s") or 0) >= 9.5,
    "audio_played_once_on_open": R.get("audio_played_once_on_open"),
    "audio_aligns_door_open": R.get("audio_play_aligns_with_door_open"),
    "audio_off_respected": R.get("audio_off_respected"),
    "skip_closes_fast": R.get("skip_closes_fast"),
    "skip_tap_flag": R.get("skip_tap_flag") is True,
    "tap_closes_fast": R.get("closed_by_tap_ms", 9999) <= 700,
    "hidden_on_revisit": R.get("hidden_on_same_session_revisit") and R.get("hidden_after_reload_same_session"),
    "q_prefill": R.get("q_prefill_value") == "전세사기" and R.get("q_prefill_cards", 0) > 0,
    "count_124862": R.get("count_total") == "124,862",
    "promo_ok": R.get("promo_ok"),
    "overflow_0": R.get("overflow_x", 1) <= 0,
    "scroll_unlocked": R.get("scroll_unlocked") != "hidden",
    "console_errors_0": R.get("console_errors") == [],
    "request_failures_0": R.get("request_failures") == [],
    "reduced_ok": bool(R.get("reduced_state")) and R["reduced_state"]["videoDisplay"] == "none"
                   and R["reduced_state"]["bgImage"] and R["reduced_state"]["titleOpacity"] >= 0.95
                   and R["reduced_state"]["videoTime"] == 0 and R.get("reduced_motion_closed_ms", 9999) <= 1800,
    "fallback_ok": bool(R.get("fallback_state")) and R["fallback_state"]["videoDisplay"] == "none"
                   and R["fallback_state"]["sceneDisplay"] != "none" and R["fallback_state"]["sceneDoors"] == 2
                   and 1500 <= R.get("fallback_closed_ms", 0) <= 3500,
    "shot3_title_opacity": R.get("shot3_title_opacity", 0) >= 0.95,
    "shots_video_times_ok": (R.get("shot1_video_time", 99) < 1.5 and 2.3 <= R.get("shot2_video_time", 0) <= 4.2
                             and 7.8 <= R.get("shot3_video_time", 0) <= 9.6),
    "shots_not_fallback": R.get("shot_cls_at_shot1", "").find("is-fallback") < 0,
}
R["checks"] = checks
R["all_ok"] = all(v is True for v in checks.values())

print(json.dumps(R, ensure_ascii=False, indent=2))
