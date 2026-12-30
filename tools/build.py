#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
수집한 원문(data/raw/prec_*.json)을 앱이 쓰는 형태로 정제해
가벼운 목록·검색 인덱스(data/index.json)와 판례별 원문 조각(data/chunks/<id>.json)을 만든다.

- 분야 분류: 사건번호 접두어(가단·가합·나·다 / 도·고단·노 / 구합·두·누 / 므·드단·스) + 사건명·판시사항 키워드
- 결론 배지: 전문의 【주 문】에서 규칙으로 추출 (원문 그대로도 함께 저장)
- 쉬운 3줄 요약: data/curated.json 이 있으면 그 문장을 쓰고, 없으면 원문에서 뽑은 자동 요약을 쓴다.
"""
import json
import os
import re
import sys
import glob
import time
import html as _html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "data", "index.json")          # 가벼운 목록·검색 인덱스
CHUNKS = os.path.join(ROOT, "data", "chunks")          # 판례별 원문 조각 (상세 모달에서만 받음)

# 인덱스 한 행의 열 순서 — 앱(app.js)의 COLS 와 반드시 같아야 한다
COLS = ["id", "cat", "name", "court", "date", "case_no", "verdict", "form", "snip", "tags"]
SNIP_MAX = 48       # 카드에 보이는 두 줄 (한글 48자 ≈ 150바이트)

# ── 검색 꼬리표(tags) 사전 ───────────────────────────────
# 판례 본문에 실제로 들어 있는 '생활 낱말'을 골라 번호로만 저장한다.
# (이름·카드 인덱스에 이미 보이는 말과 달리, 층간소음·전세사기처럼 본문에만 있는 말을 잡아낸다)
LIFE_TERMS = [
    "전세사기", "깡통전세", "전세보증금", "임대차보증금", "권리금", "층간소음", "층간흡연",
    "누수", "곰팡이", "결로", "반려견", "개물림", "맹견", "소음", "악취", "담배연기",
    "주차", "옹벽", "낙하물", "산재", "업무상재해", "과로사", "퇴직금", "임금체불",
    "최저임금", "부당해고", "직장내괴롭힘", "보이스피싱", "전기통신금융사기", "스토킹",
    "데이트폭력", "가정폭력", "몰카", "불법촬영", "악플", "모욕", "명예훼손", "유튜버",
    "유튜브", "인터넷방송", "댓글", "카페글", "리뷰", "별점", "중고거래", "당근",
    "중고나라", "번개장터", "청약철회", "환불", "반품", "택배", "쇼핑몰", "오픈마켓",
    "공사대금", "하도급", "도급", "하자보수", "지체상금", "기성고", "설계변경",
    "추가공사", "에어컨", "환기", "태양광", "보험금", "고지의무", "면책", "실손",
    "해지환급금", "보험설계사", "지역주택조합", "분담금", "안심보장증서", "분양대금",
    "입주지연", "의료사고", "설명의무", "오진", "수술", "마취", "분만", "투약",
    "진료기록", "교통사고", "과실비율", "음주운전", "뺑소니", "도주", "무면허",
    "후미추돌", "신호위반", "횡단보도", "어린이보호구역", "이혼", "재산분할", "양육비",
    "친권", "면접교섭", "위자료", "상속", "유류분", "유언", "한정승인", "상속포기",
    "사기", "횡령", "배임", "폭행", "상해", "협박", "공갈", "절도", "강요",
    "주거침입", "재물손괴", "무고", "위증", "마약", "도박", "성희롱", "성폭력",
    "대여금", "차용금", "차용증", "약정금", "구상금", "부당이득", "보증금", "투자금",
    "동업", "정산금", "내용증명", "지급명령", "소멸시효", "상계", "영업정지", "과징금",
    "부과처분", "정보공개", "국가배상", "손실보상", "토지수용", "면허취소", "세금",
    "종합소득세", "양도소득세", "건강보험료", "국민연금", "산업안전", "중대재해",
    "종합부동산세", "재산세", "취득세", "상속세", "증여세", "부가가치세", "법인세", "관세", "조세심판",
    "담합", "과징금", "하도급", "가맹", "표시광고", "불공정거래", "약관", "시정명령",
    "개인정보", "개인정보유출", "분쟁조정", "계약갱신", "원상복구", "수선의무",
]
_GLOBAL = ["사기", "폭행", "계약", "손해배상", "합의", "고소", "경찰", "검사", "법원",
           "원고", "피고", "취소", "무효", "인정", "위법", "과실", "책임", "청구"]

def load_vocab():
    """수집기·확장기의 검색어까지 모아 검색 꼬리표 사전을 만든다."""
    words = []
    def add(ws):
        for w in ws:
            w = str(w).strip()
            if 2 <= len(w) <= 12 and "(" not in w and "/" not in w and " " not in w:
                words.append(w)
    for _cat, ws in KW:
        add(ws)
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import expand as _ex
        for ws in _ex.EXTRA.values():
            add(ws)
        for ws in _ex.DEEP.values():
            add(ws)
        import fetch_prec as _fp
        for _c, _n, qs in _fp.PLAN:
            add(qs)
    except Exception as e:  # noqa: BLE001
        print("  ! 검색어 사전 일부를 못 읽음", e)
    add(LIFE_TERMS)
    seen, out = set(), []
    for w in words:
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out


def tag_text(text, vocab, pairs):
    """본문에 들어 있는 꼬리표 번호 → [4, 17, 88]"""
    return [i for i, w in pairs if w in text]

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
SPECIFIC = {"build", "estate", "labor", "traffic", "family", "medical", "defamation",
            "insurance", "neighbor", "housing", "resale"}
CAT_HINT = {
    "build": re.compile(r"공사|도급|하도급|하자|지체상금|시공|기성|설비|건설"),
    "estate": re.compile(r"임대차|보증금|전세|건물인도|명도|권리금|월세|상가건물|소유권이전등기|임차"),
    "labor": re.compile(r"해고|임금|퇴직금|근로|산재|업무상재해|요양|장해|괴롭힘|최저임금|근로자"),
    "traffic": re.compile(r"교통사고|자동차|운전|음주|도주|과실"),
    "family": re.compile(r"이혼|재산분할|양육|친권|상속|유류분|면접교섭|혼인|가사"),
    "medical": re.compile(r"의료|진료|수술|마취|병원|의사|설명의무|오진|분만|투약|감염|요양병원"),
    "defamation": re.compile(r"명예훼손|모욕|비방|악플|게시글|댓글|정보통신망|유튜브|방송"),
    "insurance": re.compile(r"보험"),
    "neighbor": re.compile(r"누수|물이\s*새|층간|소음|반려견|개가\s*물|공작물|악취|담배|주차|화재|이웃"),
    "housing": re.compile(r"지역주택조합|지주택|분담금|분양|조합원|안심보장증서|입주"),
    "resale": re.compile(r"중고|물품대금|청약철회|환불|반품|전자상거래|매매대금|쇼핑몰|택배"),
}
ALLOW_AUTO = {
    "build": {"civil", "criminal"},
    "estate": {"civil", "criminal"},
    "labor": {"civil", "admin"},
    "traffic": {"criminal", "civil"},
    "family": {"civil"},
    "medical": {"civil", "criminal"},
    "defamation": {"criminal", "civil"},
    "insurance": {"civil", "criminal"},
    "neighbor": {"civil", "criminal", "build", "estate"},
    "housing": {"civil", "build", "estate"},
    "resale": {"civil", "criminal"},
}
GENERIC_CATS = {"civil", "admin", "criminal"}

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


def classify_why(case_no, name, *texts):
    """(분야, 사건명에서 바로 판단했는지) — 사건명이 일반적이면 본문 키워드에 끌려가지 않게."""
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
    if re.search(r"산재|업무상재해|요양급여|장해급여|유족급여|휴업급여|평균임금|근로복지공단", (name or "") + body[:400]):
        return "labor", False
    if p in PFX["family"]:
        return "family", False
    if p in PFX["admin"]:
        return "admin", False
    if p in PFX["criminal"]:
        if any(k in (name or "") for k in ("교통사고처리특례법", "도주치상", "도주치사",
                                            "중상해교통사고", "교통사고처리")):
            return "traffic", False
        return "criminal", False
    if hn:
        return hn, True
    GENERIC = ("손해배상(기)", "손해배상", "기타(금전)", "부당이득", "약정금", "구상금",
               "채무부존재확인", "공유물분할", "추심금", "정산금", "청구이의", "매매대금",
               "손해배상(자)", "보증금", "임대료", "건물인도", "토지인도", "공사대금")
    if any(g in (name or "") for g in GENERIC) and hb in ("build", "labor", "traffic", "estate"):
        return hb, False
    return "civil", False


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
    if re.search(r"산재|업무상재해|요양급여|장해급여|유족급여|휴업급여|평균임금|근로복지공단", (name or "") + body[:400]):
        return "labor", False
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


def verdict_of(case_no, cat, order, holding, crim_fn=None):
    o = order or ""
    crim = (crim_fn or pfx_crim)(case_no)
    head = re.split(r"\d+\.\s", o)[0] if o else ""
    # 일부 무죄(이유무죄)가 섞여 있어도 형이 선고되면 유죄가 결론
    if crim and re.search(r"(징역|금고|벌금|유죄|형을\s*선고|처한다)", o):
        if re.search(r"무죄", o) and not re.search(r"(징역|금고|벌금|처한다)", head):
            return "무죄"
        return "유죄"
    if "무죄" in o:
        return "무죄"
    if "각하" in o:
        return "각하"
    if re.search(r"환송", o) and re.search(r"(취소|파기)", o):
        return "파기·환송"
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


# ── 하급심(1·2심) 판례 분류 — 기존 규칙에 없는 사건번호 접두어를 보탠다 ──
LOW_FAMILY_PFX = {"드단", "드합", "드", "므", "스", "으", "터", "브", "르", "즈", "즈기",
                  "즈합", "즈단", "느", "느단", "느합", "재드단", "재르", "쥬"}
LOW_CRIM_PFX = {"도", "고단", "고합", "고정", "노", "모", "초", "초기", "감고", "재고", "감노",
                "재노", "허", "오", "고", "재고합", "형공", "형상", "형재", "전도"}
LOW_ADMIN_PFX = {"구합", "구단", "두", "누", "행", "구"}


def pfx_crim_low(case_no):
    """하급심 형사 사건번호 — 기존 pfx_crim 에 1심 고정·재고합·옛 형사 부호를 더한다."""
    return prefix_of(case_no) in LOW_CRIM_PFX


def classify_low(court, case_no, name, *texts):
    """하급심 판례 분야 — 법원·사건번호 접두어를 먼저 보고, 나머지는 기존 규칙."""
    if court and "가정법원" in court:
        return "family"
    if court == "특허법원":
        return "civil"
    p = prefix_of(case_no)
    if p in LOW_FAMILY_PFX:
        return "family"
    if p in LOW_CRIM_PFX:
        if any(k in (name or "") for k in ("교통사고처리특례법", "도주치상", "도주치사",
                                            "중상해교통사고", "교통사고처리")):
            return "traffic"
        return "criminal"
    if p in LOW_ADMIN_PFX:
        return "admin"
    cat, _by = classify_why(case_no, name, *texts)
    return cat


def low_reason(full):
    """하급심 전문에서 【이유】 원문을 꺼낸다 (판시사항·판결요지가 없는 하급심 다수)."""
    t = full or ""
    m = re.search(r"【\s*이\s*유\s*】(.*)", t, re.S)
    if m:
        x = m.group(1)
        x = re.split(r"【\s*(?:증\s*거|첨\s*부|관련\s*법령|별\s*지)\s*】", x)[0]
        return clean(x)
    return ""


LOW_HEAD = re.compile(r"(요\s*지|기초\s*사실|처분의?\s*경위|범죄\s*사실|공소\s*사실|인정\s*사실|사실\s*관계|"
                      r"청구\s*취지|원심\s*판결|제1심\s*판결|이\s*법원의?\s*판단|항소\s*이유|"
                      r"소송\s*경과|당사자의?\s*주장)")


def low_kp(text, cat=""):
    """하급심 전문에서 핵심 쟁점 한 문장 — 머리말·법조문 인용·절차 문장은 건너뛰고 고른다."""
    for s in _sents(text, 2600):
        x = re.sub(r"^\s*(?:\d+\.\s*|[가-하]\.\s*|\(\d+\)\s*|[-•※]\s*)", "", s).strip(" ,·")
        x = re.sub(r"^(?:다만|그런데|그러나|한편|또한|결론|이에)\s*,?\s*", "", x)
        if len(x) < 30 or len(x) > 260:
            continue
        if LOW_HEAD.search(x) and len(x) < 90:
            continue
        if re.match(r"^(?:그렇다면|따라서|그러므로|결국)", x):
            continue
        if "이하" in x and "한다" in x:
            continue
        if re.search(r"(제\s*\d+\s*조|민사소송법|형사소송법|그대로\s*인용|설시할\s*이유|기재와\s*같)", x):
            continue
        if x.endswith(("요지", "사실", "경위", "관계", "취지")):
            continue
        return tidy(plain_party(x, cat), 108)
    return ""


def verdict_low_post(v, o):
    """하급심 주문에서 기존 규칙이 놓친 인용(무효확인·철거·인도·반환 등)을 보정한다."""
    if v != "기타":
        return v
    if re.search(r"(무효임을\s*확인한다|무효로\s*한다|존재하지\s*아니함을\s*확인한다|"
                 r"인도하라|철거하라|반환하라|상환하라|허가한다|승인한다)", o or ""):
        return "인용"
    return v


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


PARTY = {"甲": "A", "乙": "B", "丙": "C", "丁": "D"}
JOSA = (("이", "가"), ("은", "는"), ("을", "를"), ("과", "와"), ("으로", "로"),
        ("에게", "에게"), ("에서", "에서"), ("의", "의"), ("도", "도"), ("만", "만"))


def plain_party(s, cat=""):
    """판결문의 甲·乙·丙·丁을 만화에서 읽기 쉬운 A·B·C·D로 바꾸고 조사를 맞춘다."""
    s = s or ""
    for k, v in PARTY.items():
        for j, r in JOSA:
            s = s.replace(k + j, v + r)
        s = s.replace(k, v)
    return s


def tidy(s, limit=120):
    """괄호 안 부연·법령 인용을 떼고 문장이 자연스러운 곳에서 자른다."""
    s = re.sub(r"\s+", " ", s or "").strip(" ,·")
    s = re.sub(r"\s*\([^)]{0,90}\)", "", s)     # (contract de mariage) 같은 부연
    s = re.sub(r"\s*\[[^\]]{0,60}\]", "", s)
    s = re.sub(r"\s+", " ", s).strip(" ,·")
    if len(s) <= limit:
        return s
    cut = max(s.rfind(",", 0, limit), s.rfind("다.", 0, limit), s.rfind("며", 0, limit),
              s.rfind("고", 0, limit), s.rfind(" ", 0, limit))
    if cut < limit * 0.5:
        cut = limit
    return s[:cut].rstrip(" ,·며고") + "…"
SIT_DELIM = re.compile(
    r"(한\s*사안이다|한\s*사안에서|는\s*사안이다|사안에서|사안이다|한\s*사례|사례이다|사례|사건에서|사건이다|문제\s*된\s*사안)")
MODIFIER_END = re.compile(r"(한|된|난|간|온|든|린|긴|친|본|준|쳐|겨|서|고|며)$")


TPL = {
    "criminal": [
        ("업무상과실치상", "상대의 부주의로 다쳐서 과실을 다투고 있어요"),
        ("업무상과실치사", "상대의 부주의로 사람이 숨져서 다투고 있어요"),
        ("변호사법", "변호사 자격 없이 법률 일을 해 준 일로 다투고 있어요"),
        ("공무상비밀누설|군기누설|직권남용|권리행사방해", "공무원이 직무상 알게 된 비밀이나 권한을 남용한 일로 다투고 있어요"),
        ("범죄수익은닉", "범죄로 번 돈을 숨긴 일로 다투고 있어요"),
        ("약사법|의약품", "약을 잘못 만들거나 판 일로 다투고 있어요"),
        ("자동차관리법|자동차불법사용", "자동차 등록·사용 규정을 어긴 일로 다투고 있어요"),
        ("전자장치부착|보호관찰", "전자발찌 부착 등 보호처분을 두고 다투고 있어요"),
        ("총포|도검|화약", "총포·칼 같은 위험한 물건을 다룬 일로 다투고 있어요"),
        ("결혼중개", "결혼중개업의 부실한 소개로 다투고 있어요"),
        ("가축분뇨|사료관리", "축산 관련 규정 위반으로 다투고 있어요"),
        (r"전기통신금융사기|보이스피싱|피싱|기관사칭|공무원자격사칭", "기관을 사칭한 사람에게 속아 돈을 송금해서 다투고 있어요"),
        (r"유사수신|자본시장|금융투자|투자사기|리딩방", "원금 보장·고수익을 내세운 투자에 돈을 넣었다가 못 받아서 다투고 있어요"),
        (r"특정경제범죄.*사기|특경법.*사기", "큰돈을 속여 빼앗긴 사기 사건으로 다투고 있어요"),
        (r"사기미수", "돈을 뜯어내려다 미수에 그친 사기 사건으로 다투고 있어요"),
        (r"컴퓨터등사용사기|전자금융거래법", "남의 계좌·정보를 이용해 돈을 빼간 일로 다투고 있어요"),
        (r"사기", "상대를 속여 돈이나 물건을 가로챈 사기 사건으로 다투고 있어요"),
        (r"특정경제범죄.*횡령|업무상횡령|횡령", "맡긴 회사 돈이나 남의 재산을 빼내 쓴 횡령 사건으로 다투고 있어요"),
        (r"특정경제범죄.*배임|업무상배임|배임", "회사에 손해를 끼친 배임 사건으로 다투고 있어요"),
        (r"배임수증재|뇌물|알선수재|부정청탁", "직무와 관련해 금품을 주고받은 일로 다투고 있어요"),
        (r"강도", "협박해서 재물을 빼앗은 강도 사건으로 다투고 있어요"),
        (r"준강간|강간|강제추행|성폭력|성희롱", "성적인 침해를 당했다는 사건으로 다투고 있어요"),
        (r"카메라등이용촬영|불법촬영|몰카", "허락 없이 촬영한 영상·사진 때문에 다투고 있어요"),
        (r"통신매체이용음란|성적목적", "성적인 메시지·영상으로 괴롭힘을 당했다며 다투고 있어요"),
        (r"스토킹", "지속적으로 따라다니고 연락하는 스토킹 때문에 다투고 있어요"),
        (r"가정폭력", "가족 사이 폭력 때문에 다투고 있어요"),
        (r"아동학대|아동복지법|아동청소년", "아이를 학대했다는 사건으로 다투고 있어요"),
        (r"데이트폭력|교제폭력", "교제하던 사람의 폭력 때문에 다투고 있어요"),
        (r"폭행치사|상해치사|폭행치상", "폭행해서 다치거나 숨진 일로 다투고 있어요"),
        (r"특수협박|특수폭행|흉기", "흉기나 위협적인 방법으로 겁을 준 일로 다투고 있어요"),
        (r"협박", "상대가 해코지하겠다고 협박해서 다투고 있어요"),
        (r"공갈", "돈을 주지 않으면 해치겠다는 협박에 돈을 뜯겨서 다투고 있어요"),
        (r"강요", "하기 싫은 일을 억지로 시켜서 다투고 있어요"),
        (r"폭행", "말다툼이 몸싸움으로 번져 폭행 사건이 됐어요"),
        (r"상해", "맞거나 다쳐서 상해 사건으로 다투고 있어요"),
        (r"감금|체포", "붙잡아 두거나 나가지 못하게 한 일로 다투고 있어요"),
        (r"주거침입|건조물침입", "허락 없이 집이나 건물에 들어간 일로 다투고 있어요"),
        (r"재물손괴|손괴", "남의 물건을 망가뜨린 일로 다투고 있어요"),
        (r"절도|장물", "남의 물건을 가져간 절도 사건으로 다투고 있어요"),
        (r"마약|향정|대마|필로폰", "마약을 투약·소지한 사건으로 다투고 있어요"),
        (r"도박|경마|카지노", "도박을 열거나 한 일로 다투고 있어요"),
        (r"무고", "없는 일로 상대를 고소한 무고 사건으로 다투고 있어요"),
        (r"위증", "법정에서 거짓으로 증언한 일로 다투고 있어요"),
        (r"증거인멸|증거위조", "증거를 없애거나 꾸민 일로 다투고 있어요"),
        (r"공문서위조|허위공문서|사문서위조|문서위조|위조사문서", "서류를 위조해 쓴 일로 다투고 있어요"),
        (r"공무집행방해", "경찰·공무원의 업무를 방해한 일로 다투고 있어요"),
        (r"모욕", "욕설로 모욕을 당했다며 다투고 있어요"),
        (r"명예훼손|정보통신망.*명예|비방", "허위 사실이나 욕설이 퍼져 명예가 상했다며 다투고 있어요"),
        (r"업무방해", "영업이나 업무를 방해당했다며 다투고 있어요"),
        (r"산업안전|중대재해|산업기술|영업비밀|부정경쟁", "현장 안전·기술 유출 문제로 다투고 있어요"),
        (r"근로기준법|근로자퇴직급여|최저임금", "임금·퇴직금을 주지 않은 일로 다투고 있어요"),
        (r"노동조합|부당노동행위", "노조 활동을 이유로 불이익을 받았다며 다투고 있어요"),
        (r"성매매", "성매매 알선·행위로 다투고 있어요"),
        (r"음란물|청소년보호|풍속", "음란물이나 청소년 유해물로 다투고 있어요"),
        (r"군사기밀|군인|병역", "군 관련 규정 위반으로 다투고 있어요"),
        (r"공직선거|선거법", "선거운동·기부행위로 다투고 있어요"),
        (r"조세범|관세법|세금계산서", "세금 신고·계산서 문제로 다투고 있어요"),
        (r"식품위생|폐기물|환경|대기|수질", "영업·환경 기준 위반으로 다투고 있어요"),
        (r"저작권|상표|특허|디자인", "저작권·상표 침해로 다투고 있어요"),
        (r"개인정보보호", "개인정보를 허락 없이 모으거나 넘긴 일로 다투고 있어요"),
        (r"살인|치사", "사람이 숨진 중대한 사건으로 다투고 있어요"),
        (r"방화|실화", "불을 낸 사건으로 다투고 있어요"),
        (r"유기|학대", "돌봐야 할 사람을 돌보지 않은 일로 다투고 있어요"),
        (r"도로교통법.*음주|음주운전|음주측정", "술을 마시고 운전한 일로 다투고 있어요"),
        (r"도로교통법.*무면허|무면허", "면허 없이 운전한 일로 다투고 있어요"),
        (r"도주치상|도주치사|뺑소니|사고후미조치", "사고를 내고 달아난 일로 다투고 있어요"),
        (r"교통사고처리특례법|중상해교통사고", "교통사고로 사람을 다치게 해서 다투고 있어요"),
    ],
    "civil": [
        ("재해위로금|위로금", "재해를 입고 위로금을 받지 못해 다투고 있어요"),
        ("소송비용액확정|소송비용", "소송에 든 비용을 누가 낼지를 두고 다투고 있어요"),
        ("사해행위취소", "돈을 피하려고 재산을 넘긴 것을 취소해 달라며 다투고 있어요"),
        ("기타\\\\(금전\\\\)|금전청구|예금", "빌린 돈이나 맡긴 돈을 돌려달라며 다투고 있어요"),
        ("개인회생|파산", "빚을 정리하는 회생·파산 절차에서 다투고 있어요"),
        ("근로에관한소송|근로자지위", "일한 대가와 근로자 신분을 두고 다투고 있어요"),
        ("약정금|위약금|위약벌", "약속한 돈을 주지 않아서 다투고 있어요"),
        (r"대여금|차용금|금전소비대차", "빌려준 돈을 갚지 않아서 다투고 있어요"),
        (r"약정금", "하기로 약속한 돈을 주지 않아서 다투고 있어요"),
        (r"구상금", "대신 물어준 돈을 되받으려고 다투고 있어요"),
        (r"부당이득", "받을 이유가 없는 돈을 돌려달라며 다투고 있어요"),
        (r"보증금반환|보증금", "맡긴 보증금을 돌려받지 못해 다투고 있어요"),
        (r"보증채무|연대보증", "보증을 섰다가 빚을 떠안게 돼서 다투고 있어요"),
        (r"채무부존재확인", "내가 갚을 빚이 아니라고 다투고 있어요"),
        (r"추심금|양수금|채권압류", "돈을 받아내려고 채권을 압류·추심하며 다투고 있어요"),
        (r"청구이의|집행판결", "이미 내려진 집행에 이의를 제기하며 다투고 있어요"),
        (r"손해배상\(국\)|국가배상", "국가·공무원의 잘못으로 손해를 입었다며 다투고 있어요"),
        (r"공유물분할", "공동으로 가진 재산을 나누지 못해 다투고 있어요"),
        (r"투자금|동업|정산", "같이 투자하거나 사업한 돈의 정산을 두고 다투고 있어요"),
        (r"손해배상\(기\)|손해배상", "상대의 잘못으로 손해를 입었다며 배상을 다투고 있어요"),
    ],
    "build": [
        (r"하도급", "하도급 공사대금을 받지 못해 다투고 있어요"),
        (r"공사대금|도급|시설공사|건설", "공사를 다 해 놓고 대금을 받지 못해 다투고 있어요"),
        (r"지체상금|위약금", "공사가 늦어지거나 계약을 어겨 위약금을 두고 다투고 있어요"),
        (r"하자보수|하자", "해 놓은 공사에 하자가 생겨 보수를 두고 다투고 있어요"),
        (r"용역|개발|프로그램|디자인|광고", "맡긴 일을 해 주고 용역비를 받지 못해 다투고 있어요"),
        (r"물품공급|납품|자재|장비", "물건을 납품하고 대금을 받지 못해 다투고 있어요"),
        (r"감리|철거|설비", "현장 공사·철거를 두고 다투고 있어요"),
    ],
    "estate": [
        ("주택법|공동주택관리법|민간임대주택", "아파트·임대주택 관리 규정을 두고 다투고 있어요"),
        ("관리처분계획|정비사업", "재개발 관리처분을 두고 다투고 있어요"),
        ("빈집|소규모주택정비", "빈집·소규모 정비사업을 두고 다투고 있어요"),
        (r"전세사기|깡통전세", "전세보증금을 돌려받지 못한 전세사기 사건으로 다투고 있어요"),
        (r"임대차보증금|주택임대차|상가건물|임대차", "집이나 상가를 빌렸다가 보증금·계약을 두고 다투고 있어요"),
        (r"건물인도|명도|퇴거", "세 들어 사는 사람을 내보내거나 건물을 넘겨받는 일로 다투고 있어요"),
        (r"권리금", "가게를 넘기면서 권리금을 받지 못해 다투고 있어요"),
        (r"월세|임대료|관리비|차임", "밀린 월세·관리비를 두고 다투고 있어요"),
        (r"소유권이전등기|가등기|등기말소", "집·땅의 이름을 넘기지 않아서 다투고 있어요"),
        (r"매매대금", "부동산을 사고팔고 대금을 두고 다투고 있어요"),
        (r"토지인도|경계침범|땅\s*경계|담장", "땅 경계를 넘어 쓴 일로 이웃과 다투고 있어요"),
        (r"재개발|재건축|정비사업", "재개발·재건축 조합 일로 다투고 있어요"),
        (r"분양|입주", "분양 계약이나 입주를 두고 다투고 있어요"),
        (r"경매|배당", "경매로 넘어간 재산의 배당을 두고 다투고 있어요"),
    ],
    "labor": [
        (r"부당해고|해고무효|징계", "일방적으로 해고당했다며 다투고 있어요"),
        (r"임금|최저임금|연차|수당|해고예고", "일하고도 임금을 제대로 받지 못해 다투고 있어요"),
        (r"퇴직금", "일을 그만두고 퇴직금을 받지 못해 다투고 있어요"),
        (r"산업재해|업무상재해|산재|요양|장해|유족급여|휴업급여|평균임금", "일하다 다쳤는데 산재로 인정받지 못해 다투고 있어요"),
        (r"과로|직업병|뇌심혈관|근골격", "일이 너무 많아 병이 났다며 산재를 다투고 있어요"),
        (r"근로자지위|근로자성|특수고용|플랫폼|배달", "일하는 사람이 근로자인지를 두고 다투고 있어요"),
        (r"직장내괴롭힘|성희롱", "직장에서 괴롭힘·성희롱을 당했다며 다투고 있어요"),
        (r"실업급여|고용보험", "실업급여를 받지 못해 다투고 있어요"),
    ],
    "traffic": [
        (r"손해배상\(자\)|자동차손해배상", "교통사고로 다친 사람이 보상을 두고 다투고 있어요"),
        (r"교통사고", "교통사고 때문에 다쳐서 보상을 두고 다투고 있어요"),
    ],
    "family": [
        (r"이혼", "이혼과 재산·아이 문제로 다투고 있어요"),
        (r"재산분할", "이혼하면서 재산을 어떻게 나눌지를 두고 다투고 있어요"),
        (r"양육비|양육|친권|면접교섭", "아이를 누가 키우고 양육비를 얼마 낼지를 두고 다투고 있어요"),
        (r"위자료", "외도·폭력 등으로 위자료를 청구하며 다투고 있어요"),
        (r"유류분", "물려받지 못한 몫을 돌려달라며 유류분을 다투고 있어요"),
        (r"상속재산분할|상속", "돌아가신 분의 재산을 어떻게 나눌지를 두고 다투고 있어요"),
        (r"유언|상속포기|한정승인", "유언장이나 빚을 물려받는 문제로 다투고 있어요"),
        (r"혼인무효|혼인취소|사실혼|약혼", "혼인 관계가 성립하는지를 두고 다투고 있어요"),
        (r"친생자|인지|입양|양자", "아이와의 친자관계를 두고 다투고 있어요"),
        (r"성년후견|후견|금치산", "판단이 어려운 가족의 후견을 두고 다투고 있어요"),
    ],
    "medical": [
        (r"손해배상\(의\)|의료법|의료사고|설명의무|오진|수술|마취|분만|투약|감염|전원|강제입원", "병원 진료·수술을 받다가 상태가 나빠져 다투고 있어요"),
        (r"보건범죄|부정의료|무면허의료", "자격 없이 의료행위를 한 일로 다투고 있어요"),
    ],
    "insurance": [
        (r"보험금|보험계약|고지의무|면책|실손|상해보험|질병보험|해지환급|보험수익자", "보험금을 청구했는데 보험사가 안 준다고 해서 다투고 있어요"),
    ],
    "neighbor": [
        (r"누수", "윗집에서 물이 새 내 집이 젖은 일로 다투고 있어요"),
        (r"층간소음|소음|진동", "층간소음·진동 때문에 이웃과 다투고 있어요"),
        (r"반려견|개물림|맹견|동물", "반려견이 물거나 짖어서 이웃과 다투고 있어요"),
        (r"공작물|옹벽|붕괴|낙하물|수목", "건물·시설이 무너지거나 물건이 떨어져 다투고 있어요"),
        (r"담배연기|악취|주차|일조|조망|CCTV|사생활", "이웃의 생활 피해 때문에 다투고 있어요"),
        (r"화재", "불이 나서 옆집까지 탄 일로 다투고 있어요"),
    ],
    "housing": [
        (r"지역주택조합|지주택|조합원|분담금|안심보장증서|조합", "지역주택조합에 넣은 분담금을 돌려달라며 다투고 있어요"),
    ],
    "resale": [
        (r"청약철회|환불|반품|전자상거래|쇼핑몰|소비자", "산 물건을 환불·반품하려다 다투고 있어요"),
        (r"물품대금|중고|당근|매매", "물건을 사고팔고 대금·환불을 두고 다투고 있어요"),
    ],
    "admin": [
        ("부작위위법|이행명령|조치명령|차별구제", "행정청이 해야 할 일을 안 했다며 다투고 있어요"),
        ("등록무효|등록취소|등록거부", "등록·자격을 취소·거부당해 다투고 있어요"),
        ("조세|세금|관세|과세", "세금 부과가 부당하다며 다투고 있어요"),
        (r"영업정지|영업허가|면허취소|면허정지|사업일부정지", "영업정지·면허 처분이 부당하다며 다투고 있어요"),
        (r"과징금|시정명령|소비자권익", "과징금·시정명령 처분을 두고 다투고 있어요"),
        (r"정보공개", "공공기관이 자료를 안 준다며 다투고 있어요"),
        (r"손실보상|토지수용|보상금", "공사·수용으로 생긴 손실 보상을 두고 다투고 있어요"),
        (r"취득세|양도소득세|법인세|종합소득세|상속세|증여세|부가가치세|관세|재산세|지방세|조세", "세금 부과가 부당하다며 다투고 있어요"),
        (r"건강보험|국민연금|보험료|환수", "건강보험·연금료 부과나 환수를 두고 다투고 있어요"),
        (r"부과처분|징수|경정거부|취소청구|처분취소|처분등취소|무효확인|재결|소청|심판", "관공서 처분이 부당하다며 소송을 냈어요"),
        (r"교원|징계|해임|파면", "공무원·교원 징계 처분을 두고 다투고 있어요"),
    ],
}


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


FACT_BAD = re.compile(
    r"^(위\s*법리|법리|원심은|원심판결|상고이유|나아가|살피건대|기록에 의하면|헌법 제|형법 제|민법 제|"
    r"제\d+조|한편|다만|이와 같은|그런데|그리고|또한|결론|판단|제1심|제2심|즉|따라서|그러므로|결국|"
    r"이에|이때|당시|같은|위법|적법|정당|\d|결과|이유|원고의|피고의|피고인의|원고들|피고들|그러나|"
    r"학교폭력|첨부|대법관)")
FACT_SUBJ = re.compile(r"^(원고|피고인|피고|망인|소외|甲|乙|이 사건|[가-힣]{2,10}(은|는|이|가)\s)")
FACT_ACT = re.compile(r"기망|편취|체결|지급|요구|거절|해고|해지|매수|매도|수리|시공|도급|대여|빌려|갚|반환|"
                      r"손해|다치|다쳐|폭행|상해|협박|모욕|비방|게시|올렸|송금|이체|입금|근로|퇴직|"
                      r"임대|분양|조합|가입|청약|수술|진료|보험|사고|충돌|추돌|절취|횡령|배임|"
                      r"투자|모집|광고|계약|약정|합의|고소|신고|부과|과세|처분|정지")
JUNK = re.compile(r"(첨부파일이 존재하지 않습니다|저장 취소 저장|닫기\s*목록|파일 다운로드)")


def _sents(t, cap):
    t = clean(t or "")[:cap]
    t = re.sub(r"【[^】]{2,10}】", " ", t)
    t = re.sub(r"\[\d+\]", " ", t)
    out = []
    for p in re.split(r"(?<=[.?!])\s+|\n+", t):
        p = p.strip(" ,·")
        if p:
            out.append(p)
    return out


def best_fact(issues, holding, full):
    """판결문에서 '무슨 일이 있었는지' 문장을 고른다. (문장, 점수)"""
    reason = ""
    t = clean(full or "")
    for mark in ("【이 유】", "【이유】", "【청구원인】", "【기초사실】", "【사실관계】"):
        i = t.find(mark)
        if i >= 0:
            reason = t[i + len(mark): i + len(mark) + 2500]
            break
    pool = []
    for txt, cap in ((issues, 3000), (holding, 3000), (reason, 2200), (full, 1600)):
        if not txt or not cap:
            continue
        ss = _sents(txt, cap)
        for i, x in enumerate(ss):
            pool.append((x, i, len(ss)))
    best, bs = "", -9
    for x, i, n in pool:
        if not (40 <= len(x) <= 180) or JUNK.search(x) or "【" in x or "】" in x:
            continue
        if FACT_BAD.search(x):
            continue
        if len(re.findall(r"제\s*\d+\s*조", x)) >= 2:
            continue
        if re.search(r"(\d\s*$|하여\s*$|하고\s*$|하며\s*$|지만\s*$|으나\s*$|[,(]\s*$)", x):
            continue
        v = 0.0
        if FACT_SUBJ.match(x):
            v += 3
        v += min(4, 1.2 * len(set(PARTY_W.findall(x)))) if 'PARTY_W' in globals() else 0
        v += min(3, 1.0 * len(set(FACT_ACT.findall(x))))
        if re.search(r"(하여|하였|받았|당하|있었|되었다|한 사실|라는 내용)", x):
            v += 1.5
        if re.search(r"(사안이다|사안에서|문제가?\s*되었|다투게?\s*되었)", x):
            v += 1.5
        if "판단" in x or "법리" in x:
            v -= 1.0
        v += max(0, 1.0 - 1.0 * (i / max(1, n)))
        if v > bs:
            best, bs = x, v
    return best, bs


PARTY_W = re.compile(r"원고|피고인|피고|甲|乙|피해자|근로자|임차인|임대인|조합원|환자|회사|상대방")


def bsum_of(raw_name):
    m = re.search(r"\[([^\]]{8,300})\]", raw_name or "")
    if not m:
        return ""
    x = m.group(1)
    x = re.sub(r"\s+", " ", x).strip(" ,·")
    x = re.sub(r"(이|가)?\s*문제\s*된\s*사건$", "", x)
    x = re.sub(r"^[‘\'\"\[]|[’\'\"\]]$", "", x)
    return x


def tpl_phrase(name, cat=""):
    own = TPL.get(cat) or []
    for group in (own, [x for k, v in TPL.items() if k != cat for x in v]):
        for pat, txt in group:
            if re.search(pat, name or ""):
                return txt
    return "당사자끼리 다투다가 재판까지 간 사안이에요"


def situation_of(cat, issues, holding, name="", full=""):
    """만화 상단 말풍선 — 실제 다툼 상황. 사실문장이 좋으면 그것, 아니면 사건명 기반."""
    fact, sc = best_fact(issues, holding, full)
    if sc >= 6.5:
        x = tidy(plain_party(fact, cat), 72)
        if len(x) >= 24:
            return x if x.endswith('…') else (x if re.search(r'(요|다)\.?$', x) else x + ' 일이 있었어요')
    return tpl_phrase(name, cat)


def summary_of(cat, name, court, date, kind, kp, verdict, order_short, issues, holding,
               full="", bsum=""):
    """쉬운 3줄 요약 — ①무슨 일 ②법원이 따진 점 ③결과"""
    fact, sc = best_fact(issues, holding, full)
    if sc >= 6.5:
        line1 = tidy(plain_party(fact, cat), 96)
        if line1.endswith(('다.', '요.', '?', '…')):
            pass
        else:
            line1 = line1.rstrip('.') + ' 사안입니다.'
    else:
        line1 = tpl_phrase(name, cat).replace('다투고 있어요', '다툰 사건입니다.')

    issue = bsum or kp
    issue = tidy(plain_party(issue or '', cat), 108)
    issue = re.sub(r'^(법원이?\s*)?(따진\s*것은\s*)?', '', issue)
    legal = bool(re.search(r"(여부|법리|의미|요건|성립|해석|기준|책임|정당|위법|효력|한계|해당|인정)", issue))
    if issue and issue.replace(' ', '')[:20] in line1.replace(' ', ''):
        alt = ''
        for sent in _sents(issues, 2500) + _sents(holding, 2500):
            sent = tidy(plain_party(sent, cat), 108)
            if len(sent) >= 24 and sent.replace(' ', '')[:20] not in line1.replace(' ', ''):
                alt = sent
                break
        issue = alt or issue
    line2 = (f"법원이 따진 것은 {issue}" if issue else f"{CAT_NAME[cat][0]} 사건의 쟁점입니다.")
    if issue and not line2.endswith(('.', '?', '요', '다', '…')):
        line2 += '.' if legal else '입니다.'
    line3 = (f"결과는 {verdict}입니다. {order_short}" if order_short else f"결과는 {verdict}입니다.")
    return [line1, line2, line3]


_TMPL_LINE1 = None


def _tmpl_line1_set():
    """summary_of 가 사실문장을 못 찾았을 때 쓰는 분야별 빈 문장들(‘…다툰 사건입니다.’)."""
    global _TMPL_LINE1
    if _TMPL_LINE1 is None:
        _TMPL_LINE1 = {re.sub(r'다투고 있어요.*$', '다툰 사건입니다.', t).strip()
                       for v in TPL.values() for _, t in v}
        _TMPL_LINE1.update(t.strip() for v in TPL.values() for _, t in v)
        _TMPL_LINE1.add('당사자끼리 다투다가 재판까지 간 사안이에요')
    return _TMPL_LINE1


def is_tmpl_line1(s):
    s = (s or '').strip()
    return s in _tmpl_line1_set() or s.endswith('다투다가 재판까지 간 사안이에요')


def comic_caption(summary, key_point=''):
    """만화 말풍선 — 그 사건의 원문·요약에서만 뽑은 사실관계 한 줄.

    지어낸 양쪽 대화(예전 disputes.py 템플릿)는 실제 사건과 어긋나는 경우가 많아 쓰지 않는다.
    요약 1줄이 사실문장이면 그대로, 분야 빈 문장이면 쟁점(요약 2줄)을 ‘쟁점: …’으로 쓴다."""
    sm = list(summary or [])
    s0 = (sm[0] if len(sm) > 0 else '').strip()
    s1 = (sm[1] if len(sm) > 1 else '').strip()
    if s0 and not is_tmpl_line1(s0):
        txt = s0
    else:
        t = re.sub(r'^.{0,24}?(?:따진 것은|따진 점은)\s+', '', s1).strip().rstrip('. ')
        if not t:
            t = (key_point or '').strip().rstrip('. ')
        txt = ('쟁점: ' + t) if t else ''
    if len(txt) > 92:
        cut = txt[:90]
        sp = cut.rfind(' ')
        if sp >= 60:
            cut = cut[:sp]
        txt = cut.rstrip(' ,·') + '…'
    return txt


def comic_of(cat, key_point, holding, verdict, order="", issues="", name="", full="", cid="", summary=None):
    """(만화 위 말풍선, 아래 말풍선) — 사건 원문에서 뽑은 사실관계 한 줄만 쓴다.

    예전에는 disputes.dispute_of 로 분야·사건명 키워드에 맞는 양쪽 다툼 대화를 지어 냈지만,
    같은 키워드의 다른 사건에 엉뚱한 대화가 붙는 불일치가 많아 폐기했다(2026-12-30 v45).
    아래 말풍선(comic_b)은 비워 두고, 손으로 검수한 curated.json 사건만 양쪽 대화를 쓴다."""
    if summary:
        return comic_caption(summary, key_point), ""
    kp = (key_point or '').strip().rstrip('. ')
    return (('쟁점: ' + kp) if kp else ''), ""


# ── 헌법재판소 결정례 (detc_*.json) ─────────────────────────────
# 분야 분류: 사건명 우선. 사건명이 일반적(기소유예처분취소 등)이면 사건명 규칙에 걸리고,
# 그래도 없으면 civil(민사·재산)로 둔다. (law.go.kr 헌재결정례 원문 그대로)
DETC_RULES = [
    ("admin", re.compile(r"세금|조세|국세|지방세|소득세|법인세|상속세|증여세|부가가치세|재산세|종합부동산세|관세|지방교부세|지방소비세")),
    ("criminal", re.compile(r"형법|형사소송법|형의\s*집행|기소유예|치료감호|보호관찰|성폭력|성범죄|마약|도박|사기|횡령|배임|폭행|상해|협박|절도|교도소|구치소|과밀수용|수용자|가석방|소년법|특정범죄|성매매|스토킹|데이트폭력|가정폭력|아동학대|범죄|형소법|형사\s*보상|피해자|변호사법")),
    ("traffic", re.compile(r"도로교통|자동차|운전|교통|여객자동차|화물자동차|주차|운수|철도|항공")),
    ("labor", re.compile(r"근로|노동|임금|해고|퇴직|산재|산업재해|직업|취업|노동조합|파업|고용보험|최저임금|노사|근로복지|산업안전|중대재해")),
    ("defamation", re.compile(r"명예훼손|모욕|표현의\s*자유|언론|방송|신문|집회|시위|결사|정보통신망|게시글|댓글|학문의\s*자유|예술의\s*자유|출판|저작권|초상권|사생활|개인정보|정보\s*기본권|알\s*권리|정보공개|통신의\s*자유|성명권|퍼블리시티|광고")),
    ("family", re.compile(r"혼인|이혼|양육|친권|상속(?!세)|유언|유류분|가족|배우자|입양|성년후견|친생자|재산분할|가사|가족관계")),
    ("medical", re.compile(r"의료|병원|의사|간호|보건|진료|수술|약사|의약품|혈액|장기이식|감염|건강보험|요양급여|응급의료|마취|분만|치과|한의")),
    ("housing", re.compile(r"주택|분양|재건축|재개발|임대주택|지역주택조합|주거|도시\s*및\s*주거환경|빈집|정비사업|공공주택|임대차|전세")),
    ("estate", re.compile(r"부동산|토지|소유권|수용|보상|국토의\s*계획|건축법|개발행위|재산권|등기|물권|민법|가등기|지상권|공유|점유|매매")),
    ("build", re.compile(r"건설|공사|도급|하도급|시공|건설업|설비|건축|감리")),
    ("insurance", re.compile(r"보험")),
    ("admin", re.compile(r"선거|공직선거|정당|지방자치|행정|처분|면허|영업|과징금|복지|사회보장|보조금|국가배상|평등권|차별|외국인|난민|병역|국방|군인|군무원|양심|헌법소원|예산|조례|시행령|고시|훈령|공직|국가유공자|보훈|장애인|노인|아동|청소년|복무|교육|학교|학생|입시|대학|교원|교수|연금|공무원|지방|사회|산업|중소기업|연구|과학|체육|문화|국가|공공|정부|시험|자격|징계|안보|전기|가스|수도|환경|폐기물|산림|농업|수산|축산|식품|위생|소방|경찰|검찰|법무|법원|재판|소송|국회|의원|탄핵|조약|통일|북한|주민")),
]


def classify_detc(name):
    for cat, rx in DETC_RULES:
        if rx.search(name or ""):
            return cat
    return "civil"


def strip_cc_junk(t):
    return re.split(r"첨부\s*파일\s*다운로드|첨부파일\s*다운로드", t or "")[0].strip()


def extract_cc_section(text, a, b=None):
    """헌재결정문의 【주 문】/[주 문]/【주 문〕 … 표기를 모두 받아들인다."""
    if b:
        mm = re.search(r"[【\[]\s*" + a + r"\s*[】\]〕]?\s*(.*?)(?=[【\[]\s*" + b + r"\s*[】\]〕]?|$)",
                       text or "", re.S)
    else:
        mm = re.search(r"[【\[]\s*" + a + r"\s*[】\]〕]?\s*(.*)$", text or "", re.S)
    return strip_cc_junk(mm.group(1)) if mm else ""


def cc_lead_off(t):
    t = clean(t)
    for _ in range(4):
        t2 = re.sub(r"^\s*(?:사건\s*개요\s*|\(?\d{1,2}\)\s*|\d+\.\s*|[가-힣]\.\s*|\d{4}헌[가-힣]+\d+\s+)", "", t)
        t2 = t2.strip()
        if t2 == t:
            break
        t = t2
    return t


def cc_first_sentence(text, limit=110):
    ss = cc_sents(text, 2200)
    if ss:
        return tidy(ss[0], limit)
    t = cc_lead_off(text)
    if not t:
        return ""
    return first_sentence(t, limit)


def verdict_detc(result, order, full):
    v = clean(result).replace(",", "·")
    if v and v != "기타":
        return v
    o = order or extract_cc_section(full, "주\\s*문", "이\\s*유")
    if "헌법불합치" in o:
        return "헌법불합치"
    if "각하" in o and not re.search(r"(기각|위헌|합헌|인용)", o):
        return "각하"
    if "기각" in o and not re.search(r"(위헌|합헌|인용)", o):
        return "기각"
    if re.search(r"헌법에\s*위반(?:된다|됨|하는|합니다)", o) and "위반되지" not in o:
        return "위헌"
    if re.search(r"위반되지\s*아니한다|합헌", o):
        return "합헌"
    if "인용" in o:
        return "인용"
    if "각하" in o:
        return "각하"
    if "기각" in o:
        return "기각"
    if "위헌" in o:
        return "위헌"
    if v:
        return v
    return "기타"


def vgroup_detc(v):
    v = str(v or "")
    if re.search(r"인용|위헌|헌법불합치", v):
        return "인용"
    if re.search(r"합헌|기각", v):
        return "기각"
    if "각하" in v:
        return "각하"
    return "기타"


CC_LEAD = re.compile(r"^(?:그러나|따라서|그런데|다만|한편|결론적으로|이에)\s*,?\s*")


def cc_sents(text, cap=2600):
    t = cc_lead_off(strip_cc_junk(text))[:cap]
    t = re.sub(r"(\d+\.\s*사건\s*개요)\s*", " ", t)
    t = re.sub(r"【[^】]{1,14}】|\[[^\]]{1,20}\]", " ", t)
    out = []
    # 날짜(2021. 5. 4.) 안의 마침표에서는 끊지 않는다 — 문장 끝이 '다/요'로 끝날 때만 나눈다
    for p in re.split(r"(?<=[다요]\.)\s+(?=[가-힣A-Z0-9(「『])|(?<=[?!])\s+|\n+", t):
        p = cc_lead_off(p)
        p = re.sub(r"\s+", " ", p).strip()
        if len(p) >= 18 and not re.search(r"(첨부|다운로드|목록)", p):
            out.append(p)
    return out


def summary_detc(cat, name, court, date, kind, kp, verdict, order_short, issues, holding, reason, full):
    """헌재 결정례 3줄 요약 — ①무슨 일 ②헌법재판소가 따진 점 ③결과"""
    rs = strip_cc_junk(reason or "") or strip_cc_junk(full or "")
    m = re.search(r"(?:^|\n|\s)1\.\s*사건\s*개요\s*(.*?)(?=\s2\.\s*[가-힣]|\sⅡ\.\s*[가-힣]|\Z)", rs, re.S)
    synopsis = m.group(1) if m else ""
    pool = cc_sents(synopsis) or cc_sents(issues) or cc_sents(holding) or cc_sents(rs)
    if pool:
        line1 = tidy(plain_party(pool[0], cat), 96)
        if not line1.endswith(("다.", "요.", "?", "…")):
            line1 = line1.rstrip(". ") + " 사안입니다."
    else:
        line1 = f"{name} 사안입니다." if name else f"{CAT_NAME.get(cat, ('법률', ''))[0]} 사안입니다."

    has_sec = bool(clean(issues) or clean(holding))
    if not has_sec:
        # 판시사항·결정요지가 없는 결정(주로 기소유예처분취소 등) — 이유 마지막 문장(헌재 판단)을 쓴다
        rsent = [CC_LEAD.sub("", tidy(plain_party(x, cat), 108)) for x in cc_sents(rs) if len(x) >= 24]
        pick = ""
        for x in reversed(rsent):
            if re.search(r"(판단|위반|침해|아니한다|없다|각하|기각|정당|합헌|위헌|인정|볼\s*수\s*없|해당하지|이유\s*없)", x):
                pick = x
                break
        if not pick and len(rsent) > 1:
            pick = rsent[-1]
        if pick and pick.replace(" ", "")[:16] != line1.replace(" ", "")[:16]:
            line2 = f"헌법재판소는 {pick}"
            if not line2.endswith((".", "?", "요", "다", "…")):
                line2 += "라고 판단했습니다."
        else:
            line2 = f"{name} 사안의 쟁점입니다."
    else:
        issue = tidy(plain_party(kp or "", cat), 108)
        issue = re.sub(r"^(?:법원이?\s*)?(?:따진\s*것은\s*)?", "", issue)
        if not issue or issue.replace(" ", "")[:16] == line1.replace(" ", "")[:16]:
            alt = []
            for src in (holding, issues, rs):
                alt = cc_sents(src)
                if alt:
                    break
            for x in alt:
                x = CC_LEAD.sub("", tidy(plain_party(x, cat), 108))
                if len(x) >= 22 and x.replace(" ", "")[:16] != line1.replace(" ", "")[:16]:
                    issue = x
                    break
        issue = CC_LEAD.sub("", issue)
        legal = bool(re.search(r"(여부|법리|의미|요건|성립|해석|기준|책임|정당|위법|효력|한계|해당|인정|침해|위반|합헌|위헌|평등|자유|권리)", issue or ""))
        if issue:
            line2 = f"헌법재판소가 따진 것은 {issue}"
            if not line2.endswith((".", "?", "요", "다", "…")):
                line2 += "." if legal else "입니다."
        else:
            line2 = f"{CAT_NAME.get(cat, ('법률', ''))[0]} 사안의 쟁점입니다."
    line3 = (f"결과는 {verdict}입니다. {order_short}" if order_short else f"결과는 {verdict}입니다.")
    return [line1, line2, line3]


# ── 한국소비자원 소비자분쟁조정위원회 결정사례 (kca_*.json) ──────────────
# 원천: 한국소비자원 「품목별 분쟁조정결정사례」 — 사건개요·당사자주장·판단·결정사항 원문 그대로.
# 품목 탭(cats)과 제목 키워드로 기존 분야 칩에 편입한다.
KCA_INS = re.compile(r"보험|공제")
KCA_MED = re.compile(r"병원|의원|치과|한의원|의료|간호|수술|임플란트|교정치료|오진|진단|처방|약물|투약|성형|피부\s*시술|라식|라섹|도수치료|물리치료|한약|진료|마취|검진|치료비|시술|주사|질병|부작용|백내장|골절|암\s*(?:진단|수술)")
KCA_NEI = re.compile(r"층간소음|윗집|아래집|이웃|악취|담배|반려견|반려묘|공동주택\s*소음")
KCA_HOU = re.compile(r"분양|분담금|지역주택조합|조합원|안심보장증서|재건축|재개발|입주지연")
KCA_EST = re.compile(r"임대차|전세|월세|권리금|상가\s*임대|부동산\s*중개|중개보수|중개수수료|명도|집주인|전세자금|확정일자|오피스텔\s*중개")
KCA_BLD = re.compile(r"시공|인테리어|하자|보수|공사|리모델링|창호|샷시|주방가구|집수리|공사대금|마루|도배|타일|방수|보일러|조명|배관|확장|지체상금|스위치|다락방|균열|창문|도장|단열|누수|결로|아파트")
KCA_BLD2 = re.compile(r"인테리어|시공\s*하자|하자보수|재시공|공사대금|도급|리모델링|집수리")
KCA_TRF = re.compile(r"교통사고|접촉사고|뺑소니|음주운전|운전\s*중|주차\s*중|차량\s*충돌|차에\s*치|대리운전\s*중")
KCA_PROD = re.compile(r"청약철회|구입대금|구매대금|구입가|반품|교환\s*요구|환불|하자|미배송|배송\s*(?:지연|오류|중|비)|전자상거래|중고|상품권|이어폰|노트북|스마트폰|휴대폰|세탁|의류|가방|신발|운동화|패딩|커피|가구|침대|소파|냉장고|세탁기|에어컨|TV|컴퓨터|게임|콘텐츠|구독|어플|무선|전기매트|안마의자|정수기|청소기|식품|음료|고기|떡|과일|복숭아|호두|새우젓|케이크|건강식품|장판|가죽|시계|반지|귀금속|골드바|화장품|샴푸")
KCA_SERV = re.compile(r"예식|웨딩|결혼|장례|상조|학습|학원|수강|어학|교육|여행|항공|숙박|호텔|리조트|헬스|필라테스|PT|골프|수영|강습|교습|분양|렌터카|리스|보험|상품권")
KCA_PET = re.compile(r"애완견|반려견|반려묘|폐사")
KCA_BUL = re.compile(r"^(?:[\s□ㅁ○●•▣■◇◆\-–]+|o\s+)\s*")
KCA_START = re.compile(r"^(?:[□ㅁ○●•▣■◇◆\-–]|o\s)")


def classify_kca(title, cats=(), synopsis="", judgment=""):
    t = title or ""
    tap = (cats or [""])[0]
    body = t + " " + (synopsis or "")[:400] + " " + (judgment or "")[:400]
    if KCA_INS.search(t) or (tap == "금융/보험" and KCA_INS.search(body[:600])):
        return "insurance"
    if not KCA_PET.search(t) and (tap == "보건/의료" or KCA_MED.search(t)):
        return "medical"
    if tap == "주거/시설" and KCA_NEI.search(t):
        return "neighbor"
    if KCA_HOU.search(t) and "반려" not in t and "상품권" not in t:
        return "housing"
    if KCA_EST.search(t) and not re.search(r"차량|렌터카|결혼|이성", t):
        return "estate"
    if (tap == "주거/시설" and KCA_BLD.search(t)) or KCA_BLD2.search(t):
        return "build"
    if KCA_TRF.search(t):
        return "traffic"
    if (tap in ("가전/생활용품", "의류/세탁", "정보통신", "자동차/기계류", "식품") or KCA_PROD.search(t)) and not KCA_SERV.search(t):
        if not re.search(r"청소서비스|이사화물|이사|대행|수수료|비자", t):
            return "resale"
    return "civil"


def verdict_kca(decision, judgment=""):
    d = clean(decision or "")
    if re.search(r"조정하지\s*(?:않|아니)|조정\s*거부|조정\s*불성립", d) and not re.search(r"조정결정|지급|배상|환급|반환|교환|교체|수리|인도|시공|이행|확인|정산", d):
        return "조정불성립"
    if re.search(r"(?:신청|청구)\s*(?:을|를)?\s*기각|기각\s*(?:한다|결정|함)|각하\s*(?:한다|결정|함)", d) and not re.search(r"지급|배상|환급|반환|교환|교체|수리|인도|시공|이행", d):
        return "기각" if "기각" in d else "각하"
    return "조정결정"


def vgroup_kca(v):
    v = str(v or "")
    if "기각" in v or "불성립" in v:
        return "기각"
    if "각하" in v:
        return "각하"
    return "인용"


def kca_text(t):
    t = (t or "").replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t.strip()


def kca_unwrap(t):
    """PDF에서 뽑은 글은 글자 단위로 줄이 바뀌므로, 문장 끝이 아니면 앞 줄에 이어 붙인다."""
    lines = [ln.strip() for ln in (t or "").replace("\r", "").split("\n") if ln.strip()]
    out = []
    for ln in lines:
        if out and not re.search(r"[.?!:]$", out[-1]) and not re.match(r"^(?:[①-⑩]|\d+\)|[가-하]\.\s|【)", ln):
            joiner = "" if (re.search(r"[가-힣]$", out[-1]) and re.match(r"^[가-힣]", ln)) else " "
            out[-1] = out[-1] + joiner + ln
        else:
            out.append(ln)
    return "\n".join(out)


def kca_sents(text, cap=2400):
    t = kca_text(text)[:cap]
    paras, buf = [], ""
    for ln in t.split("\n"):
        s = ln.strip()
        if not s:
            continue
        if KCA_START.match(s):
            if buf:
                paras.append(buf)
            buf = KCA_BUL.sub("", s)
        elif len(s) <= 20 and not re.search(r"[.?!]$", s) and not buf:
            continue        # 「가. 사실관계」「1) 손해배상책임의 발생」 같은 소제목
        elif len(s) <= 20 and not re.search(r"[.?!]$", s) and re.match(r"^(?:[가-하]\.|\d+\)|[①-⑩]|[가-힣]+\s*$)", s):
            if buf:
                paras.append(buf)
            buf = ""
        else:
            buf = (buf + " " + s).strip() if buf else s
    if buf:
        paras.append(buf)
    out = []
    for p in paras:
        p = KCA_BUL.sub("", p).strip()
        if not p:
            continue
        for x in re.split(r"(?<=[다요음함]\.)\s+|(?<=[?!])\s+", p):
            x = KCA_BUL.sub("", x).strip()
            if len(x) >= 12:
                out.append(x)
    return out


KCA_BRACE = re.compile(r"\s*\{[^{}]*\}")
KCA_ENUM = re.compile(r"^(?:[가-하]\.\s*|\d{1,2}[).]\s+)")
KCA_REASON = re.compile(r"상당|타당|판단|인정|책임|의무|위반|해당|적법|부당|면책|제한|성립|불가|지급하여야|환급|반환|배상|해지|해제|취소|무효|효력")


def kca_drop_braces(s):
    s = KCA_BRACE.sub("", s or "")
    while "{" in s:
        i = s.find("{")
        j = s.find(")", i)
        k = s.find("}", i)
        if k != -1 and (j == -1 or k < j):
            s = s[:i] + s[k + 1:]
        elif j != -1 and j - i <= 260:
            s = s[:i] + s[j + 1:]
        else:
            m = re.search(r"[을를은는이가과와에의](?=\s|$|체결|지급|요구|하여|함|다)", s[i:i + 260])
            if m:
                s = s[:i] + s[i + m.start():]
            else:
                break
    return s


def kca_tidy(s, limit=110):
    s = kca_drop_braces(s or "")
    s = KCA_ENUM.sub("", s.strip())
    return tidy(s, limit)


def kca_pick_first(sents, min_len=18):
    for x in sents:
        x2 = kca_tidy(x, 100)
        if len(x2) < min_len:
            continue
        if re.match(r"^(?:[-–•·]|[①-⑩]|※|\[)", x2):
            continue
        if re.search(r"(?:아래|다음)\s*(?:와|과)\s*같", x2):
            continue
        if len(x) < 40 and not x.rstrip().endswith((".", "다", "요", "함")):
            continue
        return x2
    return ""


def kca_pick_reason(sents, avoid="", min_len=24):
    av = (avoid or "").replace(" ", "")[:16]
    cands = []
    for i, x in enumerate(sents):
        x2 = kca_tidy(x, 110)
        if len(x2) < min_len:
            continue
        if av and x2.replace(" ", "")[:16] == av:
            continue
        if re.match(r"^(?:[-–•·]|[①-⑩]|\[)", x2):
            continue
        if len(x) < 40 and not x.rstrip().endswith((".", "다", "요", "함")):
            continue          # 「1) 손해배상책임의 발생」 같은 소제목
        sc = 0.0
        if KCA_REASON.search(x2):
            sc += 3
        if x2.rstrip().endswith(("다.", "요.", ".")):
            sc += 1
        elif x2.rstrip().endswith("함."):
            sc += 0.5
        if re.search(r"[:：]", x2[:30]):
            sc -= 1.5
        if re.match(r"^\d{4}\.\s*\d", x2):
            sc -= 0.5           # 날짜로 시작하는 사실 나열 문장
        if x.startswith(("※", "o ")) or x2.startswith("※"):
            sc -= 1.5
        if re.match(r"^\d+\)\s", x2):
            x2 = re.sub(r"^\d+\)\s*", "", x2)
        if i == 0:
            sc += 0.5
        cands.append((sc, -i, x2))
    if not cands:
        return ""
    best = max(cands)
    return best[2] if best[0] >= 1 else ""


def key_point_kca(judgment, claim, decision, name):
    for src in (judgment, claim, decision):
        x = kca_pick_reason(kca_sents(src, 1600), min_len=22)
        if x:
            return x
    return kca_tidy(name or "", 110)


def summary_kca(cat, name, synopsis, claim, judgment, decision, verdict, court="소비자분쟁조정위원회"):
    """분쟁조정 결정사례 3줄 요약 — ①무슨 일 ②위원회가 따진 점 ③결정 내용"""
    line1 = kca_pick_first(kca_sents(synopsis, 1800))
    if not line1:
        line1 = f"{name} 사안입니다." if name else f"{CAT_NAME.get(cat, ('법률', ''))[0]} 사안입니다."
    elif not line1.endswith((".", "?", "…")):
        line1 = line1.rstrip(". ") + " 사안입니다."

    js = kca_sents(judgment, 2000) or kca_sents(claim, 1200) or kca_sents(decision, 500)
    line2 = kca_pick_reason(js, avoid=line1, min_len=24)
    if not line2 and js:
        line2 = kca_tidy(js[0], 108)
    if line2:
        line2 = f"소비자분쟁조정위원회는 {line2}"
        if not line2.endswith((".", "?", "요", "다", "…")):
            line2 += "."
    else:
        line2 = f"{CAT_NAME.get(cat, ('법률', ''))[0]} 사안의 쟁점입니다."

    ds = kca_sents(decision, 600)
    dshort = kca_tidy(ds[0], 110) if ds else ""
    line3 = f"결과는 {verdict}입니다." + (f" {dshort}" if dshort else "")
    return [line1, line2, line3]



# ── 금융감독원 금융분쟁조정위원회 결정례·분쟁조정사례 (fss_*.json) ──────
def classify_fss(area, kind, title, claim="", reason=""):
    """권역(보험/금융투자/은행·중소서민)과 제목·본문 키워드로 기존 14개 분야에 편입."""
    t = title or ""
    k = (kind or "") + " " + (area or "")
    if area == "보험" or KCA_INS.search(t) or KCA_INS.search(k):
        return "insurance"
    if KCA_MED.search(t):
        return "medical"
    if KCA_NEI.search(t):
        return "neighbor"
    if KCA_HOU.search(t):
        return "housing"
    if KCA_EST.search(t) and not re.search(r"차량|렌터카|결혼", t):
        return "estate"
    if KCA_BLD2.search(t):
        return "build"
    if KCA_TRF.search(t):
        return "traffic"
    return "civil"


def vgroup_fss(v):
    v = str(v or "")
    if "기각" in v:
        return "기각"
    if "각하" in v:
        return "각하"
    return "인용"


def key_point_fss(order, reason, claim, title, case_no=""):
    for src in (order, reason, claim):
        x = kca_pick_reason(kca_sents(src or "", 1600), min_len=18)
        if x:
            return x
    return kca_tidy(title or case_no or "", 110)


def summary_fss(r, cat, name, verdict):
    """3줄 요약 — ①무슨 일 ②위원회가 따진 점 ③결과"""
    is_case = r.get("type") == "case"
    if is_case:
        s1 = kca_pick_first(kca_sents(r.get("summary") or "", 1400))
        s2 = kca_pick_first(kca_sents(r.get("issue") or "", 800))
        s3 = kca_pick_first(kca_sents(r.get("result") or "", 1400))
    else:
        s1 = kca_pick_first(kca_sents(r.get("claim") or "", 1200))
        s2 = kca_pick_reason(kca_sents(r.get("reason") or "", 1800), min_len=22)
        s3 = kca_pick_first(kca_sents(r.get("order") or "", 600))
    if not s1:
        s1 = f"{name} 사안입니다." if name else "금융분쟁조정 사안입니다."
    elif re.search(r"(?:하라|하시오|바라)[.\s]*$", s1):
        s1 = re.sub(r"(?:하라|하시오|바라)[.\s]*$", "라고 요구했습니다.", s1)
    elif not s1.endswith((".", "?", "…", "다", "요")):
        s1 = s1.rstrip(". ") + " 사안입니다."
    if s2:
        s2 = ("쟁점은 " + s2) if is_case else ("금융분쟁조정위원회는 " + s2)
        if not s2.endswith((".", "?", "요", "다", "…")):
            s2 += "."
    else:
        s2 = f"{name}의 쟁점을 따졌습니다." if name else "쟁점을 따졌습니다."
    if is_case:
        s3 = ("처리결과는 " + (s3 or "사례를 참고하세요.")) if s3 else "처리 결과는 사례 원문을 참고하세요."
        if not s3.endswith((".", "?", "요", "다", "…")):
            s3 += "."
    else:
        s3 = f"결정은 {verdict}입니다." + (f" {s3}" if s3 else "")
    return [s1, s2, s3]

# ── 국민권익위원회 중앙행정심판위원회 행정심판재결례 (adm_*.json) ────────
# 원천: law.go.kr 행정심판재결례 — 재결요지·주문·청구취지·이유 원문 그대로.
# 분야: 사건명 규칙에 걸리는 것만 기존 분야로, 나머지는 admin(행정·기타).
ADM_RULES = [
    ("traffic", re.compile(r"운전면허|도로교통|자동차|주차|견인|교통|운수|화물|여객|철도|항공|차량|번호판|정기검사|검사유효|과속|음주운전|무면허|어린이보호구역")),
    ("labor", re.compile(r"근로|산재|산업재해|임금|해고|노동|고용|직업|취업|산업안전|퇴직|중대재해|최저임금|기능장|직업능력")),
    ("medical", re.compile(r"의료|병원|의사\s*면허|의사\s*자격|약사|약국|보건|요양|진료|수술|간호|마취|치과|한의|의약품|응급구조")),
    ("insurance", re.compile(r"보험|공제")),
    ("housing", re.compile(r"주택|임대|분양|재건축|재개발|정비사업|입주|전세|조합원|지역주택|공동주택")),
    ("build", re.compile(r"건축|건설|공사|도급|하도급|시공|철거|개발행위|하자|불법건축|옥외광고")),
    ("estate", re.compile(r"부동산|토지|등기|소유권|수용|손실보상|공시지가|지목|국유재산|공유재산|매매|농지|산지|개간")),
    ("family", re.compile(r"양육|친권|가족|입양|출생|혼인|이혼")),
    ("defamation", re.compile(r"명예훼손|모욕|언론|방송|게시글|댓글|집회|시위|저작권")),
    ("neighbor", re.compile(r"층간소음|소음|악취|반려견|이웃")),
]

ADM_EVIDENCE = ["처분서(고지서·통지서) 원본과 송달 확인", "처분 사유 설명서·관련 법령·조례 사본",
                "행정심판청구서 접수증·사건번호", "증거서류(계약서·영수증·사진·진단서 등)"]


def classify_adm(name, claim="", reason=""):
    t = name or ""
    for cat, rx in ADM_RULES:
        if rx.search(t):
            return cat
    return "admin"


def verdict_adm(result, order=""):
    """재결결과 — 인용·일부인용·기각·각하·감경·취소. 목록 값이 비거나 이상하면 주문에서 읽는다."""
    v = clean(result or "").replace(",", " ")
    o = order or ""
    for label, rx in (("일부인용", r"일부\s*인용"), ("각하", r"각하"), ("기각", r"기각"),
                      ("감경", r"감경"), ("취소", r"취소"), ("인용", r"인용")):
        if re.search(rx, v):
            return label
    for label, rx in (("각하", r"각하"), ("기각", r"기각"), ("감경", r"감경"),
                      ("인용", r"취소|인용")):
        if re.search(rx, o):
            return label
    if re.search(r"변경(?:한다|하여|하고)", o):
        return "감경"        # 원래 처분을 줄여 바꾸는 재결(영업정지 2개월 → 1개월, 정직 → 견책 등)
    return "기타"


def vgroup_adm(v):
    v = str(v or "")
    if "각하" in v:
        return "각하"
    if "기각" in v:
        return "기각"
    if re.search(r"인용|취소|감경|변경|무효", v):
        return "인용"
    return "기타"


ADM_HEADLINE = re.compile(r"^\s*(?:사건명|사건번호|재결일자|재결결과)\s")
ADM_HD = re.compile(r"^\s*(?:\d{1,2}\.\s*[^\n]{1,40}|[가-하]\.\s*[^\n]{1,40})\s*$", re.M)
ADM_LEAD = re.compile(r"^(?:그러나|따라서|그런데|다만|한편|그렇다면|이에|살피건대|위\s*사정|이를\s*종합)[^\s]*\s*,?\s*")
ADM_BAD = re.compile(r"^(?:다\s*음|사\s*건|청\s*구\s*인|피\s*청\s*구\s*인|○|◾|-|\*|※)")


def adm_summary_body(t):
    """재결요지 섹션은 대개 머리 4줄뿐 — 그 머리줄을 뺀 본문만 남긴다."""
    lines = [ln.strip() for ln in (t or "").split("\n") if ln.strip()]
    return "\n".join(ln for ln in lines if not ADM_HEADLINE.match(ln))


def adm_reason(t):
    return ADM_HD.sub("", (t or "").replace("\r", "")).strip()


def adm_part(reason, pat):
    """이유의 번호 절('1. 사건개요', '6. 결 론' …) 하나를 떼어 낸다."""
    t = reason or ""
    m = re.search(r"(?m)^\s*\d{1,2}\.\s*(?:" + pat + r")[^\n]*$", t)
    if not m:
        return ""
    rest = t[m.end():]
    ms = re.search(r"(?m)^\s*\d{1,2}\.\s*[가-하]", rest)
    if ms:
        rest = rest[:ms.start()]
    return rest.strip()


def adm_sents(text, cap=2400):
    out = []
    for p in kca_sents(adm_reason(text), cap):
        p = ADM_LEAD.sub("", p).strip()
        if len(p) >= 14:
            out.append(p)
    return out


def key_point_adm(reason, claim, name, avoid=""):
    av = (avoid or "").replace(" ", "")[:16]
    for src in (reason, claim):
        cands = [x for x in adm_sents(src, 2000) if not ADM_BAD.match(x)]
        if av:
            cands = [x for x in cands if x.replace(" ", "")[:16] != av]
        x = kca_pick_reason(cands, avoid=avoid, min_len=20)
        if x:
            return x
    return kca_tidy(name or "", 110)


def summary_adm(cat, name, kp, verdict, order_short, claim, reason, raw_reason=None):
    """행정심판재결례 3줄 요약 — ①무슨 일 ②중앙행정심판위원회가 따진 점 ③재결 결과"""
    syn = adm_part(raw_reason or reason, r"사건\s*(?:의\s*)?개요") or claim or reason
    s1 = kca_pick_first(adm_sents(syn, 1800))
    if not s1:
        s1 = f"{name} 사안입니다." if name else f"{CAT_NAME.get(cat, ('행정', ''))[0]} 행정심판 사안입니다."
    else:
        mreq = re.search(r"(취소|변경|확인|이행|원상회복|구제)한다[.\s]*$", s1)
        if mreq:
            s1 = s1[:mreq.start()] + mreq.group(1) + "해 달라고 요구했습니다."
        elif re.search(r"(?:하라|하시오|바라|청구한다)[.\s]*$", s1):
            s1 = re.sub(r"(?:하라|하시오|바라|청구한다)[.\s]*$", "라고 요구했습니다.", s1)
        elif not s1.endswith((".", "?", "…", "다", "요")):
            s1 = s1.rstrip(". ") + " 사안입니다."
    k = (kp or "").strip()
    if k and k.replace(" ", "")[:16] == s1.replace(" ", "")[:16]:
        k = ""
    if k:
        line2 = f"중앙행정심판위원회가 따진 것은 {k}"
        if not line2.endswith((".", "?", "요", "다", "…")):
            legal = bool(re.search(r"(여부|법리|의미|요건|성립|해석|기준|책임|정당|위법|효력|한계|해당|인정)", k))
            line2 += "." if legal else "입니다."
    else:
        line2 = f"{name}의 쟁점을 따졌습니다." if name else "행정심판 사안의 쟁점을 따졌습니다."
    line3 = f"재결은 {verdict}입니다." + (f" {order_short}" if order_short else "")
    return [s1, line2, line3]


# ── 법제처 법령해석례 (expc_*.json) ────────────────────────────────
# 원천: law.go.kr 법제처해석례 — 질의요지·회답·이유 원문 그대로.
# 분야: 안건명·질의요지 규칙에 걸리는 것만 기존 분야로, 나머지는 admin(행정·기타).
EXPC_EVIDENCE = ["관련 법령·시행령·조례 사본", "질의 배경이 된 사실관계 자료(계약서·처분서·통지서 등)",
                 "담당 부서 회신·질의 공문", "법제처 법령해석례 원문 출력본"]


def classify_expc(name, question="", answer=""):
    """법령해석례 분야 — 공식 안건명 기준(본문의 일반 법령 인용으로 쏠리지 않게)."""
    t = name or ""
    for cat, rx in ADM_RULES:
        if rx.search(t):
            return cat
    return "admin"


def expc_clean_notes(s):
    """질의요지 속 '(각주: … )'를 중첩 괄호까지 통째로 뺀다."""
    s = s or ""
    out, i = [], 0
    while True:
        k = s.find("(각주:", i)
        if k < 0:
            out.append(s[i:])
            break
        out.append(s[i:k])
        depth, j = 0, k
        while j < len(s):
            if s[j] == "(":
                depth += 1
            elif s[j] == ")":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
            j += 1
        i = j
    return "".join(out)


EXPC_BAD = re.compile(r"^(?:제\s*\d+\s*조|이\s*법에서\s*사용하는\s*용어|＜|\[)")
EXPC_LEAD = re.compile(r"^(?:그리고|먼저|또한|아울러|결국|우선|나아가)\s*,?\s*")
EXPC_REQ = re.compile(r"^(?:민원인|[가-힣]+부|[가-힣]+청|[가-힣]+위원회|[가-힣]+시|[가-힣]+도|[가-힣]+구|\S+특별시|\S+광역시)\s*-\s*")


def expc_strip_parens(s, maxlen=120):
    """질의요지를 짧게 줄일 때 괄호 주석(…이하 …라 함, 각주, 관련 조문 등)을 덜어 낸다."""
    s = s or ""
    out, i = [], 0
    while i < len(s):
        if s[i] == "(":
            depth, j = 0, i
            while j < len(s):
                if s[j] == "(":
                    depth += 1
                elif s[j] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if j < len(s) and j - i - 1 <= maxlen:
                i = j + 1
                continue
        out.append(s[i])
        i += 1
    return "".join(out)


def expc_sents(text, cap=2400):
    return [EXPC_LEAD.sub("", x).strip() for x in adm_sents(text, cap)]


def expc_q_short(question, name=""):
    """질의요지 — 마지막 문단(실제로 물은 '…인지?' 문장)을 고르고, 앞의 법조문 나열은 덜어 낸다."""
    t = expc_clean_notes(question or "").strip()
    if re.search(r"＜\s*질의\s*배경\s*＞|\[\s*질의\s*배경\s*\]|질의\s*배경", t):
        t = re.split(r"＜\s*질의\s*배경\s*＞|\[\s*질의\s*배경\s*\]|질의\s*배경", t)[0].strip()
    paras = [re.sub(r"\s+", " ", p).strip() for p in t.split("\n") if p.strip()]
    last = paras[-1] if paras else t
    if not last:
        last = EXPC_REQ.sub("", name or "")
    last = re.sub(r"\s+", " ", last).strip()
    if len(last) > 120:
        short = expc_strip_parens(last)
        short = re.sub(r"\s+", " ", short).strip(" ,·")
        if len(short) >= 30:
            last = short
    if len(last) > 130:
        n = len(last)
        win0 = max(0, n - 150)
        search = last[win0:max(win0, n - 68)]
        cuts = [m.end() for m in re.finditer(r"(?:,\s+|바\s+|고\s+|며\s+|한편\s*|그런데\s*|다만\s*|경우\s+)", search)]
        if cuts:
            cand = last[win0 + cuts[-1]:].strip()
            if 40 <= len(cand) <= 132:
                last = cand
        if len(last) > 135:
            last = last[-135:].strip()
            sp = last.find(" ")
            if 0 < sp < 30:
                last = last[sp + 1:].strip()
    return kca_tidy(last, 125)


def expc_answer_short(answer):
    sents = expc_sents(answer or "", 900)
    if sents:
        return kca_tidy(sents[0], 110)
    return kca_tidy(answer or "", 110)


def key_point_expc(reason, question, name, avoid=""):
    import difflib
    av = re.sub(r"[\s,.“”\"'()]", "", avoid or "")
    sents = expc_sents(reason or "", 6000)
    cands = []
    for i, x in enumerate(sents):
        if ADM_BAD.match(x) or EXPC_BAD.match(x):
            continue
        x2 = kca_tidy(x, 115)
        if len(x2) < 24:
            continue
        nx = re.sub(r"[\s,.“”\"'()]", "", x2)
        if av and (nx[:20] in av or av[:20] in nx or
                   difflib.SequenceMatcher(None, nx, av).ratio() > 0.55):
            continue
        sc = 0.0
        if re.match(r"^(?:따라서|그러므로|그렇다면|결국|이\s*사안|종합하면|위\s*규정|이러한)", x):
            sc += 4
        if re.search(r"타당|해석|적용|해당|위반|의무|권한|책임|가능|어렵|해야|할\s*수\s*(?:있|없)|아니", x2):
            sc += 2
        if re.search(r"규정하고\s*(?:있고|있으며|있는바)", x2):
            sc -= 2
        if x2.endswith("…"):
            sc -= 1
        if i == 0:
            sc += 0.5
        cands.append((sc, -i, x2))
    if cands:
        best = max(cands)
        if best[0] >= 2:
            return best[2]
    x = kca_pick_reason(sents, avoid=avoid, min_len=22)
    if x:
        return x
    return kca_tidy(EXPC_REQ.sub("", name or ""), 110)


def expc_law_name(name, question=""):
    m = re.search(r"「([^」]{2,45})」", (name or "") + " " + (question or "")[:300])
    return m.group(1).strip() if m else ""


def summary_expc(name, qshort, kp, ashort):
    """법령해석례 3줄 요약 — ①무엇을 물었나 ②어느 법령의 적용 기준인가 ③회답"""
    nm = EXPC_REQ.sub("", name or "")
    line1 = qshort or kca_tidy(nm, 108) or "법령 해석을 물은 사안입니다."
    if line1 and not line1.endswith(("?", ".", "…", "다", "요")):
        line1 += "?"
    law = expc_law_name(nm, kp or "")
    if law:
        line2 = f"법제처가 따진 것은 「{law}」의 적용 기준입니다."
    elif nm:
        line2 = f"법제처가 {kca_tidy(nm, 90)}의 쟁점을 법령에 비추어 따졌습니다."
    else:
        line2 = "법제처가 법령 적용의 쟁점을 따졌습니다."
    if ashort:
        line3 = f"회답은 {ashort}"
        if not line3.endswith((".", "?", "요", "다", "…")):
            line3 += "."
    else:
        line3 = "자세한 내용은 법제처 법령해석례 원문을 참고하세요."
    return [line1, line2, line3]


def load_curated():
    p = os.path.join(ROOT, "data", "curated.json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    return {}


G_CURATED = {}
G_FEATURED = []


def _src_prec():
    items = []
    rich = []
    for path in sorted(glob.glob(os.path.join(RAW, "prec_*.json"))):
        r = json.load(open(path, encoding="utf-8"))
        case_no = clean(r.get("case_no"))
        raw_name = r.get("case_name") or ""
        name = clean(raw_name)
        name = re.sub(r"\[[^\]]*\]$", "", name).strip()
        bsum = bsum_of(raw_name)
        issues = clean(r.get("issues"))
        holding = clean(r.get("holding"))
        if holding.startswith("【"):
            holding = LABEL_RE.sub("", holding)
        given = r.get("category")
        if given == "skip":
            continue
        newset = given in NEW_CATS or given == "criminal2"
        if len(holding) < 120 and len(issues) < 150:
            continue      # 요지도 판시사항도 너무 짧으면(심리불속행 등) 싣지 않는다
        auto_cat, by_name = classify_why(case_no, name, issues[:600])
        hint = CAT_HINT.get(given)
        if given == "criminal2":
            cat = "criminal"
        elif given in SPECIFIC and (hint and hint.search(name + " " + issues[:700] + " " + holding[:700])):
            cat = given        # 생활 분야 검색으로 모은 사건은 그 분야로 (해고→행정, 교통사고→형사로 새지 않게)
        elif given in SPECIFIC and auto_cat in ALLOW_AUTO.get(given, set()) and not by_name:
            cat = given
        else:
            cat = auto_cat
        court, date, kind = court_of(r.get("header") or "")
        if not court:
            court = "법원"
        order = extract_order(r.get("full"))
        verdict = verdict_of(case_no, cat, order, holding)
        kp = key_point_of(issues) or first_sentence(holding, 100)
        cid = r["seq"]
        cur = G_CURATED.get(cid) or {}
        order_short = order.split("다.")[0] + "다." if "다." in order else order
        order_short = clean(order_short)[:150]
        auto = summary_of(cat, name, court, date, kind, kp, verdict, order_short, issues,
                          holding, r.get("full") or "", bsum)
        summary = cur.get("summary") or auto
        a, b = comic_of(cat, kp, holding, verdict, order, issues, name, r.get("full") or "", cid, summary=summary)
        snip = clean(re.sub(r"^\d+\.\s*", "", order_short or ""))
        if len(snip) < 24:
            snip = kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        # 검색 꼬리표 — 이름·카드에 이미 보이는 말은 빼고, 본문(판시사항·요지)의 생활 낱말만
        body = name + " " + kp + " " + issues + " " + holding
        tags = tag_text(body, VOCAB, VOCAB_ALL)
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
            "tags": tags,
            "snip": snip,
            "o": order_short,
            "feat": (G_FEATURED.index(cid) + 1) if cid in G_FEATURED else 0,
        }
        full = {
            "id": cid,
            "order": order[:1200],
            "issues": issues[:6000],
            "holding": holding[:7000],
            "summary": summary,
            "key_point": kp,
            "form_q": light["form_q"],
            "comic_a": light["comic_a"],
            "comic_b": light["comic_b"],
            "kind": light["kind"],
        }
        rich.append(full)
        items.append(light)

    # ── 하급심(1·2심) 판례 (data/raw/low_*.json) ──────────────────
    return items, rich


def _src_low():
    items = []
    rich = []
    for path in sorted(glob.glob(os.path.join(RAW, "low_*.json"))):
        if not re.match(r"^low_\d+\.json$", os.path.basename(path)):
            continue
        r = json.load(open(path, encoding="utf-8"))
        cid = str(r.get("seq") or "")
        if not cid:
            continue
        raw_name = r.get("case_name") or ""
        name = clean(raw_name)
        name = re.sub(r"\[[^\]]*\]$", "", name).strip()
        if not name:
            continue
        bsum = bsum_of(raw_name)
        case_no = clean(r.get("case_no"))
        date = r.get("date") or ""
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            continue
        court = r.get("court") or "법원"
        issues = clean(r.get("issues"))
        holding = clean(r.get("holding"))
        if holding.startswith("【"):
            holding = LABEL_RE.sub("", holding)
        fulltext = r.get("full") or ""
        reason = ""
        if len(holding) < 120 and len(issues) < 150:
            reason = low_reason(fulltext) or clean(fulltext)
        elif len(holding) + len(issues) < 500:
            reason = low_reason(fulltext)      # 요지가 짧으면 전문의 이유도 함께 보여 준다
        if len(holding) < 120 and len(issues) < 150 and len(reason) < 120:
            continue          # 판시사항·요지·전문 어느 것도 없으면 싣지 않는다
        cat = classify_low(court, case_no, name, issues[:600])
        order = extract_order(fulltext)
        kind = r.get("kind") or "판결"
        verdict = verdict_of(case_no, cat, order, holding or reason, pfx_crim_low)
        verdict = verdict_low_post(verdict, order)
        kp = key_point_of(issues) or first_sentence(holding, 100)
        if not kp:
            kp = low_kp(reason, cat) or first_sentence(reason, 100) or name[:110]
        order_short = order.split("다.")[0] + "다." if "다." in order else order
        order_short = clean(order_short)[:150]
        summary = summary_of(cat, name, court, date, kind, kp, verdict, order_short, issues,
                             holding, fulltext, bsum)
        a, b = comic_of(cat, kp, holding or reason[:1500], verdict, order, issues, name,
                        fulltext, cid, summary=summary)
        snip = clean(re.sub(r"^\d+\.\s*", "", order_short or ""))
        if len(snip) < 24:
            snip = kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        body = name + " " + kp + " " + issues + " " + holding + " " + reason[:1500]
        tags = tag_text(body, VOCAB, VOCAB_ALL)
        src = r.get("src") or f"https://www.law.go.kr/LSW/precInfoP.do?precSeq={cid}&viewCls=precInfoP"
        fq = form_q(cat, name)
        light = {
            "id": cid, "cat": cat, "catnm": CAT_NAME[cat][0], "name": name,
            "court": court, "date": date, "kind": kind, "case_no": case_no,
            "verdict": verdict, "vgroup": VGROUP.get(verdict, "기타"),
            "key_point": kp, "summary": summary, "form_q": fq,
            "evidence": EVIDENCE.get(cat, []), "comic_a": a, "comic_b": b,
            "src": src, "tags": tags, "snip": snip, "o": order_short, "feat": 0,
            "low": True,
        }
        fullchunk = {
            "id": cid, "order": order[:1200], "issues": issues[:6000],
            "holding": holding[:7000], "reason": reason[:2400],
            "summary": summary, "key_point": kp, "form_q": fq,
            "comic_a": a, "comic_b": b, "kind": kind,
            "court": court, "date": date, "case_no": case_no, "name": name,
            "low": True, "src": src,
        }
        rich.append(fullchunk)
        items.append(light)

    # ── 헌법재판소 결정례 (data/raw/detc_*.json) ──────────────────
    return items, rich


def _src_detc():
    items = []
    rich = []
    for path in sorted(glob.glob(os.path.join(RAW, "detc_*.json"))):
        if os.path.basename(path) == "detc_list.json":
            continue
        r = json.load(open(path, encoding="utf-8"))
        cid = "d" + str(r.get("detc_seq") or "")
        if cid == "d":
            cid = str(r.get("seq") or "")
        raw_name = r.get("case_name") or ""
        name = clean(re.sub(r"^[\d,]+\s+", "", raw_name))
        name = re.sub(r"\[[^\]]*\]$", "", name).strip()
        if not name or not cid:
            continue
        case_no = clean(r.get("case_no"))
        ds = str(r.get("date") or "")
        if re.match(r"^\d{8}$", ds):
            date = f"{ds[:4]}-{ds[4:6]}-{ds[6:]}"
        else:
            date = ds or ""
        court = "헌법재판소"
        kind = "결정"
        issues = strip_cc_junk(clean(r.get("issues")))
        holding = strip_cc_junk(clean(r.get("holding")))
        full = strip_cc_junk(r.get("full") or "")
        order = strip_cc_junk(clean(r.get("order"))) or extract_cc_section(full, "주\\s*문", "이\\s*유")
        reason = strip_cc_junk(r.get("reason") or "") or extract_cc_section(full, "이\\s*유")
        if len(issues) + len(holding) + len(reason) + len(full) < 120:
            continue        # 원문이 거의 빈 항목은 싣지 않는다
        cat = classify_detc(name)
        verdict = verdict_detc(r.get("result"), order, full)
        vg = vgroup_detc(verdict)
        if issues:
            kp = key_point_of(issues)
        elif holding:
            kp = cc_first_sentence(holding, 110)
        else:
            kp = ""
        if not kp:
            kp = name[:110]
        kp = cc_lead_off(kp)
        order_short = order.split("다.")[0] + "다." if "다." in order else order
        order_short = clean(order_short)[:150]
        auto = summary_detc(cat, name, court, date, kind, kp, verdict, order_short, issues, holding, reason, full)
        summary = auto
        a, b = comic_of(cat, kp, holding or reason[:1500], verdict, order, issues, name, full, cid, summary=summary)
        snip = clean(re.sub(r"^\d+\.\s*", "", order_short or ""))
        if len(snip) < 24:
            snip = kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        body = name + " " + kp + " " + issues + " " + holding + " " + reason[:1500]
        tags = tag_text(body, VOCAB, VOCAB_ALL)
        src = r.get("src") or f"https://www.law.go.kr/LSW/detcInfoP.do?detcSeq={cid[1:]}"
        light = {
            "id": cid,
            "cat": cat,
            "catnm": CAT_NAME[cat][0],
            "name": name,
            "court": court,
            "date": date,
            "kind": kind,
            "case_no": case_no,
            "verdict": verdict,
            "vgroup": vg,
            "key_point": kp,
            "summary": summary,
            "form_q": form_q(cat, name),
            "evidence": EVIDENCE.get(cat, []),
            "comic_a": a,
            "comic_b": b,
            "src": src,
            "tags": tags,
            "snip": snip,
            "o": order_short,
            "feat": 0,
            "cc": True,
        }
        fullchunk = {
            "id": cid,
            "order": order[:1800],
            "issues": issues[:6000],
            "holding": holding[:7000],
            "reason": reason[:6000],
            "summary": summary,
            "key_point": kp,
            "form_q": light["form_q"],
            "comic_a": light["comic_a"],
            "comic_b": light["comic_b"],
            "kind": kind,
            "cc": True,
            "src": src,
        }
        rich.append(fullchunk)
        items.append(light)

    # ── 한국소비자원 소비자분쟁조정위원회 결정사례 (data/raw/kca_*.json) ──
    return items, rich


def _src_kca():
    items = []
    rich = []
    for path in sorted(glob.glob(os.path.join(RAW, "kca_*.json"))):
        if os.path.basename(path) == "kca_list.json":
            continue
        r = json.load(open(path, encoding="utf-8"))
        seq = str(r.get("seq") or "")
        if not seq:
            continue
        name = clean(r.get("title") or "")
        name = re.sub(r"^\[([^\]]*)\]\s*", r"\1 ", name).strip()
        if not name or "사례집" in name:
            continue          # 사례집 PDF 묶음 안내 페이지는 개별 결정이 아니라 제외
        cid = "kca" + seq
        pdf = r.get("pdf_sections") or {}
        if pdf:
            synopsis = kca_text(kca_unwrap(pdf.get("사건개요") or ""))
            claim = kca_text(kca_unwrap(pdf.get("당사자주장") or ""))
            judgment = kca_text(kca_unwrap(pdf.get("판단") or ""))
            decision = kca_text(kca_unwrap(pdf.get("결정사항") or ""))
            law = ""
        else:
            synopsis = kca_text(r.get("synopsis") or "")
            claim = kca_text(r.get("claim") or "")
            judgment = kca_text(r.get("judgment") or "")
            decision = kca_text(r.get("decision") or "")
            law = kca_text(r.get("law") or "")
        if len(synopsis) + len(claim) + len(judgment) + len(decision) < 80:
            continue
        date = str(r.get("date") or "")
        m = re.match(r"(\d{4})[.\-/ ]?\s*(\d{1,2})[.\-/ ]?\s*(\d{1,2})", date)
        if m:
            date = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        cats = r.get("cats") or []
        cat = classify_kca(name, cats, synopsis, judgment)
        verdict = verdict_kca(decision, judgment)
        vg = vgroup_kca(verdict)
        kp = key_point_kca(judgment, claim, decision, name)
        ds = kca_sents(decision, 600)
        order_short = clean(re.sub(r"^\d+\.\s*", "", ds[0])) if ds else ""
        order_short = kca_tidy(plain_party(order_short, cat), 150)
        if not order_short:
            order_short = kp
        summary = summary_kca(cat, name, synopsis, claim, judgment, decision, verdict)
        a, b = comic_of(cat, kp, judgment[:1800], verdict, decision[:1200], claim[:1500], name,
                        claim[:800] + " " + judgment[:800] + " " + decision[:400], cid, summary=summary)
        snip = clean(re.sub(r"^\d+\.\s*", "", order_short or ""))
        if len(snip) < 24:
            snip = kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        body = name + " " + synopsis + " " + claim + " " + judgment[:2500] + " " + decision + " " + law
        tags = tag_text(body, VOCAB, VOCAB_ALL)
        src = f"https://www.kca.go.kr/odr/cm/cm/boardsDtl.do?seq={seq}&brdId=00000007"
        fq = form_q(cat, name)
        light = {
            "id": cid,
            "cat": cat,
            "catnm": CAT_NAME[cat][0],
            "name": name,
            "court": "소비자분쟁조정위원회",
            "date": date,
            "kind": "조정결정",
            "case_no": f"사례 {r.get('row_no', '')}".strip(),
            "verdict": verdict,
            "vgroup": vg,
            "key_point": kp,
            "summary": summary,
            "form_q": fq,
            "evidence": EVIDENCE.get(cat, []),
            "comic_a": a,
            "comic_b": b,
            "src": src,
            "tags": tags,
            "snip": snip,
            "o": order_short,
            "feat": 0,
            "kca": True,
        }
        fullchunk = {
            "id": cid,
            "kca": True,
            "synopsis": synopsis[:6000],
            "claim": claim[:5000],
            "judgment": judgment[:8000],
            "decision": decision[:4000],
            "law": law[:2000],
            "summary": summary,
            "key_point": kp,
            "form_q": fq,
            "comic_a": a,
            "comic_b": b,
            "kind": "조정결정",
            "verdict": verdict,
            "court": "소비자분쟁조정위원회",
            "date": date,
            "case_no": light["case_no"],
            "name": name,
            "cats": cats,
            "pdf": bool(pdf),
            "src": src,
        }
        rich.append(fullchunk)
        items.append(light)

    # ── 금융감독원 금융분쟁조정위원회 결정례·분쟁조정사례 (data/raw/fss_*.json) ──
    return items, rich


def _src_fss():
    items = []
    rich = []
    fss_src = {}
    for path in sorted(glob.glob(os.path.join(RAW, "fss*.json"))):
        r = json.load(open(path, encoding="utf-8"))
        cid = str(r.get("id") or "")
        if not cid or not cid.startswith("fss"):
            continue
        is_case = r.get("type") == "case"
        name = clean(r.get("title") or "")
        if not name or "사례집" in name:
            continue
        date = str(r.get("date") or "")
        m = re.match(r"(\d{4})[.\-/ ]?\s*(\d{1,2})[.\-/ ]?\s*(\d{1,2})", date)
        if m:
            date = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        area = clean(r.get("area") or "")
        kind_l = clean(r.get("kind") or "")
        case_no = clean(r.get("case_no") or "")
        court = "금융분쟁조정위원회"
        if is_case:
            synopsis = kca_text(r.get("summary") or "")
            claim = kca_text(r.get("issue") or "")
            judgment = kca_text(r.get("result") or "")
            decision = kca_text(r.get("tip") or "")
            order_txt = ""
        else:
            order_txt = kca_text(r.get("order") or "")
            claim = kca_text(r.get("claim") or "")
            judgment = kca_text(r.get("reason") or "")
            synopsis = ""
            decision = order_txt
        if len(synopsis) + len(claim) + len(judgment) + len(order_txt) < 60 and not is_case:
            continue
        cat = classify_fss("" if is_case else area, kind_l, name, claim, judgment)
        verdict = clean(r.get("verdict") or ("조정사례" if is_case else "조정결정"))
        if is_case and verdict not in ("조정사례", "조정결정", "기각", "각하"):
            verdict = "조정사례"
        vg = vgroup_fss(verdict)
        kp = key_point_fss(order_txt, judgment, claim, name, case_no)
        ds = kca_sents(order_txt or judgment or synopsis, 600)
        order_short = ""
        if not is_case:
            order_short = clean(re.sub(r"^\d+\.\s*", "", ds[0])) if ds else ""
            order_short = kca_tidy(plain_party(order_short, cat), 150)
        if not order_short:
            order_short = kp
        summary = summary_fss(r, cat, name, verdict)
        a, b = comic_of(cat, kp, judgment[:1800], verdict, (order_txt or decision)[:1200],
                        claim[:1500], name, claim[:800] + " " + judgment[:800] + " " + (order_txt or "")[:400], cid, summary=summary)
        snip = clean(re.sub(r"^\d+\.\s*", "", order_short or ""))
        if len(snip) < 24:
            snip = kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        body = name + " " + area + " " + kind_l + " " + synopsis + " " + claim + " " + judgment[:2500] + " " + order_txt
        tags = tag_text(body, VOCAB, VOCAB_ALL)
        src = clean(r.get("url") or "https://www.fss.or.kr/")
        fss_src[cid] = src
        fq = form_q(cat, name)
        kind_nm = "분쟁조정사례" if is_case else "조정결정"
        light = {
            "id": cid,
            "cat": cat,
            "catnm": CAT_NAME[cat][0],
            "name": name,
            "court": court,
            "date": date,
            "kind": kind_nm,
            "case_no": case_no,
            "verdict": verdict,
            "vgroup": vg,
            "key_point": kp,
            "summary": summary,
            "form_q": fq,
            "evidence": EVIDENCE.get(cat, []),
            "comic_a": a,
            "comic_b": b,
            "src": src,
            "tags": tags,
            "snip": snip,
            "o": order_short,
            "feat": 0,
            "fss": True,
        }
        fullchunk = {
            "id": cid,
            "fss": True,
            "type": "case" if is_case else "decision",
            "summary": summary,
            "key_point": kp,
            "form_q": fq,
            "comic_a": a,
            "comic_b": b,
            "kind": kind_nm,
            "verdict": verdict,
            "court": court,
            "date": date,
            "case_no": case_no,
            "name": name,
            "area": area,
            "bkind": kind_l,
            "src": src,
        }
        if is_case:
            fullchunk.update({
                "민원내용": synopsis[:4000],
                "쟁점": claim[:2000],
                "처리결과": judgment[:4000],
                "유의사항": decision[:2000],
            })
        else:
            fullchunk.update({
                "order": order_txt[:4000],
                "claim": claim[:3000],
                "reason": judgment[:9000],
            })
        rich.append(fullchunk)
        items.append(light)

    # ── 국민권익위원회 중앙행정심판위원회 행정심판재결례 (data/raw/adm_*.json) ──
    return items, rich, fss_src


def _src_adm():
    items = []
    rich = []
    for path in sorted(glob.glob(os.path.join(RAW, "adm_*.json"))):
        if os.path.basename(path) == "adm_list.json":
            continue
        r = json.load(open(path, encoding="utf-8"))
        seq = str(r.get("seq") or r.get("decc_seq") or "")
        if not seq:
            continue
        cid = "adm" + seq
        name = clean(re.sub(r"\s+", " ", r.get("name") or ""))
        name = re.sub(r"\[[^\]]*\]$", "", name).strip()
        if not name:
            continue
        case_no = clean(r.get("case_no") or "")
        date = str(r.get("date") or "")
        if re.match(r"^\d{8}$", date):
            date = f"{date[:4]}-{date[4:6]}-{date[6:]}"
        elif not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            date = ""
        order = clean(r.get("order") or "")
        claim = kca_text(r.get("claim") or "")
        raw_reason = kca_text(r.get("reason") or "")
        reason = adm_reason(raw_reason)
        if len(order) + len(claim) + len(reason) < 120:
            continue        # 원문이 거의 빈 항목은 싣지 않는다
        cat = classify_adm(name, claim, reason[:600])
        verdict = verdict_adm(r.get("result"), order)
        vg = vgroup_adm(verdict)
        kp = key_point_adm(reason, claim, name)
        ds = adm_sents(order, 600)
        order_short = clean(re.sub(r"^\d+\.\s*", "", ds[0])) if ds else ""
        order_short = kca_tidy(plain_party(order_short, cat), 150)
        if not order_short:
            order_short = kp
        summary = summary_adm(cat, name, kp, verdict, order_short, claim, reason, raw_reason)
        a, b = comic_of(cat, kp, reason[:1800], verdict, order[:1200], claim[:1500], name,
                        claim[:800] + " " + reason[:800] + " " + order[:400], cid, summary=summary)
        snip = clean(re.sub(r"^\d+\.\s*", "", order_short or ""))
        if len(snip) < 24:
            snip = kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        body = name + " " + kp + " " + claim[:1200] + " " + reason[:2500] + " " + order
        tags = tag_text(body, VOCAB, VOCAB_ALL)
        src = clean(r.get("src") or f"https://www.law.go.kr/LSW/deccInfoP.do?deccSeq={seq}")
        court = clean(r.get("court") or r.get("org") or "국민권익위원회")
        if "국민권익위원회" in court:
            court = "국민권익위원회"        # 구형 재결례 머리에서 따온 이상한 기관명 보정
        org = clean(r.get("org") or court)
        if "국민권익위원회" in org:
            org = "국민권익위원회"
        fq = "이의신청서" if re.search(r"조세|세금|과세|재결세|재산세|취득세|등록세|소득세|법인세|상속세|증여세|부가가치세|지방세|관세", name) else "행정심판청구서"
        light = {
            "id": cid,
            "cat": cat,
            "catnm": CAT_NAME[cat][0],
            "name": name,
            "court": court,
            "date": date,
            "kind": "행정심판",
            "case_no": case_no,
            "verdict": verdict,
            "vgroup": vg,
            "key_point": kp,
            "summary": summary,
            "form_q": fq,
            "evidence": ADM_EVIDENCE,
            "comic_a": a,
            "comic_b": b,
            "src": src,
            "tags": tags,
            "snip": snip,
            "o": order_short,
            "feat": 0,
            "adm": True,
        }
        fullchunk = {
            "id": cid,
            "adm": True,
            "summary": summary,
            "key_point": kp,
            "form_q": fq,
            "comic_a": a,
            "comic_b": b,
            "kind": "행정심판",
            "verdict": verdict,
            "court": court,
            "org": org,
            "date": date,
            "case_no": case_no,
            "name": name,
            "src": src,
            "order": order[:4000],
            "claim": claim[:3000],
            "reason": reason[:9000],
        }
        rich.append(fullchunk)
        items.append(light)
    return items, rich


def _src_expc():
    items = []
    rich = []
    for path in sorted(glob.glob(os.path.join(RAW, "expc_*.json"))):
        if os.path.basename(path) == "expc_list.json":
            continue
        r = json.load(open(path, encoding="utf-8"))
        seq = str(r.get("seq") or "")
        if not seq:
            continue
        cid = "expc" + seq
        name = clean(re.sub(r"\s+", " ", r.get("name") or ""))
        name = re.sub(r"\[[^\]]*\]$", "", name).strip()
        if not name:
            continue
        case_no = clean(r.get("case_no") or "")
        date = str(r.get("date") or "")
        if re.match(r"^\d{8}$", date):
            date = f"{date[:4]}-{date[4:6]}-{date[6:]}"
        elif not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            date = ""
        question = clean(r.get("question") or "")
        answer = clean(r.get("answer") or "")
        reason = clean(r.get("reason") or "")
        ref_prec = clean(r.get("ref_prec") or "")
        if len(question) + len(answer) + len(reason) < 120:
            continue        # 원문이 거의 빈 항목은 싣지 않는다
        cat = classify_expc(name, question, answer)
        qshort = expc_q_short(question, name)
        ashort = expc_answer_short(answer)
        kp = qshort or key_point_expc(reason, question, name, avoid=ashort)
        verdict = "회답"
        vg = "기타"
        summary = summary_expc(name, qshort, kp, ashort)
        a, b = comic_of(cat, kp, answer[:1800], verdict, answer[:1200], question[:1500], name,
                        question[:800] + " " + reason[:800] + " " + answer[:400], cid, summary=summary)
        snip = ashort or kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        body = name + " " + kp + " " + question[:1200] + " " + reason[:2500] + " " + answer
        tags = tag_text(body, VOCAB, VOCAB_ALL)
        src = clean(r.get("src") or f"https://www.law.go.kr/LSW/expcInfoP.do?expcSeq={seq}")
        court = "법제처"
        org = clean(r.get("org") or "법제처")
        dept = clean(r.get("dept") or "")
        fq = form_q(cat, name)
        light = {
            "id": cid,
            "cat": cat,
            "catnm": CAT_NAME[cat][0],
            "name": name,
            "court": court,
            "date": date,
            "kind": "법령해석례",
            "case_no": case_no,
            "verdict": verdict,
            "vgroup": vg,
            "key_point": kp,
            "summary": summary,
            "form_q": fq,
            "evidence": EXPC_EVIDENCE,
            "comic_a": a,
            "comic_b": b,
            "src": src,
            "tags": tags,
            "snip": snip,
            "o": snip,
            "feat": 0,
            "expc": True,
        }
        fullchunk = {
            "id": cid,
            "expc": True,
            "summary": summary,
            "key_point": kp,
            "form_q": fq,
            "comic_a": a,
            "comic_b": b,
            "kind": "법령해석례",
            "verdict": verdict,
            "court": court,
            "org": org,
            "dept": dept,
            "date": date,
            "case_no": case_no,
            "name": name,
            "src": src,
            "question": question[:3000],
            "answer": answer[:1500],
            "reason": reason[:9000],
            "ref_prec": ref_prec[:2000],
        }
        rich.append(fullchunk)
        items.append(light)
    return items, rich



# ══ 7단계 신규 원천: 조세심판원 · 공정거래위원회 · 개인정보 분쟁조정 · 주택·상가 임대차 분쟁조정 ══
TAX_RULES = [
    ("estate", re.compile(r"양도소득세|양도세|취득세|재산세|종합부동산세|종부세|종합합산|주택|토지|부동산|임대|분양|재개발|재건축|조합|농지|임야|지방세|등록면허세|자동차세|주민세|도시지역분|재산분")),
    ("family", re.compile(r"상속세|증여세|상속|증여|배우자|유류분")),
    ("labor", re.compile(r"근로소득|원천징수|퇴직소득|산재|고용보험|연말정산")),
    ("civil", re.compile(r"부가가치세|부가세|법인세|종합소득세|소득세|관세|개별소비세|주세|인지세|교육세")),
]


def classify_tax(name, gist="", reason=""):
    t = name or ""
    for cat, rx in TAX_RULES:
        if rx.search(t):
            return cat
    for cat, rx in ADM_RULES:
        if rx.search(t):
            return cat
    return "admin"


def verdict_tax(order, gist=""):
    o = order or ""
    if re.search(r"각하", o) and re.search(r"기각", o):
        return "각하·기각"
    if re.search(r"각하", o):
        return "각하"
    if re.search(r"일부\s*인용", o):
        return "일부인용"
    if re.search(r"기각", o):
        return "기각"
    if re.search(r"취하", o):
        return "취하"
    if re.search(r"취소|경정|인용|무효|감액|환급", o):
        return "인용"
    return "기타"


def vgroup_tax(v):
    v = str(v or "")
    if "각하" in v:
        return "각하"
    if "기각" in v:
        return "기각"
    if re.search(r"인용|취소|경정|감액|환급|무효", v):
        return "인용"
    return "기타"


def new_sents(text, cap=2400):
    return kca_sents(kca_text(text), cap)


def key_point_tax(gist, name, reason):
    g0 = re.sub(r"(?<=[가-힣\)])o\s*\(", " / ", gist or "")
    g0 = re.sub(r"^\s*(?:o|○|●|·)\s*", "", g0)
    for part in re.split(r"\s*/\s*", g0):
        part = re.sub(r"^\s*(?:o|○|●|·)\s*", "", part).strip()
        if len(part) < 14:
            continue
        x = kca_tidy(part, 115)
        if len(x) >= 12:
            return x
    gs = new_sents(gist, 1200)
    if gs:
        x = kca_tidy(gs[0], 115)
        if len(x) >= 12:
            return x
    x = kca_pick_reason(new_sents(reason, 3000), min_len=22)
    if x:
        return x
    return kca_tidy(name or "", 110)


def summary_tax(name, kp, verdict, order_short, gist=""):
    nm = kca_tidy(name or "", 108)
    if nm and not nm.endswith(("?", ".", "…", "다", "요")):
        nm = nm + ("?" if re.search(r"(여부|당부|것인지|인지)$", nm) else " 사안입니다.")
    line1 = nm or "조세심판원 심판청구 사안입니다."
    if kp:
        line2 = f"조세심판원이 따진 것은 {kp}"
        if not line2.endswith((".", "?", "요", "다", "…")):
            line2 += "입니다."
    else:
        line2 = "조세심판원이 세금 부과처분의 적법성을 따졌습니다."
    line3 = f"심판결정은 {verdict}입니다." + (f" {order_short}" if order_short else "")
    return [line1, line2, line3]


def _src_tax():
    items, rich = [], []
    for path in sorted(glob.glob(os.path.join(RAW, "tax_*.json"))):
        if os.path.basename(path) == "tax_list.json":
            continue
        r = json.load(open(path, encoding="utf-8"))
        seq = str(r.get("seq") or "")
        if not seq:
            continue
        cid = "tax" + seq
        name = clean(re.sub(r"\s+", " ", r.get("name") or ""))
        name = re.sub(r"\[[^\]]*\]$", "", name).strip()
        if not name:
            continue
        case_no = clean(r.get("case_no") or "")
        date = str(r.get("date") or "")
        if re.match(r"^\d{8}$", date):
            date = f"{date[:4]}-{date[4:6]}-{date[6:]}"
        elif not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            date = ""
        gist = clean(r.get("gist") or "")
        order = clean(r.get("order") or "")
        claim = kca_text(r.get("claim") or "")
        reason = adm_reason(kca_text(r.get("reason") or ""))
        tax_item = clean(r.get("tax_item") or "")
        ref_dec = clean(r.get("ref_dec") or "")
        law = clean(r.get("law") or "")
        if len(gist) + len(order) + len(claim) + len(reason) < 80:
            continue
        cat = classify_tax(name, gist, reason[:400])
        verdict = verdict_tax(order, gist)
        vg = vgroup_tax(verdict)
        kp = key_point_tax(gist, name, reason)
        ds = new_sents(order, 600)
        order_short = clean(re.sub(r"^\d+\.\s*", "", ds[0])) if ds else ""
        order_short = kca_tidy(plain_party(order_short, cat), 150)
        if not order_short:
            order_short = kp
        summary = summary_tax(name, kp, verdict, order_short, gist)
        a, b = comic_of(cat, kp, gist[:1800] or reason[:1800], verdict, order[:1200], claim[:1500], name,
                        claim[:800] + " " + gist[:800] + " " + reason[:800], cid, summary=summary)
        snip = clean(re.sub(r"^\d+\.\s*", "", order_short or ""))
        if len(snip) < 24:
            snip = kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        body = name + " " + kp + " " + tax_item + " " + gist[:1200] + " " + order + " " + reason[:2000]
        tags = tag_text(body, VOCAB, VOCAB_ALL)
        src = clean(r.get("src") or f"https://www.law.go.kr/LSW/specialDeccInfoP.do?specialDeccSeq={seq}&trbClsCd=360101")
        fq = "이의신청서"
        light = {
            "id": cid, "cat": cat, "catnm": CAT_NAME[cat][0], "name": name,
            "court": "조세심판원", "date": date, "kind": "조세심판", "case_no": case_no,
            "verdict": verdict, "vgroup": vg, "key_point": kp, "summary": summary,
            "form_q": fq, "evidence": ADM_EVIDENCE, "comic_a": a, "comic_b": b,
            "src": src, "tags": tags, "snip": snip, "o": order_short, "feat": 0, "tax": True,
        }
        fullchunk = {
            "id": cid, "tax": True, "summary": summary, "key_point": kp, "form_q": fq,
            "comic_a": a, "comic_b": b, "kind": "조세심판", "verdict": verdict,
            "court": "조세심판원", "org": "조세심판원", "date": date, "case_no": case_no,
            "name": name, "src": src, "tax_item": tax_item[:120], "gist": gist[:500],
            "ref_dec": ref_dec[:120], "order": order[:450], "claim": claim[:200],
            "reason": reason[:1200], "law": law[:150],
        }
        rich.append(fullchunk)
        items.append(light)
    return items, rich


FTC_RULES = [
    ("build", re.compile(r"하도급|도급|건설|건축|시공|입찰|공사|골재|레미콘|엔지니어링")),
    ("insurance", re.compile(r"보험|금융|증권|은행|카드|저축은행")),
    ("medical", re.compile(r"의약품|의료|병원|제약|건강기능식품")),
    ("resale", re.compile(r"소비자|전자상거래|표시\s*광고|광고|방문판매|다단계|할부|청약철회|환불|통신판매|상품권|온라인")),
    ("civil", re.compile(r"가맹|대리점|유통|판매|공급|약관|계약|거래|재판매|판매가격|고객유인")),
]


def classify_ftc(name, gist="", reason=""):
    t = name or ""
    for cat, rx in FTC_RULES:
        if rx.search(t):
            return cat
    return "admin"


def verdict_ftc(order, gist, head):
    o = order or ""
    h = head or ""
    if "시정권고" in h or "시정권고" in o[:120]:
        return "시정권고"
    if re.search(r"기각", o):
        return "기각"
    if re.search(r"각하", o):
        return "각하"
    has_sm = "시정명령" in o or "시정명령" in gist
    has_gj = "과징금" in o or "과징금" in gist
    if has_sm and has_gj:
        return "시정명령·과징금"
    if has_gj:
        return "과징금"
    if has_sm:
        return "시정명령"
    if "경고" in o:
        return "경고"
    if "고발" in o:
        return "고발"
    return "의결"


def vgroup_ftc(v):
    v = str(v or "")
    if "각하" in v:
        return "각하"
    if "기각" in v:
        return "기각"
    return "인용"


def key_point_ftc(order, gist, reason, name):
    os_ = new_sents(order, 800)
    if os_:
        x = kca_tidy(os_[0], 115)
        if len(x) >= 14:
            return x
    gs = new_sents(gist, 1200)
    for g in gs:
        if re.match(r"^(?:사건번호|사건명|피심인|피\s*심\s*인|심의종결일)", g):
            continue
        x = kca_tidy(g, 115)
        if len(x) >= 14:
            return x
    x = kca_pick_reason(new_sents(reason, 3000), min_len=22)
    return x or kca_tidy(name or "", 110)


def summary_ftc(name, kp, verdict, order_short):
    nm = re.sub(r"\s*에\s*대한\s*건$", "", name or "").strip()
    line1 = (kca_tidy(nm, 100) + " 사안입니다.") if nm else "공정거래위원회 의결 사안입니다."
    if kp:
        line2 = f"공정거래위원회가 따진 것은 {kp}"
        if not line2.endswith((".", "?", "요", "다", "…")):
            line2 += "입니다."
    else:
        line2 = "공정거래위원회가 불공정거래 여부를 따졌습니다."
    line3 = f"의결은 {verdict}입니다." + (f" {order_short}" if order_short else "")
    return [line1, line2, line3]


def _src_ftc():
    items, rich = [], []
    for path in sorted(glob.glob(os.path.join(RAW, "ftc_*.json"))):
        if os.path.basename(path) == "ftc_list.json":
            continue
        r = json.load(open(path, encoding="utf-8"))
        seq = str(r.get("seq") or "")
        if not seq:
            continue
        cid = "ftc" + seq
        name = clean(re.sub(r"\s+", " ", r.get("name") or ""))
        if not name:
            continue
        case_no = clean(r.get("case_no") or "")
        date = str(r.get("date") or "")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            date = ""
        gist = clean(r.get("gist") or "")
        order = clean(r.get("order") or "")
        claim = kca_text(r.get("claim") or "")
        reason = adm_reason(kca_text(r.get("reason") or ""))
        extra = clean(r.get("extra") or "")
        head = clean(r.get("head") or "")
        if len(gist) + len(order) + len(claim) + len(reason) < 80:
            continue
        cat = classify_ftc(name, gist, reason[:300])
        verdict = verdict_ftc(order, gist, head)
        vg = vgroup_ftc(verdict)
        kp = key_point_ftc(order, gist, reason, name)
        ds = new_sents(order, 600)
        order_short = clean(re.sub(r"^\d+\.\s*", "", ds[0])) if ds else ""
        order_short = kca_tidy(plain_party(order_short, cat), 150)
        if not order_short:
            order_short = kp
        summary = summary_ftc(name, kp, verdict, order_short)
        a, b = comic_of(cat, kp, order[:1800] or reason[:1800], verdict, order[:1200], claim[:1500], name,
                        gist[:800] + " " + reason[:800], cid, summary=summary)
        snip = clean(re.sub(r"^\d+\.\s*", "", order_short or ""))
        if len(snip) < 24:
            snip = kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        body = name + " " + kp + " " + gist[:1000] + " " + order + " " + reason[:2000]
        tags = tag_text(body, VOCAB, VOCAB_ALL)
        src = clean(r.get("src") or f"https://www.law.go.kr/LSW/ftcInfoP.do?ftcSeq={seq}&cmtClsCd=460101")
        fq = form_q(cat, name)
        light = {
            "id": cid, "cat": cat, "catnm": CAT_NAME[cat][0], "name": name,
            "court": "공정거래위원회", "date": date, "kind": "공정위 결정", "case_no": case_no,
            "verdict": verdict, "vgroup": vg, "key_point": kp, "summary": summary,
            "form_q": fq, "evidence": EVIDENCE.get(cat, []), "comic_a": a, "comic_b": b,
            "src": src, "tags": tags, "snip": snip, "o": order_short, "feat": 0, "ftc": True,
        }
        fullchunk = {
            "id": cid, "ftc": True, "summary": summary, "key_point": kp, "form_q": fq,
            "comic_a": a, "comic_b": b, "kind": "공정위 결정", "verdict": verdict,
            "court": "공정거래위원회", "org": "공정거래위원회", "date": date, "case_no": case_no,
            "name": name, "src": src, "head": head[:150], "gist": gist[:350],
            "order": order[:400], "claim": claim[:200], "reason": reason[:800], "extra": extra[:150],
        }
        rich.append(fullchunk)
        items.append(light)
    return items, rich


def classify_pipc(name, violation="", synopsis=""):
    v = violation or ""
    if re.search(r"유출|누설|해킹|안전조치|훼손", v):
        return "civil"
    if re.search(r"동의 없는|수집|이용|제공|목적 외|과도한", v):
        return "civil"
    if re.search(r"열람|정정|삭제|처리정지|동의철회", v):
        return "admin"
    return "civil"


def dehtml(s):
    """게시판 본문에 섞여 오는 HTML(이중 이스케이프 포함)을 걷어 낸다 — 개인정보 조정사례용."""
    s = _html.unescape(s or "")
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|li|tr|h[1-6])>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = _html.unescape(s).replace("\u200b", "").replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s)
    return s.strip()


def pipc_split(text, result="", judgment=""):
    t = dehtml(text)
    i1 = re.search(r"(?:❍|○|o)\s*사건\s*개요\s*[:：]?", t)
    i2 = re.search(r"(?:❍|○|o)\s*위원회\s*판단\s*[:：]?\s*", t)
    syn, jud, res = "", "", dehtml(result)
    if i1:
        end = i2.start() if i2 and i2.start() > i1.end() else len(t)
        syn = t[i1.end():end].strip()
    if i2:
        tail = t[i2.end():]
        nl = tail.find("\n")
        first = tail[:nl].strip() if nl >= 0 else tail.strip()
        rest = tail[nl + 1:].strip() if nl >= 0 else ""
        if first and len(first) <= 40:
            if not res:
                res = first
            jud = rest
        else:
            jud = tail.strip()
    if not jud:
        jud = dehtml(judgment) or t
    return syn, jud, res


def verdict_pipc(result, judgment=""):
    r = (result or "") + " " + (judgment or "")[:200]
    if re.search(r"각하", r):
        return "각하"
    if re.search(r"기각", r):
        return "기각"
    if re.search(r"손해배상", r) and re.search(r"재발방지", r):
        return "손해배상·재발방지"
    if re.search(r"손해배상", r):
        return "손해배상"
    if re.search(r"재발방지|대책", r):
        return "재발방지"
    if re.search(r"조정성립", r):
        return "조정성립"
    if re.search(r"인용", r):
        return "인용"
    if result and len(result) <= 24 and not re.match(r"^[-–•]", result):
        return kca_tidy(result, 20)
    return "조정사례"


def vgroup_pipc(v):
    v = str(v or "")
    if "각하" in v:
        return "각하"
    if "기각" in v:
        return "기각"
    return "인용"


def key_point_pipc(synopsis, judgment, name):
    for src in (synopsis, judgment):
        x = kca_pick_first(new_sents(src, 1500))
        if x:
            return x
    x = kca_pick_reason(new_sents(judgment, 2000), min_len=22)
    return x or kca_tidy(name or "", 110)


def summary_pipc(name, kp, verdict, violation):
    nm = kca_tidy(name or "", 100)
    line1 = (nm + " 사안입니다.") if nm else "개인정보 분쟁조정 사안입니다."
    if kp:
        line2 = f"개인정보분쟁조정위원회가 따진 것은 {kp}"
        if not line2.endswith((".", "?", "요", "다", "…")):
            line2 += "입니다."
    else:
        line2 = "개인정보분쟁조정위원회가 개인정보 침해 여부를 따졌습니다."
    line3 = ("공개된 개인정보 분쟁조정 사례입니다." if verdict == "조정사례" else f"위원회 판단은 {verdict}입니다.") + (f" ({violation})" if violation else "")
    return [line1, line2, line3]


def _src_pipc():
    items, rich = [], []
    for path in sorted(glob.glob(os.path.join(RAW, "pipc_*.json"))):
        if os.path.basename(path) == "pipc_list.json":
            continue
        r = json.load(open(path, encoding="utf-8"))
        seq = str(r.get("seq") or "")
        if not seq:
            continue
        cid = "pipc" + seq
        name = clean(re.sub(r"\s+", " ", r.get("name") or ""))
        if not name:
            continue
        year = str(r.get("year") or "").strip()
        pdate = str(r.get("date") or "").strip()
        date = pdate if re.match(r"^\d{4}-\d{2}-\d{2}$", pdate) else year
        synopsis, judgment, result = pipc_split(r.get("text") or "", r.get("result") or "", r.get("judgment") or "")
        if len(synopsis) + len(judgment) < 60:
            synopsis = clean(kca_text(r.get("synopsis") or ""))
            judgment = clean(kca_text(r.get("judgment") or ""))
            result = clean(r.get("result") or "")
        violation = clean(r.get("violation") or "")
        if len(synopsis) + len(judgment) < 60:
            continue
        cat = classify_pipc(name, violation, synopsis)
        verdict = verdict_pipc(result, judgment)
        vg = vgroup_pipc(verdict)
        kp = key_point_pipc(synopsis, judgment, name)
        summary = summary_pipc(name, kp, verdict, violation)
        a, b = comic_of(cat, kp, (synopsis + " " + judgment)[:1800], verdict, "", synopsis[:1500], name,
                        synopsis[:800] + " " + judgment[:800], cid, summary=summary)
        snip = kca_tidy((synopsis.split("\n")[0] if synopsis else kp), SNIP_MAX)
        if len(snip) < 12:
            snip = kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        body = name + " " + kp + " " + violation + " " + synopsis[:1200] + " " + judgment[:1500]
        tags = tag_text(body, VOCAB, VOCAB_ALL)
        src = clean(r.get("src") or "https://kopico.go.kr/mng/exammngMain.do")
        fq = form_q(cat, name)
        case_no = f"{year} {r.get('kind') or '조정결정사례'}".strip()
        light = {
            "id": cid, "cat": cat, "catnm": CAT_NAME[cat][0], "name": name,
            "court": "개인정보분쟁조정위원회", "date": date, "kind": "개인정보 조정", "case_no": case_no,
            "verdict": verdict, "vgroup": vg, "key_point": kp, "summary": summary,
            "form_q": fq, "evidence": EVIDENCE.get(cat, []), "comic_a": a, "comic_b": b,
            "src": src, "tags": tags, "snip": snip, "o": snip, "feat": 0, "pipc": True,
        }
        fullchunk = {
            "id": cid, "pipc": True, "summary": summary, "key_point": kp, "form_q": fq,
            "comic_a": a, "comic_b": b, "kind": "개인정보 조정", "verdict": verdict,
            "court": "개인정보분쟁조정위원회", "org": "개인정보분쟁조정위원회", "date": date,
            "case_no": case_no, "name": name, "src": src, "violation": violation[:200],
            "result": result[:400], "synopsis": synopsis[:3000], "judgment": judgment[:4000],
        }
        rich.append(fullchunk)
        items.append(light)
    return items, rich


def _rent_parts(text):
    """임대차 조정사례 본문에서 사건개요·쟁점·조정 결과를 뽑는다."""
    t = kca_text(text)
    syn = ""
    m = re.search(r"(?:사건\s*개요|사실\s*관계)\s*\n?(.*?)(?=\n\s*(?:[가-힣]\s*\.\s*|[□■◈]|\d+\s*\.\s*)[^\n]{0,30}(?:의견|쟁점|관련|조정|판단)|" 
                  r"신청인[^\n]{0,12}의견|피신청인[^\n]{0,12}의견|\n\s*쟁점|$)", t, re.S)
    if m:
        syn = m.group(1).strip()
    kp = ""
    m = re.search(r"쟁점\s*\)?\s*[:：]?\s*\n?([^\n]{8,220})", t)
    if m:
        kp = m.group(1).strip()
        kp = re.split(r"\s+(?=\d+\s*\.\s)", kp)[0].strip()
    res = ""
    m = re.search(r"조정\s*결과\s*[:：]?\s*\n?([^\n]{4,260})", t)
    if m:
        res = m.group(1).strip()
    if not res:
        m = re.search(r"조정\s*주문\s*\n?([^\n]{4,260})", t)
        if m:
            res = m.group(1).strip()
    return syn, kp, res


def verdict_rent(text, res=""):
    t = text or ""
    if re.search(r"조정\s*불성립|불성립", t):
        return "조정불성립"
    if re.search(r"기각", res or ""):
        return "기각"
    return "조정"


def vgroup_rent(v):
    v = str(v or "")
    if "불성립" in v or "기각" in v:
        return "기각"
    return "인용"


def _src_rent():
    items, rich = [], []
    paths = [p for p in glob.glob(os.path.join(RAW, "rent*.json")) if os.path.basename(p) != "rent_list.json"]
    paths += glob.glob(os.path.join(RAW, "reb*.json"))
    for path in sorted(paths):
        r = json.load(open(path, encoding="utf-8"))
        cid = str(r.get("id") or "")
        if not cid:
            continue
        is_hl = r.get("src") == "hl"
        name = clean(re.sub(r"\s+", " ", r.get("name") or ""))
        text = clean(kca_text(r.get("text") or ""))
        if not name or len(text) < 60:
            continue
        date = str(r.get("date") or "")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            date = ""
        syn, kp_raw, res_raw = _rent_parts(text)
        cat = "estate"
        verdict = verdict_rent(text, res_raw)
        vg = vgroup_rent(verdict)
        kp = kca_tidy(kp_raw, 115) if kp_raw else ""
        if not kp:
            kp = kca_pick_first(new_sents(syn or text[:1200], 1200)) or kca_tidy(name, 110)
        res_short = kca_tidy(res_raw, 140) if res_raw else ""
        summary = [
            (kca_tidy(name, 100) + " 사안입니다."),
            (f"임대차분쟁조정위원회가 따진 것은 {kp}" + ("" if kp.endswith((".", "?", "요", "다", "…")) else "입니다.")),
            ("조정 결과는 " + res_short if res_short else "자세한 조정 내용은 원문을 참고하세요."),
        ]
        a, b = comic_of(cat, kp, (syn + " " + text)[:1800], verdict, res_short[:1200], syn[:1500], name,
                        syn[:800] + " " + text[:800], cid, summary=summary)
        snip = res_short or kp
        if len(snip) > SNIP_MAX:
            snip = snip[:SNIP_MAX].rstrip(" ,·") + "…"
        body = name + " " + kp + " " + (r.get("cat") or "") + " " + text[:2500]
        tags = tag_text(body, VOCAB, VOCAB_ALL)
        src = clean(r.get("url") or r.get("src") or "")
        court = "대한법률구조공단 임대차분쟁조정위원회" if is_hl else "한국부동산원·LH 임대차분쟁조정위원회"
        fq = form_q("estate", name)
        case_no = "임대차 조정사례"
        light = {
            "id": cid, "cat": cat, "catnm": CAT_NAME[cat][0], "name": name,
            "court": court, "date": date, "kind": "임대차 조정", "case_no": case_no,
            "verdict": verdict, "vgroup": vg, "key_point": kp, "summary": summary,
            "form_q": fq, "evidence": EVIDENCE["estate"], "comic_a": a, "comic_b": b,
            "src": src, "tags": tags, "snip": snip, "o": res_short or kp, "feat": 0, "rent": True,
        }
        fullchunk = {
            "id": cid, "rent": True, "summary": summary, "key_point": kp, "form_q": fq,
            "comic_a": a, "comic_b": b, "kind": "임대차 조정", "verdict": verdict,
            "court": court, "org": clean(r.get("org") or court), "date": date, "case_no": case_no,
            "name": name, "src": src, "rcat": clean(r.get("cat") or ""), "rkind": clean(r.get("kind") or ""),
            "synopsis": syn[:1500], "result_text": res_raw[:500], "text": text[:3500],
        }
        rich.append(fullchunk)
        items.append(light)
    return items, rich


def main():
    global VOCAB, VOCAB_ALL, G_CURATED, G_FEATURED
    curated = load_curated()
    G_FEATURED = curated.pop("__featured__", []) if isinstance(curated, dict) else []
    G_CURATED = curated
    VOCAB = load_vocab()
    VOCAB_ALL = list(enumerate(VOCAB))
    print("검색 꼬리표 사전", len(VOCAB), "개")
    _t0 = time.time()
    items = []
    rich = []
    FSS_SRC = {}
    _t0 = time.time()
    items = []
    rich = []
    FSS_SRC = {}
    _srcs = [("prec", _src_prec), ("low", _src_low), ("detc", _src_detc),
             ("kca", _src_kca), ("fss", _src_fss), ("adm", _src_adm), ("expc", _src_expc),
             ("tax", _src_tax), ("ftc", _src_ftc), ("pipc", _src_pipc), ("rent", _src_rent)]
    _jobs = int(os.environ.get("SEMOPAN_BUILD_JOBS", "4"))
    print(f"  [build] 원천 {len(_srcs)}개 · 병렬 {_jobs} (VOCAB {len(VOCAB)})", flush=True)

    def _collect(k, _res):
        if k == "fss":
            _it, _ri, _fs = _res
            FSS_SRC.update(_fs or {})
        else:
            _it, _ri = _res
        items.extend(_it)
        rich.extend(_ri)
        print(f"  [build] {k} {len(items)}건 {time.time() - _t0:.0f}s", flush=True)

    if _jobs > 1:
        try:
            import multiprocessing as _mp
            from concurrent.futures import ProcessPoolExecutor
            with ProcessPoolExecutor(max_workers=_jobs, mp_context=_mp.get_context("fork")) as _ex:
                _futs = [(k, _ex.submit(fn)) for k, fn in _srcs]
                for k, _fut in _futs:
                    _collect(k, _fut.result())
        except Exception as _e:  # 병렬 빌드가 막히면 순차로 다시
            print("  [build] 병렬 빌드 실패, 순차로 다시:", _e, flush=True)
            items, rich, FSS_SRC = [], [], {}
            for k, fn in _srcs:
                _collect(k, fn())
    else:
        for k, fn in _srcs:
            _collect(k, fn())

    # 중복 정리 — 기존 항목은 (사건번호+사건명) 그대로, 하급심은 (법원+사건번호) 기준
    print(f"  [build] adm {len(items)}건 {time.time() - _t0:.0f}s", flush=True)
    seen, seen_low, out = set(), set(), []
    for it in items:
        k = (it["case_no"], it["name"])
        if it.get("tax") or it.get("ftc") or it.get("pipc") or it.get("rent"):
            k = ("new", it["id"])
        if it.get("low"):
            lk = (it["court"], it["case_no"])
            if lk in seen_low or k in seen:
                continue
            seen_low.add(lk)
            out.append(it)
            continue
        if k in seen:
            continue
        seen.add(k)
        out.append(it)
    out.sort(key=lambda x: x["date"], reverse=True)
    keep = {it["id"] for it in out}

    # ── 상세 조각: data/chunks/<id>.json (카드를 눌렀을 때만 받아 간다)
    os.makedirs(CHUNKS, exist_ok=True)
    print(f"  [build] dedupe {len(out)}건 {time.time() - _t0:.0f}s", flush=True)
    wrote = set()
    for f in rich:
        if f["id"] not in keep:
            continue
        with open(os.path.join(CHUNKS, f["id"] + ".json"), "w", encoding="utf-8") as fp:
            json.dump(f, fp, ensure_ascii=False, separators=(",", ":"))
        wrote.add(f["id"])
    print(f"  [build] chunks {len(wrote)}건 {time.time() - _t0:.0f}s", flush=True)
    removed = 0
    for fn in os.listdir(CHUNKS):
        if fn.endswith(".json") and fn[:-5] not in keep:
            os.remove(os.path.join(CHUNKS, fn))
            removed += 1

    # ── 가벼운 인덱스: 법원·서식·결론 이름은 사전으로 한 번만 적는다
    court_dict, form_dict, ver_dict, tag_dict = [], [], [], []
    def didx(d, v):
        if v not in d:
            d.append(v)
        return d.index(v)
    def tdidx(d, i):
        i = int(i)
        if i not in d:
            d.append(i)
        return d.index(i)
    rows = []
    for it in out:
        rows.append([
            it["id"],
            it["cat"],
            it["name"],
            didx(court_dict, it["court"]),
            it["date"],
            it["case_no"],
            didx(ver_dict, it["verdict"]),
            didx(form_dict, it["form_q"]),
            it["snip"],
            " ".join(str(tdidx(tag_dict, t)) for t in it["tags"]),
        ])
    feat = [it["id"] for it in sorted([x for x in out if x["feat"]], key=lambda x: x["feat"])]
    kinds = {it["id"]: it["kind"] for it in out if it["kind"] != "판결"}
    cc_ids = [it["id"] for it in out if it.get("cc")]
    kca_ids = [it["id"] for it in out if it.get("kca")]
    fss_ids = [it["id"] for it in out if it.get("fss")]
    adm_ids = [it["id"] for it in out if it.get("adm")]
    expc_ids = [it["id"] for it in out if it.get("expc")]
    low_ids = [it["id"] for it in out if it.get("low")]
    tax_ids = [it["id"] for it in out if it.get("tax")]
    ftc_ids = [it["id"] for it in out if it.get("ftc")]
    pipc_ids = [it["id"] for it in out if it.get("pipc")]
    rent_ids = [it["id"] for it in out if it.get("rent")]
    meta = {
        "v": 2,
        "total": len(out),
        "cc_total": len(cc_ids),
        "cc": cc_ids,
        "kca_total": len(kca_ids),
        "kca": kca_ids,
        "fss_total": len(fss_ids),
        "fss": fss_ids,
        "adm_total": len(adm_ids),
        "adm": adm_ids,
        "expc_total": len(expc_ids),
        "expc": expc_ids,
        "tax_total": len(tax_ids),
        "tax": tax_ids,
        "ftc_total": len(ftc_ids),
        "ftc": ftc_ids,
        "pipc_total": len(pipc_ids),
        "pipc": pipc_ids,
        "rent_total": len(rent_ids),
        "rent": rent_ids,
        "low_total": len(low_ids),
        "updated": max((it["date"] for it in out), default=""),
        "built": __import__("datetime").date.today().isoformat(),
        "cats": {c: sum(1 for it in out if it["cat"] == c) for c in ORDER},
        "source": "국가법령정보센터(law.go.kr) 공개 판례(대법원·고등법원·지방법원·행정법원·가정법원·특허법원 등) · 헌법재판소 결정례 · 한국소비자원 소비자분쟁조정위원회 결정사례(kca.go.kr) · 금융감독원 금융분쟁조정위원회 결정례·분쟁조정사례(fss.or.kr) · 국민권익위원회 중앙행정심판위원회 행정심판재결례(law.go.kr) · 법제처 법령해석례(law.go.kr) · 조세심판원 결정례(law.go.kr) · 공정거래위원회 결정문(law.go.kr) · 개인정보분쟁조정위원회 조정사례(kopico.go.kr) · 주택·상가건물 임대차분쟁조정위원회 조정사례(hldcc.or.kr) · 한국부동산원·LH 임대차분쟁조정위원회 조정사례(adrhome.reb.or.kr)",
    }
    index = {
        "v": 2,
        "built": meta["built"],
        "total": len(out),
        "cc_total": len(cc_ids),
        "cc": cc_ids,
        "kca_total": len(kca_ids),
        "fss_total": len(fss_ids),
        "adm_total": len(adm_ids),
        "expc_total": len(expc_ids),
        "tax_total": len(tax_ids),
        "ftc_total": len(ftc_ids),
        "pipc_total": len(pipc_ids),
        "rent_total": len(rent_ids),
        "low_total": len(low_ids),
        "cats": meta["cats"],
        "cols": COLS,
        "court": court_dict,
        "form": form_dict,
        "verdict": ver_dict,
        "tags": [VOCAB[i] for i in tag_dict],
        "kinds": kinds,
        "feat": feat,
        "fss_src": {k: v for k, v in FSS_SRC.items() if k in keep},
        "items": rows,
    }
    json.dump(index, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              separators=(",", ":"))
    json.dump(meta, open(os.path.join(ROOT, "data", "meta.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    print("index rows", len(rows), "chunks", len(wrote), "removed", removed, f"{time.time() - _t0:.0f}s")
    cnt = {}
    for it in out:
        cnt[it["cat"]] = cnt.get(it["cat"], 0) + 1
    print("total", len(out), cnt)
    v = {}
    for it in out:
        v[it["verdict"]] = v.get(it["verdict"], 0) + 1
    print("verdicts", v)
    print("index", os.path.getsize(OUT) // 1024, "KB",
          "(건당 %.0f B)" % (os.path.getsize(OUT) / max(1, len(rows))))


if __name__ == "__main__":
    main()
