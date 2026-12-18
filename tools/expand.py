#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세모판 확장 수집 — 생활 밀착 검색어로 후보를 넓히고, 본문을 예산만큼 더 받아 온다.

  python3 tools/expand.py search          # 검색어 확장 → data/raw/search2_<cat>.json
  python3 tools/expand.py pick            # 아직 없는 후보 선별 → data/raw/targets_expand.json
  python3 tools/expand.py detail 300      # 본문 수집(재개 가능)

가짜 판례는 만들지 않는다. law.go.kr 응답에서 그대로 뽑는다.
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_prec as fp  # noqa: E402

RAW = fp.RAW

# 분야별 추가 검색어 — 생활에서 실제로 부딪히는 말투 위주
EXTRA = {
    "criminal": ["보이스피싱", "전기통신금융사기", "공무원사칭", "기관사칭", "대출사기", "투자사기",
                 "중고거래사기", "데이트사기", "로맨스스캠", "몰카", "불법촬영", "성희롱",
                 "아동청소년성보호", "데이터위조", "무고죄", "위증", "증거인멸", "절도야간",
                 "주거침입", "재물손괴", "협박죄", "특수협박", "공갈", "강요", "감금",
                 "폭행치상", "상해치사", "존속폭행", "데이트폭력", "가정폭력", "스토킹처벌법",
                 "마약류관리", "대마", "도박개장", "사설경마", "보험사기", "문서위조",
                 "사문서위조", "전자금융거래법", "정보통신망이용촉진", "음란물", "통신매체이용음란",
                 "성폭력처벌법", "장물", "횡령배임", "업무상횡령", "특정경제범죄"],
    "civil": ["대여금", "차용금", "금전소비대차", "약정금", "부당이득금", "구상금", "보증채무",
              "채무부존재확인", "청구이의", "추심금", "양수금", "손해배상(기)", "위자료",
              "공동불법행위", "사용자책임", "명의신탁", "계약금반환", "해제", "취소",
              "이행강제금", "강제집행", "전부명령", "채권압류", "가압류이의", "지급명령",
              "소멸시효", "변제", "상계", "보증인", "연대보증", "이자제한법", "사채",
              "투자금반환", "동업", "조합", "정산", "위약금", "손실보상"],
    "build": ["공사대금", "하도급대금", "도급계약", "건설공사", "전기공사", "설비공사",
              "소방시설공사", "냉난방", "에어컨", "환기", "태양광", "기성고", "추가공사",
              "설계변경", "하자보수", "하자담보", "지체상금", "공사중단", "현장", "장비대금",
              "자재대금", "노무비", "직불", "발주자", "감리", "준공", "사용검사", "인도",
              "철거", "보수", "견적", "용역대금", "결과물", "프로그램개발", "디자인용역",
              "광고비", "물품공급", "납품대금", "선급금", "계약해제", "공동도급"],
    "estate": ["주택임대차", "상가건물임대차", "전세보증금", "보증금반환", "임대료", "월세",
               "관리비", "수선비", "원상복구", "계약갱신요구", "묵시적갱신", "전세권",
               "확정일자", "임차권등기명령", "우선변제", "건물인도", "명도", "퇴거",
               "가처분", "권리금", "재개발", "재건축", "분양권", "매매대금", "소유권이전등기",
               "가등기", "등기말소", "토지인도", "공유물분할", "경매", "배당", "전세사기",
               "깡통전세", "보증보험", "HUG", "임대인", "집주인", "계약해지", "반환청구"],
    "labor": ["임금체불", "최저임금", "연장근로", "야간근로", "휴일수당", "연차휴가", "퇴직금",
              "부당해고", "해고무효", "징계해고", "권고사직", "실업급여", "산업재해",
              "업무상재해", "출퇴근재해", "과로사", "뇌심혈관", "근골격계", "직업병",
              "장해급여", "휴업급여", "유족급여", "요양급여", "재해보험", "근로계약",
              "수습기간", "근로자성", "프리랜서", "특수고용", "플랫폼노동", "배달기사",
              "직장내괴롭힘", "성희롱", "산업안전", "중대재해", "노동조합", "부당노동행위",
              "해고예고", "합의금", "손해배상", "임금우선변제", "체불사업주"],
    "traffic": ["교통사고", "손해배상(자)", "자동차손해배상", "과실비율", "중과실", "12대중과실",
                "음주운전", "음주측정거부", "무면허", "뺑소니", "도주치상", "도주치사",
                "신호위반", "중앙선침범", "과속", "안전거리", "후미추돌", "차선변경",
                "좌회전", "우회전", "보행자", "횡단보도", "어린이보호구역", "이륜차",
                "자전거", "PM", "킥보드", "주차", "문콕", "렌터카", "대물", "대인",
                "자동차보험", "보험금", "자기신체사고", "무보험", "뇌물", "교통사고처리특례법",
                "종합보험", "형사합의", "반성문", "면허취소", "벌점", "사고부담금"],
    "family": ["이혼", "협의이혼", "재판이혼", "재산분할", "양육비", "양육권", "친권",
               "면접교섭", "위자료", "외도", "부정행위", "가정폭력", "상속재산분할",
               "유류분", "유언", "유언장", "상속포기", "한정승인", "기여도", "혼인무효",
               "혼인취소", "친생자", "인지", "입양", "양자", "성년후견", "금치산",
               "후견인", "가족관계", "이혼숙려기간", "조정", "양육비이행", "과태료",
               "상속세", "증여", "배우자상속", "동거", "사실혼", "약혼", "파혼", "예물"],
    "medical": ["의료사고", "손해배상(의)", "진료과실", "설명의무", "오진", "지연진료",
                "수술사고", "마취사고", "분만사고", "신생아", "감염", "욕창", "낙상",
                "투약오류", "수혈", "CT", "MRI", "영상판독", "치과", "임플란트",
                "성형수술", "부작용", "피부과", "한방", "한약", "의료법위반", "무면허의료",
                "간호사", "요양병원", "정신병원", "강제입원", "의료분쟁조정", "감정",
                "진료기록", "동의서", "전원", "응급", "이송", "산재병원", "재활"],
    "defamation": ["명예훼손", "모욕", "정보통신망법", "허위사실", "공연성", "악플",
                   "댓글", "카페글", "블로그", "유튜브", "인터넷방송", "라이브",
                   "BJ", "유튜버", "SNS", "인스타", "페이스북", "트위터", "단체카톡",
                   "회사게시판", "학교", "학부모", "아파트게시판", "리뷰", "별점",
                   "사실적시", "의견표명", "진실성", "위법성조각", "공익", "언론",
                   "기자", "보도", "정정보도", "반론보도", "삭제요청", "게시중단",
                   "사이버수사", "명예훼손고소", "모욕고소", "합의", "위자료"],
    "insurance": ["보험금", "보험계약", "고지의무", "위험변경", "면책", "실손의료보험",
                  "상해보험", "질병보험", "암보험", "종신보험", "자동차보험", "운전자보험",
                  "화재보험", "배상책임보험", "여행자보험", "펫보험", "치아보험", "간병보험",
                  "연금보험", "변액보험", "해지환급금", "약관해석", "보험설계사", "모집인",
                  "부지급", "지급거절", "보험사기", "이중보험", "중복보험", "보험수익자",
                  "상속인", "실효", "부활", "감액", "자살면책", "재해사망", "후유장해",
                  "진단비", "수술비", "입원비", "통원", "도수치료", "한방치료"],
    "neighbor": ["누수", "층간소음", "소음", "진동", "곰팡이", "결로", "누수손해",
                 "반려견", "개물림", "맹견", "고양이", "소음피해", "담배연기", "악취",
                 "주차", "주차방해", "공용부분", "관리사무소", "입주자대표", "관리비",
                 "옥상", "테라스", "난방", "배관", "하자", "누전", "화재", "화재확산",
                 "공작물", "옹벽", "붕괴", "낙하물", "수목", "뿌리", "일조", "조망",
                 "경계", "침범", "울타리", "CCTV", "사생활", "층간흡연"],
    "housing": ["지역주택조합", "분담금", "조합원", "안심보장증서", "분양계약", "분양대금",
                "중도금", "잔금", "입주", "입주지연", "계약해제", "해약", "위약금",
                "조합설립", "총회", "대의원", "조합장", "업무대행", "시공사", "신탁",
                "토지확보", "인허가", "사업승인", "청약", "특별공급", "부적격", "당첨취소",
                "분양권전매", "전매제한", "재당첨", "미분양", "분양홍보", "허위광고",
                "기망", "환불", "원금보장", "확정수익", "세대수", "평형", "옵션", "발코니"],
    "resale": ["물품대금", "중고거래", "당근", "중고나라", "번개장터", "전자상거래",
               "청약철회", "환불", "반품", "교환", "하자담보", "하자", "미배송",
               "배송지연", "택배분실", "사기", "입금", "선입금", "직거래", "에스크로",
               "쇼핑몰", "오픈마켓", "네이버", "쿠팡", "해외직구", "면세", "통관",
               "가품", "짝퉁", "명품", "리퍼", "중고차", "허위매물", "매매대금",
               "계약금", "잔금", "인도", "소유권이전", "등록", "이전비", "성능점검"],
    "admin": ["영업정지", "과징금", "영업허가취소", "면허취소", "면허정지", "벌점",
              "과태료", "이행강제금", "건축허가", "개발행위허가", "용도변경", "토지형질변경",
              "산지전용", "농지전용", "국유재산", "공유재산", "정보공개", "공공기관",
              "국가배상", "공무원", "손실보상", "토지수용", "보상금", "징수처분",
              "부과처분", "취소처분", "신고수리", "등록취소", "자격정지", "취업제한",
              "조세", "종합소득세", "부가가치세", "양도소득세", "상속세", "증여세",
              "지방세", "재산세", "건강보험료", "국민연금", "고용보험", "산재보험료",
              "행정심판", "이의신청", "감사원", "국민권익위"],
}

CORE_EXTRA = {
    "criminal": ["사기", "폭행", "상해", "협박", "횡령", "배임", "명예훼손", "모욕",
                 "음주운전", "성폭력", "절도", "공갈", "보이스피싱", "스토킹"],
    "civil": ["대여금", "손해배상", "부당이득", "약정금", "구상금", "보증금"],
    "build": ["공사대금", "하도급", "하자", "지체상금"],
    "estate": ["임대차보증금", "건물인도", "전세사기", "권리금"],
    "labor": ["임금", "퇴직금", "해고", "산재", "업무상재해"],
    "traffic": ["교통사고", "음주운전", "손해배상(자)", "도주"],
    "family": ["이혼", "재산분할", "양육비", "상속", "유류분"],
    "medical": ["의료사고", "손해배상(의)", "설명의무"],
    "defamation": ["명예훼손", "모욕", "정보통신망"],
    "insurance": ["보험금", "보험계약", "고지의무"],
    "neighbor": ["누수", "층간소음", "반려견"],
    "housing": ["지역주택조합", "분담금", "분양"],
    "resale": ["물품대금", "청약철회", "중고거래"],
    "admin": ["영업정지", "과징금", "부과처분", "정보공개"],
}


def cmd_search(only=None):
    for key, queries in EXTRA.items():
        if only and key not in only:
            continue
        found = {}
        old = os.path.join(RAW, f"search2_{key}.json")
        if os.path.exists(old):
            for r in json.load(open(old, encoding="utf-8")):
                found[r["seq"]] = r
        pages = int(os.environ.get("PAGES", "2"))
        for q in queries:
            for pg in range(1, pages + 1):
                try:
                    rows = fp.search(q, pg=pg)
                except Exception as e:  # noqa: BLE001
                    print("  !", key, q, pg, e)
                    continue
                for r in rows:
                    if r["seq"] not in found:
                        found[r["seq"]] = dict(r, query=q)
                time.sleep(0.35)
            print(f"  {key:10s} {q:14s} → 누적 {len(found)}")
        data = list(found.values())
        json.dump(data, open(old, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"[{key}] {len(data)}건")


DEEP = {
    "criminal": ["사기", "폭행", "상해", "협박", "횡령", "배임", "명예훼손", "모욕",
                 "음주운전", "성폭력", "절도", "공갈", "보이스피싱", "스토킹"],
    "civil": ["대여금", "손해배상", "부당이득", "약정금", "구상금", "보증금", "투자금"],
    "build": ["공사대금", "하도급", "하자", "지체상금", "도급"],
    "estate": ["임대차보증금", "건물인도", "전세사기", "권리금", "상가건물", "명도"],
    "labor": ["임금", "퇴직금", "해고", "산재", "업무상재해", "근로기준법"],
    "traffic": ["교통사고", "음주운전", "손해배상(자)", "도주", "자동차"],
    "family": ["이혼", "재산분할", "양육비", "상속", "유류분", "친권"],
    "medical": ["의료사고", "손해배상(의)", "설명의무", "의료법"],
    "defamation": ["명예훼손", "모욕", "정보통신망"],
    "insurance": ["보험금", "보험계약", "고지의무", "면책"],
    "neighbor": ["누수", "층간소음", "반려견", "공작물"],
    "housing": ["지역주택조합", "분담금", "분양", "조합원"],
    "resale": ["물품대금", "청약철회", "중고", "매매대금"],
    "admin": ["부과처분취소", "영업정지", "과징금", "정보공개", "국가배상", "면허"],
}


def cmd_deep(only=None):
    pages = int(os.environ.get("PAGES", "8"))
    for key, queries in DEEP.items():
        if only and key not in only:
            continue
        path = os.path.join(RAW, f"search3_{key}.json")
        found = {}
        if os.path.exists(path):
            for r in json.load(open(path, encoding="utf-8")):
                found[r["seq"]] = r
        for q in queries:
            for pg in range(1, pages + 1):
                try:
                    rows = fp.search(q, pg=pg)
                except Exception as e:  # noqa: BLE001
                    print("  !", key, q, pg, e, flush=True)
                    continue
                before = len(found)
                for r in rows:
                    found.setdefault(r["seq"], dict(r, query=q))
                print(f"  {key:10s} {q:12s} p{pg} +{len(found)-before} → {len(found)}", flush=True)
                if not rows:
                    break
                time.sleep(0.2)
        json.dump(list(found.values()), open(path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print(f"[{key}] {len(found)}건", flush=True)


CASE_RE = re.compile(r"\[[^\]]*?(\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.)\s*(?:선고|자)?\s*([0-9가-힣]+)\s*(?:판결|결정)\]")
GOOD_PFX = {"가합", "가단", "가소", "구합", "고단", "고합", "드단", "드합", "므", "스",
            "르", "나", "노", "도", "구단", "두", "누", "카합", "카단", "허", "오", "초",
            "다", "다카", "마", "그", "모", "으", "재다", "재두", "무", "추"}
WANT = {"criminal": 40, "civil": 90, "build": 45, "estate": 50, "labor": 50, "traffic": 45,
        "family": 40, "medical": 50, "defamation": 45, "insurance": 50, "neighbor": 45,
        "housing": 45, "resale": 45, "admin": 30}


def cmd_pick():
    have = {f[5:-5] for f in os.listdir(RAW) if f.startswith("prec_")}
    out = []
    for key, n in WANT.items():
        rows = []
        for fn in (f"search3_{key}.json", f"search2_{key}.json", f"search_{key}.json"):
            p = os.path.join(RAW, fn)
            if os.path.exists(p):
                rows += json.load(open(p, encoding="utf-8"))
        seen, pool = set(), []
        for r in rows:
            if r["seq"] in have or r["seq"] in seen:
                continue
            m = CASE_RE.search(r["title"])
            if not m:
                continue
            if "대법원" not in r["title"] and "헌법재판소" not in r["title"]:
                continue      # 판시사항·판결요지가 있는 대법원·헌재 판례만
            no = m.group(2)
            pfx = re.match(r"^\d{2,4}([가-힣]{1,3})", no)
            if not pfx or pfx.group(1) not in GOOD_PFX:
                continue
            seen.add(r["seq"])
            y = int(m.group(1)[:4])
            pool.append((y, r["seq"], r.get("query", "")))
        pool.sort(reverse=True)
        take = pool[:n]
        print(f"[{key}] 후보 {len(pool)} → {len(take)}")
        for y, seq, q in take:
            out.append({"category": key, "seq": seq, "query": q})
    json.dump(out, open(os.path.join(RAW, "targets_expand.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("targets", len(out))


def fetch_one(key, seq):
    """fetch_prec.cmd_detail 한 건과 같은 저장 형식으로 본문을 받아 둔다."""
    out = os.path.join(RAW, f"prec_{seq}.json")
    if os.path.exists(out):
        return "skip"
    try:
        html = fp.get(f"/precInfoP.do?precSeq={seq}&viewCls=precInfoP")
    except Exception as e:  # noqa: BLE001
        print("  !", seq, e, flush=True)
        return "fail"
    rec = {
        "seq": seq,
        "category": key,
        "case_name": fp.hidden(html, "precNm", "name"),
        "case_no": fp.hidden(html, "precNo", "name"),
        "date": fp.hidden(html, "precYd", "name"),
        "header": "",
        "issues": fp.section(html, "sa", seq),
        "holding": fp.section(html, "yo", seq),
        "ref_law": fp.section(html, "conLsJo", seq) or fp.section(html, "conJo", seq),
        "full": fp.section(html, "jun", seq),
    }
    m = re.search(r'(?is)<div class="ct_sub">\s*<span>(.*?)</span>', html)
    if m:
        rec["header"] = re.sub(r"\s+", " ", fp.strip_tags(m.group(1))).strip()
    if not rec["holding"] and not rec["issues"]:
        return "empty"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False)
    print(f"  + {seq} {rec['case_no']} {rec['case_name'][:30]}", flush=True)
    return "ok"


def cmd_detail(budget=300, workers=4):
    seqs = []
    tp = os.path.join(RAW, "targets_expand.json")
    for r in json.load(open(tp, encoding="utf-8")):
        if not os.path.exists(os.path.join(RAW, f"prec_{r['seq']}.json")):
            seqs.append((r["category"], r["seq"]))
    seqs = seqs[:budget]
    print("to fetch", len(seqs), flush=True)
    n = {"ok": 0, "skip": 0, "fail": 0, "empty": 0}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(lambda kv: fetch_one(*kv), seqs):
            n[res] = n.get(res, 0) + 1
    print(n, flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "search"
    if cmd == "search":
        cmd_search(set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None)
    elif cmd == "deep":
        cmd_deep(set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None)
    elif cmd == "pick":
        cmd_pick()
    elif cmd == "detail":
        cmd_detail(int(sys.argv[2]) if len(sys.argv) > 2 else 300)
    else:
        print(__doc__)
