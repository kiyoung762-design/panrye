"""세모판 🎁 홍보·테스트 기간 전체 무료 오픈(PROMO_FREE_OPEN) 검수 (Playwright 390×844).

확인하는 것
- 메인: 헤더 💎 PRO 버튼 · 🎁 3일 무료 체험 표시줄(상단/하단) · 「🔒 PRO 전용」 배지 미노출, 구독/체험 문구 0
- 목록: 124,862건 유지 · 잠금 꼬리표 없음
- 판례 상세: 잠금 카드 없이 만화 컷 · 3줄 요약 · 핵심 쟁점 · 원문 전문(rawBox) · 서식왕 버튼이 바로 열림
- 변론 도우미: 탭/버튼/샘플 질문이 구독 모달 없이 바로 답변(법정 변론 포인트 등 4단계)
- 3일 체험 시계(localStorage.semopan_teaser_v1)를 시작하지 않음
- 법원 문 열림 오프닝 정상(문 2짝 · 자동 닫힘) · 콘솔 오류 0 · 요청 실패 0
- 되돌림 확인: CONFIG.PROMO_FREE_OPEN=false 로 바꾸면 기존 3일 체험+PRO 잠금 모드 복귀
- 스크린샷 2장(메인 화면, 판례 전문 열린 화면)

실행: LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 tools/test_promo.py [BASE] [SHOT_DIR]
"""
import json
import os
import socket
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

PORT = 8778
ROOT = "/workspace/panrye"
BASE = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{PORT}/"
SHOT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/semopan"
LIVE = "127.0.0.1" not in BASE
os.makedirs(SHOT, exist_ok=True)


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
        pg = ctx.new_page()
        errs, fails = [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}")
              if "abacus" not in r.url and "favicon" not in r.url and "ERR_ABORTED" not in str(r.failure) else None)

        pg.goto(BASE, wait_until="domcontentloaded")

        # ⑤ 법원 문 열림 오프닝
        pg.wait_for_selector("#splash", state="visible", timeout=8000)
        R["splash_visible"] = True
        R["splash_doors"] = pg.evaluate("document.querySelectorAll('#splash .door').length")
        t0 = time.time()
        pg.wait_for_selector("#splash", state="detached", timeout=15000)
        R["splash_auto_closed_ms"] = int((time.time() - t0) * 1000)

        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(500)

        # ① 구독 안내 배너 · PRO 버튼 미노출 / ③ 124,862건
        R["pro_btn_hidden"] = pg.evaluate("(() => { const b = document.querySelector('#proBtn'); return !b || b.hidden || getComputedStyle(b).display === 'none'; })()")
        R["teaser_bar_hidden"] = pg.evaluate("(() => { const b = document.querySelector('#teaserBar'); return !b || b.hidden || getComputedStyle(b).display === 'none'; })()")
        R["teaser_foot_hidden"] = pg.evaluate("(() => { const b = document.querySelector('#teaserFoot'); return !b || b.hidden || getComputedStyle(b).display === 'none'; })()")
        R["prob_badges_hidden"] = pg.evaluate("Array.from(document.querySelectorAll('.prob')).every(e => e.hidden || getComputedStyle(e).display === 'none')")
        R["teaser_state"] = pg.evaluate("window.SEMOPRO.teaserState()")
        R["teaser_clock_not_started"] = pg.evaluate("localStorage.getItem('semopan_teaser_v1') === null")
        body_txt = pg.inner_text("body")
        R["visible_has_trial_banner"] = ("3일 무료 체험" in body_txt) or ("PRO 전용" in body_txt) or ("PRO 구독" in body_txt)
        R["visible_has_subs_word"] = ("구독" in body_txt)
        R["count_total"] = pg.inner_text("#count b").strip()
        R["cards_rendered"] = pg.eval_on_selector_all("#list .card", "e=>e.length")
        R["lock_tags"] = pg.locator("#list .tag.lock").count()
        R["lock_cards_main"] = pg.locator(".teaserlock").count()
        R["overflow_x"] = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")

        shot_main = os.path.join(SHOT, "세모판-홍보무료-1-메인화면.png")
        pg.screenshot(path=shot_main)

        # ② 판례 상세 — 잠금 없이 전문·쟁점·서식
        pg.locator("#list .card").first.click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#rawBox') && !document.querySelector('#rawBox').textContent.includes('불러오는 중')", timeout=15000)
        pg.wait_for_timeout(500)
        R["detail_lock_card"] = pg.locator("#teaserLock").count()
        R["detail_teaserlock_any"] = pg.locator("#modal .teaserlock").count()
        R["detail_plan_modal"] = pg.locator(".spp-ov").count()
        R["detail_has_kp"] = pg.evaluate("(() => { const e = document.querySelector('#kpBox'); return !!e && e.textContent.trim().length > 0 && !e.textContent.includes('불러오는 중'); })()")
        R["detail_raw_len"] = pg.evaluate("(document.querySelector('#rawBox') || {}).textContent?.trim().length || 0")
        R["detail_acts_btn"] = pg.evaluate("(() => { const a = document.querySelector('#actsBox a'); return a ? a.textContent.trim() : ''; })()")
        R["detail_summary_steps"] = pg.eval_on_selector_all("#sumBlk .steps li", "e=>e.filter(x=>!x.textContent.includes('불러오는')).length")
        R["detail_has_comic_bubbles"] = pg.evaluate("!!document.querySelector('#bubA') && !!document.querySelector('#bubB')")

        # 스크린샷 2 — 판례 전문(핵심 쟁점·원문)이 보이도록 스크롤
        pg.eval_on_selector("#rawBox", "e => e.scrollIntoView({block:'center'})")
        pg.wait_for_timeout(300)
        shot_detail = os.path.join(SHOT, "세모판-홍보무료-2-판례전문-열림.png")
        pg.screenshot(path=shot_detail)

        # 상세 닫기 → 변론 도우미
        pg.locator("#modal .x").click()
        pg.wait_for_timeout(300)
        pg.locator(".tabbar button[data-view='chat']").click()
        pg.wait_for_timeout(300)
        R["chat_view_visible"] = pg.locator("#view-chat:visible").count() == 1
        R["chat_plan_modal_on_tab"] = pg.locator(".spp-ov").count()
        R["chat_lock_visible"] = pg.locator("#chatLock .teaserlock").count()
        R["chat_placeholder"] = pg.get_attribute("#chatInput", "placeholder")
        pg.locator("#samples .chip").first.click()
        pg.wait_for_function("document.querySelector('#chatlog').innerText.includes('지금 챙겨야 할 증거')", timeout=25000)
        pg.wait_for_timeout(400)
        chat_txt = pg.inner_text("#chatlog")
        R["chat_answer_has_steps"] = all(x in chat_txt for x in ["법정 변론 포인트", "상대방 예상 반박", "지금 챙겨야 할 증거"])
        R["chat_lock_cards_in_log"] = pg.locator("#chatlog .teaserlock").count()
        R["chat_plan_modal_after_ask"] = pg.locator(".spp-ov").count()
        R["chat_form_btn_visible_prob_hidden"] = pg.evaluate("Array.from(document.querySelectorAll('.prob')).every(e => getComputedStyle(e).display === 'none')")

        R["console_errors"] = errs
        R["request_failures"] = fails
        R["shots"] = [shot_main, shot_detail]

        # 되돌림 확인(런타임에서 스위치 false) — 기존 3일 체험+PRO 모드 복귀
        pg.locator(".tabbar button[data-view='feed']").click()
        pg.evaluate("""() => {
          localStorage.removeItem('semopan_teaser_v1');
          window.SEMOPRO.CONFIG.PROMO_FREE_OPEN = false;
          if (window.refreshTeaserUI) window.refreshTeaserUI();
        }""")
        pg.wait_for_timeout(300)
        R["revert_state"] = pg.evaluate("window.SEMOPRO.teaserState()")
        R["revert_bar_visible"] = pg.evaluate("(() => { const b = document.querySelector('#teaserBar'); return !!b && !b.hidden && getComputedStyle(b).display !== 'none'; })()")
        R["revert_bar_text"] = pg.inner_text("#teaserBar .tb-tx") if pg.locator("#teaserBar .tb-tx").count() else ""
        R["revert_probtn_visible"] = pg.evaluate("(() => { const b = document.querySelector('#proBtn'); return !!b && !b.hidden; })()")
        R["revert_read_gate"] = pg.evaluate("window.SEMOPRO.teaserRead('x')")
        R["revert_chat_gate"] = pg.evaluate("window.SEMOPRO.teaserChat()")
        R["revert_clock_started"] = pg.evaluate("localStorage.getItem('semopan_teaser_v1') !== null")

        ctx.close()
        br.close()
finally:
    if srv:
        srv.terminate()

print(json.dumps(R, ensure_ascii=False, indent=2))
