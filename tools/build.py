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
    "admin": ("행정·기타", "🏛️"),
}
ORDER = ["criminal", "civil", "build", "estate", "labor", "traffic", "family", "admin"]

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
    if hb in ("labor", "traffic") and p in ("가단", "가합", "나", "다"):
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
    "admin": ["처분서 원본·송달 확인", "처분 사유 설명서", "행정심판·이의신청 접수증", "관련 고시·조례 사본"],
}


def comic_of(cat, key_point, holding, verdict):
    a = key_point
    if len(a) > 46:
        a = a[:46].rsplit(" ", 1)[0] + "…"
    b = first_sentence(holding, 52)
    b = f"{verdict} · {b}" if b else verdict
    if len(b) > 62:
        b = b[:62].rsplit(" ", 1)[0] + "…"
    return a, b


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
        if len(holding) < 120:
            continue
        cat = classify(case_no, name, issues[:600])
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
        auto = [
            f"{name} 사건입니다. {court} {date} {kind or '판결'}입니다." if name else f"{catnm_of(cat)} 사건입니다.",
            f"법원이 따진 것은 {kp}" if kp else f"{CAT_NAME[cat][0]} 사건의 쟁점입니다.",
            f"결과는 {verdict}입니다. {order_short}" if order_short else f"결과는 {verdict}입니다.",
        ]
        summary = cur.get("summary") or auto
        a, b = comic_of(cat, kp, holding, verdict)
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
