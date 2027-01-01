"""세모판 v48 — 분야별 전용 웹툰 일러스트 검수 (Playwright 390×844).

확인하는 것
- 정적: assets/comics/cat_*.webp 15컷 = 880×495 WebP, 장당 20~80KB, 합계 ≤ 0.9MB
  · sw.js VER semopan-v48 · SHELL 에 새 컷 15장 + scene_court/scene_work 포함
  · index.html app.js?v=49 · app.js CAT_SCENE 14분야 전부 · SCENE_RULES(산재→scene_work · 교통사고→cat_traffic ·
    형사 사기류→cat_criminal_fraud · 민사 지재권→scene_court)
- 모바일 390×844
  · 분야 칩 14개를 하나씩 눌러 목록 첫 24장 썸네일이 그 분야 전용 컷인지(최빈값 == cat_<분야>.webp)
  · 실제로 사건을 열어(상세 모달) .comic img 가 분야별로 서로 다른 전용 컷을 띄우는지 — 사기→cat_criminal_fraud,
    폭행→cat_criminal, 산재→scene_work, 교통사고→cat_traffic, 614389(빈대 고시텔)→cat_estate …
  · 말풍선 매칭 정상: 모든 모달 #bubA 문구 비어 있지 않음 · curated 614389 는 양쪽 말풍선(bubA·bubB)
  · 전용 컷 이미지가 실제로 로드됨(naturalWidth 880 · naturalHeight 495) · HTTP 200
  · 콘솔 에러 0 · 요청 실패 0 · 가로 넘침 0 · 124,862건 · 목록 24장
- 캡처: downloads/semopan_v48_live_390.png (LIVE) / semopan_v48_local_390.png (로컬) + 분야별 상세 캡처
  semopan_v48_cat_<분야>_390.png

실행: LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 tools/test_v48_webtoon.py [BASE]
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from collections import Counter

from PIL import Image
from playwright.sync_api import sync_playwright

PORT = 8787
ROOT = "/workspace/panrye"
BASE = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{PORT}/"
if not BASE.endswith("/"):
    BASE += "/"
LIVE = "127.0.0.1" not in BASE
SHOT = "/workspace/downloads"
MAIN_SHOT = os.path.join(SHOT, "semopan_v48_live_390.png" if LIVE else "semopan_v48_local_390.png")
OUT_JSON = os.path.join(SHOT, ("semopan_v48_webtoon_live_qa.json" if LIVE else "semopan_v48_webtoon_qa.json"))

SKIP_SPLASH = "try{sessionStorage.setItem('semopan_opening_v5','1')}catch(e){}"

CAT_SCENE = {
    "criminal": "cat_criminal", "civil": "cat_civil", "build": "cat_build", "estate": "cat_estate",
    "labor": "cat_labor", "traffic": "cat_traffic", "family": "cat_family", "medical": "cat_medical",
    "defamation": "cat_defamation", "insurance": "cat_insurance", "neighbor": "cat_neighbor",
    "housing": "cat_housing", "resale": "cat_resale", "admin": "cat_admin",
}
NEW_FILES = ["cat_criminal", "cat_criminal_fraud", "cat_civil", "cat_build", "cat_estate", "cat_labor",
             "cat_traffic", "cat_family", "cat_medical", "cat_defamation", "cat_insurance", "cat_neighbor",
             "cat_housing", "cat_resale", "cat_admin"]


def port_open(port):
    s = socket.socket(); s.settimeout(.4)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def serve():
    if port_open(PORT):
        return None
    p = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                         cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        if port_open(PORT):
            return p
        time.sleep(.15)
    p.kill()
    raise RuntimeError("로컬 서버를 띄우지 못했습니다")


R = {}
srv = None if LIVE else serve()
try:
    # ── 0) 정적 검사 ───────────────────────────────────────────────
    api = os.path.join(ROOT, "assets", "comics")
    sizes = {}
    dims_ok = True
    for n in NEW_FILES:
        fp = os.path.join(api, n + ".webp")
        im = Image.open(fp)
        sizes[n] = round(os.path.getsize(fp) / 1024, 1)
        if im.size != (880, 495):
            dims_ok = False
    R["static_sizes_kb"] = sizes
    R["static_total_kb"] = round(sum(sizes.values()), 1)
    R["static_count_ok"] = len(sizes) == 15
    R["static_dims_ok"] = dims_ok
    R["static_size_ok"] = all(20 <= v <= 80 for v in sizes.values()) and R["static_total_kb"] <= 900

    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    R["sw_ver"] = (re.search(r"const VER = '([^']+)'", sw) or [None, None])[1]
    R["sw_ver_ok"] = R["sw_ver"] == "semopan-v48"
    R["sw_shell_ok"] = all(f"assets/comics/{n}.webp" in sw for n in NEW_FILES) and \
        "assets/comics/scene_court.webp" in sw and "assets/comics/scene_work.webp" in sw
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    R["app_ver_ok"] = "app.js?v=49" in html
    appjs = open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()
    R["cat_scene_ok"] = all(f"{k}: '{v}'" in appjs for k, v in CAT_SCENE.items()) and "CAT_SCENE[cat]" in appjs
    R["rules_ok"] = all(s in appjs for s in ("산재(?!개)", "'scene_work', null", "'cat_traffic', null",
                                             "'cat_criminal_fraud', 'criminal'", "'scene_court', 'civil'", "[^수조검])사기"))
    R["legacy_scene_const_removed"] = "const SCENE = {" not in appjs

    # ── 1) 모바일 390×844 ────────────────────────────────────────
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale="ko-KR", reduced_motion="no-preference")
        ctx.add_init_script(SKIP_SPLASH)
        pg = ctx.new_page()
        errs, fails, img_resp = [], [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: fails.append(f"{r.url} :: {r.failure}")
              if "abacus" not in r.url and "favicon" not in r.url and "ERR_ABORTED" not in str(r.failure) else None)
        pg.on("response", lambda r: img_resp.append({"url": r.url.split("/")[-1], "status": r.status})
              if "/assets/comics/" in r.url else None)
        pg.goto(BASE, wait_until="domcontentloaded")
        pg.wait_for_selector("#list .card", timeout=25000)
        pg.wait_for_timeout(900)

        R["version_refs"] = pg.evaluate("""() => ({
          css: (document.querySelector('link[rel=stylesheet]') || {}).getAttribute('href') || '',
          app: [...document.querySelectorAll('script[src]')].map(s => s.getAttribute('src')) })""")
        R["total_data"] = pg.evaluate("window.SEMOTOTAL || 0")
        R["count_text"] = pg.inner_text("#count")[:30].replace("\n", " ")
        R["cards_n"] = pg.evaluate("document.querySelectorAll('#list .card').length")
        R["total_ok"] = R["total_data"] == 124862 and "124,862" in R["count_text"] and R["cards_n"] == 24
        R["rail_ready"] = pg.evaluate("document.querySelectorAll('#rail .comiccard.ready').length")
        R["rail_ok"] = R["rail_ready"] == 4
        R["rail_imgs"] = pg.evaluate("""() => [...document.querySelectorAll('#rail .comiccard')].map(c => ({
          id: c.dataset.id, src: (c.querySelector('.shot img') || {}).getAttribute('src'),
          a: (c.querySelector('[data-bub=a]') || {}).textContent || '',
          b: (c.querySelector('[data-bub=b]') || {}).textContent || '' }))""")
        R["rail_scene_ok"] = all(x["src"] for x in R["rail_imgs"]) and len(set(x["src"] for x in R["rail_imgs"])) >= 3
        R["h_overflow"] = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        R["no_hscroll"] = R["h_overflow"] <= 0
        pg.evaluate("window.scrollTo(0,0)")
        pg.wait_for_timeout(300)
        pg.screenshot(path=MAIN_SHOT)

        # 분야 칩 14개 → 첫 24장 썸네일이 전용 컷인지
        cat_scan = {}
        for k in CAT_SCENE:
            pg.evaluate("(k) => document.querySelector('#catChips .chip[data-cat=' + k + ']').click()", k)
            pg.wait_for_timeout(260)
            info = pg.evaluate("""() => ({
              n: document.querySelectorAll('#list .card').length,
              cnt: (document.querySelector('#count .cnt') || {}).textContent || '',
              srcs: [...document.querySelectorAll('#list .card img.thumb')].map(i => i.getAttribute('src')),
              cats: [...new Set([...document.querySelectorAll('#list .card .cat')].map(e => e.textContent))] })""")
            top = Counter(info["srcs"]).most_common(3)
            cat_scan[k] = {"top": top, "n": info["n"], "cnt": info["cnt"], "cats": info["cats"]}
        R["cat_scan"] = cat_scan
        R["cat_chip_ok"] = all(
            cat_scan[k]["top"] and cat_scan[k]["top"][0][0].endswith(f"/{CAT_SCENE[k]}.webp")
            and cat_scan[k]["n"] == 24 for k in CAT_SCENE)
        R["cat_scene_diverse"] = len(set(cat_scan[k]["top"][0][0] for k in CAT_SCENE)) == 14

        # 분야별 사건 열기 — 상세 모달 .comic img · 말풍선 · 전용 컷 로드
        cases = pg.evaluate("""() => {
          const pick = (fn) => { const x = S.all.find(fn); return x ? { id: x.id, name: x.name, cat: x.cat } : null; };
          return {
            fraud: pick(x => x.cat === 'criminal' && /(?:^|[^수조검])사기/.test(x.name) && !/횡령|배임/.test(x.name)),
            violence: pick(x => x.cat === 'criminal' && /폭행|협박|공갈/.test(x.name) && !/사기|횡령|배임/.test(x.name)),
            civil: pick(x => x.cat === 'civil' && /손해배상/.test(x.name)),
            build: pick(x => x.cat === 'build' && /공사대금/.test(x.name)),
            estate: pick(x => x.cat === 'estate' && /건물명도|임대차|보증금/.test(x.name)),
            labor: pick(x => x.cat === 'labor' && /임금|해고|퇴직금/.test(x.name)),
            injury: pick(x => /산업재해|산업안전/.test(x.name) && x.cat !== 'medical'),
            traffic: pick(x => x.cat === 'traffic' && /교통사고/.test(x.name)),
            family: pick(x => x.cat === 'family' && /이혼/.test(x.name)),
            medical: pick(x => x.cat === 'medical' && /손해배상/.test(x.name)),
            defamation: pick(x => x.cat === 'defamation' && /명예훼손|모욕|정보통신망/.test(x.name)),
            insurance: pick(x => x.cat === 'insurance' && /보험금/.test(x.name)),
            neighbor: pick(x => x.cat === 'neighbor' && /손해배상|누수/.test(x.name)),
            housing: pick(x => x.cat === 'housing' && /부당이득|소유권|분양/.test(x.name)),
            resale: pick(x => x.cat === 'resale' && /물품대금|하자|환불/.test(x.name)),
            admin: pick(x => x.cat === 'admin' && /양도소득세|부가가치세/.test(x.name)),
            ip: pick(x => x.cat === 'civil' && /상표|거절사정|등록무효/.test(x.name)),
            curated: { id: '614389', name: '빈대 고시텔', cat: 'estate' },
            injury_featured: { id: '622955', name: '산업안전보건법위반', cat: 'estate' },
            traffic_featured: { id: '620367', name: '교통사고처리특례법위반', cat: 'traffic' },
          };
        }""")
        R["cases"] = cases
        expect = {"fraud": "cat_criminal_fraud", "violence": "cat_criminal", "civil": "cat_civil",
                  "build": "cat_build", "estate": "cat_estate", "labor": "cat_labor", "injury": "scene_work",
                  "traffic": "cat_traffic", "family": "cat_family", "medical": "cat_medical",
                  "defamation": "cat_defamation", "insurance": "cat_insurance", "neighbor": "cat_neighbor",
                  "housing": "cat_housing", "resale": "cat_resale", "admin": "cat_admin", "ip": "scene_court",
                  "curated": "cat_estate", "injury_featured": "scene_work", "traffic_featured": "cat_traffic"}
        opened = {}
        for key, exp in expect.items():
            c = cases.get(key)
            if not c:
                opened[key] = {"missing": True}
                continue
            pg.evaluate("""(id) => { const m = document.querySelector('#modal'); if (m.classList.contains('on')) closeModal(); openModal(id); }""", c["id"])
            pg.wait_for_selector("#modal.on", timeout=6000)
            pg.wait_for_function("document.querySelector('#sumBlk .steps li span') && !/불러오는 중/.test(document.querySelector('#sumBlk').textContent)", timeout=9000)
            pg.wait_for_timeout(450)
            m = pg.evaluate("""() => { const m = document.querySelector('#modal'); const im = m.querySelector('.comic img');
              const bb = m.querySelector('#bubB'); const ba = m.querySelector('#bubA');
              return { title: (m.querySelector('.mhead h2') || {}).textContent || '',
                       src: im ? im.getAttribute('src') : '', nw: im ? im.naturalWidth : 0, nh: im ? im.naturalHeight : 0,
                       complete: im ? im.complete : false,
                       a: ba ? ba.textContent : '', aSolo: ba ? ba.classList.contains('solo') : false,
                       b: bb ? bb.textContent : '', bShown: bb ? getComputedStyle(bb).display !== 'none' : false,
                       steps: m.querySelectorAll('#sumBlk .steps li').length,
                       stepsText: [...m.querySelectorAll('#sumBlk .steps li span')].map(s => s.textContent).join(' | '),
                       badge: (m.querySelector('.badge-comic') || {}).textContent || '' }; }""")
            m["expect"] = exp
            m["src_ok"] = m["src"].endswith(f"/{exp}.webp")
            m["img_ok"] = m["complete"] and m["nw"] == 880 and m["nh"] == 495
            m["bubble_ok"] = bool(m["a"].strip()) and m["steps"] == 3
            opened[key] = m
            if key in ("curated", "fraud", "injury_featured", "medical", "neighbor", "admin"):
                path = os.path.join(SHOT, f"semopan_v48_cat_{key}_390.png")
                pg.evaluate("document.querySelector('#modal').scrollTop = 0")
                pg.wait_for_timeout(200)
                pg.screenshot(path=path)
                m["shot"] = path
            pg.evaluate("closeModal()")
            pg.wait_for_timeout(200)
        R["opened"] = opened
        ok_keys = [k for k, v in opened.items() if v.get("src_ok") and v.get("img_ok") and v.get("bubble_ok")]
        R["opened_ok"] = len(ok_keys) == len(expect)
        R["opened_fail"] = [k for k in expect if k not in ok_keys]
        R["distinct_cuts"] = len(set(v.get("src") for v in opened.values() if v.get("src")))
        R["distinct_ok"] = R["distinct_cuts"] == 17  # cat_* 15 + scene_work + scene_court
        R["curated_both_ok"] = bool(opened.get("curated", {}).get("a") and opened["curated"].get("b")
                                    and opened["curated"].get("bShown") and "빈대" in opened["curated"]["a"])
        R["bubbles_nonempty"] = all((opened[k].get("a") or "").strip() for k in expect)

        # 실제 클릭 경로 1회 — 분야 칩(의료사고) → 첫 카드 탭 → 모달
        pg.evaluate("document.querySelector('#catChips .chip[data-cat=medical]').click()")
        pg.wait_for_timeout(300)
        pg.locator("#list .card").first.tap()
        pg.wait_for_selector("#modal.on", timeout=5000)
        pg.wait_for_timeout(500)
        R["click_path"] = pg.evaluate("""() => { const im = document.querySelector('#modal .comic img');
          return { src: im ? im.getAttribute('src') : '', title: (document.querySelector('#modal .mhead h2') || {}).textContent || '' }; }""")
        R["click_path_ok"] = R["click_path"]["src"].endswith("/cat_medical.webp")
        pg.evaluate("closeModal()")
        pg.wait_for_timeout(200)

        # 전용 컷 HTTP 200 목록
        comic_resp = [x for x in img_resp if x["status"] == 200]
        R["comic_http200_files"] = sorted(set(x["url"] for x in comic_resp))
        R["comic_http_ok"] = all(any(f == n + ".webp" for f in R["comic_http200_files"]) for n in NEW_FILES) and \
            all(x["status"] == 200 for x in img_resp)

        R["console_errors"] = errs[:]
        R["request_fails"] = fails[:]
        R["errors_zero"] = len(errs) == 0 and len(fails) == 0
        ctx.close()
        br.close()
finally:
    if srv:
        srv.terminate()

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(R, f, ensure_ascii=False, indent=1)

print(json.dumps({k: v for k, v in R.items() if k not in ("cat_scan", "opened", "cases")}, ensure_ascii=False, indent=1)[:6000])
print("\n== 분야별 썸네일 최빈값 ==")
for k, v in R["cat_scan"].items():
    print(f"  {k:11s} -> {v['top'][0][0].split('/')[-1]:22s} x{v['top'][0][1]:2d}  ({v['cnt']})")
print("\n== 연 사건 ==")
for k, v in R["opened"].items():
    if v.get("missing"):
        print(f"  {k:18s} MISSING CASE"); continue
    print(f"  {k:18s} {'OK ' if v['src_ok'] and v['img_ok'] and v['bubble_ok'] else 'FAIL'} {v['src'].split('/')[-1]:22s} expect {v['expect']:20s} nw={v['nw']}x{v['nh']} | {v['title'][:34]} | bubA={v['a'][:26]!r} bubB={'on' if v['bShown'] else 'off'}")

print("\n== 요약 ==")
checks = ["static_count_ok", "static_dims_ok", "static_size_ok", "sw_ver_ok", "sw_shell_ok", "app_ver_ok",
          "cat_scene_ok", "rules_ok", "legacy_scene_const_removed", "total_ok", "rail_ok", "rail_scene_ok",
          "no_hscroll", "cat_chip_ok", "cat_scene_diverse", "opened_ok", "distinct_ok", "curated_both_ok",
          "bubbles_nonempty", "click_path_ok", "comic_http_ok", "errors_zero"]
for c in checks:
    print(("PASS " if R.get(c) else "FAIL ") + c, "" if R.get(c) else R.get(c))
print("SHOT:", MAIN_SHOT)
print("JSON:", OUT_JSON)
