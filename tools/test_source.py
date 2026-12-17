"""세모판 — 판례 출처 상시 표기 검수.
- 상단(헤더 아래) 출처 뱃지 노출·문구
- 스크롤해도(sticky) 출처가 보이는지
- 판례 상세 모달 하단 출처 줄 노출
- 하단 푸터 출처·참고 고지 노출(피드·변론 도우미 두 화면)
- 콘솔 오류 0건
실행: python3 tools/test_source.py [BASE]
  BASE 기본값은 로컬 서버(http://127.0.0.1:8765/)이며, 넘기면 그 주소를 쓴다.
"""
import sys, json, subprocess, time, socket
from playwright.sync_api import sync_playwright

PORT = 8765
SHOT = "/workspace/downloads/semopan"


def port_open(host="127.0.0.1", port=PORT):
    s = socket.socket()
    s.settimeout(0.4)
    try:
        return s.connect_ex((host, port)) == 0
    finally:
        s.close()


def serve():
    """로컬 서버가 없으면 띄운다(테스트가 끝나면 종료)."""
    if port_open():
        return None
    p = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
        cwd="/workspace/panrye", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        if port_open():
            return p
        time.sleep(0.15)
    p.kill()
    raise RuntimeError("로컬 서버를 띄우지 못했습니다")


BASE = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{PORT}/"
LIVE = BASE.startswith("http") and "127.0.0.1" not in BASE
srv = None if LIVE else serve()

report = {}
try:
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale="ko-KR")
        pg = ctx.new_page()
        errs, fails = [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}"))

        # 오프닝은 건너뛰고 본 화면부터 본다(세션 1회 규칙과 같은 경로)
        pg.add_init_script("try{sessionStorage.setItem('semopan_opening_v3','1')}catch(e){}")
        pg.goto(BASE, wait_until="load")
        pg.wait_for_selector("#list .card, #list .empty", timeout=15000)

        # 1) 상단 출처(헤더 아래) — 보이고, 문구에 법제처·law.go.kr이 들어가는지
        badge = pg.locator(".srcbadge").first
        report["header_badge_visible"] = badge.is_visible()
        report["header_badge_text"] = badge.inner_text().replace("\n", " ")
        report["header_badge_top"] = round(badge.bounding_box()["y"])
        report["header_badge_within_first_screen"] = badge.bounding_box()["y"] < 844
        pg.screenshot(path=f"{SHOT}/1-상단-출처.png")

        # 2) 스크롤해도 검색줄(sticky)이 붙어 있는지 — 출처 뱃지가 화면 밖이므로 이때는 푸터·상세가 보탠다
        pg.evaluate("window.scrollTo(0, 900)")
        pg.wait_for_timeout(500)
        report["sticky_top_after_scroll"] = round(pg.eval_on_selector(".sticky", "e=>e.getBoundingClientRect().top"))
        report["sticky_pinned"] = abs(report["sticky_top_after_scroll"]) <= 1
        report["header_badge_offscreen_after_scroll"] = pg.eval_on_selector(
            ".srcbadge", "e=>e.getBoundingClientRect().bottom < 0")
        pg.screenshot(path=f"{SHOT}/2-스크롤-중.png")

        # 3) 목록 첫 카드가 실제 판례 번호를 보여 주는지(신뢰 표기의 기본)
        pg.evaluate("window.scrollTo(0, 0)")
        report["card_count"] = pg.eval_on_selector_all("#list .card", "e=>e.length")
        report["first_card_meta"] = pg.eval_on_selector("#list .card .meta", "e=>e.innerText")

        # 4) 판례 상세 모달 하단 출처
        pg.locator("#list .card").first.click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_timeout(900)
        src = pg.locator("#modal .srcbox").first
        report["modal_source_visible"] = src.is_visible()
        report["modal_source_text"] = src.inner_text().replace("\n", " ")
        report["modal_source_has_case_no"] = pg.eval_on_selector(
            "#modal .srcbox", "e=>e.dataset.caseNo || ''")
        pg.evaluate("document.querySelector('.sheet').scrollTop = 99999")
        pg.wait_for_timeout(500)
        pg.screenshot(path=f"{SHOT}/4-상세-하단-출처.png")

        # 5) 상세 안의 원문 링크가 실제 law.go.kr 로 가는지
        links = pg.eval_on_selector_all("#modal a[href*='law.go.kr']", "e=>e.map(a=>a.href)")
        report["modal_lawgo_links"] = links
        pg.locator("#modal .x").click()
        pg.wait_for_timeout(300)

        # 6) 하단 푸터(피드) — 화면 맨 아래로 내려 확인
        foot = pg.locator("footer.appfoot").first
        report["footer_exists"] = foot.count() > 0
        report["footer_text"] = foot.inner_text().replace("\n", " ") if foot.count() else ""
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pg.wait_for_timeout(400)
        fb = foot.bounding_box()
        report["footer_reachable_at_bottom"] = bool(fb and fb["y"] < 844)
        pg.screenshot(path=f"{SHOT}/3-하단-푸터.png")

        # 7) 변론 도우미 화면에서도 푸터가 보이는지
        pg.locator(".tabbar button[data-view='chat']").click()
        pg.wait_for_timeout(400)
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pg.wait_for_timeout(400)
        report["footer_on_chat_view"] = foot.is_visible()
        # 푸터가 고정 입력창에 가리지 않는지: 푸터 아래 끝이 채팅바 위인지
        fb2 = foot.bounding_box()
        cb = pg.locator(".chatbar").bounding_box()
        report["footer_bottom_vs_chatbar"] = {"foot_bottom": round(fb2["y"] + fb2["height"]),
                                              "chatbar_top": round(cb["y"])}
        pg.screenshot(path=f"{SHOT}/5-변론도우미-푸터.png")

        report["console_errors"] = errs
        report["request_failures"] = [f for f in fails if "favicon" not in f]
        br.close()
finally:
    if srv:
        srv.terminate()

print(json.dumps(report, ensure_ascii=False, indent=2))
