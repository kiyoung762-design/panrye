"""세모판 — 5만 건 조각 분할 구조 검수.

확인하는 것
- 목록·검색·분야 필터가 data/index.json 만으로 즉시 동작하는가
- 상세 모달이 열 때만 data/chunks/<id>.json 을 받아 3줄 요약·쟁점·판결요지·서식 버튼을 채우는가
- 상황별 변론 도우미(sit.json)·PRO 시트·오프닝·판례 출처 표기가 그대로 도는가
- 콘솔 오류 0건 / 실패한 요청 0건

실행: python3 tools/test_split.py [BASE]
  BASE 기본값은 로컬 서버(http://127.0.0.1:8766/), 넘기면 그 주소(라이브)를 쓴다.
"""
import sys, json, subprocess, time, socket
from playwright.sync_api import sync_playwright

PORT = 8766
SHOT = "/workspace/downloads/semopan"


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
try:
    meta = json.load(open("/workspace/panrye/data/meta.json", encoding="utf-8"))
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale="ko-KR")
        pg = ctx.new_page()
        errs, fails, reqs = [], [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}"))
        pg.on("request", lambda r: reqs.append(r.url))

        # 오프닝은 그대로 두고 한 번 본 뒤 진행(오프닝 자체도 확인)
        pg.goto(BASE, wait_until="domcontentloaded")
        R["splash_shown"] = pg.locator("#splash .splash-emblem").count() > 0
        pg.click("#splash")                      # 눌러서 닫기
        pg.wait_for_selector("#list .card", timeout=25000)

        # ① 목록 인덱스
        total_txt = pg.inner_text("#count")
        R["count_text"] = total_txt.replace("\n", " ")
        R["cards_first_page"] = pg.locator("#list .card").count()
        R["rail_cards"] = pg.locator("#rail .comiccard").count()
        R["rail_bubbles_filled"] = pg.locator("#rail .comiccard .bub.a", has_text="").count() and \
            pg.evaluate("[...document.querySelectorAll('#rail .bub.a')].filter(e=>e.textContent.trim()).length")
        chunks_before = [u for u in reqs if "/data/chunks/" in u]
        R["chunk_reqs_before_modal"] = len(chunks_before)
        idx_reqs = [u for u in reqs if "data/index.json" in u]
        R["index_loaded"] = len(idx_reqs) > 0

        # ② 분야 필터
        pg.click('#catChips [data-cat="criminal"]')
        pg.wait_for_timeout(300)
        R["criminal_count"] = pg.inner_text("#count").split("\n")[0]
        R["criminal_cards"] = pg.locator("#list .card").count()
        # 분야 '전체' 칩은 사용자 요청으로 비활성화 — 눌러도 분야가 그대로인지 확인
        R["all_chip_disabled"] = pg.eval_on_selector('#catChips [data-cat="all"]', "e=>!!e.disabled")
        R["all_chip_click_blocked"] = pg.evaluate(
            "(()=>{const b=document.querySelector('#catChips [data-cat=\\\"all\\\"]');b.click();"
            "const on=document.querySelector('#catChips .chip.on');return on?on.dataset.cat:''})()") == "criminal"
        pg.reload(wait_until="domcontentloaded")   # 새로고침하면 기본 '전체'(S.cat='all') 목록으로 돌아온다
        pg.wait_for_selector("#list .card", timeout=25000)
        pg.wait_for_timeout(300)

        # ③ 검색
        pg.fill("#q", "전세사기")
        pg.wait_for_timeout(400)
        R["search_count"] = pg.inner_text("#count").split("\n")[0]
        R["search_cards"] = pg.locator("#list .card").count()
        pg.fill("#q", "")
        pg.wait_for_timeout(300)

        # ④ 상세 모달 — 조각을 그때 받아 오는지
        # 2026-12-22 정책 개편: 판례 원문 전문·변론 도우미는 PRO 전용 — 이 검수는 데이터·엔진 검수라 게이트를 끄고 본다
        pg.evaluate("() => { window.SEMOPRO.CONFIG.TEASER_ENABLED = false; window.SEMOPRO.CONFIG.PAYWALL_ENABLED = false; if (window.refreshTeaserUI) window.refreshTeaserUI(); }")
        first = pg.locator("#list .card").first
        case_no = ""
        first.click()
        pg.wait_for_selector("#modal.on", timeout=8000)
        pg.wait_for_function("document.querySelectorAll('#sumBlk .steps li').length>=3 && "
                             "document.querySelector('#rawBox').innerText.length>80", timeout=15000)
        R["modal_summary_lines"] = pg.locator("#sumBlk .steps li").count()
        R["modal_kp_len"] = pg.eval_on_selector("#kpBox", "e=>e.innerText.trim().length")
        R["modal_raw_len"] = pg.eval_on_selector("#rawBox", "e=>e.innerText.length")
        R["modal_highlight"] = pg.locator("#rawBox strong.hl").count()
        R["modal_form_btn"] = pg.locator("#actsBox a.btn.gold").count()
        R["modal_bubbles"] = pg.evaluate("(document.querySelector('#bubA').innerText||'').length + "
                                         "(document.querySelector('#bubB').innerText||'').length")
        R["modal_src_badge"] = pg.locator("#modal .srcbox .srcl").count()
        R["modal_order"] = pg.evaluate("document.querySelector('#orderBox').innerText.trim().length")
        chunks_in_modal = [u for u in reqs if "/data/chunks/" in u]
        R["chunk_reqs_total"] = len(chunks_in_modal)
        pg.screenshot(path=f"{SHOT}/split-1-모달.png")
        pg.click("#modal .x")
        pg.wait_for_timeout(250)

        # ⑤ 변론 도우미
        pg.click('.tabbar button[data-view="chat"]')
        pg.wait_for_timeout(300)
        pg.fill("#chatInput", "공사하고 대금을 못 받았어요")
        pg.click("#chatForm .send")
        pg.wait_for_function("document.querySelectorAll('#chatlog .msg').length>=4", timeout=25000)
        pg.wait_for_function("/서식/.test(document.querySelector('#chatlog').innerText)", timeout=25000)
        log_txt = pg.inner_text("#chatlog")
        R["chat_has_points"] = "법정 변론 포인트" in log_txt
        R["chat_has_rebuttal"] = "예상 반박" in log_txt
        R["chat_has_evidence"] = "증거" in log_txt and "서식" in log_txt
        R["chat_cites_case"] = "「" in log_txt and "」" in log_txt
        R["sit_meta"] = pg.inner_text("#sitMeta")[:60]
        pg.screenshot(path=f"{SHOT}/split-2-변론도우미.png", full_page=False)
        pg.click('.tabbar button[data-view="feed"]')
        pg.wait_for_timeout(200)
        pg.evaluate("() => { window.SEMOPRO.CONFIG.TEASER_ENABLED = true; window.SEMOPRO.CONFIG.PAYWALL_ENABLED = true; if (window.refreshTeaserUI) window.refreshTeaserUI(); }")
        pg.wait_for_timeout(150)

        # ⑥ PRO 시트
        pg.click("#proBtn")
        pg.wait_for_selector(".spp-sheet", timeout=8000)
        R["pro_sheet"] = pg.locator(".spp-sheet").count() > 0
        R["pro_plans"] = pg.locator(".spp-plan").count()
        sheet_txt = pg.inner_text(".spp-sheet")
        want_total = f"{meta['total']:,}건"
        R["pro_sheet_shows_total"] = want_total in sheet_txt
        R["pro_sheet_has_old_7800"] = ("7,800" in sheet_txt) or ("7800" in sheet_txt)
        R["pro_sheet_has_trial"] = ("3일" in sheet_txt) or ("무료 체험" in sheet_txt)
        R["pro_sheet_has_teaser"] = "3일 무료 체험" in sheet_txt
        R["pro_sheet_has_no_free_trial_wording"] = ("맛보기 끝" not in sheet_txt) and ("하루 2건" not in sheet_txt)
        R["teaser_bar"] = pg.inner_text("#teaserBar .tb-tx") if pg.locator("#teaserBar").count() else ""
        R["pro_feats"] = [s.strip() for s in pg.locator(".spp-feats span").all_inner_texts()]
        R["trial_hours"] = pg.evaluate("window.SEMOPRO.CONFIG.TRIAL_HOURS")
        pg.screenshot(path=f"{SHOT}/split-3-PRO.png")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)

        # ⑦ 출처 표기 3곳
        R["src_badge_top"] = pg.locator(".srcbadge").count()
        R["src_footer"] = pg.locator("footer.appfoot .fsrc").count()

        pg.wait_for_timeout(600)
        R["console_errors"] = errs
        R["request_failed"] = fails
        br.close()
finally:
    if srv:
        srv.terminate()

print(json.dumps(R, ensure_ascii=False, indent=1))
ok = (not R["console_errors"] and not R["request_failed"]
      and R["modal_summary_lines"] >= 3 and R["modal_raw_len"] > 80
      and R["chat_has_points"] and R["chat_has_evidence"] and R["cards_first_page"] > 0
      and R["all_chip_disabled"] and R["all_chip_click_blocked"]
      and R["pro_sheet_shows_total"] and not R["pro_sheet_has_old_7800"]
      and R["pro_sheet_has_teaser"] and R["pro_sheet_has_no_free_trial_wording"] and R["trial_hours"] == 0
      and "3일 무료 체험" in R["teaser_bar"])
print("검수", "통과" if ok else "실패")
sys.exit(0 if ok else 1)
