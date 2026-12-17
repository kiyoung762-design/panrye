# -*- coding: utf-8 -*-
"""변론 도우미 증거 체크리스트(없는 서류 → 대체 증거) 동작 검증"""
import json, re, sys
import quickjs

APP = open('/workspace/panrye/app.js', encoding='utf-8').read()
ev_def = APP[APP.index('const EV = {'):APP.index('};', APP.index('const EV = {')) + 2]
block = APP[APP.index('/* ── 준비서류'):APP.index('const sleep =')]
form = APP[APP.index('const FORM = {'):APP.index('};', APP.index('const FORM = {')) + 2]

js = ev_def + form + block + r"""
const out = {};
const cases = [
  ['돈을 빌려줬는데 차용증이 없다고 안 준다', 'civil'],
  ['공사했는데 계약서가 없어', 'build'],
  ['돈 빌려줬는데 갚지 않아', 'civil'],
  ['공사대금 못 받았어', 'build'],
  ['일하다 다쳤는데 진단서가 없어', 'labor'],
  ['병원에서 수술 잘못해서 다쳤어', null],
];
for (const [q, cat] of cases) {
  const top = { evidence: [] };
  const p = evPlan(q, cat, top);
  out[q] = p;
}
JSON.stringify(out);
"""
ctx = quickjs.Context()
print(ctx.eval(js))
