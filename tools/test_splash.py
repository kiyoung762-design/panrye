"""세모판 오프닝(스플래시) 화면 로컬 검수.
- 스플래시가 뜨는지 / 약 5초 뒤 스스로 닫히는지 / 터치하면 즉시 닫히는지
- 세션 1회 규칙(새로고침하면 안 뜸, 새 탭이면 뜸)
- 콘솔 오류 0건
"""
import sys, json, time
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/"
SHOT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/downloads/semopan/스플래시-오프닝.png"
report = {}

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844},
                         device_scale_factor=2, is_mobile=True, has_touch=True,
                         locale="ko-KR")
    page = ctx.new_page()
    errs, fails = [], []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}"))

    # 1) 첫 진입 — 스플래시가 떠야 한다
    t0 = time.time()
    page.goto(BASE, wait_until="load")
    page.wait_for_selector("#splash", state="visible", timeout=3000)
    report["splash_visible_on_first_visit"] = True
    report["bg_color"] = page.eval_on_selector("#splash", "e=>getComputedStyle(e).backgroundColor")
    report["z_index"] = page.eval_on_selector("#splash", "e=>getComputedStyle(e).zIndex")
    report["text"] = page.eval_on_selector("#splash", "e=>e.innerText")
    report["logo_svg"] = page.eval_on_selector("#splash svg", "e=>e.getBoundingClientRect().width")
    report["scroll_locked"] = page.evaluate("getComputedStyle(document.body).overflow")
    page.wait_for_timeout(450)  # 등장 애니메이션 뒤
    page.screenshot(path=SHOT)
    report["shot_at_ms"] = int((time.time() - t0) * 1000)

    # 2) 자동으로 닫히는지 (약 5초 + 페이드아웃 0.6초)
    page.wait_for_selector("#splash", state="detached", timeout=9000)
    report["closed_by_ms"] = int((time.time() - t0) * 1000)
    report["auto_close_within_5s_plus_fade"] = 5000 <= report["closed_by_ms"] <= 7000
    report["scroll_restored"] = page.evaluate("getComputedStyle(document.body).overflow")

    # 3) 세션 1회 — 새로고침하면 안 뜬다
    page.reload(wait_until="load")
    page.wait_for_timeout(300)
    report["hidden_after_reload_same_session"] = page.eval_on_selector_all("#splash", "e=>e.length") == 0

    # 4) 탭해서 바로 닫기 (강제 표시)
    page.goto(BASE + "?opening=1", wait_until="load")
    page.wait_for_selector("#splash", state="visible", timeout=3000)
    t1 = time.time()
    page.mouse.click(195, 420)
    page.wait_for_selector("#splash", state="detached", timeout=2000)
    report["closed_by_tap_ms"] = int((time.time() - t1) * 1000)

    # 5) 앱 화면이 정상인지
    page.wait_for_selector("#list .card, #list .empty", timeout=8000)
    report["feed_cards"] = page.eval_on_selector_all("#list .card", "e=>e.length")
    page.screenshot(path="/workspace/downloads/semopan/오프닝-닫힌-뒤-피드.png")

    report["console_errors"] = errs
    report["request_failures"] = [f for f in fails if "favicon" not in f]
    br.close()

print(json.dumps(report, ensure_ascii=False, indent=2))
