# -*- coding: utf-8 -*-
"""변론 도우미 매칭·증거 로직 실제 JS 엔진 검증"""
import json, sys
import quickjs

APP = open('/workspace/panrye/app.js', encoding='utf-8').read()


def cut(a, b):
    i = APP.index(a)
    return APP[i:APP.index(b, i)]

consts = cut('const SCENE = {', 'const $ =')
tokens = cut('function tokens(q)', 'function matchQ')
scen = cut('const SCENARIO = [', 'function sentences')
evb = cut('const DOC_ALT = [', 'const sleep =')
DATA = open('/workspace/panrye/data/precedents.json', encoding='utf-8').read()

js = consts + tokens + scen + evb + r"""
S.all = typeof globalThis.__DATA__ === 'string' ? JSON.parse(globalThis.__DATA__) : globalThis.__DATA__;
globalThis.__Q = function(q) {
  const { cat, kws, pre, neg } = detect(q);
  const matches = scoreItems(q, cat, kws, pre, neg);
  const top = matches[0] || {};
  const p = evPlan(q, cat, top);
  return { cat: cat, top: [top.name, top.court, top.case_no, top.verdict],
           others: matches.slice(1).map(m => [m.name, m.case_no]),
           miss: p.miss, alt: p.alt, base: p.base };
};
'ok';
"""
ctx = quickjs.Context()
ctx.eval('globalThis.__DATA__ = ' + json.dumps(DATA, ensure_ascii=True) + ';')
print('type check:', ctx.eval('typeof globalThis.__DATA__ + ":" + globalThis.__DATA__.length'))
ctx.eval(js)

QUERIES = [
    '돈을 빌려줬는데 차용증이 없다고 안 준다',
    '병원에서 수술 잘못해서 다쳤어요',
    '아파트 윗집에서 물이 새서 천장이 젖었어요',
    '전세 살던 집주인이 보증금을 안 줘요',
    '지역주택조합 분담금 돌려받고 싶어요',
    '중고거래로 물건 샀는데 하자가 있어요',
    '카페에 악플 달려서 명예훼손으로 고소하고 싶어요',
    '보험금 청구했는데 보험사가 안 준다며 면책이라고 해요',
    '전 남자친구가 협박하고 돈을 요구해요',
    '검사 사칭해서 돈 보내라고 전화가 왔어요',
    '회사에서 해고됐는데 부당해고인가요',
    '공사대금을 못 받았습니다',
]
for q in QUERIES:
    r = json.loads(ctx.eval('JSON.stringify(__Q(%s))' % json.dumps(q, ensure_ascii=False)))
    print('Q:', q)
    print('   cat=%s  top=%s' % (r['cat'], r['top']))
    print('   next=', r['others'][:2])
    print('   miss=', r['miss'], ' alt=', r['alt'][:2])
    print('   base=', r['base'][:3])
