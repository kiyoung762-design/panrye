#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""상황 문장 추출 실험 — 판결문에서 '무슨 일이 있었는지' 문장을 고른다."""
import json
import glob
import random
import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build as b

PARTY_W = re.compile(r"원고|피고인|피고|甲|乙|피해자|근로자|임차인|임대인|조합원|환자|회사|상대방|의뢰인")
ACTION_W = re.compile(r"기망|편취|체결|지급|요구|거절|해고|해지|매수|매도|수리|시공|도급|대여|빌려|갚|반환|"
                      r"손해|다치|다쳐|폭행|상해|협박|모욕|비방|게시|올렸|송금|이체|입금|근로|퇴직|"
                      r"임대|분양|조합|가입|청약|수술|진료|보험|사고|충돌|추돌|절취|훔|횡령|배임|"
                      r"투자|유치|모집|광고|계약|약정|합의|고소|신고|취소|정지|부과|과세|처분")
BAD_HEAD = re.compile(r"^(위\s*법리|법리|원심은|원심판결|상고이유|나아가|살피건대|기록에 의하면|"
                      r"헌법 제|형법 제|민법 제|제\d+조|한편|다만|이와 같은|그런데|그리고|또한|"
                      r"결론|판단|제1심|제2심|즉|따라서|그러므로|결국|이에|이때|당시|같은|위법|적법|정당|"
                      r"\d|결과|이유|원고의|피고의|피고인의|원고들|피고들|그러나|한편,|학교폭력)")
STATUTE = re.compile(r"제\s*\d+\s*조")


def split_sents(t, cap=4000):
    t = b.clean(t or "")[:cap]
    t = re.sub(r"【[^】]{2,8}】", " ", t)
    t = re.sub(r"\[\d+\]", " ", t)
    parts = re.split(r"(?<=[.?!])\s+|\n+", t)
    return [p.strip(" ,·") for p in parts if p.strip()]


def score_sent(s, pos, total):
    if not (38 <= len(s) <= 170):
        return -9
    if s.count("【") or "】" in s:
        return -9
    if BAD_HEAD.search(s):
        return -9
    if len(STATUTE.findall(s)) >= 2:
        return -9
    v = 0.0
    if not re.match(r"^(원고|피고인|피고|망인|소외|甲|乙|이 사건|[가-힣]{2,10}(은|는|이|가)\s)", s):
        v -= 3
    if re.search(r"(하여|하였|받았|당하|있었|되었다|한 사실|라는 내용)", s):
        v += 2
    if re.search(r"(사안이다|사안에서|문제가?\s*되었|다투게?\s*되었)", s):
        v += 2
    v += min(4, 1.5 * len(set(PARTY_W.findall(s))))
    v += min(4, 1.0 * len(set(ACTION_W.findall(s))))
    if "사안" in s or "사건" in s:
        v += 1.5
    if re.search(r"(고 하여|라고 하여)", s):
        v += 0.5
    if "판단" in s or "법리" in s:
        v -= 1.0
    v += max(0, 1.2 - 1.2 * (pos / max(1, total)))     # 앞쪽 문장 우선
    return v


def reason_text(full):
    """전문에서 이유·사실 부분을 뽑는다."""
    t = b.clean(full or "")
    for mark in ("【이 유】", "【이유】", "【청구원인】", "【기초사실】", "【사실관계】"):
        i = t.find(mark)
        if i >= 0:
            return t[i + len(mark): i + len(mark) + 2500]
    return ""


def best_situation(r):
    pool = []
    for txt, cap in ((r.get("issues"), 3000), (r.get("holding"), 3000),
                     (reason_text(r.get("full")), 2200), (r.get("full"), 0)):
        if not txt or not cap:
            continue
        sents = split_sents(txt, cap)
        for i, s in enumerate(sents):
            pool.append((s, i, len(sents)))
    best, bs = "", -9
    for s, i, n in pool:
        v = score_sent(s, i, n)
        if v > bs:
            best, bs = s, v
    return best, bs


if __name__ == "__main__":
    files = sorted(glob.glob(os.path.join(b.RAW, "prec_*.json")))
    random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    for f in random.sample(files, 25):
        r = json.load(open(f, encoding="utf-8"))
        s, sc = best_situation(r)
        print(f"[{sc:4.1f}] {r.get('case_name','')[:34]} / {r.get('case_no','')}")
        print("   ", b.tidy(b.plain_party(s), 110) if s else "(없음)")
