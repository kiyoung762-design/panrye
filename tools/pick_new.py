# -*- coding: utf-8 -*-
"""새 분야 후보 선정 → data/raw/targets_<cat>.json"""
import json, os, re, sys

RAW = 'data/raw'
done = {os.path.basename(f)[:-5] for f in __import__('glob').glob('data/chunks/*.json')}

# (분야, 검색파일, 개수, 반드시 걸려야 하는 정규식, 가점 정규식)
PICK = [
    ('medical', 'search_medical.json', 42,
     r'(손해배상\(의\)|의료사고|진료상 과실|진료기록|의사의 설명의무|설명의무 위반|수술|마취|오진|전원조치|의료분쟁|투약|처방|분만|태아|신생아)',
     r'(진료상 과실|의료과실|의료사고|오진|마취|수술 후|합병증|진료기록|전원|태아|신생아|설명의무 위반|감염)'),
    ('defamation', 'search_defamation.json', 18,
     r'(명예훼손|모욕|공연성|정보통신망|악플|댓글|게시글|허위사실|비방|명예)',
     r'(명예훼손|모욕죄|공연성|정보통신망 이용촉진|댓글|게시물|허위)'),
    ('insurance', 'search_insurance.json', 20,
     r'(보험금|보험계약|보험자|피보험자|고지의무|면책|약관|상해보험|질병보험|보험료|보험사)',
     r'(고지의무|면책|보험금|상해보험|질병보험|자문의|약관 해석|보험계약자)'),
    ('neighbor', 'search_neighbor.json', 20,
     r'(누수|층간소음|소음|반려견|개 물림|점유자|공작물|건물 소유자|이웃|아파트|수리비|결로|곰팡이)',
     r'(누수|층간소음|반려견|개에게 물|점유자 책임|공작물 책임|소음|수인한도)'),
    ('resale', 'search_resale.json', 20,
     r'(물품대금|전자상거래|청약철회|환불|하자담보|중고|매매대금|계약해제|온라인|인터넷|통신판매)',
     r'(청약철회|물품대금|하자담보|전자상거래|환불|중고|매매대금 반환)'),
    ('housing', 'search_housing.json', 18,
     r'(지역주택조합|안심보장증서|조합가입|분담금|분양계약|분양대금|조합원|주택조합)',
     r'(지역주택조합|안심보장증서|조합원|분담금|분양계약|분양대금)'),
]


def court_bonus(title):
    if '대법원' in title:
        return 3
    if '고등법원' in title or '고법' in title:
        return 1
    return 0


def pick(cat, fname, n, must, bonus):
    rows = json.load(open(os.path.join(RAW, fname), encoding='utf-8'))
    rm, rb = re.compile(must), re.compile(bonus)
    scored = []
    for r in rows:
        if r['seq'] in done:
            continue
        body = (r.get('snippet') or '') + ' ' + r['title']
        if not rm.search(body):
            continue
        if cat == 'medical' and re.search(r'(보험약관|보험자|문신|공인중개|근로자|마약류|약국개설|부가가치세|국가유공자|직장어린이집|대불금)', body):
            continue
        BAN = {
            'insurance': r'(채무자 회생|파산|면책불허가|양수금|구상금등)',
            'neighbor': r'(출판물|소유권이전등기|보험자대위|채권양도|자주점유)',
            'resale': r'(국제물품매매|중화인민|당사자적격|시효중단|법인격|조합원지분)',
        }
        if cat in BAN and re.search(BAN[cat], body):
            continue
        ym2 = re.search(r'\((20\d\d|19\d\d)\.', r['title'])
        if ym2 and int(ym2.group(1)) < 2014:
            continue
        s = 2 * len(rb.findall(body)) + court_bonus(r['title'])
        ym = re.search(r'(20\d\d)\.', r['title'])
        if ym:
            s += max(0, (int(ym.group(1)) - 2018)) * 0.6
        scored.append((s, r))
    scored.sort(key=lambda x: -x[0])
    out = []
    seen = set()
    for s, r in scored:
        if r['seq'] in seen:
            continue
        seen.add(r['seq'])
        out.append({'category': cat, 'seq': r['seq'], 'score': round(s, 1),
                    'title': r['title'], 'snippet': (r.get('snippet') or '')[:110]})
        if len(out) >= n:
            break
    return out


if __name__ == '__main__':
    only = sys.argv[1].split(',') if len(sys.argv) > 1 else None
    for cat, fname, n, must, bonus in PICK:
        if only and cat not in only:
            continue
        rows = pick(cat, fname, n, must, bonus)
        json.dump(rows, open(os.path.join(RAW, 'targets_%s.json' % cat), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('=' * 20, cat, len(rows))
        for r in rows:
            print('  %-12s %s | %s' % (r['score'], r['title'][:60], r['snippet'][:70]))
