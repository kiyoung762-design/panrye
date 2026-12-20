"""세모판 — 2단계: 한국소비자원 소비자분쟁조정 결정사례 통합 검수 (Playwright 390×844).

확인하는 것
- 표지(오프닝) 숫자·출처 문구, 390px 폭에서 금빛 배지 넘침 없음
- 출처 필터 4개: 출처 전체 / 법원 판례(50,283) / 헌재 결정례(3,000) / 소비자분쟁조정(1,742)
- 분쟁조정 카드·상세 헤더 `분쟁조정` 배지, 상세 원문(사건개요·당사자주장·판단·결정사항) + kca 원문 링크
- 변론 도우미·PRO 모달의 총 건수(55,025)와 분쟁조정 문구
- 콘솔 오류 0 · 실패 요청 0 · HTTP 4xx/5xx 0
- 캡처: /workspace/downloads/semopan-kca-{cover,home,detail,helper}.png

실행: python3 tools/test_kca.py [BASE]   (기본: 로컬 서버 http://127.0.0.1:8766/)
"""
import json
import os
import socket
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

PORT = 8766
SHOT = "/workspace/downloads"
PREFIX = sys.argv[2] if len(sys.argv) > 2 else "semopan-kca"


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
TOTAL = meta["total"]                    # 55,025
CC = meta["cc_total"]                    # 3,000
KCA = meta["kca_total"]                  # 1,742
COURT = TOTAL - CC - KCA                 # 50,283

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

        # ── 2. 홈 · 출처 필터 ────────────────────────────────────────
        R["total_count_txt"] = pg.inner_text("#count").strip()
        R["src_chips"] = pg.eval_on_selector_all("#sChips .chip", "els => els.map(e => e.textContent.trim())")

        def pick_src(label):
            pg.click(f'#sChips .chip:has-text("{label}")')
            pg.wait_for_function("document.querySelector('#count b') && "
                                 "document.querySelector('#count').textContent.length > 5", timeout=8000)
            pg.wait_for_timeout(350)
            return pg.inner_text("#count b").strip()

        R["count_전체"] = pg.inner_text("#count b").strip()
        R["count_법원"] = pick_src("법원 판례")
        R["count_헌재"] = pick_src("헌재 결정례")
        R["count_kca"] = pick_src("소비자분쟁조정")
        R["kca_cards_page1"] = pg.locator("#list .card").count()
        R["kca_tags_page1"] = pg.locator("#list .card .kca-tag").count()
        R["kca_badge_text"] = pg.locator("#list .card .kca-tag").first.inner_text().strip() \
            if R["kca_tags_page1"] else ""
        pg.evaluate("""() => { const c = document.querySelector('#count'), st = document.querySelector('.sticky');
          const y = c.getBoundingClientRect().top + window.scrollY - st.getBoundingClientRect().height - 6;
          window.scrollTo(0, Math.max(0, y)); }""")
        pg.wait_for_timeout(700)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-home.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)

        # 출처 배지·푸터 문구
        R["src_badge_txt"] = pg.inner_text(".srcbadge").strip().replace("\n", " ")
        R["footer_src"] = pg.inner_text(".appfoot .fsrc").strip()

        # ── 3. 분쟁조정 상세 모달 ──────────────────────────────────
        first_id = pg.get_attribute("#list .card", "data-id")
        R["first_kca_id"] = first_id
        pg.click("#list .card")
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#rawBox') && "
                             "!document.querySelector('#rawBox').textContent.includes('불러오는 중')",
                             timeout=15000)
        pg.wait_for_timeout(400)
        R["detail_badge"] = pg.inner_text("#modal .mhead .rowtop").strip()
        R["detail_k_label"] = pg.inner_text("#modal .bigv .k").strip()
        R["detail_raw_sections"] = pg.eval_on_selector_all("#rawBox .rl", "els => els.map(e => e.textContent.trim())")
        R["detail_raw_len"] = len(pg.inner_text("#rawBox"))
        R["detail_raw_head"] = pg.inner_text("#modal .blk h3:has-text('원문')").strip() \
            if pg.locator("#modal .blk h3:has-text('원문')").count() else ""
        R["detail_src"] = pg.inner_text("#modal .srcbox .srcl").strip()
        R["detail_src_link"] = pg.get_attribute("#modal .srcbox a.btn", "href")
        R["detail_srcp"] = pg.inner_text("#modal .srcbox .srcp").strip()
        R["detail_summary_lines"] = pg.locator("#sumBlk .steps li").count()
        # 상세 모달 상단이 보이도록 스크롤 후 캡처
        pg.evaluate("document.querySelector('#modal .sheet').scrollTop = 0")
        pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-detail.png"))
        # 원문 영역이 보이게 스크롤한 두 번째 캡처는 선택
        pg.click("#modal .x")
        pg.wait_for_timeout(300)

        # ── 4. 변론 도우미 ──────────────────────────────────────────
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_selector("#view-chat:not([hidden])", timeout=5000)
        pg.wait_for_function("!document.querySelector('#sitMeta').textContent.includes('불러오는 중')",
                             timeout=10000)
        R["sit_meta"] = pg.inner_text("#sitMeta").strip()
        pg.fill("#chatInput", "헬스장 중도해지 했는데 환불을 거부해요")
        pg.click("#chatForm .send")
        pg.wait_for_function("document.querySelector('#chatlog').innerText.includes('지금 챙겨야 할 증거')",
                             timeout=30000)
        R["chat_has_kca_cite"] = "소비자분쟁조정위원회" in pg.inner_text("#chatlog")
        R["chat_mcard_count"] = pg.locator("#chatlog .mcard").count()
        pg.wait_for_timeout(300)
        pg.evaluate("""() => { const msgs = [...document.querySelectorAll('#chatlog .msg')];
          const t = msgs.find(m => /이렇게 정리했습니다|비슷한 실제 판례를 찾았습니다/.test(m.innerText));
          if (t) window.scrollTo(0, t.getBoundingClientRect().top + window.scrollY - 60); }""")
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-helper.png"))

        # ── 5. PRO 모달 ───────────────────────────────────────────
        pg.click("#proBtn")
        pg.wait_for_selector(".spp-sheet", timeout=5000)
        pg.wait_for_timeout(300)
        sheet = pg.inner_text(".spp-sheet")
        R["pro_has_total"] = f"{TOTAL:,}건" in sheet
        R["pro_has_kca_wording"] = "분쟁조정" in sheet
        R["pro_no_old"] = all(x not in sheet for x in ("7,800", "30,713", "40,744", "53,283"))
        R["pro_feats"] = pg.eval_on_selector_all(".spp-feats span", "els => els.map(e => e.textContent.trim())")
        pg.keyboard.press("Escape")

        R["console_errors"] = errs
        R["request_failed"] = fails
        R["bad_http"] = bad_http
        br.close()
        R = {"R": R}
finally:
    if srv:
        srv.terminate()

res = R["R"]
print(json.dumps(res, ensure_ascii=False, indent=1))
ok = (
    res["splash_badge"] == f"판례·헌재·분쟁조정 {TOTAL:,}건"
    and "한국소비자원 소비자분쟁조정위원회 결정사례" in res["splash_src"]
    and res["splash_badge_box"]["right"] <= res["splash_badge_box"]["vw"]
    and res["splash_badge_box"]["sw"] <= res["splash_badge_box"]["cw"] + 1
    and res["src_chips"] == ["출처 전체", "법원 판례", "헌재 결정례", "소비자분쟁조정"]
    and res["count_전체"] == f"{TOTAL:,}"
    and res["count_법원"] == f"{COURT:,}"
    and res["count_헌재"] == f"{CC:,}"
    and res["count_kca"] == f"{KCA:,}"
    and res["kca_cards_page1"] > 0 and res["kca_tags_page1"] == res["kca_cards_page1"]
    and res["kca_badge_text"] == "분쟁조정"
    and "분쟁조정" in res["detail_badge"]
    and res["detail_k_label"] == "소비자분쟁조정위원회의 결정"
    and "【사건개요】" in res["detail_raw_sections"]
    and "【당사자주장】" in res["detail_raw_sections"]
    and "【판단】" in res["detail_raw_sections"]
    and "【결정사항】" in res["detail_raw_sections"]
    and res["detail_raw_len"] > 200
    and "한국소비자원 소비자분쟁조정위원회 결정사례" in res["detail_src"]
    and "kca.go.kr/odr/cm/cm/boardsDtl.do?seq=" in (res["detail_src_link"] or "")
    and "brdId=00000007" in (res["detail_src_link"] or "")
    and res["detail_summary_lines"] >= 3
    and res["sit_meta"] == f"실제 판례·헌재결정·분쟁조정 {TOTAL:,}건에서 근거를 찾아 · 내 상황에 딱 맞는 변론을 정리합니다"
    and res["chat_has_kca_cite"] and res["chat_mcard_count"] >= 1
    and res["pro_has_total"] and res["pro_has_kca_wording"] and res["pro_no_old"]
    and not res["console_errors"] and not res["request_failed"] and not res["bad_http"]
    and "한국소비자원 소비자분쟁조정위원회 결정사례" in res["footer_src"]
)
print("검수", "통과" if ok else "실패", f"({PREFIX})")
sys.exit(0 if ok else 1)
