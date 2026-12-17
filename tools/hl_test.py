# -*- coding: utf-8 -*-
"""app.js 의 하이라이트 코드를 실제 JS 엔진(quickjs)에서 그대로 돌려 검증한다."""
import json, glob, re, sys, collections
import quickjs

APP = open('/workspace/panrye/app.js', encoding='utf-8').read()
start = APP.index('/* ── 원문 핵심문장 하이라이트')
end = APP.index('/* ── 모달')
BLOCK = APP[start:end]

DATA = {}
for f in sorted(glob.glob('/workspace/panrye/data/chunks/*.json')):
    d = json.load(open(f, encoding='utf-8'))
    DATA[d['id']] = {'holding': d.get('holding') or '', 'issues': d.get('issues') or '', 'order': d.get('order') or ''}

js = r"""
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
""" + BLOCK + r"""
const DATA = JSON.parse(globalThis.__DATA__);
const out = {};
for (const id in DATA) {
  const d = DATA[id];
  out[id] = { html: rawHTML(d), spans: hlSpans(d) };
}
JSON.stringify(out);
"""
ctx = quickjs.Context()
ctx.set_memory_limit(512 * 1024 * 1024)
ctx.eval('globalThis.__DATA__ = ' + json.dumps(json.dumps(DATA, ensure_ascii=False), ensure_ascii=True) + ';')
res = json.loads(ctx.eval(js))

cnt = collections.Counter()
bad = []
for i, r in res.items():
    hs = r['html'].count('<strong class="hl">')
    cnt[hs] += 1
    if hs > 3:
        bad.append((i, hs))
    if '<strong' in r['html'] and r['html'].count('<strong') != r['html'].count('</strong>'):
        bad.append((i, 'unbalanced'))
print('items', len(res), 'highlight-count dist', dict(sorted(cnt.items())))
print('bad', bad[:10])

mode = sys.argv[1] if len(sys.argv) > 1 else ''
if mode == 'show':
    ids = sys.argv[2:] or list(res)[:4]
    for i in ids:
        print('=' * 76, i)
        h = res[i]['html']
        h = re.sub(r'<div class="rsec"><b class="rl">', '\n', h)
        h = h.replace('</b><p class="rp">', '  ').replace('</p></div>', '')
        h = h.replace('<strong class="hl">', '【').replace('</strong>', '】')
        print(h[:1400])
elif mode == 'frags':
    n = 0
    for i, r in res.items():
        for m in re.finditer(r'<strong class="hl">(.*?)</strong>', r['html']):
            t = m.group(1).replace('&quot;', '"').replace('&#39;', "'").replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
            print('%s\t%d\t%s' % (i, len(t), t))
            n += 1
    print('#total', n, file=sys.stderr)
elif mode == 'zero':
    z = [i for i, r in res.items() if not r['spans']['holding'] and not r['spans']['issues']]
    print('zero', len(z))
    for i in z[:15]:
        d = DATA[i]
        print(' ', i, 'h', len(d['holding']), 'i', len(d['issues']), (d['holding'] or d['issues'])[:60])
elif mode == 'of':
    for i in sys.argv[2:]:
        print('==' , i)
        for m in re.finditer(r'<strong class="hl">(.*?)</strong>', res[i]['html']):
            print('  ★', m.group(1))
        print('  [holding]', (DATA[i]['holding'] or '(없음)')[:80])
elif mode == 'lens':
    L = []
    for i, r in res.items():
        for m in re.finditer(r'<strong class="hl">(.*?)</strong>', r['html']):
            L.append(len(m.group(1)))
    L.sort()
    print('n', len(L), 'min', L[0], 'p10', L[len(L)//10], 'med', L[len(L)//2], 'p90', L[9*len(L)//10], 'max', L[-1])
