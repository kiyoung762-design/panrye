"""세모판 — 6단계: 법제처 공식 법령해석례 8,041건 통합 검수 (Playwright 390×844).

확인하는 것
- 표지 숫자 실측 총 건수 · 출처에 법제처 법령해석례 포함
- 출처 필터 7개(법원 판례 / 헌재 결정례 / 소비자분쟁조정 / 금융분쟁조정 / 행정심판 / 법령해석례)
- 법령해석례 카드 `법령해석례` 배지 · 「법제처 · 해석일자 · 안건번호」 메타
- 상세 원문(질의요지·회답·이유) · 「법제처의 회답」 · 원문 링크(law.go.kr expcInfoP.do)
- 법령해석례 검색(하수도 등), 변론 도우미·PRO 모달의 총 건수 동적 표시, 옛 숫자(101,611) 없음
- 첫 화면 로딩 시간(첫 카드까지 ms) · 콘솔 오류 0 · 실패 요청 0 · HTTP 4xx/5xx 0
- 캡처: /workspace/downloads/semopan-expc-{cover,home,detail}.png

실행: python3 tools/test_expc.py [BASE]   (기본: 로컬 서버 http://127.0.0.1:8769/)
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

PORT = 8769
SHOT = "/workspace/downloads"
PREFIX = "semopan-expc"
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
TOTAL = meta["total"]
CC = meta["cc_total"]
KCA = meta["kca_total"]
FSS = meta["fss_total"]
ADM = meta["adm_total"]
EXPC = meta["expc_total"]
COURT = TOTAL - CC - KCA - FSS - ADM - EXPC
OLD_TOTALS = ("101,611", "86,206", "85,223", "55,025", "53,283", "40,744", "30,713")
OLD_NUMS = OLD_TOTALS + ("7,800",)
CHIP_LABELS = ["출처 전체", "법원 판례", "헌재 결정례", "소비자분쟁조정", "금융분쟁조정", "행정심판", "법령해석례"]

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

        t0 = time.time()
        pg.goto(BASE + "?opening=1", wait_until="domcontentloaded")
        pg.wait_for_selector("#splash .splash-emblem", timeout=15000)
        pg.wait_for_timeout(700)
        R["splash_badge"] = pg.inner_text("#splash .splash-count").strip()
        R["splash_src"] = pg.inner_text("#splash .splash-src").strip()
        R["splash_badge_box"] = pg.evaluate("""() => { const e = document.querySelector('#splash .splash-count');
            const r = e.getBoundingClientRect(); return {w: r.width, left: r.left, right: r.right,
            vw: innerWidth, sw: e.scrollWidth, cw: e.clientWidth}; }""")
        os.makedirs(SHOT, exist_ok=True)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-cover.png"))
        pg.click("#splash")
        pg.wait_for_function("!document.querySelector('#splash')", timeout=6000)
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.evaluate(GATE_OFF)
        pg.wait_for_timeout(600)
        R["load_ms_first_card"] = int((time.time() - t0) * 1000)

        # 홈 · 출처 필터
        R["total_count_txt"] = pg.inner_text("#count").strip()
        R["src_chips"] = pg.eval_on_selector_all("#sChips .chip", "els => els.map(e => e.textContent.trim())")
        R["count_전체"] = pg.inner_text("#count b").strip()
        R["page_has_old"] = any(x in pg.inner_text("body") for x in OLD_TOTALS)

        def pick(sel, label):
            pg.click(f'{sel} .chip:has-text("{label}")')
            pg.wait_for_timeout(450)
            return pg.inner_text("#count b").strip().replace(",", "")

        R["count_법원"] = pick("#sChips", "법원 판례")
        R["count_헌재"] = pick("#sChips", "헌재 결정례")
        R["count_kca"] = pick("#sChips", "소비자분쟁조정")
        R["count_fss"] = pick("#sChips", "금융분쟁조정")
        R["count_adm"] = pick("#sChips", "행정심판")
        R["count_expc"] = pick("#sChips", "법령해석례")
        R["expc_cards"] = pg.locator("#list .card").count()
        R["expc_badges"] = pg.locator("#list .card .expc-tag").count()
        R["expc_badge_txt"] = pg.locator("#list .card .expc-tag").first.inner_text().strip()
        R["expc_verdict_txt"] = pg.locator("#list .card .badge").first.inner_text().strip()
        R["expc_meta"] = pg.eval_on_selector_all("#list .card .meta", "els => els.slice(0,6).map(e => e.textContent.trim())")

        pg.evaluate("""() => { const c = document.querySelector('#count'), st = document.querySelector('.sticky');
          const y = c.getBoundingClientRect().top + window.scrollY - st.getBoundingClientRect().height - 6;
          window.scrollTo(0, Math.max(0, y)); }""")
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-home.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)

        # 법령해석례 상세
        pg.locator("#list .card").first.click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#rawBox') && "
                             "!document.querySelector('#rawBox').textContent.includes('불러오는 중')", timeout=15000)
        pg.wait_for_timeout(400)
        R["detail_badge"] = pg.inner_text("#modal .mhead .rowtop").strip()
        R["detail_meta"] = pg.inner_text("#modal .mhead .meta").strip()
        R["detail_k_label"] = pg.inner_text("#modal .bigv .k").strip()
        R["detail_v"] = pg.inner_text("#modal .bigv .v").strip()
        R["detail_raw_head"] = pg.inner_text("#modal .blk h3:has-text('원문')").strip()
        R["detail_raw_sections"] = pg.eval_on_selector_all("#rawBox .rl", "els => els.map(e => e.textContent.trim())")
        R["detail_raw_len"] = len(pg.inner_text("#rawBox"))
        R["detail_src"] = pg.inner_text("#modal .srcbox .srcl").strip()
        R["detail_srcp"] = pg.inner_text("#modal .srcbox .srcp").strip()
        R["detail_src_link"] = pg.get_attribute("#modal .srcbox a.btn", "href")
        R["detail_src_link_txt"] = pg.inner_text("#modal .srcbox a.btn").strip()
        R["detail_summary_lines"] = pg.locator("#sumBlk .steps li").count()
        R["detail_modal_old"] = any(x in pg.inner_text("#modal") for x in OLD_TOTALS)
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-detail.png"))
        pg.click("#modal .x")
        pg.wait_for_timeout(300)

        # 검색 — 법령해석례 안에서
        pg.fill("#q", "하수도")
        pg.wait_for_timeout(600)
        R["search_하수도"] = pg.inner_text("#count b").strip()
        pg.fill("#q", "건축")
        pg.wait_for_timeout(600)
        R["search_건축"] = pg.inner_text("#count b").strip()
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

        # PRO 모달
        pg.click("#proBtn")
        pg.wait_for_selector(".spp-sheet", timeout=5000)
        pg.wait_for_timeout(300)
        sheet = pg.inner_text(".spp-sheet")
        R["pro_has_total"] = f"{TOTAL:,}건" in sheet
        R["pro_has_expc"] = "법령해석례" in sheet
        R["pro_no_old"] = all(x not in sheet for x in OLD_NUMS)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)

        # 표지·본문에 옛 숫자 없음
        R["body_has_old_after"] = any(x in pg.inner_text("body") for x in OLD_TOTALS)

        R["console_errors"] = errs
        R["request_failed"] = fails
        R["bad_http"] = bad_http
        ctx.close()
        br.close()
finally:
    if srv:
        srv.terminate()

print(json.dumps(R, ensure_ascii=False, indent=1))
ok = (
    R["splash_badge"] == f"세모판 수록 {TOTAL:,}건"
    and "법령해석례" in R["splash_src"]
    and R["splash_badge_box"]["right"] <= R["splash_badge_box"]["vw"]
    and R["splash_badge_box"]["sw"] <= R["splash_badge_box"]["cw"] + 1
    and R["src_chips"] == CHIP_LABELS
    and R["count_전체"] == f"{TOTAL:,}"
    and R["count_법원"] == str(COURT) and R["count_헌재"] == str(CC) and R["count_kca"] == str(KCA)
    and R["count_fss"] == str(FSS) and R["count_adm"] == str(ADM) and R["count_expc"] == str(EXPC)
    and "법령해석례" in R["total_count_txt"]
    and not R["page_has_old"] and not R["detail_modal_old"] and not R["body_has_old_after"]
    and R["expc_cards"] > 0 and R["expc_badges"] == R["expc_cards"] and R["expc_badge_txt"] == "법령해석례"
    and R["expc_verdict_txt"] == "회답"
    and all("법제처" in x for x in R["expc_meta"])
    and "법령해석례" in R["detail_badge"] and "회답" in R["detail_badge"]
    and "법제처" in R["detail_meta"] and "법령해석례" in R["detail_meta"]
    and R["detail_k_label"] == "법제처의 회답" and R["detail_v"] == "회답"
    and R["detail_raw_head"].startswith("📄 실제 법령해석례 원문")
    and R["detail_raw_sections"] == ["【질의요지】", "【회답】", "【이유】"]
    and R["detail_raw_len"] > 300
    and "법제처 법령해석례" in R["detail_src"]
    and R["detail_src_link"].startswith("https://www.law.go.kr/LSW/expcInfoP.do?expcSeq=")
    and "법령해석례" in R["detail_srcp"] and "법제처" in R["detail_srcp"]
    and "해석례 원문 보기" in R["detail_src_link_txt"]
    and R["detail_summary_lines"] >= 3
    and 0 < int(R["search_하수도"].replace(",", "")) < EXPC
    and 0 < int(R["search_건축"].replace(",", "")) < EXPC
    and f"{TOTAL:,}건" in R["sit_meta"] and "법령해석례" in R["sit_meta"]
    and R["chat_mcard_count"] > 0 and R["chat_text_has"]
    and R["pro_has_total"] and R["pro_has_expc"] and R["pro_no_old"]
    and not R["console_errors"] and not R["request_failed"] and not R["bad_http"]
)
print("PASS" if ok else "FAIL")
