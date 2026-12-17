#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
수집한 원문(data/raw/prec_*.json)을 앱이 쓰는 형태로 정제해 data/precedents.json 을 만든다.

- 분야 분류: 사건번호 접두어(가단·가합·나·다 / 도·고단·노 / 구합·두·누 / 므·드단·스) + 사건명·판시사항 키워드
- 결론 배지: 전문의 【주 문】에서 규칙으로 추출 (원문 그대로도 함께 저장)
- 쉬운 3줄 요약: data/curated.json 이 있으면 그 문장을 쓰고, 없으면 원문에서 뽑은 자동 요약을 쓴다.
"""
import json
import os
import re
import glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "data", "precedents.json")

CAT_NAME = {
    "criminal": ("형사", "🚨"),
    "civil": ("민사·돈", "💰"),
    "build": ("공사·계약", "🏗️"),
    "estate": ("부동산·임대차", "🏠"),
    "labor": ("산재·노동", "👷"),
    "traffic": ("교통사고", "🚗"),
    "family": ("가사·이혼·상속", "👪"),
    "medical": ("의료사고", "🏥"),
    "defamation": ("명예훼손·악플", "💬"),
    "insurance": ("보험금 분쟁", "🛡️"),
    "neighbor": ("이웃·누수·층간소음", "💧"),
    "housing": ("지주택·분양", "🏢"),
    "resale": ("중고거래·환불", "🛍️"),
    "admin": ("행정·기타", "🏛️"),
}
ORDER = ["criminal", "civil", "build", "estate", "labor", "traffic", "family",
         "medical", "defamation", "insurance", "neighbor", "housing", "resale", "admin"]
NEW_CATS = {"medical", "defamation", "insurance", "neighbor", "housing", "resale"}

# 사건번호 접두어 → 분야
PFX = {
    "family": ("드단", "드합", "므", "스", "으", "터", "브", "르", "즈", "드", "쥬"),
    "admin": ("구합", "구단", "두", "누"),
    "criminal": ("도", "고단", "고합", "노", "모", "초기", "감고", "재고", "전도",
                 "감노", "재노", "허", "오", "초", "고"),
    "civil": ("가단", "가합", "가소", "나", "다", "카단", "카합", "라", "마", "사",
              "구단", "후", "허", "추", "머"),
}

KW = [
    ("traffic", ["교통사고", "자동차손해", "손해배상(자)", "도주치상", "도주치사",
                 "뺑소니", "무면허운전", "음주운전", "차량", "운전자", "과실비율",
                 "자동차보험", "중상해교통사고", "교통사고처리특례법"]),
    ("labor", ["근로", "임금", "퇴직금", "해고", "산재", "업무상재해", "산업재해",
               "직업병", "최저임금", "노동조합", "산업안전", "근로자", "평균임금",
               "휴업급여", "장해급여", "유족급여", "과로", "근로계약", "연차휴가"]),
    ("build", ["공사", "도급", "하도급", "시공", "건설", "용역", "하자", "지체상금",
               "설비", "공정", "건축", "전기공사", "소방시설", "감리", "철거"]),
    ("estate", ["임대차", "보증금", "전세", "상가건물", "건물인도", "토지인도",
                "소유권이전등기", "매매대금", "분양", "명도", "권리금", "임차",
                "가등기", "주택임대차", "재건축", "입주자", "관리비", "층간소음"]),
    ("family", ["이혼", "재산분할", "양육", "친권", "상속", "유류분", "유언",
                "혼인", "면접교섭", "가족", "배우자", "혼인무효", "성년후견",
                "친생자", "입양"]),
    ("admin", ["처분", "부과", "과징금", "영업정지", "허가취소", "면허", "조세",
               "세금", "국가배상", "정보공개", "개발행위", "행정심판", "징수",
               "취소소송", "관세", "등록취소"]),
    ("criminal", ["사기", "횡령", "배임", "폭행", "상해", "협박", "명예훼손",
                  "모욕", "강간", "추행", "성폭력", "절도", "공갈", "유사수신",
                  "마약", "스토킹", "아동학대", "보이스피싱", "무고", "위증",
                  "뇌물", "알선수재", "사문서", "보험사기", "도박", "방화"]),
]


LABEL_RE = re.compile(r"^\s*【[^】]{1,6}】\s*")


def clean(s):
    s = re.sub(r"\s+", " ", s or "").strip()
    s = LABEL_RE.sub("", s)
    return s


def prefix_of(case_no):
    m = re.match(r"^\s*(\d{2,4})?([가-힣]{1,3})", case_no or "")
    if not m:
        return ""
    return m.group(2) or ""


def classify(case_no, name, *texts):
    p = prefix_of(case_no)
    body = " ".join(texts)

    def hit(text):
        for cat, words in KW:
            for w in words:
                if w in text:
                    return cat
        return None

    hn = hit(name or "")
    hb = hit(body)
    if p in PFX["family"]:
        return "family"
    if p in PFX["admin"]:
        return "admin"
    if p in PFX["criminal"]:
        if any(k in (name or "") for k in ("교통사고처리특례법", "도주치상", "도주치사",
                                            "중상해교통사고", "교통사고처리")):
            return "traffic"
        return "criminal"
    if hn in ("build", "estate", "labor", "traffic", "family"):
        return hn
    GENERIC = ("손해배상(기)", "손해배상", "기타(금전)", "부당이득", "약정금", "구상금",
               "채무부존재확인", "공유물분할", "추심금", "정산금", "청구이의", "매매대금",
               "손해배상(자)", "보증금", "임대료", "건물인도", "토지인도", "공사대금")
    if any(g in (name or "") for g in GENERIC) and hb in ("build", "labor", "traffic", "estate"):
        return hb
    return "civil"


def court_of(header):
    """'[대법원 2026. 10. 1. 선고 2024도19179 판결]' → (법원, 날짜, 종류)"""
    h = header.strip("[] ")
    m = re.match(r"^(.*?)\s*(\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.)\s*(선고|자)?\s*", h)
    court = m.group(1).strip() if m else ""
    date = m.group(2).replace(" ", "") if m else ""
    dm = re.match(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", date)
    if dm:
        date = f"{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}"
    kind = ""
    if re.search(r"판결\s*\]?$", h):
        kind = "판결"
    elif re.search(r"결정\s*\]?$", h):
        kind = "결정"
    if re.search(r"\b자\b", h):
        kind = "결정" if kind != "판결" else kind
    return court, date.rstrip("."), kind


def extract_order(full):
    m = re.search(r"【주\s*문】(.*?)(【이\s*유】|【청구취지|$)", full or "", re.S)
    return clean(m.group(1)) if m else ""


def verdict_of(case_no, cat, order, holding):
    o = order or ""
    crim = pfx_crim(case_no)
    if "무죄" in o:
        return "무죄"
    if crim and re.search(r"(징역|금고|벌금|유죄|형을\s*선고|처한다)", o):
        return "유죄"
    if "각하" in o:
        return "각하"
    if "파기" in o:
        return "파기·환송"
    if "기각" in o and re.search(r"(지급하라|인용|취소한다|이행하라)", o):
        return "일부인용"
    if "기각" in o:
        if "상고" in o:
            return "상고기각"
        if "항소" in o:
            return "항소기각"
        if "청구" in o:
            return "청구기각"
        return "기각"
    if "인용" in o:
        return "인용"
    if re.search(r"(취소한다|지급하라|이행하라|명한다)", o):
        return "인용"
    if crim and re.search(r"(징역|금고|벌금|유죄)", holding or ""):
        return "유죄"
    return "기타"


VGROUP = {
    "유죄": "유죄", "무죄": "무죄",
    "인용": "인용", "일부인용": "인용",
    "청구기각": "기각", "상고기각": "기각", "항소기각": "기각", "기각": "기각",
    "파기·환송": "파기",
    "각하": "각하", "기타": "기타",
}


def pfx_crim(case_no):
    p = prefix_of(case_no)
    return p in ("도", "고단", "고합", "노", "모", "초", "초기", "감고", "재고", "전도", "감노", "재노", "오")


def first_sentence(text, limit=90):
    t = clean(text)
    t = re.sub(r"^[\[【]?\d+[\]】]?\s*", "", t)          # [1] 같은 번호
    t = re.sub(r"^[-·•]\s*", "", t)
    if not t:
        return ""
    m = re.match(r"(.{20,%d}?[.。])\s" % limit, t)
    if m:
        return m.group(1).strip()
    cut = t[:limit]
    if len(t) > limit:
        cut = cut.rsplit(" ", 1)[0] + "…"
    return cut


def catnm_of(cat):
    return CAT_NAME.get(cat, ("기타", ""))[0]


def key_point_of(issues):
    t = clean(issues)
    t = re.sub(r"^【판시사항】", "", t).strip()
    first = re.split(r"\s/\s|\s\[\d+\]|【|(?<=\?)\s(?=[가-힣])", t)[0]
    first = re.sub(r"^[\[【]?\d+[\]】]?\s*", "", first)
    first = clean(first)
    if len(first) > 110:
        first = first[:110].rsplit(" ", 1)[0] + "…"
    return first


FORM_Q = {
    "criminal": "고소장",
    "civil": "지급명령신청서",
    "build": "공사도급계약서",
    "estate": "임대차계약서",
    "labor": "퇴직금청구서",
    "traffic": "교통사고합의서",
    "family": "이혼소장",
    "medical": "진료기록",
    "defamation": "고소장",
    "insurance": "보험금 청구서",
    "neighbor": "손해배상 청구서",
    "housing": "분담금 반환 청구서",
    "resale": "물품대금 청구서",
    "admin": "행정심판청구서",
}
FORM_Q2 = [
    ("보이스피싱", "전자금융거래 사기 피해 신고서"), ("사기", "고소장"),
    ("횡령", "고소장"), ("배임", "고소장"), ("폭행", "고소장"), ("상해", "고소장"),
    ("명예훼손", "고소장"), ("모욕", "고소장"), ("음주운전", "반성문"),
    ("임금", "임금체불 진정서"), ("퇴직금", "퇴직금청구서"), ("해고", "부당해고 구제신청서"),
    ("산재", "산업재해보험 청구서"), ("업무상재해", "산업재해보험 청구서"),
    ("공사대금", "공사대금 청구서"), ("하도급", "하도급대금 지급명령 신청서"),
    ("하자", "하자보수 청구서"), ("지체상금", "지체상금 청구서"),
    ("임대차", "임대차계약서"), ("보증금", "임대차보증금 반환 청구서"),
    ("전세", "전세계약서"), ("건물인도", "건물명도 청구서"), ("권리금", "권리금 회수 청구서"),
    ("이혼", "이혼소장"), ("재산분할", "재산분할 청구서"), ("양육비", "양육비 청구서"),
    ("유류분", "유류분 반환 청구서"), ("상속", "상속재산분할 협의서"),
    ("교통사고", "교통사고 사실확인원"), ("손해배상", "손해배상 청구서"),
    ("영업정지", "행정심판청구서"), ("과징금", "행정심판청구서"), ("세금", "이의신청서"),
    ("조세", "이의신청서"), ("국가배상", "국가배상 청구서"),
]


def form_q(cat, name):
    if cat == 'medical':          # 의료사고는 진료기록이 먼저
        return FORM_Q['medical']
    for kw, q in FORM_Q2:
        if kw in (name or ""):
            return q
    return FORM_Q.get(cat, "고소장")


EVIDENCE = {
    "criminal": ["진단서·상해 사진", "카카오톡·문자 대화 내역", "목격자 진술·연락처", "수사기관 접수·사건번호"],
    "civil": ["차용증·계약서 원본", "계좌이체 내역(거래명세)", "독촉 문자·내용증명", "보증인·증인 연락처"],
    "build": ["도급계약서·변경 합의서", "기성고 확인서·검수 조서", "현장 사진·시공 전후 기록", "하자 통지·보수 요구 문서"],
    "estate": ["임대차계약서·등기사항전부증명서", "보증금 이체 내역", "내용증명·해지 통지서", "전입세대·확정일자 확인"],
    "labor": ["근로계약서·급여명세서", "출퇴근·업무 지시 기록", "재해 경위서·진단서", "동료 진술·산재 신청서"],
    "traffic": ["교통사고 사실확인원", "블랙박스·CCTV 영상", "진단서·치료비 영수증", "보험사 접수번호·과실비율 심의"],
    "family": ["혼인관계증명서·가족관계증명서", "재산 목록·계좌 내역", "양육·교섭 관련 기록", "상담·폭력 신고 기록"],
    "medical": ["진료기록부 사본(초진·경과·간호기록)", "수술·시술 동의서", "CT·MRI 등 영상 CD",
                "진료비 세부내역서", "의료분쟁조정중재원 감정 안내"],
    "defamation": ["문제된 게시글·댓글 캡처(주소·작성 시각)", "카카오톡·문자 원본(삭제 금지)",
                   "조회수·공유 등 전파 범위 자료", "삭제·반박 요청 내역", "정신과 진료·상담 기록(위자료)"],
    "insurance": ["보험증권·약관 원본", "보험사 청구 접수번호·진행 내역", "진단서·입퇴원 확인서",
                  "보험사 부지급(거절) 통지서", "보험설계사 설명·상담 기록"],
    "neighbor": ["누수·소음 사진과 발생 일시 기록", "관리사무소·입주자대표 회의 기록", "수리 견적서·영수증",
                 "층간소음 측정 앱 기록", "반려견 목줄·입마개 등 관리 자료"],
    "housing": ["조합가입계약서·안심보장증서", "분담금 납입 영수증·계좌이체 내역", "모집 홍보물·설명회 자료",
                "조합총회 결의서·통지문", "분양계약서·해제 통보 내용증명"],
    "resale": ["판매글·거래 대화 캡처", "입금·송금 내역(계좌이체)", "물품·하자 부위 사진",
               "반품·환불 요구 내역", "택배 송장·수령 확인"],
    "admin": ["처분서 원본·송달 확인", "처분 사유 설명서", "행정심판·이의신청 접수증", "관련 고시·조례 사본"],
}


PARTY = {"甲": "의뢰인", "乙": "상대방", "丙": "제3자", "丁": "그 사람"}
SIT_DELIM = re.compile(
    r"(한\s*사안이다|한\s*사안에서|는\s*사안이다|사안에서|사안이다|한\s*사례|사례이다|사례|사건에서|사건이다|문제\s*된\s*사안)")
MODIFIER_END = re.compile(r"(한|된|난|간|온|든|린|긴|친|본|준|쳐|겨|서|고|며)$")


CASE_TPL = [
    (r"손해배상\(의\)|의료법위반|업무상과실치[상사]", "병원에서 치료나 수술을 받다가 상태가 나빠져 다투고 있어요"),
    (r"손해배상\(자\)|교통사고", "교통사고 때문에 다쳐서 보상을 두고 다투고 있어요"),
    (r"명예훼손|모욕", "욕설이나 허위 사실이 퍼져서 명예가 상해서 다투고 있어요"),
    (r"보험금|보험", "보험금을 청구했는데 보험사가 안 준다고 해서 다투고 있어요"),
    (r"지역주택조합|분담금|분양", "조합에 넣은 분담금이나 분양 계약을 두고 다투고 있어요"),
    (r"임대차|보증금|건물인도|명도", "집이나 상가를 빌렸다가 보증금·명도를 두고 다투고 있어요"),
    (r"물품대금|매매대금|청약철회|환불", "물건을 사고팔면서 대금이나 환불을 두고 다투고 있어요"),
    (r"공사대금|공사|하자|지체상금", "공사를 하고도 대금이나 하자를 두고 다투고 있어요"),
    (r"임금|퇴직금|해고|산재|업무상재해", "일하다가 임금이나 다친 것 때문에 다투고 있어요"),
    (r"누수|층간소음|소음|반려견|공작물", "이웃과 새는 물·소음·반려견 문제로 다투고 있어요"),
    (r"협박|공갈|강요", "상대방이 협박하고 돈을 요구해서 다투고 있어요"),
    (r"사칭|피싱|전기통신금융사기", "기관을 사칭한 사람에게 돈을 뜯겨서 다투고 있어요"),
    (r"이혼|재산분할|양육|친권|상속|유류분", "이혼이나 상속 재산을 두고 가족끼리 다투고 있어요"),
    (r"취소$|취소등|처분", "관공서 처분이 부당하다며 소송을 냈어요"),
    (r"위반|고발|기소", "형사처벌을 받을 일인지를 두고 다투고 있어요"),
    (r"청구|반환|부당이득|약정금|대여금|구상금", "돈을 돌려달라며 법정 다툼을 하고 있어요"),
]


def looks_like_story(c):
    if not c or len(c) < 18:
        return False
    if re.search(r"여부\(|\[\d\]|의 의미|판단하는 기준|판단 기준|구성요건", c):
        return False
    if not re.search(r"[甲乙丙丁]|원고|피고인|회사|근로자|환자|조합원|임차인|세입자|의뢰인|상대방", c):
        return False
    return len(c) >= 24


def tpl_of(name):
    for pat, txt in CASE_TPL:
        if re.search(pat, name or ""):
            return txt
    return "당사자끼리 다투다가 재판까지 간 사건이에요"


def situation_src(issues, holding, name=""):
    """판결문에서 '무슨 일이 있었는지'(사안) 부분만 뽑아낸다.

    판시사항은 '~의 의미 / ~인지 여부' 같은 법리 질문인 경우가 많아, 두 후보 중
    당사자(甲·乙·원고·피고인)가 등장하는 이야기 쪽을 고른다."""
    cands = []
    for text in (issues, holding):
        t = clean(text or '')
        t = re.sub(r"^\[?\d+\]?\s*", "", t)
        t = re.sub(r"^\[?\d+\]\s*", "", t)
        m = SIT_DELIM.search(t)
        if m and m.start() > 24:
            cands.append(t[:m.start()].strip(' ,·“”\'"'))
    if not cands:
        t = clean(issues or holding or '')
        t = re.sub(r"^\[?\d+\]\s*", "", t)
        t = re.sub(r"\s+", " ", t)
        return t[:160] if looks_like_story(t[:200]) else tpl_of(name)

    def score(c):
        v = len(c) * 0.05
        if re.search(r"[甲乙丙丁]", c):
            v += 3
        if re.search(r"(원고|피고인|회사|근로자|환자|조합원|세입자|임차인)", c):
            v += 1
        if re.search(r"(여부\(|의 의미|기준$|판단하는|\[\d\])", c):
            v -= 2
        return v

    best = max(cands, key=score)
    # 마지막 문장(실제 사연)이 이야기 형태면 그걸 쓴다
    parts = [p for p in re.split(r"(?<=다\.)\s+", best) if p.strip()]
    for p in reversed(parts[-2:]):
        if looks_like_story(p):
            return p.strip()
    if looks_like_story(best):
        return best
    return tpl_of(name)


def situation_of(cat, issues, holding, name=""):
    """만화 상단 말풍선 — 어려운 법률 문장이 아니라 상황 이야기."""
    s = situation_src(issues, holding, name)
    for k, v in PARTY.items():
        s = s.replace(k, '피해자' if (cat == 'criminal' and k == '甲') else v)
    s = re.sub(r'\s+', ' ', s).strip(' ,·')
    s = re.sub(r'(이라는|라는)\s*사실이?\s*문제', ' 문제', s)
    if len(s) > 46:
        cut = max(s.rfind(',', 0, 46), s.rfind('·', 0, 46))
        if cut < 20:
            cut = s.rfind(' ', 0, 46)
        s = s[:cut] if cut >= 20 else s[:46]
        s = s.rstrip(' ,·')
        return s + '…'
    if MODIFIER_END.search(s):
        return s + ' 일이 있었어요'
    s = re.sub(r'(입니다|습니다|합니다)\.?$', '어요', s)
    s = re.sub(r'(였다|이었다|했다|였다)\.?$', '였어요', s)
    if not re.search(r'(요|다)\.?$', s):
        s += ' 일이 있었어요'
    return s


def money_str(order):
    m = re.search(r'(\d{1,3}(?:,\d{3})+|\d+)\s*원', order or '')
    if not m:
        return ''
    n = int(m.group(1).replace(',', ''))
    if n >= 100000000:
        return ('%g억원' % round(n / 100000000, 1)) if n % 100000000 else '%d억원' % (n // 100000000)
    if n >= 10000:
        return '%s만원' % (('%g' % round(n / 10000, 1)).rstrip('0').rstrip('.'))
    return '{:,}원'.format(n)


def plain_verdict(verdict, order, cat):
    """만화 하단 말풍선 — 주문 대신 쉬운 결론."""
    o = order or ''
    fine = re.search(r'벌금\s*([\d,]+)\s*원', o)
    jail = re.search(r'(징역|금고)\s*([^\s,]{1,8})', o)
    money = money_str(o)
    if verdict == '유죄':
        tail = ''
        if jail:
            tail = '징역 %s' % jail.group(2)
        elif fine:
            tail = '벌금 %s원' % fine.group(1)
        return '법원 결론: 유죄! 처벌을 피하지 못했어요' + (' · ' + tail if tail else '')
    if verdict == '무죄':
        return '법원 결론: 무죄! 범죄가 증명되지 않았어요'
    if verdict in ('인용', '일부인용'):
        head = '법원 결론: 일부만 인정됐어요' if verdict == '일부인용' else '법원 결론: 이긴 쪽 손을 들어줬어요'
        return head + (' · %s 배상' % money if money else '')
    if verdict in ('파기·환송', '파기'):
        return '법원 결론: 원심 판단을 뒤집고 다시 따져보게 했어요'
    if verdict in ('상고기각', '항소기각', '청구기각', '기각'):
        return '법원 결론: 청구가 받아들여지지 않았어요'
    if verdict == '각하':
        return '법원 결론: 소송 요건이 안 맞아 문을 닫았어요'
    return '법원 결론: %s' % verdict


def summary_of(cat, name, court, date, kind, kp, verdict, order_short, issues, holding):
    """쉬운 3줄 요약 — ①무슨 일 ②쟁점 ③결과"""
    s = situation_src(issues, holding, name)
    for k, v in PARTY.items():
        s = s.replace(k, '피해자' if (cat == 'criminal' and k == '甲') else v)
    s = re.sub(r'\s+', ' ', s).strip(' ,·')
    if len(s) > 118:
        cut = s.rfind(',', 0, 118)
        s = (s[:cut] if cut > 40 else s[:118]).rstrip(' ,·') + '…'
    if MODIFIER_END.search(s):
        s = s + ' 사안입니다.'
    elif not re.search(r'(다|요|…)$', s):
        s = s + ' 사안입니다.'
    line1 = s if s else f"{name} 사건입니다."
    line2 = f"법원이 따진 것은 {kp}" if kp else f"{CAT_NAME[cat][0]} 사건의 쟁점입니다."
    line3 = (f"결과는 {verdict}입니다. {order_short}" if order_short else f"결과는 {verdict}입니다.")
    return [line1, line2, line3]


def comic_of(cat, key_point, holding, verdict, order="", issues="", name=""):
    """만화 말풍선은 판결문이 아니라 '상황'과 '쉬운 결론'으로 만든다."""
    return situation_of(cat, issues, holding, name), plain_verdict(verdict, order, cat)


def load_curated():
    p = os.path.join(ROOT, "data", "curated.json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    return {}


def main():
    curated = load_curated()
    featured = curated.pop("__featured__", []) if isinstance(curated, dict) else []
    items = []
    rich = []
    for path in sorted(glob.glob(os.path.join(RAW, "prec_*.json"))):
        r = json.load(open(path, encoding="utf-8"))
        case_no = clean(r.get("case_no"))
        name = clean(r.get("case_name"))
        name = re.sub(r"\[[^\]]*\]$", "", name).strip()
        issues = clean(r.get("issues"))
        holding = clean(r.get("holding"))
        if holding.startswith("【"):
            holding = LABEL_RE.sub("", holding)
        given = r.get("category")
        if given == "skip":
            continue
        newset = given in NEW_CATS or given == "criminal2"
        if len(holding) < 120 and not (newset and len(issues) >= 120):
            continue      # 새 분야는 판결요지가 없으면 판시사항·주문만으로도 싣는다
        cat = "criminal" if given == "criminal2" else (given if given in NEW_CATS else classify(case_no, name, issues[:600]))
        court, date, kind = court_of(r.get("header") or "")
        if not court:
            court = "법원"
        order = extract_order(r.get("full"))
        verdict = verdict_of(case_no, cat, order, holding)
        kp = key_point_of(issues) or first_sentence(holding, 100)
        cid = r["seq"]
        cur = curated.get(cid) or {}
        order_short = order.split("다.")[0] + "다." if "다." in order else order
        order_short = clean(order_short)[:150]
        auto = summary_of(cat, name, court, date, kind, kp, verdict, order_short, issues, holding)
        summary = cur.get("summary") or auto
        a, b = comic_of(cat, kp, holding, verdict, order, issues, name)
        kw = clean((name or "") + " " + kp + " " + issues[:400] + " " + holding[:400])
        light = {
            "id": cid,
            "cat": cat,
            "catnm": CAT_NAME[cat][0],
            "name": name,
            "court": court,
            "date": date,
            "kind": kind or "판결",
            "case_no": case_no,
            "verdict": verdict,
            "vgroup": VGROUP.get(verdict, "기타"),
            "key_point": kp,
            "summary": summary,
            "form_q": cur.get("form_q") or form_q(cat, name),
            "evidence": EVIDENCE.get(cat, []),
            "comic_a": cur.get("comic_a") or a,
            "comic_b": cur.get("comic_b") or b,
            "src": f"https://www.law.go.kr/LSW/precInfoP.do?precSeq={cid}&viewCls=precInfoP",
            "kw": kw[:900],
            "o": order_short,
            "feat": (featured.index(cid) + 1) if cid in featured else 0,
        }
        full = {
            "id": cid,
            "order": order[:1200],
            "issues": issues[:6000],
            "holding": holding[:7000],
        }
        rich.append(full)
        items.append(light)
    # 중복(사건번호+사건명) 정리
    seen, out = set(), []
    for it in items:
        k = (it["case_no"], it["name"])
        if k in seen:
            continue
        seen.add(k)
        out.append(it)
    out.sort(key=lambda x: x["date"], reverse=True)
    keep = {it["id"] for it in out}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              separators=(",", ":"))
    pdir = os.path.join(ROOT, "data", "p")
    os.makedirs(pdir, exist_ok=True)
    for f in rich:
        if f["id"] not in keep:
            continue
        json.dump(f, open(os.path.join(pdir, f["id"] + ".json"), "w", encoding="utf-8"),
                  ensure_ascii=False, separators=(",", ":"))
    meta = {
        "total": len(out),
        "updated": max((it["date"] for it in out), default=""),
        "built": "2026-12-17",
        "cats": {c: sum(1 for it in out if it["cat"] == c) for c in ORDER},
        "source": "국가법령정보센터(law.go.kr) 공개 판례",
    }
    json.dump(meta, open(os.path.join(ROOT, "data", "meta.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    print("detail files", len(os.listdir(pdir)))
    cnt = {}
    for it in out:
        cnt[it["cat"]] = cnt.get(it["cat"], 0) + 1
    print("total", len(out), cnt)
    v = {}
    for it in out:
        v[it["verdict"]] = v.get(it["verdict"], 0) + 1
    print("verdicts", v)
    print("size", os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    main()
