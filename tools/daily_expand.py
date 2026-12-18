#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세모판 매일 확장 — 재개 가능한 대량 수집 + 조각 빌드.

한 번 실행에 정해진 건수(기본 2,500)만큼 law.go.kr 에서 실제 공개 판례를 더 받아
data/index.json(가벼운 목록·검색 인덱스) + data/chunks/<id>.json(원문 조각)으로 다시 빌드한다.
목표(기본 50,000건)에 닿으면 스스로 완료를 알린다.

  python3 tools/daily_expand.py                 # 2,500건 수집 → 빌드 (기본)
  python3 tools/daily_expand.py --batch 800     # 이번 실행에서 800건만
  python3 tools/daily_expand.py --fetch-only    # 수집만 (빌드는 다음 실행에서)
  python3 tools/daily_expand.py --build-only    # 이미 받은 원문으로 빌드만
  python3 tools/daily_expand.py --push          # 빌드 후 git commit·push 까지

재개(resumable): data/raw/prec_<seq>.json 이 이미 있으면 다시 받지 않는다.
따라서 실행이 중간에 끊겨도 다음 실행이 이어서 받는다.
가짜 판례는 만들지 않는다 — 모든 값은 law.go.kr 응답에서 그대로 뽑는다.
"""
import json
import os
import re
import sys
import time
import subprocess
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_prec as fp  # noqa: E402
import expand as ex      # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = fp.RAW
STATE = os.path.join(ROOT, "data", "progress.json")

CATS = ["criminal", "civil", "build", "estate", "labor", "traffic", "family",
        "medical", "defamation", "insurance", "neighbor", "housing", "resale", "admin"]

CASE_RE = re.compile(r"\[[^\]]*?(\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.)\s*(?:선고|자)?\s*([0-9가-힣]+)\s*(?:전원합의체\s*)?(?:판결|결정|기각|처분청\s*(?:승소|패소)|국승|원고\s*일부\s*승소|원고\s*승소|피고\s*승소)\s*\]")
GOOD_PFX = {"가합", "가단", "가소", "구합", "고단", "고합", "드단", "드합", "므", "스",
            "르", "나", "노", "도", "구단", "두", "누", "카합", "카단", "허", "오", "초",
            "다", "다카", "마", "그", "모", "으", "재다", "재두", "무", "추",
            "후", "민상", "행상", "형상", "감도"}
# 생활 사건이 아니라 절차만 다투는 사건명 — 받을 자리를 아낀다
SKIP_NAME = re.compile(r"소송비용액확정|소송비용담보|권리행사최고|중재판정승인|조례안재의결|"
                       r"조례안의결|재의결무효확인|형사보상|공탁|전자감독|소송구조|선거무효|"
                       r"정당법|정치자금|탄핵|권한쟁의|위헌법률")
SEARCH_FILES = ("search4_{}.json", "search3_{}.json", "search2_{}.json", "search_{}.json")


def log(*a):
    print(*a, flush=True)


def load_state():
    if os.path.exists(STATE):
        try:
            return json.load(open(STATE, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {"target": 50000, "built_total": 0, "done": False, "runs": []}


def save_state(st):
    st["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def fetched_ids():
    return {f[5:-5] for f in os.listdir(RAW) if f.startswith("prec_") and f.endswith(".json")}


def build_pool():
    """아직 안 받은 후보를 분야별로 모은다(최신 연도 우선)."""
    have = fetched_ids()
    pool = {}
    for key in CATS:
        rows = []
        for fn in SEARCH_FILES:
            p = os.path.join(RAW, fn.format(key))
            if os.path.exists(p):
                rows += json.load(open(p, encoding="utf-8"))
        seen, cand = set(), []
        for r in rows:
            seq = r.get("seq")
            if not seq or seq in have or seq in seen:
                continue
            title = r.get("title") or ""
            m = CASE_RE.search(title)
            if not m:
                continue
            if "대법원" not in title and "헌법재판소" not in title:
                continue
            pfx = re.match(r"^\d{2,4}([가-힣]{1,3})", m.group(2))
            if not pfx or pfx.group(1) not in GOOD_PFX:
                continue
            if SKIP_NAME.search(title.split("[")[0]):
                continue
            seen.add(seq)
            cand.append((int(m.group(1)[:4]), seq, r.get("query", "")))
        cand.sort(reverse=True)
        pool[key] = cand
    return pool


def pick(pool, batch):
    """분야를 고르게 섞어 batch 건을 뽑는다(분야가 달라도 같은 사건은 한 번만)."""
    total = sum(len(v) for v in pool.values())
    if total == 0:
        return []
    out, idx, used = [], {k: 0 for k in pool}, set()

    def take(k):
        while idx[k] < len(pool[k]):
            _y, s, q = pool[k][idx[k]]
            idx[k] += 1
            if s in used:
                continue
            used.add(s)
            return {"category": k, "seq": s, "query": q}
        return None

    # 1차: 후보 수에 비례해 할당
    quota = {k: int(batch * len(v) / total) for k, v in pool.items()}
    for k in CATS:
        while quota.get(k, 0) > 0 and len(out) < batch:
            t = take(k)
            if not t:
                break
            out.append(t)
            quota[k] -= 1
    # 2차: 남은 자리는 후보가 남은 분야에서 연도 최신 순으로
    while len(out) < batch:
        moved = False
        for k in CATS:
            if len(out) >= batch:
                break
            t = take(k)
            if t:
                out.append(t)
                moved = True
        if not moved:
            break
    return out


def fetch_many(targets, workers=4):
    """본문 수집 — 이미 받은 파일은 건너뛴다(재개 가능)."""
    todo = [t for t in targets
            if not os.path.exists(os.path.join(RAW, f"prec_{t['seq']}.json"))]
    log(f"  받을 대상 {len(todo)}건 (이미 받음 {len(targets) - len(todo)}건)")
    n = {"ok": 0, "skip": 0, "fail": 0, "empty": 0}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, res in enumerate(pool.map(lambda kv: ex.fetch_one(kv["category"], kv["seq"]), todo), 1):
            n[res] = n.get(res, 0) + 1
            if i % 100 == 0:
                log(f"  … {i}/{len(todo)}  ok={n['ok']} fail={n['fail']} "
                    f"({time.time() - t0:.0f}s)")
    log(f"  수집 결과 {n} / {time.time() - t0:.0f}s")
    return n


def run_build():
    import build  # noqa: E402  (빌드 스크립트 재사용)
    return build.main()


def git_push(batch_note):
    def run(*cmd):
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            log("  !", " ".join(cmd), r.stdout[-400:], r.stderr[-400:])
        return r.returncode == 0
    run("git", "add", "-A", "data", "app.js", "index.html", "sw.js", "pro.js", "styles.css", "tools")
    run("git", "commit", "-m", batch_note)
    ok = run("git", "push", "origin", "HEAD:main")
    log("  push", "ok" if ok else "failed")
    return ok


def main(argv):
    batch = 2500
    workers = 4
    do_fetch, do_build, do_push = True, True, False
    target = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--batch":
            batch = int(argv[i + 1]); i += 2; continue
        if a == "--workers":
            workers = int(argv[i + 1]); i += 2; continue
        if a == "--target":
            target = int(argv[i + 1]); i += 2; continue
        if a == "--fetch-only":
            do_build = False
        elif a == "--build-only":
            do_fetch = False
        elif a == "--push":
            do_push = True
        i += 1

    st = load_state()
    if target:
        st["target"] = target
    goal = st.get("target", 50000)
    log(f"== 세모판 매일 확장 == 목표 {goal:,}건 / 지금 원문 {len(fetched_ids()):,}건")

    if do_fetch:
        pool = build_pool()
        log("  후보: " + " ".join(f"{k}={len(v)}" for k, v in pool.items()))
        targets = pick(pool, batch)
        log(f"  이번 배치 {len(targets)}건 선별")
        json.dump(targets, open(os.path.join(RAW, "targets_daily.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        if targets:
            fetch_many(targets, workers)

    if do_build:
        log("== 빌드 ==")
        run_build()

    total = 0
    try:
        total = json.load(open(os.path.join(ROOT, "data", "meta.json"), encoding="utf-8"))["total"]
    except Exception:  # noqa: BLE001
        total = 0
    st.setdefault("runs", []).append({"at": time.strftime("%Y-%m-%d %H:%M"),
                                      "total": total, "batch": batch,
                                      "raw": len(fetched_ids())})
    st["built_total"] = total
    st["done"] = total >= goal
    save_state(st)
    log(f"== 현재 앱 판례 {total:,}건 / 목표 {goal:,}건"
        + ("  ✅ 목표 달성 — 자동 수집을 마칩니다" if st["done"] else ""))

    if do_push:
        git_push(f"판례 자동 확장: 총 {total:,}건 (이번 배치 {batch:,}건 목표)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
