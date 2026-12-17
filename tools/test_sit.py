#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""변론 매칭 테스트 — 실제 app.js 의 매칭 함수를 quickjs로 돌려 본다(브라우저 없이)."""
import json
import os
import sys

import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()

def slice_between(text, start, end):
    a = text.index(start)
    b = text.index(end, a)
    return text[a:b]

tokens_fn = slice_between(app, "function tokens(q)", "function matchQ")
match_block = slice_between(app, "const NQ = (s)", "async function ask(text)")
_idx = json.load(open(os.path.join(ROOT, "data", "index.json"), encoding="utf-8"))
_T = _idx["tags"]
doc = [{"id": r[0], "cat": r[1], "name": r[2], "case_no": r[5], "key_point": r[8],
        "kw": " ".join(_T[int(i)] for i in r[9].split() if i)} for r in _idx["items"]]
sit = json.load(open(os.path.join(ROOT, "data", "sit.json"), encoding="utf-8"))

PRE = "const S={all:%s};const $=()=>({});" % json.dumps(doc[:1], ensure_ascii=False)
ctx = quickjs.Context()
ctx.eval(PRE)
ctx.eval("const SIT=%s;" % json.dumps(sit, ensure_ascii=False))
ctx.eval("const DATA_VER='x';")
ctx.eval(tokens_fn)
ctx.eval(match_block)

QUERIES = [
    "돈 빌려줬는데 안 갚아요", "차용증이 없는데 빌려준 돈 받을 수 있나요", "현금으로 빌려줬는데 증거가 없어요",
    "당근에서 물건 샀는데 안 보내요", "중고거래 사기 당했어요", "쇼핑몰 환불 거절",
    "윗집 누수로 천장이 젖었어요", "층간소음 때문에 힘들어요", "윗집 개가 저를 물었어요",
    "전세보증금을 못 받고 있어요", "집주인이 나가라고 해요", "월세를 안 내는 세입자",
    "공사대금을 못 받았습니다", "하도급 대금 미지급", "공사 하자 보수 요구",
    "일하다 다쳤는데 산재 되나요", "회사에서 부당해고 당했어요", "알바비를 못 받았어요",
    "퇴직금을 안 줘요", "직장에서 괴롭힘을 당했어요",
    "교통사고 났는데 상대가 과실을 인정하지 않아요", "음주운전 처벌이 걱정돼요",
    "보이스피싱 당했어요", "투자 사기 당했어요", "협박 문자를 받았어요", "욕설로 모욕당했어요",
    "카페에 악플이 올라왔어요", "유튜브에서 비방당했어요",
    "보험금 청구했는데 거절당했어요", "병원 수술 후 상태가 나빠졌어요", "오진으로 병을 늦게 발견했어요",
    "이혼하면서 재산분할", "양육비를 안 줘요", "상속 재산 분할 다툼", "유류분 반환 청구",
    "지역주택조합 분담금 반환", "분양계약 해제하고 싶어요",
    "영업정지 처분을 받았습니다", "세금 부과가 부당해요", "정보공개 청구 거부",
    "회사가 갑자기 해고 통보했어요", "계약서 없이 일했어요", "상대가 연락을 피해요",
    "가족끼리 빌린 돈", "내용증명 보내려고요", "소액인데 소송 가능한가요",
    "친구가 돈을 안 갚고 잠적했어요", "카톡으로 갚겠다고 했는데 안 갚아요",
    "전세사기 당한 것 같아요", "권리금을 못 받았어요", "주차 시비가 났어요",
]

ctx.eval("""
function run(q){
  const r = sitMatch(q), m = modMatch(q);
  return JSON.stringify({top: r.slice(0,2).map(x=>({id:x.t.id,t:x.t.t,s:x.s})), mods:m.map(x=>x.id)});
}
""")
bad = 0
for q in QUERIES:
    out = json.loads(ctx.eval("run(%s)" % json.dumps(q, ensure_ascii=False)))
    top = out["top"][0] if out["top"] else None
    weak = (not top) or top["s"] < 10
    if weak:
        bad += 1
    print(("✗ " if weak else "✓ ") + q)
    for x in out["top"]:
        print("    %5.1f %s (%s)" % (x["s"], x["t"], x["id"]))
    print("    mods:", ",".join(out["mods"]))
print(f"\n미매칭/약함 {bad}/{len(QUERIES)}")
