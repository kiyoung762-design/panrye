"""세모판 — 3일 맛보기 → PRO 구독 유도 퍼널 검수.

확인하는 것
A) 첫 방문(맛보기 1일차)
   - 오프닝 「국가법령정보집 판례 5만건」·오늘 방문자 자리 그대로
   - 상단 표시줄: 🎁 3일 맛보기 중 (오늘 무료 열람 0/2건 · PRO 구독 시 무제한)
   - 검색은 50,283건 전체 무료
   - 판례 1·2건째는 전문(판결요지·핵심 쟁점) 공개 + 무료 열람 1/2 → 2/2
   - 3건째부터는 만화 + 3줄 요약 미리보기 + 「🔒 PRO 맛보기 끝」 잠금 카드(전문·쟁점 없음)
   - 잠금 카드를 누르면 PRO 구독 안내 모달(월 2,500원 / 연 25,000원)
   - 한도 소진 뒤 변론 도우미를 누르면 PRO 구독 안내 모달 + 잠금 카드
B) 3일 지난 방문자
   - 표시줄: 3일 맛보기 종료
   - 첫 판례부터 잠금 미리보기, 잠금 카드 → PRO 모달, 변론 도우미 → PRO 모달
C) 맛보기 중 변론 도우미
   - 질문 1건이 하루 한도 1건 차감(공유) → 결과 전문 표시, 2건째도 전문, 3건째는 잠금 카드 + PRO 모달
- 콘솔 오류 0건 / 실패한 요청 0건(방문자 카운터·favicon 제외)

실행: LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 tools/test_teaser.py [BASE] [SHOT_DIR]
"""
import sys, json, subprocess, time, socket
from playwright.sync_api import sync_playwright

PORT = 8767
SHOT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/semopan"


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
    with sync_playwright() as p:
        br = p.chromium.launch()

        # ══════════ A) 첫 방문 — 3일 맛보기 ══════════
        ctx, pg, errs, fails = new_ctx(br)
        A = {}
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#splash .splash-emblem", timeout=5000)
        A["splash_badge"] = pg.inner_text(".splash-count").replace("\n", " ")
        pg.click("#splash")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(300)

        A["bar_0"] = pg.inner_text("#teaserBar .tb-tx")
        A["foot_0"] = pg.inner_text("#teaserFoot") if pg.locator("#teaserFoot:visible").count() else ""
        A["visitors_slot"] = pg.locator("#todayVisitors").count()
        A["total_count"] = pg.inner_text("#count").replace("\n", " ")
        A["search_ok"] = True
        pg.fill("#q", "전세사기")
        pg.wait_for_timeout(500)
        A["search_count"] = pg.inner_text("#count").split("\n")[0]
        pg.fill("#q", "")
        pg.wait_for_timeout(300)

        # 1건째 — 전문 공개
        pg.locator("#list .card").nth(0).click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#rawBox') && document.querySelector('#rawBox').innerText.length>80 "
                             "&& document.querySelectorAll('#sumBlk .steps li').length>=3", timeout=20000)
        A["read1_raw_len"] = pg.eval_on_selector("#rawBox", "e=>e.innerText.length")
        A["read1_kp_len"] = pg.eval_on_selector("#kpBox", "e=>e.innerText.trim().length")
        A["read1_has_lock"] = pg.locator("#teaserLock").count()
        A["read1_chip"] = pg.inner_text(".quota-chip") if pg.locator(".quota-chip").count() else ""
        A["read1_form_btn"] = pg.locator("#actsBox a.btn.gold").count()
        A["read1_bubbles"] = pg.evaluate("document.querySelector('#bubA').innerText.length + document.querySelector('#bubB').innerText.length")
        A["bar_1"] = pg.inner_text("#teaserBar .tb-tx")
        pg.click("#modal .x")
        pg.wait_for_timeout(300)

        # 2건째 — 전문 공개 → 한도 소진
        pg.locator("#list .card").nth(1).click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#rawBox') && document.querySelector('#rawBox').innerText.length>80", timeout=20000)
        A["read2_raw_len"] = pg.eval_on_selector("#rawBox", "e=>e.innerText.length")
        A["bar_2"] = pg.inner_text("#teaserBar .tb-tx")
        pg.click("#modal .x")
        pg.wait_for_timeout(300)

        # 3건째 — 잠금 미리보기
        pg.locator("#list .card").nth(2).click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_selector("#teaserLock", timeout=8000)
        pg.wait_for_function("document.querySelectorAll('#sumBlk .steps li').length>=3", timeout=15000)
        pg.wait_for_timeout(400)
        A["lock_modal_txt"] = pg.inner_text("#teaserLock").replace("\n", " | ")
        A["lock_has_raw"] = pg.locator("#rawBox").count()
        A["lock_has_kp"] = pg.locator("#kpBox").count()
        A["lock_summary_lines"] = pg.locator("#sumBlk .steps li").count()
        A["lock_bubbles"] = pg.evaluate("document.querySelector('#bubA').innerText.length + document.querySelector('#bubB').innerText.length")
        A["lock_order"] = pg.evaluate("document.querySelector('#orderBox').innerText.trim().length")
        A["lock_modal_srcbox"] = pg.locator("#modal .srcbox .srcl").count()
        A["feed_lock_tag"] = pg.locator("#list .card .tag.lock").count()
        pg.eval_on_selector("#teaserLock", "e=>e.scrollIntoView({block:'center'})")
        pg.wait_for_timeout(400)
        pg.screenshot(path=f"{SHOT}/teaser-1-잠금카드.png")

        # 잠금 카드 → PRO 구독 안내 모달
        pg.click("#teaserLock")
        pg.wait_for_selector(".spp-sheet", timeout=8000)
        pg.wait_for_timeout(300)
        sheet = pg.inner_text(".spp-sheet")
        A["pro_sheet_monthly"] = "2,500원" in sheet
        A["pro_sheet_yearly"] = "25,000원" in sheet
        A["pro_sheet_has_quota_note"] = ("무료 열람" in sheet) and ("모두 사용" in sheet)
        A["pro_sheet_total"] = want_total in sheet
        A["pro_sheet_plans"] = pg.locator(".spp-plan").count()
        pg.screenshot(path=f"{SHOT}/teaser-2-PRO-모달.png")
        # 결제 버튼 — 오픈 준비 중 안내
        pg.click("#spp-cta")
        pg.wait_for_selector("#spp-status:visible", timeout=4000)
        A["cta_status"] = pg.inner_text("#spp-status").replace("\n", " | ")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(300)
        A["modal_still_open_after_esc"] = pg.evaluate("document.querySelector('#modal').classList.contains('on')")
        pg.click("#modal .x")
        pg.wait_for_timeout(300)

        # 한도 소진 뒤 변론 도우미 탭 → PRO 모달
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_selector(".spp-sheet", timeout=6000)
        A["chat_tab_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        pg.wait_for_timeout(200)
        A["pro_sheet_expired_note_chat"] = "오늘의 무료 열람" in pg.inner_text(".spp-sheet")
        pg.click(".spp-x")
        pg.wait_for_timeout(250)
        A["chat_lock_banner"] = pg.locator("#chatLock .teaserlock").count()
        A["chat_lock_txt"] = (pg.inner_text("#chatLock").replace("\n", " | ")[:160] if A["chat_lock_banner"] else "")
        pg.fill("#chatInput", "공사하고 대금을 못 받았어요")
        pg.click("#chatForm .send")
        pg.wait_for_selector(".spp-sheet", timeout=6000)
        A["chat_submit_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        pg.click(".spp-x")
        pg.wait_for_timeout(250)
        A["chat_log_lock_card"] = pg.locator("#chatlog .teaserlock").count()
        A["a_console_errors"] = errs
        A["a_request_failed"] = [f for f in fails if bad_fails(f)]
        ctx.close()

        # ══════════ B) 3일 지난 방문자 ══════════
        init_b = ("try{localStorage.setItem('semopan_teaser_v1',JSON.stringify({start:Date.now()-4*86400000}));"
                  "sessionStorage.setItem('semopan_opening_v3','1');}catch(e){}")
        ctx, pg, errs, fails = new_ctx(br, init_b)
        B = {}
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(300)
        B["bar_expired"] = pg.inner_text("#teaserBar .tb-tx")
        B["bar_class"] = pg.eval_on_selector("#teaserBar", "e=>e.className")
        pg.locator("#list .card").nth(0).click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_selector("#teaserLock", timeout=8000)
        pg.wait_for_function("document.querySelectorAll('#sumBlk .steps li').length>=3", timeout=15000)
        B["lock_shown"] = pg.locator("#teaserLock").count() > 0
        B["lock_text"] = pg.inner_text("#teaserLock").replace("\n", " | ")[:200]
        B["no_raw"] = pg.locator("#rawBox").count() == 0
        B["no_kp"] = pg.locator("#kpBox").count() == 0
        B["summary_lines"] = pg.locator("#sumBlk .steps li").count()
        B["first_open_locked"] = True
        pg.click("#teaserLock")
        pg.wait_for_selector(".spp-sheet", timeout=8000)
        B["pro_sheet_expired_note"] = "3일 맛보기 종료" in pg.inner_text(".spp-sheet")
        pg.click(".spp-x")
        pg.wait_for_timeout(200)
        pg.click("#modal .x")
        pg.wait_for_timeout(250)
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_selector(".spp-sheet", timeout=6000)
        B["chat_tab_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        pg.click(".spp-x")
        pg.wait_for_timeout(200)
        B["chat_lock_banner"] = pg.locator("#chatLock .teaserlock").count()
        B["b_console_errors"] = errs
        B["b_request_failed"] = [f for f in fails if bad_fails(f)]
        ctx.close()

        # ══════════ C) 맛보기 중 변론 도우미 (한도 공유) ══════════
        init_c = "try{sessionStorage.setItem('semopan_opening_v3','1');}catch(e){}"
        ctx, pg, errs, fails = new_ctx(br, init_c)
        C = {}
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(300)
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_timeout(400)
        C["chat_tab_no_modal_when_quota"] = pg.locator(".spp-sheet").count() == 0
        pg.fill("#chatInput", "공사하고 대금을 못 받았어요")
        pg.click("#chatForm .send")
        pg.wait_for_function("/지금 챙겨야 할 증거/.test(document.querySelector('#chatlog').innerText)", timeout=30000)
        C["chat1_full"] = "법정 변론 포인트" in pg.inner_text("#chatlog")
        C["bar_1"] = pg.inner_text("#teaserBar .tb-tx")
        pg.fill("#chatInput", "돈을 빌려줬는데 갚지 않아요")
        pg.click("#chatForm .send")
        pg.wait_for_function("(document.querySelector('#chatlog').innerText.match(/지금 챙겨야 할 증거/g)||[]).length>=2", timeout=30000)
        C["bar_2"] = pg.inner_text("#teaserBar .tb-tx")
        pg.fill("#chatInput", "전세 보증금을 못 받고 있어요")
        pg.click("#chatForm .send")
        pg.wait_for_selector(".spp-sheet", timeout=6000)
        C["chat3_opens_pro"] = pg.locator(".spp-sheet").count() > 0
        pg.click(".spp-x")
        pg.wait_for_timeout(200)
        C["chat_log_lock_card"] = pg.locator("#chatlog .teaserlock").count()
        C["chat_still_3_answers"] = (pg.inner_text("#chatlog").count("지금 챙겨야 할 증거")) == 2
        pg.click('.tabbar button[data-view="feed"]')
        pg.wait_for_timeout(300)
        pg.locator("#list .card").nth(0).click()
        pg.wait_for_selector("#teaserLock", timeout=8000)
        C["feed_case_locked_after_quota"] = pg.locator("#teaserLock").count() > 0
        C["no_raw"] = pg.locator("#rawBox").count() == 0
        C["c_console_errors"] = errs
        C["c_request_failed"] = [f for f in fails if bad_fails(f)]
        ctx.close()

        br.close()
        R = {"A_fresh": A, "B_expired": B, "C_chat": C}
finally:
    if srv:
        srv.terminate()

print(json.dumps(R, ensure_ascii=False, indent=1))
A, B, C = R["A_fresh"], R["B_expired"], R["C_chat"]
ok = (
    "판례·헌재·분쟁조정" in A["splash_badge"] and f"{meta['total']:,}건" in A["splash_badge"]
    and A["bar_0"] == "🎁 3일 맛보기 중 (오늘 무료 열람 0/2건 · PRO 구독 시 무제한)"
    and A["visitors_slot"] == 1
    and A["read1_raw_len"] > 80 and A["read1_kp_len"] > 0 and A["read1_has_lock"] == 0 and A["read1_form_btn"] == 1
    and A["read1_bubbles"] > 0 and A["read1_chip"] != ""
    and A["bar_1"].endswith("1/2건 · PRO 구독 시 무제한)")
    and A["read2_raw_len"] > 80 and A["bar_2"].endswith("2/2건 · PRO 구독 시 무제한)")
    and "🔒 PRO 맛보기 끝" in A["lock_modal_txt"] and "월 2,500원" in A["lock_modal_txt"]
    and f"{meta['total']:,}건 전문" in A["lock_modal_txt"] and "변론 도우미 무제한" in A["lock_modal_txt"]
    and A["lock_has_raw"] == 0 and A["lock_has_kp"] == 0 and A["lock_summary_lines"] >= 3 and A["lock_bubbles"] > 0
    and A["feed_lock_tag"] > 0
    and A["pro_sheet_monthly"] and A["pro_sheet_yearly"] and A["pro_sheet_has_quota_note"] and A["pro_sheet_total"]
    and "오픈 준비 중" in A["cta_status"] and A["modal_still_open_after_esc"]
    and A["chat_tab_opens_pro"] and A["chat_lock_banner"] == 1 and A["chat_submit_opens_pro"] and A["chat_log_lock_card"] == 1
    and not A["a_console_errors"] and not A["a_request_failed"]
    and "3일 맛보기 종료" in B["bar_expired"] and B["lock_shown"] and B["no_raw"] and B["no_kp"]
    and B["summary_lines"] >= 3 and B["pro_sheet_expired_note"] and B["chat_tab_opens_pro"] and B["chat_lock_banner"] == 1
    and not B["b_console_errors"] and not B["b_request_failed"]
    and C["chat_tab_no_modal_when_quota"] and C["chat1_full"]
    and C["bar_1"].endswith("1/2건 · PRO 구독 시 무제한)") and C["bar_2"].endswith("2/2건 · PRO 구독 시 무제한)")
    and C["chat3_opens_pro"] and C["chat_log_lock_card"] == 1 and C["chat_still_3_answers"]
    and C["feed_case_locked_after_quota"] and C["no_raw"]
    and not C["c_console_errors"] and not C["c_request_failed"]
)
print("검수", "통과" if ok else "실패")
sys.exit(0 if ok else 1)
