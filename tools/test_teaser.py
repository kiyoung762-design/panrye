"""세모판 — 만화 3일 무료 체험 → PRO 구독 유도 정책 검수 (2026-12-22 개편).

확인하는 것
A) 신규 방문(72시간 무료 체험 중)
   - 오프닝 표지 「세모판 수록 109,652건」 그대로
   - 상단 표시줄: 🎁 3일 무료 체험 1일차 · 만화 컷·3줄 요약 무제한 무료 · 판례 전문·변론 도우미는 PRO 전용
   - 목록·검색·분야 필터 109,652건 전체 무료, 목록 카드에 잠금 꼬리표 없음
   - 판례 4건을 연속으로 열어도 건수 제한 없이 만화 컷 + 양쪽 다툼 말풍선 + 3줄 요약이 열림
   - 판례 원문 전문(핵심 쟁점·원문·서식) 자리는 「🔒 PRO로 전문 보기」 잠금 카드 — rawBox·kpBox·actsBox 없음
   - 잠금 카드를 누르면 PRO 구독 안내 모달(월 2,500원 / 연 25,000원, 109,652건 동적 표시)
   - 옛 문구(하루 2건·무료 열람·맛보기 소진) 없음
B) 변론 도우미 PRO 유료 전용 (체험 중에도)
   - 「변론 도우미 시작하기」 버튼 → 채팅 뷰 + PRO 구독 안내 모달
   - 채팅 뷰 상단 「🔒 PRO 전용」 잠금 카드, 입력창 placeholder 안내
   - 샘플 질문·직접 질문 → 🔒 PRO 전용 잠금 카드 + PRO 모달
   - 탭바 「변론 도우미」 → PRO 모달
C) 판례 전문 잠금
   - 헤더 PRO 버튼 → PRO 모달(총 건수 동적 표시)
   - 판례 상세 → 「🔒 PRO로 전문 보기」 잠금 카드, 원문 영역 없음 → 누르면 PRO 모달
D) 72시간 만료 시뮬레이션 (localStorage.semopan_teaser_v1 start = 4일 전)
   - 첫 진입에 「PRO 맛보기 종료」 안내와 함께 PRO 모달 자동 1회
   - 표시줄: 🔒 PRO 맛보기 종료 — PRO 구독 시 109,652건 만화·전문·변론 도우미 무제한
   - 목록 카드에 🔒 PRO 맛보기 종료 꼬리표, 상세는 「🔒 PRO 맛보기 종료」 잠금 카드만(만화·요약도 잠금)
   - 변론 도우미 탭 → PRO 모달 + 체험 종료 안내 잠금 카드
   - 같은 세션 새로고침에서는 자동 모달이 다시 뜨지 않음
E) 게이트 OFF 회귀 (TEASER_ENABLED=false)
   - 판례 원문 전문(핵심 쟁점·원문·서식 버튼)·변론 도우미 답변이 예전 그대로 동작
- 모든 시나리오에서 콘솔 오류 0건 / 실패한 요청 0건(방문자 카운터·favicon 제외)
- privacy.html 링크·오프닝 음성 버튼·109,652건 데이터 보존 확인

실행: LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 tools/test_teaser.py [BASE] [SHOT_DIR]
"""
import sys, json, subprocess, time, socket, os
from playwright.sync_api import sync_playwright

PORT = 8767
SHOT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads"
PREVIEW_SHOT_DIR = "/workspace/downloads/semopan"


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
                         cwd="/workspace/panrye", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        if port_open():
            return p
        time.sleep(0.15)
    p.kill()
    raise RuntimeError("로컬 서버를 띄우지 못했습니다")


BASE = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{PORT}/"
LIVE = "127.0.0.1" not in BASE
srv = None if LIVE else serve()
R = {}
bad_fails = lambda f: (".well-known" not in f) and ("favicon" not in f) and ("abacus.jasoncameron.dev" not in f)


def new_ctx(br, init_js=None):
    ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True, locale="ko-KR")
    if init_js:
        ctx.add_init_script(init_js)
    pg = ctx.new_page()
    errs, fails = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}"))
    return ctx, pg, errs, fails


try:
    meta = json.load(open("/workspace/panrye/data/meta.json", encoding="utf-8"))
    want_total = f"{meta['total']:,}건"
    os.makedirs(SHOT, exist_ok=True)
    os.makedirs(PREVIEW_SHOT_DIR, exist_ok=True)
    with sync_playwright() as p:
        br = p.chromium.launch()

        # ══════════ A) 신규 방문 — 만화 3일 무료 체험 (72시간) ══════════
        ctx, pg, errs, fails = new_ctx(br)
        A = {}
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#splash .splash-emblem", timeout=8000)
        A["splash_badge"] = pg.inner_text(".splash-count").replace("\n", " ")
        pg.click("#splash")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(400)

        A["bar_0"] = pg.inner_text("#teaserBar .tb-tx")
        A["bar_go"] = pg.inner_text("#teaserBar .tb-go")
        A["foot_0"] = pg.inner_text("#teaserFoot") if pg.locator("#teaserFoot:visible").count() else ""
        A["total_count"] = pg.inner_text("#count").replace("\n", " ")
        A["state_0"] = pg.evaluate("window.SEMOPRO.teaserState()")
        A["privacy_href"] = pg.get_attribute("a.fpriv", "href")
        A["sound_btn"] = pg.locator("#soundBtn").count()
        A["visitors_slot"] = pg.locator("#todayVisitors").count()
        A["card_lock_tags_0"] = pg.locator("#list .card .tag.lock").count()

        # 검색 · 분야 필터 (무제한 무료)
        pg.fill("#q", "전세사기")
        pg.wait_for_timeout(500)
        A["search_count"] = pg.inner_text("#count").split("\n")[0]
        pg.fill("#q", "")
        pg.wait_for_timeout(300)
        pg.click('#catChips [data-cat="criminal"]')
        pg.wait_for_timeout(400)
        A["criminal_count"] = pg.inner_text("#count").split("\n")[0]
        pg.click('#catChips [data-cat="all"]') if not pg.eval_on_selector('#catChips [data-cat="all"]', "e=>!!e.disabled") else None
        # '전체' 칩은 비활성 — 새로고침으로 전체 목록 복귀
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(300)

        # 판례 4건 연속 열기 — 건수 제한 없이 만화 컷 + 말풍선 + 3줄 요약 + 「🔒 PRO로 전문 보기」
        cards = {}
        for i in range(4):
            pg.locator("#list .card").nth(i).click()
            pg.wait_for_selector("#modal.on", timeout=8000)
            pg.wait_for_function("document.querySelectorAll('#sumBlk .steps li').length>=3", timeout=20000)
            pg.wait_for_timeout(250)
            c = {}
            c["comic_img"] = pg.locator("#modal .comic img").count()
            c["bubbles"] = pg.evaluate("(document.querySelector('#bubA').innerText||'').length + (document.querySelector('#bubB').innerText||'').length")
            c["summary_lines"] = pg.locator("#sumBlk .steps li").count()
            c["order_len"] = pg.evaluate("(document.querySelector('#orderBox').innerText||'').trim().length")
            c["lock_count"] = pg.locator("#teaserLock").count()
            c["no_raw"] = pg.locator("#rawBox").count() == 0
            c["no_kp"] = pg.locator("#kpBox").count() == 0
            c["no_acts"] = pg.locator("#actsBox").count() == 0
            c["no_quota_chip"] = pg.locator(".quota-chip").count() == 0
            c["modal_txt"] = pg.inner_text("#modal")
            cards[i] = c
            if i == 0:
                A["lock_txt"] = pg.inner_text("#teaserLock").replace("\n", " | ")
                # 체험 중 만화 화면 스크린샷 — 상단(만화 컷 + 양쪽 다툼 말풍선 + 법원 결론 + 3줄 요약)
                pg.eval_on_selector("#modal .sheet", "e=>{ e.scrollTop = 0; }")
                pg.wait_for_timeout(300)
                pg.screenshot(path=os.path.join(SHOT, "semopan-trial-comic.png"))
                # 잠금 카드 화면은 따로 보관
                pg.eval_on_selector("#teaserLock", "e=>e.scrollIntoView({block:'center'})")
                pg.wait_for_timeout(350)
                pg.screenshot(path=os.path.join(PREVIEW_SHOT_DIR, "trial-lock-card.png"))
            pg.click("#modal .x")
            pg.wait_for_timeout(250)
        A["cards"] = cards
        A["state_after4"] = pg.evaluate("window.SEMOPRO.teaserState()")

        # 잠금 카드 → PRO 구독 안내 모달
        pg.locator("#list .card").nth(0).click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_selector("#teaserLock", timeout=8000)
        pg.click("#teaserLock .tl-cta")
        pg.wait_for_selector(".spp-sheet", timeout=8000)
        pg.wait_for_timeout(300)
        sheet = pg.inner_text(".spp-sheet")
        A["pro_sheet_note"] = pg.inner_text(".spp-ready").replace("\n", " ")
        A["pro_sheet_monthly"] = "2,500원" in sheet
        A["pro_sheet_yearly"] = "25,000원" in sheet
        A["pro_sheet_total"] = want_total in sheet
        A["pro_sheet_plans"] = pg.locator(".spp-plan").count()
        A["pro_sheet_no_old"] = all(x not in sheet for x in ("하루 2건", "맛보기 끝", "무료 열람", "맛보기 소진"))
        A["pro_sheet_has_proonly_feat"] = "변론 도우미" in sheet
        pg.screenshot(path=os.path.join(SHOT, "semopan-pro-defense.png"))
        pg.click("#spp-cta")
        pg.wait_for_selector("#spp-status:visible", timeout=4000)
        A["cta_status"] = pg.inner_text("#spp-status").replace("\n", " | ")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(300)
        A["modal_still_open_after_esc"] = pg.evaluate("document.querySelector('#modal').classList.contains('on')")
        pg.click("#modal .x")
        pg.wait_for_timeout(250)

        # 판례 상세의 옛 문구 없음 (본문 전체)
        A["body_old_wording"] = any(x in pg.inner_text("body") for x in ("하루 2건", "무료 열람 2", "맛보기 소진", "PRO 맛보기 끝"))
        A["body_has_new_wording"] = "3일 무료 체험" in pg.inner_text("#teaserBar")
        A["a_console_errors"] = errs
        A["a_request_failed"] = [f for f in fails if bad_fails(f)]
        ctx.close()

        # ══════════ B) 변론 도우미 — 체험 중에도 PRO 유료 전용 ══════════
        init_b = "try{sessionStorage.setItem('semopan_opening_v3','1');}catch(e){}"
        ctx, pg, errs, fails = new_ctx(br, init_b)
        B = {}
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(300)

        # ① 목록 아래 「변론 도우미 시작하기」 버튼 → 채팅 뷰 + PRO 모달
        pg.eval_on_selector("#openChat", "e=>e.scrollIntoView({block:'center'})")
        pg.wait_for_timeout(200)
        B["openchat_btn_has_pro_badge"] = "PRO 전용" in pg.inner_text("#openChat")
        pg.click("#openChat")
        pg.wait_for_selector(".spp-sheet", timeout=8000)
        B["openchat_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        B["openchat_sheet_note"] = pg.inner_text(".spp-ready").replace("\n", " ")
        B["openchat_in_chat_view"] = pg.evaluate("!document.querySelector('#view-chat').hidden")
        pg.click(".spp-x")
        pg.wait_for_timeout(300)
        B["chat_lock_visible"] = pg.locator("#chatLock .teaserlock").count() == 1
        B["chat_lock_txt"] = pg.inner_text("#chatLock").replace("\n", " | ")[:260] if B["chat_lock_visible"] else ""
        B["chat_input_placeholder"] = pg.get_attribute("#chatInput", "placeholder")
        B["chat_intro_badge"] = "PRO 전용" in pg.inner_text("#view-chat .intro h2")
        pg.screenshot(path=os.path.join(SHOT, "semopan-pro-defense.png"))

        # ② 샘플 질문 칩 → 🔒 PRO 전용 잠금 카드 + PRO 모달
        pg.click('#samples [data-q]')
        pg.wait_for_selector(".spp-sheet", timeout=6000)
        B["sample_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        pg.click(".spp-x")
        pg.wait_for_timeout(300)
        B["sample_lock_card"] = pg.locator("#chatlog .teaserlock").count()
        B["sample_lock_txt"] = pg.inner_text("#chatlog .teaserlock").replace("\n", " | ")[:200] if B["sample_lock_card"] else ""

        # ③ 직접 질문 전송 → 잠금 카드 + PRO 모달 (변론 결과는 생성되지 않음)
        pg.fill("#chatInput", "공사하고 대금을 못 받았어요")
        pg.click("#chatForm .send")
        pg.wait_for_selector(".spp-sheet", timeout=6000)
        B["submit_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        pg.click(".spp-x")
        pg.wait_for_timeout(300)
        B["chat_no_answer_generated"] = ("① 법정 변론 포인트" not in pg.inner_text("#chatlog")) and ("이렇게 정리했습니다" not in pg.inner_text("#chatlog"))
        B["chat_log_lock_cards"] = pg.locator("#chatlog .teaserlock").count()
        B["b_console_errors"] = errs

        # ④ 탭바 「변론 도우미」 → PRO 모달
        pg.click('.tabbar button[data-view="feed"]')
        pg.wait_for_timeout(250)
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_selector(".spp-sheet", timeout=6000)
        B["tab_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        pg.click(".spp-x")
        pg.wait_for_timeout(250)
        pg.click('.tabbar button[data-view="feed"]')
        pg.wait_for_timeout(250)
        pg.click("#proBtn")
        pg.wait_for_selector(".spp-sheet", timeout=6000)
        B["pro_btn_opens_sheet"] = pg.locator(".spp-sheet").count() > 0
        B["pro_btn_sheet_has_total"] = want_total in pg.inner_text(".spp-sheet")
        B["pro_btn_sheet_has_trial_note"] = "3일 무료 체험" in pg.inner_text(".spp-sheet")
        pg.click(".spp-x")
        pg.wait_for_timeout(200)
        B["b_request_failed"] = [f for f in fails if bad_fails(f)]
        ctx.close()

        # ══════════ C) 판례 전문 잠금 (상세 모달 잠금 영역) ══════════
        ctx, pg, errs, fails = new_ctx(br, init_b)
        C = {}
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(300)
        pg.locator("#list .card").nth(1).click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelectorAll('#sumBlk .steps li').length>=3", timeout=20000)
        C["lock_count"] = pg.locator("#teaserLock").count()
        C["lock_txt"] = pg.inner_text("#teaserLock").replace("\n", " | ")
        C["no_raw"] = pg.locator("#rawBox").count() == 0
        C["no_kp"] = pg.locator("#kpBox").count() == 0
        C["no_acts"] = pg.locator("#actsBox").count() == 0
        C["has_comic"] = pg.locator("#modal .comic img").count() == 1
        pg.click("#teaserLock .tl-cta")
        pg.wait_for_selector(".spp-sheet", timeout=8000)
        C["lock_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        C["sheet_total"] = want_total in pg.inner_text(".spp-sheet")
        pg.click(".spp-x")
        pg.wait_for_timeout(200)
        pg.click("#modal .x")
        pg.wait_for_timeout(200)
        C["c_console_errors"] = errs
        C["c_request_failed"] = [f for f in fails if bad_fails(f)]
        ctx.close()

        # ══════════ D) 72시간 만료 시뮬레이션 ══════════
        init_d = ("try{localStorage.setItem('semopan_teaser_v1',JSON.stringify({start:Date.now()-4*86400000}));"
                  "sessionStorage.setItem('semopan_opening_v3','1');}catch(e){}")
        ctx, pg, errs, fails = new_ctx(br, init_d)
        D = {}
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        # 첫 진입 — 「PRO 맛보기 종료」 안내 + PRO 구독 모달 자동 1회
        pg.wait_for_selector(".spp-sheet", timeout=8000)
        D["auto_modal"] = pg.locator(".spp-sheet").count() > 0
        D["auto_modal_note"] = pg.inner_text(".spp-ready").replace("\n", " ")
        D["auto_modal_has_total"] = want_total in pg.inner_text(".spp-sheet")
        D["auto_modal_has_prices"] = ("2,500원" in pg.inner_text(".spp-sheet")) and ("25,000원" in pg.inner_text(".spp-sheet"))
        pg.screenshot(path=os.path.join(SHOT, "semopan-trial-expired.png"))
        pg.click(".spp-x")
        pg.wait_for_timeout(300)

        D["bar_expired"] = pg.inner_text("#teaserBar .tb-tx")
        D["bar_class"] = pg.eval_on_selector("#teaserBar", "e=>e.className")
        D["foot_expired"] = pg.inner_text("#teaserFoot")
        D["state"] = pg.evaluate("window.SEMOPRO.teaserState()")
        D["card_lock_tags"] = pg.locator("#list .card .tag.lock").count()
        D["card_lock_tag_txt"] = pg.inner_text("#list .card .tag.lock") if D["card_lock_tags"] else ""

        # 상세 → 「🔒 PRO 맛보기 종료」 잠금 카드만 (만화·3줄 요약도 잠금)
        pg.locator("#list .card").nth(0).click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_selector("#teaserLock", timeout=8000)
        pg.wait_for_timeout(200)
        D["lock_txt"] = pg.inner_text("#teaserLock").replace("\n", " | ")
        D["no_comic"] = pg.locator("#modal .comic").count() == 0
        D["no_summary"] = pg.locator("#sumBlk").count() == 0
        D["no_raw"] = pg.locator("#rawBox").count() == 0
        D["no_kp"] = pg.locator("#kpBox").count() == 0
        pg.screenshot(path=os.path.join(PREVIEW_SHOT_DIR, "trial-end-lock.png"))
        pg.click("#teaserLock .tl-cta")
        pg.wait_for_selector(".spp-sheet", timeout=8000)
        D["lock_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        D["pro_note_expired"] = "PRO 맛보기 종료" in pg.inner_text(".spp-ready")
        pg.click(".spp-x")
        pg.wait_for_timeout(200)
        pg.click("#modal .x")
        pg.wait_for_timeout(200)

        # 변론 도우미 탭 → PRO 모달 + 체험 종료 안내 잠금 카드
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_selector(".spp-sheet", timeout=6000)
        D["chat_tab_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        D["chat_sheet_note"] = pg.inner_text(".spp-ready").replace("\n", " ")
        pg.click(".spp-x")
        pg.wait_for_timeout(250)
        D["chat_lock_txt"] = pg.inner_text("#chatLock").replace("\n", " | ")[:220]
        D["chat_lock_visible"] = pg.locator("#chatLock .teaserlock").count() == 1

        # 같은 세션 새로고침 — 자동 모달이 다시 뜨지 않음(세션당 1회)
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(1200)
        D["no_auto_modal_again"] = pg.locator(".spp-sheet").count() == 0
        D["d_console_errors"] = errs
        D["d_request_failed"] = [f for f in fails if bad_fails(f)]
        ctx.close()

        # ══════════ E) 게이트 OFF 회귀 — 원문 전문·변론 도우미 엔진 ══════════
        ctx, pg, errs, fails = new_ctx(br, init_b)
        E = {}
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(300)
        pg.evaluate("() => { window.SEMOPRO.CONFIG.TEASER_ENABLED = false; window.SEMOPRO.CONFIG.PAYWALL_ENABLED = false; if (window.refreshTeaserUI) window.refreshTeaserUI(); }")
        pg.wait_for_timeout(200)
        E["bar_hidden_when_off"] = pg.evaluate("document.querySelector('#teaserBar').hidden")
        pg.locator("#list .card").nth(0).click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#rawBox') && document.querySelector('#rawBox').innerText.length>80 && document.querySelectorAll('#sumBlk .steps li').length>=3", timeout=20000)
        E["raw_len"] = pg.eval_on_selector("#rawBox", "e=>e.innerText.length")
        E["kp_len"] = pg.eval_on_selector("#kpBox", "e=>e.innerText.trim().length")
        E["form_btn"] = pg.locator("#actsBox a.btn.gold").count()
        E["no_lock"] = pg.locator("#teaserLock").count() == 0
        E["bubbles"] = pg.evaluate("document.querySelector('#bubA').innerText.length + document.querySelector('#bubB').innerText.length")
        pg.click("#modal .x")
        pg.wait_for_timeout(200)
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_timeout(300)
        E["no_modal_on_chat_when_off"] = pg.locator(".spp-sheet").count() == 0
        pg.fill("#chatInput", "공사하고 대금을 못 받았어요")
        pg.click("#chatForm .send")
        pg.wait_for_function("document.querySelector('#chatlog').innerText.includes('지금 챙겨야 할 증거')", timeout=30000)
        log_txt = pg.inner_text("#chatlog")
        E["chat_has_points"] = "법정 변론 포인트" in log_txt
        E["chat_has_rebuttal"] = "예상 반박" in log_txt
        E["chat_has_evidence"] = "증거" in log_txt and "서식" in log_txt
        E["e_console_errors"] = errs
        E["e_request_failed"] = [f for f in fails if bad_fails(f)]
        ctx.close()

        # privacy.html 보존 확인 (통신판매번호 2026-광주광산-1025)
        pgp = br.new_context().new_page()
        rp = pgp.goto(BASE.rstrip("/") + "/privacy.html", wait_until="domcontentloaded")
        P = {"status": rp.status if rp else 0, "has_sales_no": "2026-광주광산-1025" in pgp.inner_text("body")}
        pgp.context.close()

        br.close()
        R = {"A_fresh_trial": A, "B_chat_pro_only": B, "C_fulltext_lock": C, "D_expired": D, "E_gate_off_regression": E, "P_privacy": P}
finally:
    if srv:
        srv.terminate()

print(json.dumps(R, ensure_ascii=False, indent=1))
A, B, C, D, E, P = R["A_fresh_trial"], R["B_chat_pro_only"], R["C_fulltext_lock"], R["D_expired"], R["E_gate_off_regression"], R["P_privacy"]
ok = (
    # A
    want_total in A["splash_badge"]
    and A["bar_0"] == "🎁 3일 무료 체험 1일차 · 만화 컷·3줄 요약 무제한 무료 · 판례 전문·변론 도우미는 PRO 전용"
    and "3일 무료 체험" in A["foot_0"]
    and A["state_0"]["active"] and not A["state_0"]["expired"] and A["state_0"]["comicFree"] and A["state_0"]["proLocked"]
    and A["privacy_href"] == "./privacy.html" and A["sound_btn"] == 1 and A["visitors_slot"] == 1
    and A["card_lock_tags_0"] == 0
    and (f"{meta['total']:,}" in A["total_count"]) and ("건" in A["total_count"])
    and A["search_count"].replace(",", "").isdigit() and int(A["search_count"].replace(",", "")) > 0
    and A["criminal_count"].replace(",", "").isdigit() and int(A["criminal_count"].replace(",", "")) > 0
    and all(all(cards[i].get(k) for k in ("comic_img", "bubbles", "order_len"))
            and cards[i]["summary_lines"] >= 3 and cards[i]["lock_count"] == 1
            and cards[i]["no_raw"] and cards[i]["no_kp"] and cards[i]["no_acts"] and cards[i]["no_quota_chip"]
            for i in range(4))
    and all("🔒 PRO로 전문 보기" in cards[i]["modal_txt"] for i in range(4))
    and all(all(x not in cards[i]["modal_txt"] for x in ("하루 2건", "무료 열람", "맛보기 소진", "PRO 맛보기 끝")) for i in range(4))
    and A["state_after4"]["active"] and A["state_after4"]["comicFree"]
    and "🔒 PRO로 전문 보기" in A["lock_txt"] and "월 2,500원" in A["lock_txt"]
    and f"{want_total} 전문" in A["lock_txt"] and "변론 도우미" in A["lock_txt"]
    and A["pro_sheet_monthly"] and A["pro_sheet_yearly"] and A["pro_sheet_total"] and A["pro_sheet_plans"] == 2
    and A["pro_sheet_no_old"] and A["pro_sheet_has_proonly_feat"] and "3일 무료 체험" in A["pro_sheet_note"]
    and "오픈 준비 중" in A["cta_status"] and A["modal_still_open_after_esc"]
    and not A["body_old_wording"] and A["body_has_new_wording"]
    and not A["a_console_errors"] and not A["a_request_failed"]
    # B
    and B["openchat_btn_has_pro_badge"] and B["openchat_opens_pro"] and B["openchat_in_chat_view"]
    and "3일 무료 체험" in B["openchat_sheet_note"]
    and B["chat_lock_visible"] and "🔒 PRO 전용" in B["chat_lock_txt"] and "월 2,500원" in B["chat_lock_txt"]
    and "PRO 전용" in (B["chat_input_placeholder"] or "") and B["chat_intro_badge"]
    and B["sample_opens_pro"] and B["sample_lock_card"] == 1 and "🔒 PRO 전용" in B["sample_lock_txt"]
    and B["submit_opens_pro"] and B["chat_no_answer_generated"] and B["chat_log_lock_cards"] == 2
    and B["tab_opens_pro"] and B["pro_btn_opens_sheet"] and B["pro_btn_sheet_has_total"] and B["pro_btn_sheet_has_trial_note"]
    and not B["b_console_errors"] and not B["b_request_failed"]
    # C
    and C["lock_count"] == 1 and "🔒 PRO로 전문 보기" in C["lock_txt"]
    and C["no_raw"] and C["no_kp"] and C["no_acts"] and C["has_comic"]
    and C["lock_opens_pro"] and C["sheet_total"]
    and not C["c_console_errors"] and not C["c_request_failed"]
    # D
    and D["auto_modal"] and "PRO 맛보기 종료" in D["auto_modal_note"] and D["auto_modal_has_total"] and D["auto_modal_has_prices"]
    and "PRO 맛보기 종료" in D["bar_expired"] and "is-locked" in D["bar_class"] and "PRO 맛보기 종료" in D["foot_expired"]
    and D["state"]["expired"] and D["state"]["comicLocked"] and D["state"]["proLocked"] and D["state"]["locked"]
    and D["card_lock_tags"] > 0 and "PRO 맛보기 종료" in D["card_lock_tag_txt"]
    and "🔒 PRO 맛보기 종료" in D["lock_txt"] and D["no_comic"] and D["no_summary"] and D["no_raw"] and D["no_kp"]
    and D["lock_opens_pro"] and D["pro_note_expired"]
    and D["chat_tab_opens_pro"] and "PRO 맛보기 종료" in D["chat_sheet_note"] and D["chat_lock_visible"]
    and "3일 무료 체험이 종료됐어요" in D["chat_lock_txt"]
    and D["no_auto_modal_again"]
    and not D["d_console_errors"] and not D["d_request_failed"]
    # E
    and E["bar_hidden_when_off"] and E["raw_len"] > 80 and E["kp_len"] > 0 and E["form_btn"] == 1 and E["no_lock"] and E["bubbles"] > 0
    and E["no_modal_on_chat_when_off"] and E["chat_has_points"] and E["chat_has_rebuttal"] and E["chat_has_evidence"]
    and not E["e_console_errors"] and not E["e_request_failed"]
    # P
    and P["status"] == 200 and P["has_sales_no"]
)
print("검수", "통과" if ok else "실패")
sys.exit(0 if ok else 1)
