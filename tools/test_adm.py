"""세모판 — 5단계: 국민권익위원회 중앙행정심판위원회 행정심판재결례 15,405건 통합 + 오프닝 음성 검수 (Playwright 390×844).

확인하는 것
- 표지 숫자 실측 총 건수 · 출처에 중앙행정심판위원회 포함
- 출처 필터 7개(법원 80,481 / 헌재 3,000 / 소비자분쟁조정 1,742 / 금융분쟁조정 983 / 행정심판 15,405 / 법령해석례 8,041)
- 행정심판 카드 `행정심판` 배지 · 상세 원문(주문·청구취지·이유)·국민권익위원회 메타·원문 링크(law.go.kr deccInfoP.do)
- 행정심판 검색(영업정지·정보공개 등), 변론 도우미·PRO 모달의 총 건수(동적), 옛 숫자 없음
- 오프닝 음성: intro_ko.mp3 HTTP 200 · 길이 · 표지 탭 닫힘 시 1회 재생 · 사운드 OFF 시 미재생 · 자동 닫힘 차단 시 첫 터치에 1회 재생(중복 0)
- 콘솔 오류 0 · 실패 요청 0 · HTTP 4xx/5xx 0
- 캡처: /workspace/downloads/semopan-100k-{cover,home,detail,helper}.png

실행: python3 tools/test_adm.py [BASE]   (기본: 로컬 서버 http://127.0.0.1:8769/)
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright

# 2026-12-22 정책 개편: 판례 원문 전문·변론 도우미는 PRO 전용 — 데이터/엔진 검수에서는 게이트를 끄고 본다
GATE_OFF = "() => { try { window.SEMOPRO.CONFIG.TEASER_ENABLED = false; window.SEMOPRO.CONFIG.PAYWALL_ENABLED = false; if (window.refreshTeaserUI) window.refreshTeaserUI(); } catch (e) {} }"

PORT = 8769
SHOT = "/workspace/downloads"
PREFIX = "semopan-100k"
ROOT = "/workspace/panrye"


def port_open(host="127.0.0.1", port=PORT):
    s = socket.socket()
    s.settimeout(0.4)
    try:
        return s.connect_ex((host, port)) == 0
    finally:
        s.close()


def serve():
    if port_open():
        return None
    p = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                         cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        if port_open():
            return p
        time.sleep(0.15)
    p.kill()
    raise RuntimeError("로컬 서버를 띄우지 못했습니다")


BASE = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{PORT}/"
LIVE = "127.0.0.1" not in BASE
srv = None if LIVE else serve()

meta = json.load(open(ROOT + "/data/meta.json", encoding="utf-8"))
TOTAL = meta["total"]            # 109,652
CC = meta["cc_total"]            # 3,000
KCA = meta["kca_total"]          # 1,742
FSS = meta["fss_total"]          # 983
ADM = meta["adm_total"]          # 15,405
EXPC = meta["expc_total"]        # 8,041
COURT = TOTAL - CC - KCA - FSS - ADM - EXPC   # 80,481
LOCAL_MP3 = ROOT + "/assets/audio/intro_ko.mp3"

AUDIO_HOOK = """
(() => {
  const orig = HTMLMediaElement.prototype.play;
  window.__plays = []; window.__playOk = 0; window.__playErr = [];
  HTMLMediaElement.prototype.play = function() {
    window.__plays.push({ src: String(this.src || ''), tag: this.tagName, t: Date.now() });
    if (window.__blockOnce) {
      window.__blockOnce = false;
      window.__playErr.push('NotAllowedError');
      try { return Promise.reject(new DOMException('blocked by test', 'NotAllowedError')); } catch (e) {}
    }
    let p;
    try { p = orig.apply(this, arguments); } catch (e) { window.__playErr.push(String(e && e.name || e)); throw e; }
    if (p && p.then) {
      p.then(() => { window.__playOk++; window.__lastDur = this.duration; }).catch(e => { window.__playErr.push(String(e && e.name || e)); });
    }
    return p;
  };
})();
"""

R = {}
try:
    with sync_playwright() as p:
        br = p.chromium.launch()

        # ═══ A. 정상(사운드 ON) ═════════════════════════════════════════════
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale="ko-KR")
        ctx.add_init_script(AUDIO_HOOK)
        pg = ctx.new_page()
        errs, fails, bad_http = [], [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}")
              if ("abacus" not in r.url and "favicon" not in r.url) else None)
        pg.on("response", lambda r: bad_http.append(f"{r.status} {r.url}")
              if r.status >= 400 and ("abacus" not in r.url and "favicon" not in r.url) else None)

        t0 = time.time()
        pg.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg.wait_for_selector("#splash .splash-emblem", timeout=15000)
        pg.wait_for_timeout(700)
        R["splash_badge"] = pg.inner_text("#splash .splash-count").strip()
        R["splash_src"] = pg.inner_text("#splash .splash-src").strip()
        R["splash_badge_box"] = pg.evaluate("""() => { const e = document.querySelector('#splash .splash-count');
            const r = e.getBoundingClientRect(); return {w: r.width, left: r.left, right: r.right,
            vw: innerWidth, sw: e.scrollWidth, cw: e.clientWidth}; }""")
        R["plays_before_close"] = pg.evaluate("() => window.__plays.length")
        os.makedirs(SHOT, exist_ok=True)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-cover.png"))
        pg.click("#splash")
        pg.wait_for_function("!document.querySelector('#splash')", timeout=6000)
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.evaluate(GATE_OFF)
        pg.wait_for_timeout(600)
        R["load_ms_first_card"] = int((time.time() - t0) * 1000)
        R["plays_after_tap_close"] = pg.evaluate("() => window.__plays")
        R["play_ok_after_tap"] = pg.evaluate("() => window.__playOk")
        R["play_err_after_tap"] = pg.evaluate("() => window.__playErr")

        # 홈 · 출처 필터
        R["total_count_txt"] = pg.inner_text("#count").strip()
        R["src_chips"] = pg.eval_on_selector_all("#sChips .chip", "els => els.map(e => e.textContent.trim())")
        R["count_전체"] = pg.inner_text("#count b").strip()

        def pick(sel, label):
            pg.click(f'{sel} .chip:has-text("{label}")')
            pg.wait_for_timeout(450)
            return pg.inner_text("#count b").strip().replace(",", "")

        R["count_법원"] = pick("#sChips", "법원 판례")
        R["count_헌재"] = pick("#sChips", "헌재 결정례")
        R["count_kca"] = pick("#sChips", "소비자분쟁조정")
        R["count_fss"] = pick("#sChips", "금융분쟁조정")
        R["count_adm"] = pick("#sChips", "행정심판")
        pg.click('#sChips .chip:has-text("행정심판")')
        pg.wait_for_timeout(350)
        R["adm_cards"] = pg.locator("#list .card").count()
        R["adm_badges"] = pg.locator("#list .card .adm-tag").count()
        R["adm_badge_txt"] = pg.locator("#list .card .adm-tag").first.inner_text().strip()
        R["adm_meta"] = pg.eval_on_selector_all("#list .card .meta", "els => els.slice(0,6).map(e => e.textContent.trim())")

        pg.evaluate("""() => { const c = document.querySelector('#count'), st = document.querySelector('.sticky');
          const y = c.getBoundingClientRect().top + window.scrollY - st.getBoundingClientRect().height - 6;
          window.scrollTo(0, Math.max(0, y)); }""")
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-home.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)

        # 행정심판 상세
        pg.locator("#list .card").first.click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#rawBox') && "
                             "!document.querySelector('#rawBox').textContent.includes('불러오는 중')", timeout=15000)
        pg.wait_for_timeout(400)
        R["detail_badge"] = pg.inner_text("#modal .mhead .rowtop").strip()
        R["detail_meta"] = pg.inner_text("#modal .mhead .meta").strip()
        R["detail_k_label"] = pg.inner_text("#modal .bigv .k").strip()
        R["detail_raw_head"] = pg.inner_text("#modal .blk h3:has-text('원문')").strip()
        R["detail_raw_sections"] = pg.eval_on_selector_all("#rawBox .rl", "els => els.map(e => e.textContent.trim())")
        R["detail_raw_len"] = len(pg.inner_text("#rawBox"))
        R["detail_src"] = pg.inner_text("#modal .srcbox .srcl").strip()
        R["detail_srcp"] = pg.inner_text("#modal .srcbox .srcp").strip()
        R["detail_src_link"] = pg.get_attribute("#modal .srcbox a.btn", "href")
        R["detail_src_link_txt"] = pg.inner_text("#modal .srcbox a.btn").strip()
        R["detail_summary_lines"] = pg.locator("#sumBlk .steps li").count()
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-detail.png"))
        pg.click("#modal .x")
        pg.wait_for_timeout(300)

        # 검색 — 영업정지
        pg.fill("#q", "영업정지")
        pg.wait_for_timeout(600)
        R["search_영업정지"] = pg.inner_text("#count b").strip()
        pg.fill("#q", "정보공개")
        pg.wait_for_timeout(600)
        R["search_정보공개"] = pg.inner_text("#count b").strip()
        pg.click("#qClear")
        pg.wait_for_timeout(250)
        pg.click('#sChips .chip:has-text("출처 전체")')
        pg.wait_for_timeout(300)

        # 맛보기 초기화 후 변론 도우미
        pg.evaluate("() => { try { localStorage.removeItem('semopan_teaser_v1'); localStorage.removeItem('semopan_teaser_day_v1'); } catch (e) {} }")
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.evaluate(GATE_OFF)
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_selector("#view-chat:not([hidden])", timeout=5000)
        pg.wait_for_function("!document.querySelector('#sitMeta').textContent.includes('불러오는 중')", timeout=10000)
        R["sit_meta"] = pg.inner_text("#sitMeta").strip()
        pg.fill("#chatInput", "영업정지 처분을 받았어요")
        pg.click("#chatForm .send")
        pg.wait_for_function("document.querySelector('#chatlog').innerText.includes('지금 챙겨야 할 증거')", timeout=30000)
        pg.wait_for_timeout(400)
        R["chat_mcard_count"] = pg.locator("#chatlog .mcard").count()
        R["chat_text_has"] = ("행정심판" in pg.inner_text("#chatlog")) or ("영업정지" in pg.inner_text("#chatlog"))
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-helper.png"))

        # PRO 모달
        pg.click("#proBtn")
        pg.wait_for_selector(".spp-sheet", timeout=5000)
        pg.wait_for_timeout(300)
        sheet = pg.inner_text(".spp-sheet")
        R["pro_has_total"] = f"{TOTAL:,}건" in sheet
        R["pro_no_old"] = all(x not in sheet for x in ("101,611", "86,206", "85,223", "55,025", "53,283", "40,744", "30,713", "7,800"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)

        # 사운드 토글 동작
        R["sound_btn_exists"] = pg.locator("#soundBtn").count() == 1
        R["sound_pressed_default"] = pg.get_attribute("#soundBtn", "aria-pressed")
        R["sound_icon_default"] = pg.inner_text("#soundIco").strip()
        pg.click("#soundBtn")
        pg.wait_for_timeout(150)
        R["sound_pressed_after_off"] = pg.get_attribute("#soundBtn", "aria-pressed")
        R["sound_icon_after_off"] = pg.inner_text("#soundIco").strip()
        R["sound_ls_after_off"] = pg.evaluate("() => localStorage.getItem('semopan_sound')")
        pg.click("#soundBtn")
        pg.wait_for_timeout(150)
        R["sound_pressed_after_on"] = pg.get_attribute("#soundBtn", "aria-pressed")
        R["sound_ls_after_on"] = pg.evaluate("() => localStorage.getItem('semopan_sound')")
        # 헤더 가로 넘침 없는지
        R["header_box"] = pg.evaluate("""() => { const t = document.querySelector('.toprow').getBoundingClientRect();
            const b = document.querySelector('#soundBtn').getBoundingClientRect();
            const p = document.querySelector('#proBtn').getBoundingClientRect();
            return {topW: t.width, vw: innerWidth, soundR: b.right, proR: p.right, sw: document.documentElement.scrollWidth}; }""")

        # 오프닝 음성 파일 직접 확인
        mp3_url = BASE + "assets/audio/intro_ko.mp3?v=2"
        R["mp3_probe"] = pg.evaluate("""async (u) => {
            const r = await fetch(u, { cache: 'no-store' });
            const b = await r.blob();
            const a = new Audio();
            const dur = await new Promise((res) => { a.preload = 'metadata'; a.onloadedmetadata = () => res(a.duration); a.onerror = () => res(-1); a.src = u; });
            return { status: r.status, type: r.headers.get('content-type'), bytes: b.size, dur };
        }""", mp3_url)
        R["mp3_local_bytes"] = os.path.getsize(LOCAL_MP3)

        R["console_errors"] = errs
        R["request_failed"] = fails
        R["bad_http"] = bad_http
        ctx.close()

        # ═══ B. 사운드 OFF → 재생 안 함 ═══════════════════════════════════
        ctx2 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="ko-KR")
        ctx2.add_init_script(AUDIO_HOOK)
        pg2 = ctx2.new_page()
        errs2 = []
        pg2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
        pg2.on("pageerror", lambda e: errs2.append("pageerror: " + str(e)))
        pg2.goto(BASE, wait_until="domcontentloaded")
        pg2.wait_for_selector("#list .card", timeout=30000)
        pg2.evaluate("() => localStorage.setItem('semopan_sound', '0')")
        pg2.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg2.wait_for_selector("#splash .splash-emblem", timeout=15000)
        pg2.wait_for_timeout(500)
        R["off_sound_pressed"] = pg2.get_attribute("#soundBtn", "aria-pressed")
        R["off_icon"] = pg2.inner_text("#soundIco").strip()
        pg2.click("#splash")
        pg2.wait_for_function("!document.querySelector('#splash')", timeout=6000)
        pg2.wait_for_timeout(900)
        R["off_plays"] = pg2.evaluate("() => window.__plays.length")
        # OFF 상태에서 토글 ON → 저장 확인
        pg2.click("#soundBtn")
        pg2.wait_for_timeout(150)
        R["off_toggle_on_ls"] = pg2.evaluate("() => localStorage.getItem('semopan_sound')")
        R["console_errors_off"] = errs2
        ctx2.close()

        # ═══ C. 자동 닫힘 + 자동재생 차단(NotAllowedError) → 첫 터치에 1회 재생 ═══
        ctx3 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="ko-KR")
        ctx3.add_init_script(AUDIO_HOOK)
        ctx3.add_init_script("window.__blockOnce = true;")
        pg3 = ctx3.new_page()
        errs3 = []
        pg3.on("console", lambda m: errs3.append(m.text) if m.type == "error" else None)
        pg3.on("pageerror", lambda e: errs3.append("pageerror: " + str(e)))
        pg3.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg3.wait_for_selector("#splash .splash-emblem", timeout=15000)
        pg3.wait_for_function("!document.querySelector('#splash')", timeout=12000)   # 5초 자동 닫힘
        pg3.wait_for_timeout(700)
        R["auto_plays_after_close"] = pg3.evaluate("() => window.__plays.length")
        R["auto_play_errs"] = pg3.evaluate("() => window.__playErr.slice()")
        pg3.mouse.click(195, 500)      # 첫 터치
        pg3.wait_for_timeout(900)
        R["auto_plays_after_touch"] = pg3.evaluate("() => window.__plays.length")
        R["auto_play_ok"] = pg3.evaluate("() => window.__playOk")
        pg3.mouse.click(195, 520)      # 두 번째 터치 — 중복 재생 0
        pg3.wait_for_timeout(500)
        R["auto_plays_after_touch2"] = pg3.evaluate("() => window.__plays.length")
        R["console_errors_auto"] = errs3
        ctx3.close()
        br.close()
finally:
    if srv:
        srv.terminate()

print(json.dumps(R, ensure_ascii=False, indent=1))
plays_tap = R["plays_after_tap_close"]
ok = (
    R["splash_badge"] == f"세모판 수록 {TOTAL:,}건"
    and "중앙행정심판위원회" in R["splash_src"]
    and R["splash_badge_box"]["right"] <= R["splash_badge_box"]["vw"]
    and R["splash_badge_box"]["sw"] <= R["splash_badge_box"]["cw"] + 1
    and R["plays_before_close"] == 0
    and len(plays_tap) == 1 and "intro_ko.mp3" in plays_tap[0]["src"] and R["play_ok_after_tap"] >= 1
    and R["src_chips"] == ["출처 전체", "법원 판례", "헌재 결정례", "소비자분쟁조정", "금융분쟁조정", "행정심판", "법령해석례"]
    and R["count_전체"] == f"{TOTAL:,}"
    and R["count_법원"] == str(COURT) and R["count_헌재"] == str(CC) and R["count_kca"] == str(KCA)
    and R["count_fss"] == str(FSS) and R["count_adm"] == str(ADM)
    and "행정심판재결례" in R["total_count_txt"]
    and R["adm_cards"] > 0 and R["adm_badges"] == R["adm_cards"] and R["adm_badge_txt"] == "행정심판"
    and all("국민권익위원회" in x for x in R["adm_meta"])
    and "행정심판" in R["detail_badge"]
    and "국민권익위원회" in R["detail_meta"] and "행정심판" in R["detail_meta"]
    and R["detail_k_label"] == "중앙행정심판위원회의 재결"
    and R["detail_raw_head"].startswith("📄 실제 행정심판 재결례 원문")
    and R["detail_raw_sections"] == ["【주문】", "【청구취지】", "【이유】"]
    and R["detail_raw_len"] > 300
    and "중앙행정심판위원회" in R["detail_src"]
    and R["detail_src_link"].startswith("https://www.law.go.kr/LSW/deccInfoP.do?deccSeq=")
    and "재결례" in R["detail_srcp"] and "중앙행정심판위원회" in R["detail_srcp"]
    and R["detail_summary_lines"] >= 3
    and 0 < int(R["search_영업정지"].replace(",", "")) < ADM
    and 0 < int(R["search_정보공개"].replace(",", "")) < ADM
    and f"{TOTAL:,}" in R["sit_meta"]
    and R["chat_mcard_count"] > 0 and R["chat_text_has"]
    and R["pro_has_total"] and R["pro_no_old"]
    and R["sound_btn_exists"] and R["sound_pressed_default"] == "true" and R["sound_icon_default"] == "🔊"
    and R["sound_pressed_after_off"] == "false" and R["sound_icon_after_off"] == "🔇" and R["sound_ls_after_off"] == "0"
    and R["sound_pressed_after_on"] == "true" and R["sound_ls_after_on"] == "1"
    and R["header_box"]["proR"] <= R["header_box"]["vw"] and R["header_box"]["sw"] <= R["header_box"]["vw"] + 1
    and R["mp3_probe"]["status"] == 200 and R["mp3_probe"]["bytes"] == R["mp3_local_bytes"] == 46018
    and ("audio/mpeg" in R["mp3_probe"]["type"] or "audio/mp3" in R["mp3_probe"]["type"])
    and 2.4 <= R["mp3_probe"]["dur"] <= 3.0
    and not R["console_errors"] and not R["request_failed"] and not R["bad_http"]
    and R["off_sound_pressed"] == "false" and R["off_icon"] == "🔇" and R["off_plays"] == 0
    and R["off_toggle_on_ls"] == "1" and not R["console_errors_off"]
    and R["auto_plays_after_close"] == 1
    and "NotAllowedError" in R["auto_play_errs"]
    and R["auto_plays_after_touch"] == 2 and R["auto_play_ok"] >= 1
    and R["auto_plays_after_touch2"] == 2 and not R["console_errors_auto"]
)
print("PASS" if ok else "FAIL")
