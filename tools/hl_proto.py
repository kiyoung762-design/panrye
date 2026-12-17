# -*- coding: utf-8 -*-
"""핵심 문장 하이라이트 튜닝 (JS 이식 전) — data/p 전체에 규칙 적용해 통계·샘플 확인"""
import json, re, glob, sys, random

# 구체적인 것부터
RULES = [
    (r'파기하고\s*환송', 9),
    (r'이유가?\s*있다', 10), (r'이유가?\s*없다', 10),
    (r'성립하지\s*않는다', 9), (r'성립할\s*수\s*없다', 9), (r'성립한다', 9),
    (r'인정하지\s*아니한다', 8), (r'인정되지\s*않는다', 8),
    (r'인정하기\s*어렵다', 8), (r'인정할\s*수\s*없다', 8), (r'인정된다', 8),
    (r'타당하지\s*않다', 7), (r'봄이\s*상당하다', 7), (r'타당하다', 7), (r'보아야\s*한다', 6),
    (r'여부\s*\((?:원칙적\s*)?(?:적극|소극)\)', 12),
    (r'위법하다', 9), (r'적법하다', 9), (r'무효이다', 9), (r'무효라고', 8), (r'유효하다', 8),
    (r'할\s*수\s*없다', 6), (r'하여야\s*한다', 6),
    (r'부담한다', 7), (r'지급하라', 9), (r'명한다', 7), (r'처한다', 7), (r'몰수한다', 7),
    (r'취소한다', 9), (r'각하한다', 9), (r'기각한다', 9), (r'인용한다', 9),
    (r'파기한다', 9), (r'환송한다', 8),
]
MARK = re.compile('|'.join('(%s)' % p for p, w in RULES))

HARD = set('.?!\n…')
SOFT = set(',;:()[]{}‘’“”"\'·/')
def expand(text, s, e, maxlen=56):
    i = s
    while i > 0 and s - i < maxlen and text[i-1] not in HARD and text[i-1] not in SOFT:
        i -= 1
    if s - i >= maxlen:
        j = i
        while j < s and text[j] != ' ':
            j += 1
        if j < s:
            i = j + 1
    # 너무 짧으면 쉼표를 한 번 넘어 조금 더 넓힌다
    if e - i < 14:
        k = i
        while k > 0 and s - k < 26 and text[k-1] not in HARD:
            k -= 1
        if s - k < 26:
            i = k
    if e - i >= 26 and text[i] != ' ':
        j = i
        while j < s and text[j] != ' ':
            j += 1
        if j < s and text[j+1:j+2] not in HARD:
            i = j + 1
    while i < s and text[i] == ' ':
        i += 1
    return i, e

def weight_of(s):
    for p, w in RULES:
        if re.fullmatch(p, s):
            return w
    return 5

def cands(text):
    out = []
    for m in MARK.finditer(text):
        s, e = expand(text, m.start(), m.end())
        out.append({'s': s, 'e': e, 't': text[s:e], 'w': weight_of(m.group(0)),
                    'rel': m.start() / max(1, len(text))})
    return out

def pick(text, n, first=False, weight=5.0):
    cs = cands(text)
    if not cs:
        return []
    if first:
        chosen = [cs[0]]
    else:
        cs2 = sorted(cs, key=lambda c: -(c['w'] + c['rel'] * weight))
        chosen = []
        for c in cs2:
            if len(chosen) >= n:
                break
            if any(not (c['e'] + 40 < p['s'] or c['s'] > p['e'] + 40) for p in chosen):
                continue
            chosen.append(c)
    return sorted(chosen, key=lambda c: c['s'])

def spans_for(d):
    out = {'order': [], 'holding': [], 'issues': []}
    order, holding, issues = d.get('order') or '', d.get('holding') or '', d.get('issues') or ''
    out['order'] = pick(order, 1, first=True, weight=0)
    h = pick(holding, 2, weight=5.0)
    out['holding'] = h
    used = [x['t'] for x in h] + [x['t'] for x in out['order']]
    if len(h) + len(out['order']) < 3:
        for c in pick(issues, 1, weight=5.0):
            if any(c['t'] in u or u in c['t'] for u in used):
                continue
            out['issues'] = [c]
    return out

if __name__ == '__main__':
    fs = sorted(glob.glob('/workspace/panrye/data/chunks/*.json'))
    n_hl = []; n_none = 0; lens = []
    for f in fs:
        d = json.load(open(f))
        sp = spans_for(d)
        c = sum(len(v) for v in sp.values())
        n_hl.append(c)
        if c == 0:
            n_none += 1
        for k, v in sp.items():
            for x in v:
                lens.append(len(x['t']))
    import collections
    print('files', len(fs), 'count dist', collections.Counter(n_hl))
    print('frag len min/avg/max', min(lens), sum(lens)/len(lens), max(lens))
    mode = sys.argv[1] if len(sys.argv) > 1 else 'ids'
    if mode == 'random':
        for f in random.sample(fs, 8):
            d = json.load(open(f))
            print('=' * 72)
            print(f, d.get('id'))
            for k in ('holding', 'issues', 'order'):
                t = d.get(k) or ''
                if not t: continue
                print('[%s] %s' % (k, t[:90].replace('\n', ' ')))
                for x in spans_for(d)[k]:
                    print('    ★', x['t'])
