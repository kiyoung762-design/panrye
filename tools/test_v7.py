"""세모판 — 7단계: 조세심판원·공정거래위원회·주택·상가 임대차·개인정보 분쟁조정 통합 검수 (Playwright 390×844).

확인하는 것
- 표지·홈 총 건수(실측 meta.total) · 출처 필터 11종(신규 조세심판/공정위 결정/임대차 조정/개인정보 조정)
- 신규 원천별 카운트·배지·상세(3줄 요약·원문·출처 링크)
- 홈 카운터 숫자+단위 줄바꿈(한 줄) · 가로 오버플로 0
- 검색(양도소득세·담합 등) · ?q= 프리필 회귀
- 만화 3일 무료 체험·변론 PRO 규칙(semopan-v37 규칙 유지: TEASER_DAYS=3, PAYWALL=true) 회귀
- PRO 모달 총 건수 동적 표시 · 옛 숫자 없음
- 첫 화면 로딩 시간·콘솔 오류 0·실패 요청 0·HTTP 4xx/5xx 0
- 캡처: /workspace/downloads/semopan_v7_home_m.png (+ 상세 캡처)

실행: python3 tools/test_v7.py [BASE]   (기본: 로컬 서버 http://127.0.0.1:8769/)
"""
import json
import os
import socket
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

GATE_OFF = "() => { try { window.SEMOPRO.CONFIG.TEASER_ENABLED = false; window.SEMOPRO.CONFIG.PAYWALL_ENABLED = false; if (window.refreshTeaserUI) window.refreshTeaserUI(); } catch (e) {} }"
PORT = 8769
SHOT = "/workspace/downloads"
PREFIX = "semopan_v7"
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
TAX = meta["tax_total"]
FTC = meta["ftc_total"]
PIPC = meta["pipc_total"]
RENT = meta["rent_total"]
COURT = TOTAL - CC - KCA - FSS - ADM - EXPC - TAX - FTC - PIPC - RENT
OLD_TOTALS = ("109,652", "101,611", "86,206", "85,223", "55,025", "53,283", "40,744", "30,713")
CHIP_LABELS = ["출처 전체", "법원 판례", "헌재 결정례", "소비자분쟁조정", "금융분쟁조정", "행정심판",
               "법령해석례", "조세심판", "공정위 결정", "임대차 조정", "개인정보 조정"]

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
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "_cover.png"))
        pg.click("#splash")
        pg.wait_for_function("!document.querySelector('#splash')", timeout=6000)
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.wait_for_timeout(500)
        R["load_ms_first_card"] = int((time.time() - t0) * 1000)

        # 체험/유료 규칙 회귀 (게이트를 끄기 전 상태)
        R["cfg"] = pg.evaluate("() => { const c = window.SEMOPRO.CONFIG; return {teaser:c.TEASER_ENABLED, days:c.TEASER_DAYS, paywall:c.PAYWALL_ENABLED, key:c.TOSS_CLIENT_KEY}; }")
        pg.locator("#list .card").first.click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#sumBlk') && !document.querySelector('#sumBlk').textContent.includes('불러오는 중')", timeout=15000)
        pg.wait_for_timeout(300)
        R["teaser_has_lock"] = pg.locator("#teaserLock").count()
        R["teaser_has_raw"] = pg.locator("#rawBox").count()
        R["teaser_summary_lines"] = pg.locator("#sumBlk .steps li").count()
        pg.click("#modal .x")
        pg.wait_for_timeout(250)

        pg.evaluate(GATE_OFF)
        pg.wait_for_timeout(400)

        # 홈 · 출처 필터
        R["total_count_txt"] = pg.inner_text("#count").strip()
        R["count_전체"] = pg.inner_text("#count b").strip()
        R["src_chips"] = pg.eval_on_selector_all("#sChips .chip", "els => els.map(e => e.textContent.trim())")
        R["count_wrap"] = pg.evaluate("""() => { const c = document.querySelector('#count .cnt');
            const r = c.getClientRects(); return {lines: r.length, height: c.getBoundingClientRect().height}; }""")
        R["overflow_x"] = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        R["page_has_old"] = any(x in pg.inner_text("body") for x in OLD_TOTALS)

        def pick(label):
            pg.click(f'#sChips .chip:has-text("{label}")')
            pg.wait_for_timeout(550)
            return pg.inner_text("#count b").strip().replace(",", "")

        R["count_법원"] = pick("법원 판례")
        R["count_헌재"] = pick("헌재 결정례")
        R["count_kca"] = pick("소비자분쟁조정")
        R["count_fss"] = pick("금융분쟁조정")
        R["count_adm"] = pick("행정심판")
        R["count_expc"] = pick("법령해석례")
        R["count_tax"] = pick("조세심판")
        R["tax_cards"] = pg.locator("#list .card").count()
        R["tax_badges"] = pg.locator("#list .card .tax-tag").count()
        R["tax_meta"] = pg.locator("#list .card .meta").first.inner_text().strip()
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "_tax_filter.png"))
        R["count_ftc"] = pick("공정위 결정")
        R["ftc_cards"] = pg.locator("#list .card").count()
        R["ftc_badges"] = pg.locator("#list .card .ftc-tag").count()
        R["count_rent"] = pick("임대차 조정")
        R["rent_cards"] = pg.locator("#list .card").count()
        R["rent_badges"] = pg.locator("#list .card .rent-tag").count()
        R["count_pipc"] = pick("개인정보 조정")
        R["pipc_cards"] = pg.locator("#list .card").count()
        R["pipc_badges"] = pg.locator("#list .card .pipc-tag").count()

        # 홈(전체) 캡처 + 카운터 줄바꿈 확인
        pick("출처 전체")
        pg.evaluate("""() => { const c = document.querySelector('#count'), st = document.querySelector('.sticky');
          const y = c.getBoundingClientRect().top + window.scrollY - st.getBoundingClientRect().height - 6;
          window.scrollTo(0, Math.max(0, y)); }""")
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(SHOT, "semopan_v7_home_m.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)

        # 신규 4원천 상세 확인
        def open_first(label):
            pick(label)
            pg.locator("#list .card").first.click()
            pg.wait_for_selector("#modal.on", timeout=8000)
            pg.wait_for_function("document.querySelector('#rawBox') && !document.querySelector('#rawBox').textContent.includes('불러오는 중')", timeout=15000)
            pg.wait_for_timeout(350)
            out = {
                "badge": pg.inner_text("#modal .mhead .rowtop").strip(),
                "meta": pg.inner_text("#modal .mhead .meta").strip(),
                "k": pg.inner_text("#modal .bigv .k").strip(),
                "raw_head": pg.inner_text("#modal .blk h3:has-text('원문')").strip(),
                "sections": pg.eval_on_selector_all("#rawBox .rl", "els => els.map(e => e.textContent.trim())"),
                "raw_len": len(pg.inner_text("#rawBox")),
                "src": pg.inner_text("#modal .srcbox .srcl").strip(),
                "srcp": pg.inner_text("#modal .srcbox .srcp").strip(),
                "link": pg.get_attribute("#modal .srcbox a.btn", "href"),
                "link_txt": pg.inner_text("#modal .srcbox a.btn").strip(),
                "sum_lines": pg.locator("#sumBlk .steps li").count(),
            }
            return out

        R["tax_detail"] = open_first("조세심판")
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "_tax_detail.png"))
        pg.click("#modal .x"); pg.wait_for_timeout(250)
        R["ftc_detail"] = open_first("공정위 결정")
        pg.click("#modal .x"); pg.wait_for_timeout(250)
        R["rent_detail"] = open_first("임대차 조정")
        pg.click("#modal .x"); pg.wait_for_timeout(250)
        R["pipc_detail"] = open_first("개인정보 조정")
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "_pipc_detail.png"))
        pg.click("#modal .x"); pg.wait_for_timeout(250)

        # 검색
        pick("출처 전체")
        pg.fill("#q", "양도소득세")
        pg.wait_for_timeout(650)
        R["search_양도소득세"] = pg.inner_text("#count b").strip()
        pg.fill("#q", "담합")
        pg.wait_for_timeout(650)
        R["search_담합"] = pg.inner_text("#count b").strip()
        pg.fill("#q", "임대차보증금")
        pg.wait_for_timeout(650)
        R["search_임대차보증금"] = pg.inner_text("#count b").strip()
        pg.click("#qClear"); pg.wait_for_timeout(200)

        # 변론 도우미 총건수(동적)
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_selector("#view-chat:not([hidden])", timeout=5000)
        pg.wait_for_function("!document.querySelector('#sitMeta').textContent.includes('불러오는 중')", timeout=10000)
        R["sit_meta"] = pg.inner_text("#sitMeta").strip()
        pg.click('.tabbar button[data-view="feed"]')
        pg.wait_for_timeout(250)

        # PRO 모달
        pg.click("#proBtn")
        pg.wait_for_selector(".spp-sheet", timeout=5000)
        pg.wait_for_timeout(300)
        sheet = pg.inner_text(".spp-sheet")
        R["pro_has_total"] = f"{TOTAL:,}건" in sheet
        R["pro_has_new"] = all(x in sheet for x in ("조세심판", "공정위 결정", "개인정보", "임대차 조정"))
        R["pro_no_old"] = all(x not in sheet for x in OLD_TOTALS)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)

        # ?q= 프리필 회귀
        pg2 = ctx.new_page()
        e2 = []
        pg2.on("pageerror", lambda e: e2.append(str(e)))
        pg2.goto(BASE + "?q=전세보증금", wait_until="domcontentloaded")
        pg2.wait_for_selector("#list .card", timeout=30000)
        pg2.wait_for_timeout(800)
        R["q_prefill"] = pg2.input_value("#q")
        R["q_count"] = pg2.inner_text("#count b").strip()
        R["q_errs"] = e2
        pg2.close()

        R["overflow_x_after"] = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        R["console_errors"] = errs
        R["request_failed"] = fails
        R["bad_http"] = bad_http
        ctx.close()
        br.close()
finally:
    if srv:
        srv.terminate()

print(json.dumps(R, ensure_ascii=False, indent=1))
td, fd, rd, pd_ = R["tax_detail"], R["ftc_detail"], R["rent_detail"], R["pipc_detail"]
ok = (
    R["splash_badge"] == f"세모판 수록 {TOTAL:,}건"
    and "조세심판원" in R["splash_src"] and "공정거래위원회" in R["splash_src"]
    and "개인정보" in R["splash_src"] and "임대차" in R["splash_src"]
    and R["cfg"]["teaser"] is True and R["cfg"]["days"] == 3 and R["cfg"]["paywall"] is True and R["cfg"]["key"] == ""
    and R["teaser_has_lock"] >= 1 and R["teaser_has_raw"] == 0 and R["teaser_summary_lines"] == 3
    and R["src_chips"] == CHIP_LABELS
    and R["count_전체"] == f"{TOTAL:,}"
    and R["count_법원"] == str(COURT) and R["count_헌재"] == str(CC) and R["count_kca"] == str(KCA)
    and R["count_fss"] == str(FSS) and R["count_adm"] == str(ADM) and R["count_expc"] == str(EXPC)
    and R["count_tax"] == str(TAX) and R["count_ftc"] == str(FTC) and R["count_rent"] == str(RENT) and R["count_pipc"] == str(PIPC)
    and R["count_wrap"]["lines"] == 1 and R["overflow_x"] <= 1 and R["overflow_x_after"] <= 1
    and not R["page_has_old"]
    and R["tax_cards"] > 0 and R["tax_badges"] == R["tax_cards"] and "조세심판원" in R["tax_meta"]
    and R["ftc_cards"] > 0 and R["ftc_badges"] == R["ftc_cards"]
    and R["rent_cards"] > 0 and R["rent_badges"] == R["rent_cards"]
    and R["pipc_cards"] > 0 and R["pipc_badges"] == R["pipc_cards"]
    and "조세심판" in td["badge"] and "조세심판원" in td["meta"] and td["k"] == "조세심판원의 결정"
    and td["raw_head"].startswith("📄 실제 조세심판원 결정례 원문") and "【재결요지】" in td["sections"] and td["raw_len"] > 200
    and td["link"].startswith("https://www.law.go.kr/LSW/specialDeccInfoP.do?specialDeccSeq=") and td["sum_lines"] == 3
    and "공정위 결정" in fd["badge"] and "공정거래위원회" in fd["meta"] and fd["k"] == "공정거래위원회의 의결"
    and fd["raw_head"].startswith("📄 실제 공정거래위원회 결정문 원문") and "【결정요지】" in fd["sections"]
    and fd["link"].startswith("https://www.law.go.kr/LSW/ftcInfoP.do?ftcSeq=") and fd["sum_lines"] == 3
    and "임대차 조정" in rd["badge"] and rd["k"] == "임대차분쟁조정위원회의 조정"
    and rd["raw_head"].startswith("📄 실제 임대차 분쟁조정 사례 원문") and rd["raw_len"] > 150
    and ("hldcc.or.kr" in rd["link"] or "adrhome.reb.or.kr" in rd["link"]) and rd["sum_lines"] == 3
    and "개인정보 조정" in pd_["badge"] and pd_["k"] == "개인정보분쟁조정위원회의 판단"
    and pd_["raw_head"].startswith("📄 실제 개인정보 분쟁조정 사례 원문") and pd_["raw_len"] > 150
    and pd_["link"].startswith("https://kopico.go.kr/") and pd_["sum_lines"] == 3
    and int(R["search_양도소득세"].replace(",", "")) > 100
    and int(R["search_담합"].replace(",", "")) > 50
    and int(R["search_임대차보증금"].replace(",", "")) > 100
    and f"{TOTAL:,}건" in R["sit_meta"]
    and R["pro_has_total"] and R["pro_has_new"] and R["pro_no_old"]
    and R["q_prefill"] == "전세보증금" and int(R["q_count"].replace(",", "")) > 100 and not R["q_errs"]
    and not R["console_errors"] and not R["request_failed"] and not R["bad_http"]
)
print("PASS" if ok else "FAIL")
