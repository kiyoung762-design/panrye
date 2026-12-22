"""세모판 — 4단계: 전국 1·2심 판례 30,198건(서울고법 잔여 5,198건 추가) 통합 검수 (Playwright 390×844).

확인하는 것
- 표지(오프닝) 숫자 85,223건 · 출처 문구, 390px 폭에서 금빛 배지 넘침 없음
- 출처 필터 4개(법원 80,481 / 헌재 3,000 / 소비자분쟁조정 1,742), 심급 필터 4개(1심 14,713 / 2심 15,551 / 3심 50,217)
- 1심·2심 카드 `1심`·`2심` 배지, 전국 법원 검색(광주지법·광주고법·서울고법 등), 하급심 상세 `이유` 원문·원문 링크
- 변론 도우미·PRO 모달의 총 건수(85,223)와 문구, 옛 숫자 없음
- 콘솔 오류 0 · 실패 요청 0 · HTTP 4xx/5xx 0
- 초기 로딩(index.json 크기·첫 카드까지 시간)
- 캡처: /workspace/downloads/semopan-seoul-{cover,home,gwangju,search,helper}.png (PREFIX 인자)

실행: python3 tools/test_low.py [BASE] [PREFIX]   (기본: 로컬 서버 http://127.0.0.1:8768/, PREFIX semopan-seoul)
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
PREFIX = sys.argv[2] if len(sys.argv) > 2 else "semopan-seoul"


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
TOTAL = meta["total"]                    # 85,223
CC = meta["cc_total"]                    # 3,000
KCA = meta["kca_total"]                  # 1,742
LOW = meta["low_total"]                  # 30,198
COURT = TOTAL - CC - KCA                 # 80,481

# 심급별 기대 건수 — index.json 에서 실제 값 계산
idx = json.load(open("/workspace/panrye/data/index.json", encoding="utf-8"))
cc_ids = set(meta["cc"])


def inst_of_row(r):
    rid = str(r[0])
    if rid in cc_ids or rid.startswith("kca"):
        return ""
    c = idx["court"][r[3]]
    if c == "대법원":
        return "3"
    if ("고법" in c) or c == "특허법원" or ("고등법원" in c):
        return "2"
    return "1"


INST = {"1": 0, "2": 0, "3": 0}
for r in idx["items"]:
    x = inst_of_row(r)
    if x:
        INST[x] += 1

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

        # ── 2. 홈 · 출처/심급 필터 ───────────────────────────────────
        R["total_count_txt"] = pg.inner_text("#count").strip()
        R["src_chips"] = pg.eval_on_selector_all("#sChips .chip", "els => els.map(e => e.textContent.trim())")
        R["inst_chips"] = pg.eval_on_selector_all("#iChips .chip", "els => els.map(e => e.textContent.trim())")
        perf = pg.evaluate("""() => { const e = performance.getEntriesByType('resource').find(x => x.name.includes('data/index.json'));
            return e ? {transfer: e.transferSize, encoded: e.encodedBodySize, decoded: e.decodedBodySize, ms: Math.round(e.duration)} : null; }""")
        R["index_perf"] = perf

        def pick(sel, label):
            pg.click(f'{sel} .chip:has-text("{label}")')
            pg.wait_for_function("document.querySelector('#count b') && "
                                 "document.querySelector('#count').textContent.length > 5", timeout=8000)
            pg.wait_for_timeout(300)
            return pg.inner_text("#count b").strip()

        R["count_전체"] = pg.inner_text("#count b").strip()
        R["count_법원"] = pick("#sChips", "법원 판례")
        R["count_헌재"] = pick("#sChips", "헌재 결정례")
        R["count_kca"] = pick("#sChips", "소비자분쟁조정")
        pick("#sChips", "출처 전체")

        R["count_1심"] = pick("#iChips", "1심")
        R["cards_1심"] = pg.locator("#list .card").count()
        R["tag_1심"] = pg.locator("#list .card .inst-tag.i1").count()
        R["count_2심"] = pick("#iChips", "2심")
        R["cards_2심"] = pg.locator("#list .card").count()
        R["tag_2심"] = pg.locator("#list .card .inst-tag.i2").count()
        R["count_3심"] = pick("#iChips", "3심")
        R["count_3심_ok"] = pg.locator("#list .card .inst-tag").count() == 0
        pick("#iChips", "심급 전체")

        # 홈 캡처(전체 목록)
        pg.evaluate("""() => { const c = document.querySelector('#count'), st = document.querySelector('.sticky');
          const y = c.getBoundingClientRect().top + window.scrollY - st.getBoundingClientRect().height - 6;
          window.scrollTo(0, Math.max(0, y)); }""")
        pg.wait_for_timeout(600)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-home.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)

        R["src_badge_txt"] = pg.inner_text(".srcbadge").strip().replace("\n", " ")
        R["footer_src"] = pg.inner_text(".appfoot .fsrc").strip()

        # ── 3. 전국 지방 법원 검색 — 광주지법 / 광주고법 ────────────
        pg.fill("#q", "광주지법")
        pg.wait_for_timeout(500)
        R["search_광주지법_count"] = pg.inner_text("#count b").strip()
        R["search_광주지법_courts"] = pg.eval_on_selector_all("#list .card .meta", "els => els.slice(0,24).map(e => e.textContent.trim())")
        R["search_광주지법_badges"] = pg.eval_on_selector_all("#list .card .rowtop", "els => els.slice(0,8).map(e => e.textContent.trim())")
        R["search_광주지법_1심태그"] = pg.locator("#list .card .inst-tag.i1").count()
        pg.click("#qClear")
        pg.wait_for_timeout(200)
        pg.fill("#q", "광주고법")
        pg.wait_for_timeout(500)
        R["search_광주고법_count"] = pg.inner_text("#count b").strip()
        R["search_광주고법_courts"] = pg.eval_on_selector_all("#list .card .meta", "els => els.slice(0,24).map(e => e.textContent.trim())")
        # 2심 필터를 함께 걸어 광주고법 판례만 골라 본다
        pg.click('#iChips .chip:has-text("2심")')
        pg.wait_for_timeout(400)
        R["search_광주고법_2심count"] = pg.inner_text("#count b").strip()
        R["search_광주고법_2심cards"] = pg.locator("#list .card").count()
        R["search_광주고법_2심tags"] = pg.locator("#list .card .inst-tag.i2").count()
        R["search_광주고법_2심courts"] = pg.eval_on_selector_all("#list .card .meta", "els => els.slice(0,8).map(e => e.textContent.trim())")
        pg.evaluate("""() => { const c = document.querySelector('#count'), st = document.querySelector('.sticky');
          const y = c.getBoundingClientRect().top + window.scrollY - st.getBoundingClientRect().height - 6;
          window.scrollTo(0, Math.max(0, y)); }""")
        pg.wait_for_timeout(600)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-gwangju.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)

        # ── 4. 하급심 상세 모달(광주고법 카드) ────────────────────
        pg.locator('#list .card:has(.meta:has-text("광주고법"))').first.click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#rawBox') && "
                             "!document.querySelector('#rawBox').textContent.includes('불러오는 중')",
                             timeout=15000)
        pg.wait_for_timeout(400)
        R["detail_id"] = ""
        R["detail_badge"] = pg.inner_text("#modal .mhead .rowtop").strip()
        R["detail_meta"] = pg.inner_text("#modal .mhead .meta").strip()
        R["detail_k_label"] = pg.inner_text("#modal .bigv .k").strip()
        R["detail_raw_sections"] = pg.eval_on_selector_all("#rawBox .rl", "els => els.map(e => e.textContent.trim())")
        R["detail_raw_len"] = len(pg.inner_text("#rawBox"))
        R["detail_raw_head"] = pg.inner_text("#modal .blk h3:has-text('원문')").strip() \
            if pg.locator("#modal .blk h3:has-text('원문')").count() else ""
        R["detail_src"] = pg.inner_text("#modal .srcbox .srcl").strip()
        R["detail_src_link"] = pg.get_attribute("#modal .srcbox a.btn", "href")
        R["detail_summary_lines"] = pg.locator("#sumBlk .steps li").count()
        pg.click("#modal .x")
        pg.wait_for_timeout(300)
        pg.click('#iChips .chip:has-text("심급 전체")')
        pg.wait_for_timeout(250)
        pg.click("#qClear")
        pg.wait_for_timeout(250)

        # 1심 카드 상세도 확인(광주지법)
        pg.fill("#q", "광주지법")
        pg.wait_for_timeout(500)
        pg.locator('#list .card:has(.meta:has-text("광주지법"))').first.click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelector('#rawBox') && "
                             "!document.querySelector('#rawBox').textContent.includes('불러오는 중')",
                             timeout=15000)
        pg.wait_for_timeout(300)
        R["detail1_badge"] = pg.inner_text("#modal .mhead .rowtop").strip()
        R["detail1_meta"] = pg.inner_text("#modal .mhead .meta").strip()
        R["detail1_sections"] = pg.eval_on_selector_all("#rawBox .rl", "els => els.map(e => e.textContent.trim())")
        R["detail1_raw_head"] = pg.inner_text("#modal .blk h3:has-text('원문')").strip() \
            if pg.locator("#modal .blk h3:has-text('원문')").count() else ""
        R["detail1_raw_len"] = len(pg.inner_text("#rawBox"))
        pg.click("#modal .x")
        pg.wait_for_timeout(300)
        pg.click("#qClear")
        pg.wait_for_timeout(250)

        # ── 4b. 서울고등법원 검색 · 2심 필터 (서울고법 잔여 5,198건 추가 완주 확인) ──
        pg.fill("#q", "서울고법")
        pg.wait_for_timeout(500)
        R["search_서울고법_count"] = pg.inner_text("#count b").strip()
        R["search_서울고법_courts"] = pg.eval_on_selector_all("#list .card .meta", "els => els.slice(0,24).map(e => e.textContent.trim())")
        R["search_서울고법_cards"] = pg.locator("#list .card").count()
        R["search_서울고법_2심tags"] = pg.locator("#list .card .inst-tag.i2").count()
        pg.click('#iChips .chip:has-text("2심")')
        pg.wait_for_timeout(400)
        R["search_서울고법_2심count"] = pg.inner_text("#count b").strip()
        R["search_서울고법_2심cards"] = pg.locator("#list .card").count()
        R["search_서울고법_2심tags2"] = pg.locator("#list .card .inst-tag.i2").count()
        R["search_서울고법_2심courts"] = pg.eval_on_selector_all("#list .card .meta", "els => els.slice(0,8).map(e => e.textContent.trim())")
        pg.evaluate("""() => { const c = document.querySelector('#count'), st = document.querySelector('.sticky');
          const y = c.getBoundingClientRect().top + window.scrollY - st.getBoundingClientRect().height - 6;
          window.scrollTo(0, Math.max(0, y)); }""")
        pg.wait_for_timeout(600)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-search.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)
        pg.click('#iChips .chip:has-text("심급 전체")')
        pg.wait_for_timeout(250)
        pg.click("#qClear")
        pg.wait_for_timeout(250)

        # 맛보기 하루 2건을 상세 모달 2개로 다 썼으므로 변론 도우미 검수 전에
        # 맛보기 상태를 지우고 새로고침해 새 맛보기(사용 0건)로 시작한다
        pg.evaluate("() => { try { localStorage.removeItem('semopan_teaser_v1'); localStorage.removeItem('semopan_teaser_day_v1'); } catch (e) {} }")
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=30000)
        pg.evaluate(GATE_OFF)
        pg.wait_for_timeout(200)

        # ── 5. 변론 도우미 ──────────────────────────────────────────
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_selector("#view-chat:not([hidden])", timeout=5000)
        pg.wait_for_function("!document.querySelector('#sitMeta').textContent.includes('불러오는 중')",
                             timeout=10000)
        R["sit_meta"] = pg.inner_text("#sitMeta").strip()
        pg.fill("#chatInput", "전세 보증금을 못 받고 있어요")
        pg.click("#chatForm .send")
        pg.wait_for_function("document.querySelector('#chatlog').innerText.includes('지금 챙겨야 할 증거')",
                             timeout=30000)
        R["chat_mcard_count"] = pg.locator("#chatlog .mcard").count()
        R["chat_text"] = pg.inner_text("#chatlog")[-800:]
        pg.wait_for_timeout(300)
        pg.evaluate("""() => { const msgs = [...document.querySelectorAll('#chatlog .msg')];
          const t = msgs.find(m => /이렇게 정리했습니다|비슷한 실제 판례를 찾았습니다/.test(m.innerText));
          if (t) window.scrollTo(0, t.getBoundingClientRect().top + window.scrollY - 60); }""")
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(SHOT, PREFIX + "-helper.png"))

        # ── 6. PRO 모달 ─────────────────────────────────────────────
        pg.click("#proBtn")
        pg.wait_for_selector(".spp-sheet", timeout=5000)
        pg.wait_for_timeout(300)
        sheet = pg.inner_text(".spp-sheet")
        R["pro_has_total"] = f"{TOTAL:,}건" in sheet
        R["pro_has_wording"] = "1·2·3심" in sheet
        R["pro_no_old"] = all(x not in sheet for x in ("7,800", "30,713", "40,744", "53,283", "55,025", "80,025"))
        pg.keyboard.press("Escape")

        R["console_errors"] = errs
        R["request_failed"] = fails
        R["bad_http"] = bad_http
        br.close()
        R = {"R": R, "INST": INST}
finally:
    if srv:
        srv.terminate()

res = R["R"]
print(json.dumps(R, ensure_ascii=False, indent=1))
ok = (
    res["splash_badge"] == f"판례·헌재·분쟁조정 {TOTAL:,}건"
    and "1·2·3심 공개 판례" in res["splash_src"]
    and res["splash_badge_box"]["right"] <= res["splash_badge_box"]["vw"]
    and res["splash_badge_box"]["sw"] <= res["splash_badge_box"]["cw"] + 1
    and res["src_chips"] == ["출처 전체", "법원 판례", "헌재 결정례", "소비자분쟁조정"]
    and res["inst_chips"] == ["심급 전체", "1심", "2심", "3심"]
    and res["count_전체"] == f"{TOTAL:,}"
    and res["count_법원"] == f"{COURT:,}"
    and res["count_헌재"] == f"{CC:,}"
    and res["count_kca"] == f"{KCA:,}"
    and res["count_1심"] == f"{INST['1']:,}"
    and res["count_2심"] == f"{INST['2']:,}"
    and res["count_3심"] == f"{INST['3']:,}"
    and res["cards_1심"] > 0 and res["tag_1심"] == res["cards_1심"]
    and res["cards_2심"] > 0 and res["tag_2심"] == res["cards_2심"]
    and res["count_3심_ok"]
    and int(res["search_광주지법_count"].replace(",", "")) > 100
    and any("광주지" in x for x in res["search_광주지법_courts"])
    and res["search_광주지법_1심태그"] > 0
    and int(res["search_광주고법_count"].replace(",", "")) > 100
    and any("광주고" in x for x in res["search_광주고법_2심courts"])
    and res["search_광주고법_2심cards"] > 0 and res["search_광주고법_2심tags"] == res["search_광주고법_2심cards"]
    and any("2심" in x for x in res["detail_badge"].split())
    and "광주고법" in res["detail_meta"]
    and "실제 판결문 원문" in res["detail_raw_head"]
    and (len(res["detail_raw_sections"]) >= 1)
    and res["detail_raw_len"] > 120
    and "1·2·3심 공개 판례" in res["detail_src"]
    and "precInfoP.do?precSeq=" in (res["detail_src_link"] or "")
    and res["detail_summary_lines"] >= 3
    and any("1심" in x for x in res["detail1_badge"].split())
    and "광주지법" in res["detail1_meta"]
    and "실제 판결문 원문" in res["detail1_raw_head"]
    and res["detail1_raw_len"] > 120
    and int(res["search_서울고법_count"].replace(",", "")) >= 16000
    and any("서울고" in x for x in res["search_서울고법_courts"])
    and res["search_서울고법_cards"] > 0 and res["search_서울고법_2심tags"] > 0
    and int(res["search_서울고법_2심count"].replace(",", "")) >= 9701
    and res["search_서울고법_2심cards"] > 0 and res["search_서울고법_2심tags2"] == res["search_서울고법_2심cards"]
)
ok = ok and (
    res["sit_meta"] == f"실제 판례·헌재결정·분쟁조정 {TOTAL:,}건에서 근거를 찾아 · 내 상황에 딱 맞는 변론을 정리합니다"
    and res["chat_mcard_count"] >= 1
    and res["pro_has_total"] and res["pro_has_wording"] and res["pro_no_old"]
    and not res["console_errors"] and not res["request_failed"] and not res["bad_http"]
    and "1·2·3심 공개 판례" in res["footer_src"]
)
print("검수", "통과" if ok else "실패", f"({PREFIX})")
sys.exit(0 if ok else 1)
