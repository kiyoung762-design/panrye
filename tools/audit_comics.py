#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세모판 만화·말풍선 전수 점검 (v44 저장값 → v45 표시 규칙).

돌리는 것
  1) 구조 점검: 조각 파일명 = id = index id, 조각 case_no/name = index 값 → 교차 매핑 0건 확인
  2) 의미 점검: v44 조각에 저장된 만화 대화(comic_a/comic_b)가 그 사건의 본문·요약과
     이어지는지(핵심 낱말 겹침) 124,862건 전수 검사 → 불일치 건수·분야별·예시
  3) v45 표시 규칙 점검: curated 6건 양쪽 대화, 나머지 124,856건은 쟁점/사실관계 한 줄
     (summary[0] 또는 summary[1]의 부분문자열) → 표시 문구가 그 사건 요약 밖에서 나올 수 없음

실행: python3 tools/audit_comics.py [--out /tmp/audit_comics.json]
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHUNKS = os.path.join(ROOT, "data", "chunks")
sys.path.insert(0, HERE)
import build  # noqa: E402

STOP = set("""
사람 우리 제가 내가 정말 그냥 지금 이거 그거 저거 어떤 어떻게 때문에 그래서 그리고 하지만
하다 했다 해요 돼요 아니 아니에요 있어요 없어요 있어 없어 거예요 건데 데요 라고 하고 해서 위해
서로 다시 계속 먼저 그때 이때 그것 이제 얼마 너무 제발 진짜 하나 관련 경우 때 것 수 등
제가 네가 저는 저희 아직 벌써 같이 다른 모든 어떤 무슨 어디 누가 언제 자꾸 막 잘 못 더 좀
그런 이런 어떤 그렇게 이렇게 하면 되면 돼요 됐어요 있잖아요 거잖아요 맞아요 몰라요 같아요
""".split())


def stems(text):
    out = set()
    for w in re.split(r"[^0-9a-zA-Z가-힣]+", text or ""):
        if len(w) < 2 or w in STOP:
            continue
        out.add(w[:2])
    return out


def case_text(c, it):
    parts = [it[2] or "", c.get("key_point") or "", " ".join(c.get("summary") or [])]
    for k in ("issues", "holding", "question", "answer", "synopsis", "claim", "decision",
              "judgment", "gist", "result", "violation", "reason"):
        v = c.get(k)
        if isinstance(v, str):
            parts.append(v[:2500])
    return " ".join(parts)


def work(fn):
    cid = fn[:-5]
    c = json.load(open(os.path.join(CHUNKS, fn), encoding="utf-8"))
    it = IDX[cid]
    # 구조
    ok_id = (str(c.get("id", cid)) == cid)
    ok_cn = (not c.get("case_no")) or (not it[5]) or c.get("case_no") == it[5]
    ok_nm = (not c.get("name")) or (not it[2]) or c.get("name") == it[2]
    a, b = c.get("comic_a") or "", c.get("comic_b") or ""
    text = case_text(c, it)
    sa, sb = stems(a), stems(b)
    hit_a = [s for s in sa if s in text]
    hit_b = [s for s in sb if s in text]
    core = (it[2] or "") + " " + (c.get("key_point") or "") + " " + " ".join(c.get("summary") or [])
    core_hit = [s for s in (sa | sb) if s in core]
    # v45 표시 문구 — ‘쟁점: ’ 머리와 ‘…’ 꼬리를 뺀 본문이 그 사건 요약·쟁점의 부분문자열이면 일치
    cap = build.comic_caption(c.get("summary"), c.get("key_point", ""))
    body = re.sub(r"\s+", "", cap[len("쟁점: "):] if cap.startswith("쟁점: ") else cap).rstrip("…")
    pool = [re.sub(r"\s+", "", s) for s in (c.get("summary") or [])]
    pool.append(re.sub(r"\s+", "", c.get("key_point") or ""))
    if body.endswith("…"):
        body = body.rstrip("…")
    ok_cap = bool(body) and any(body in p for p in pool if p)
    return (cid, it[1], ok_id, ok_cn, ok_nm, bool(hit_a or hit_b), bool(core_hit), ok_cap, bool(a), bool(b), a[:40], it[2][:30])


def main():
    global IDX
    d = json.load(open(os.path.join(ROOT, "data", "index.json"), encoding="utf-8"))
    IDX = {x[0]: x for x in d["items"]}
    files = sorted(os.listdir(CHUNKS))
    st = Counter()
    bycat = defaultdict(Counter)
    bad_samples = []
    out = {}
    with ProcessPoolExecutor(max_workers=8) as ex:
        for r in ex.map(work, files, chunksize=400):
            cid, cat, oid, ocn, onm, anyhit, corehit, okcap, ha, hb, a_s, nm_s = r
            st["total"] += 1
            st["id_mismatch"] += (not oid)
            st["caseno_mismatch"] += (not ocn)
            st["name_mismatch"] += (not onm)
            st["v44_has_dialogue"] += (ha and hb)
            st["v44_any_overlap"] += anyhit
            st["v44_core_overlap"] += corehit
            st["v44_no_overlap"] += (ha and hb and not anyhit)
            st["v45_caption_grounded"] += okcap
            bycat[cat]["n"] += 1
            bycat[cat]["no_overlap"] += (ha and hb and not anyhit)
            if ha and hb and not anyhit and len(bad_samples) < 15:
                bad_samples.append((cid, cat, nm_s, a_s))
    out["stats"] = dict(st)
    out["by_cat"] = {k: dict(v) for k, v in bycat.items()}
    out["samples"] = bad_samples
    print(json.dumps(out, ensure_ascii=False, indent=1)[:6000])
    if "--out" in sys.argv:
        p = sys.argv[sys.argv.index("--out") + 1]
        json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
