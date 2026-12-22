"""세모판 — 4단계: 금융감독원 금융분쟁조정위원회 결정례·분쟁조정사례 983건 통합 검수 (Playwright 390×844).

확인하는 것
- 표지(오프닝) 숫자 86,206건 · 출처에 금융감독원 포함
- 출처 필터 5개(법원 80,481 / 헌재 3,000 / 소비자분쟁조정 1,742 / 금융분쟁조정 983)
- 금융분쟁조정 카드 `금감원 조정` 배지 · 상세 원문(주문·청구취지·이유), 분쟁조정사례 상세(민원내용·쟁점·처리결과·유의사항)
- 상세 출처 박스·원문 링크(fss.or.kr)
- 변론 도우미·PRO 모달의 총 건수(86,206), 옛 숫자 없음
- 콘솔 오류 0 · 실패 요청 0 · HTTP 4xx/5xx 0
- 캡처: /workspace/downloads/semopan-fss-{cover,home,detail}.png

실행: python3 tools/test_fss.py [BASE]   (기본: 로컬 서버 http://127.0.0.1:8768/)
"""
import json
import os
import socket
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

# 2026-12-22 정책 개편: 판례 원문 전문·변론 도우미는 PRO 전용 — 데이터/엔진 검수에서는 게이트를 끄고 본다
GATE_OFF = "() => { try { window.SEMOPRO.CONFIG.TEASER_ENABLED = false; window.SEMOPRO.CONFIG.PAYWALL_ENABLED = false; if (window.refreshTeaserUI) window.refreshTeaserUI(); } catch (e) {} }"

PORT = 8768
SHOT = "/workspace/downloads"
PREFIX = "semopan-fss"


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

meta = json.load(open("/workspace/panrye/data/meta.json", encoding="utf-8"))
TOTAL = meta["total"]            # 86,206
CC = meta["cc_total"]            # 3,000
KCA = meta["kca_total"]          # 1,742
FSS = meta["fss_total"]          # 983
COURT = TOTAL - CC - KCA - FSS   # 80,481

R = {}
try:
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale="ko-KR")
        pg = ctx.new_page()
        errs, fails, bad_http = [], [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}")
              if ("abacus" not in r.url and "favicon" not in r.url) else None)
        pg.on("response", lambda r: bad_http.append(f"{r.status} {r.url}")
              if r.status >= 400 and ("abacus" not in r.url and "favicon" not in r.url) else None)

        # ── 1. 표지(오프닝) ───────────────────────────────────────────
        t0 = time.time()
        pg.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg.wait_for_selector("#splash .splash-emblem", timeout=15000)
        pg.wait_for_timeout(700)
        R["splash_badge"] = pg.inner_text("#splash .splash-count").strip()
        R["splash_src"] = pg.inner_text("#splash .splash-src").strip()
        box = pg.evaluate("""() => { const e = document.querySelector('#splash .splash-count');
            const r = e.getBoundingClientRect(); return {w: r.width, left: r.left, right: r.right,
            vw: innerWidth, sw: e.scrollWidth, cw: e.clientWidth}; }""")
        R["splash_badge_box"] = box
        os.makedirs(SHOT, exist_ok=True)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-cover.png"))
        pg.click("#splash")
        pg.wait_for_function("!document.querySelector('#splash')", timeout=5000)
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.evaluate(GATE_OFF)
        R["load_ms_first_card"] = int((time.time() - t0) * 1000)

        # ── 2. 홈 · 출처 필터 ────────────────────────────────────────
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
        R["fss_cards"] = pg.locator("#list .card").count()
        R["fss_badges"] = pg.locator("#list .card .fss-tag").count()
        R["fss_meta"] = pg.eval_on_selector_all("#list .card .meta", "els => els.slice(0,6).map(e => e.textContent.trim())")

        # 홈 캡처(금융분쟁조정 필터 상태)
        pg.evaluate("""() => { const c = document.querySelector('#count'), st = document.querySelector('.sticky');
          const y = c.getBoundingClientRect().top + window.scrollY - st.getBoundingClientRect().height - 6;
          window.scrollTo(0, Math.max(0, y)); }""")
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-home.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)

        # ── 3. 금융분쟁조정 결정례 상세 ─────────────────────────────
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
        R["detail_src_link"] = pg.get_attribute("#modal .srcbox a.btn", "href")
        R["detail_summary_lines"] = pg.locator("#sumBlk .steps li").count()
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-detail.png"))
        pg.click("#modal .x")
        pg.wait_for_timeout(300)

        # ── 4. 분쟁조정사례 상세 (맛보기 상태 초기화 후) ────────────
        pg.evaluate("() => { try { localStorage.removeItem('semopan_teaser_v1'); localStorage.removeItem('semopan_teaser_day_v1'); } catch (e) {} }")
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.evaluate(GATE_OFF)
        pg.click('#sChips .chip:has-text("금융분쟁조정")')
        pg.wait_for_timeout(400)
        pg.fill("#q", "실손보험금을 지급받지 못한 사례")
        pg.wait_for_timeout(600)
        R["case_search_count"] = pg.inner_text("#count b").strip()
        pg.locator('#list .card:has(.badge:has-text("조정사례"))').first.click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#rawBox') && "
                             "!document.querySelector('#rawBox').textContent.includes('불러오는 중')", timeout=15000)
        pg.wait_for_timeout(300)
        R["case_badge"] = pg.inner_text("#modal .mhead .rowtop").strip()
        R["case_meta"] = pg.inner_text("#modal .mhead .meta").strip()
        R["case_raw_sections"] = pg.eval_on_selector_all("#rawBox .rl", "els => els.map(e => e.textContent.trim())")
        R["case_raw_len"] = len(pg.inner_text("#rawBox"))
        R["case_src_link"] = pg.get_attribute("#modal .srcbox a.btn", "href")
        pg.click("#modal .x")
        pg.wait_for_timeout(250)
        pg.click("#qClear")
        pg.wait_for_timeout(200)
        pg.click('#sChips .chip:has-text("출처 전체")')
        pg.wait_for_timeout(300)

        # 맛보기 2건 소진 → 초기화하고 변론 도우미·PRO 확인
        pg.evaluate("() => { try { localStorage.removeItem('semopan_teaser_v1'); localStorage.removeItem('semopan_teaser_day_v1'); } catch (e) {} }")
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.evaluate(GATE_OFF)
        pg.wait_for_timeout(200)

        # ── 5. 변론 도우미 ──────────────────────────────────────────
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_selector("#view-chat:not([hidden])", timeout=5000)
        pg.wait_for_function("!document.querySelector('#sitMeta').textContent.includes('불러오는 중')", timeout=10000)
        R["sit_meta"] = pg.inner_text("#sitMeta").strip()
        pg.fill("#chatInput", "보험금을 못 받고 있어요")
        pg.click("#chatForm .send")
        pg.wait_for_function("document.querySelector('#chatlog').innerText.includes('지금 챙겨야 할 증거')", timeout=30000)
        R["chat_mcard_count"] = pg.locator("#chatlog .mcard").count()
        R["chat_has_fss"] = "금융분쟁조정위원회" in pg.inner_text("#chatlog") or "보험금" in pg.inner_text("#chatlog")

        # ── 6. PRO 모달 ─────────────────────────────────────────────
        pg.click("#proBtn")
        pg.wait_for_selector(".spp-sheet", timeout=5000)
        pg.wait_for_timeout(300)
        sheet = pg.inner_text(".spp-sheet")
        R["pro_has_total"] = f"{TOTAL:,}건" in sheet
        R["pro_no_old"] = all(x not in sheet for x in ("85,223", "55,025", "53,283", "40,744", "30,713", "7,800"))
        pg.keyboard.press("Escape")

        R["console_errors"] = errs
        R["request_failed"] = fails
        R["bad_http"] = bad_http
        br.close()
finally:
    if srv:
        srv.terminate()

print(json.dumps(R, ensure_ascii=False, indent=1))
ok = (
    R["splash_badge"] == f"판례·헌재·분쟁조정 {TOTAL:,}건"
    and "금융감독원" in R["splash_src"]
    and R["splash_badge_box"]["right"] <= R["splash_badge_box"]["vw"]
    and R["splash_badge_box"]["sw"] <= R["splash_badge_box"]["cw"] + 1
    and R["src_chips"] == ["출처 전체", "법원 판례", "헌재 결정례", "소비자분쟁조정", "금융분쟁조정"]
    and R["count_전체"] == f"{TOTAL:,}"
    and R["count_법원"] == str(COURT)
    and R["count_헌재"] == str(CC)
    and R["count_kca"] == str(KCA)
    and R["count_fss"] == str(FSS)
    and R["fss_cards"] > 0 and R["fss_badges"] == R["fss_cards"]
    and all("금융분쟁조정위원회" in x for x in R["fss_meta"])
    and "금감원 조정" in R["detail_badge"]
    and "금융분쟁조정위원회" in R["detail_meta"]
    and "금융분쟁조정위원회의 결정" == R["detail_k_label"]
    and R["detail_raw_sections"] == ["【주문】", "【청구취지】", "【이유】"]
    and R["detail_raw_len"] > 500
    and "금융감독원" in R["detail_src"]
    and R["detail_src_link"].startswith("https://www.fss.or.kr/")
    and R["detail_summary_lines"] >= 3
    and R["case_raw_sections"][:3] == ["【민원내용】", "【쟁점】", "【처리결과】"]
    and R["case_raw_len"] > 300
    and R["case_src_link"].startswith("https://www.fss.or.kr/")
    and f"{TOTAL:,}" in R["sit_meta"]
    and R["pro_has_total"] and R["pro_no_old"]
    and not R["console_errors"] and not R["request_failed"] and not R["bad_http"]
)
print("PASS" if ok else "FAIL")
