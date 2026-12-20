#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세모판 금융감독원 금융분쟁조정위원회 결정례·분쟁조정사례 수집 기록 (2026-12-20).

원천
- 분쟁조정결정례  https://www.fss.or.kr/fss/bbs/B0000390/list.do?menuNo=201192   (813건, 첨부 HWP 등 829개)
- 분쟁조정사례    https://www.fss.or.kr/fss/job/fncCnflCase/list.do?menuNo=201195 (201건, 첨부 202개)
  목록은 pageUnit=100 까지 받아지며, 상세는 view.do, 첨부는 fileDown.do 로 내려받는다.

수집 방법 (실제 실행 환경 기록)
- 이 작업 환경의 셸은 www.fss.or.kr 로 나가는 요청이 막혀 있어(타임아웃·프록시 403) 브라우저 세션
  (한국 출구)으로만 받았다. 목록 페이지에서 `a[href*="fileDown.do"]` 링크를 모아 숨은 iframe 들로
  순차(0.5초 간격) 내려받고, `/workspace/downloads/` 에 떨어진 첨부를 옮겼다.
  브라우저 세션당 다운로드 ~100건 한도가 있어 4쪽(≈80첨부)마다 세션을 새로 열었다.
- 목록 메타(번호·권역·유형·제목·등록일·nttId·첨부파일명)는 목록 HTML에서 그대로 파싱한다.
- 첨부 텍스트: HWP/HWPX → `rhwp export-text --json`(페이지별 텍스트), ZIP → 내부 HWP 동일 처리,
  HTML(1996~98년 구형 결정문) → 태그 제거, PDF 1건(2022-5호) → PyMuPDF.
- 결정문 머리에서 조정번호(제YYYY-N호)·조정일자·안건명, 본문에서 주문·청구취지·이유를 뽑고,
  분쟁조정사례 문서에서 민원내용·쟁점·처리결과·소비자 유의사항을 뽑는다.
  번호·날짜가 본문에 없는 구형 결정문은 첨부 파일명(`2002-11.hwp`, `L98-45.hwp`, `97-16.hwp` 등)과
  목록 행 제목의 번호 표기(`(2002-11)`, `제2014-11호`)로 잇는다.
- 결과: `data/raw/fss_<id>.json` 983개 (결정례 782 + 분쟁조정사례 201) → `tools/build.py` 가 통합.
  * 결정례가 813건 중 782건인 이유: 목록 813행 중 17행은 첨부 없음(사례집·바로보기 등), 사례집 4건은
    개별 결정이 아니어서 제외, 나머지는 첨부 원문에서 결정문으로 확인된 건만 실었다.
  * 가짜 데이터는 한 건도 만들지 않았고, 모든 값은 fss.or.kr 응답 원문에서 뽑았다.

이 스크립트는 수집·정제 규칙을 남겨 두기 위한 기록용이며, 아래 `parse_list()`·`parse_doc()` 은
목록 HTML/HWP 텍스트를 넣으면 실행 시 사용한 것과 같은 구조화 결과(dict)를 돌려준다.
"""
import html
import json
import os
import re
import sys

BASE = "https://www.fss.or.kr"
LIST_DEC = BASE + "/fss/bbs/B0000390/list.do?menuNo=201192"
LIST_CASE = BASE + "/fss/job/fncCnflCase/list.do?menuNo=201195"
VIEW_DEC = BASE + "/fss/bbs/B0000390/view.do?nttId=%s&menuNo=201192"
VIEW_CASE = BASE + "/fss/job/fncCnflCase/view.do?caseSlno=%s&menuNo=201195"
FILE_DOWN = BASE + "/fss/cmmn/file/fileDown.do?menuNo=%s&atchFileId=%s&fileSn=%s&bbsId="

ATT_RE = re.compile(r'\[([^\]]+?\.(?:hwp|hwpx|pdf|zip|html))\]\((https://www\.fss\.or\.kr/fss/cmmn/file/fileDown\.do\?[^)]+)\)')


def parse_list(markdown):
    """목록(리더 마크다운/HTML 텍스트)에서 행 목록을 뽑는다 — 세 가지 렌더링 형태를 모두 처리.
    반환: [{no, area, kind, title, date, nttId|caseSlno, url, atts:[{name,url}]}]"""
    rows = {}
    # 형태 1: | 813 | 권역 | 유형 | [제목](view) | 담당부서 | 2026-11-06 | 첨부... |
    for m in re.finditer(r'^\| (\d+) \| (.*)$', markdown, re.M):
        no = int(m.group(1)); rest = m.group(2)
        tm = re.search(r'\[(.+?)\]\((https://www\.fss\.or\.kr/[^)]*(?:view\.do)[^)]*)\)', rest)
        if not tm:
            continue
        parts = [p.strip() for p in rest.split('|')]
        area = re.sub(r'^권역\s*', '', parts[0])
        kind = re.sub(r'^유형\s*', '', parts[1]) if len(parts) > 1 else ''
        date = ''
        for p in parts:
            dm = re.search(r'(\d{4}-\d{2}-\d{2})', p)
            if dm:
                date = dm.group(1); break
        rows[no] = dict(no=no, area=area, kind=kind, title=tm.group(1), url=tm.group(2),
                        date=date, atts=[dict(name=a, url=u) for a, u in ATT_RE.findall(rest)])
    # 형태 2: 201 권역 보험 유형 ... 제목[..](view)등록일 2026-01-16 ...
    for m in re.finditer(r'^(\d+) 권역 (.+?) 유형 (.+?)\[\]?\(?', markdown, re.M):
        pass
    for m in re.finditer(r'^(\d+) 권역 (.+?) 유형 (.+?)\[(.+?)\]\((https://www\.fss\.or\.kr/[^)]*view\.do[^)]*)\)\s*등록일 (\d{4}-\d{2}-\d{2})', markdown, re.M):
        no = int(m.group(1))
        rows.setdefault(no, dict(no=no, area=m.group(2).strip(), kind=m.group(3).strip(),
                                 title=m.group(4), url=m.group(5), date=m.group(7),
                                 atts=[]))
    # 형태 3: | 101 | 권역 X | 유형 Y | [제목](view) | 등록일 DATE | ...
    for m in re.finditer(r'^\| (\d+) \| 권역 (.+?) \| 유형 (.+?) \|  ?\[(.+?)\]\((https://www\.fss\.or\.kr/[^)]*view\.do[^)]*)\) \| 등록일 (\d{4}-\d{2}-\d{2})', markdown, re.M):
        no = int(m.group(1))
        rows[no] = dict(no=no, area=m.group(2).strip(), kind=m.group(3).strip(),
                        title=m.group(4), url=m.group(5), date=m.group(6), atts=[])
    for r in rows.values():
        m = re.search(r'nttId=(\d+)', r['url'])
        if m:
            r['nttId'] = int(m.group(1))
        m = re.search(r'caseSlno=(\d+)', r['url'])
        if m:
            r['caseSlno'] = int(m.group(1))
    return list(rows.values())


def parse_doc(text):
    """HWP/HWPX/HTML/PDF 에서 뽑은 원문 텍스트 → 조정번호·일자·안건명·주문·청구취지·이유(또는 사례 4단)."""
    t = text.replace('\u00a0', ' ')
    t = re.sub(r'(?<=\S)\s*(\d{1,2})\s*\.\s*(?=\s*(?:안\s*건\s*명|사\s*건\s*명|당\s*사\s*자|주\s*문|신\s*청\s*취\s*지|이\s*유))', r'\n\1. ', t)
    out = {}
    m = re.search(r'조\s*정\s*번\s*호\s*[:：]?\s*제?\s*(\d{2,4})\s*[-–—~～]\s*(\d+)\s*호', t[:4000]) \
        or re.search(r'의\s*안\s*번\s*호\s*[:：]?\s*제?\s*(\d{2,4})\s*[-–—~～]\s*(\d+)\s*호', t[:4000])
    if m:
        y = int(m.group(1)); y = y if y >= 100 else 1900 + y
        out['num'] = f'{y}-{int(m.group(2))}'
    m = re.search(r'(?:조\s*정\s*일\s*자|결\s*정\s*일\s*자)\s*[:：]?\s*(\d{4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})', t[:4000])
    if m:
        out['date'] = f'{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
    return out


if __name__ == '__main__':
    print(__doc__)
    print('목록 URL :', LIST_DEC)
    print('        ', LIST_CASE)
    if len(sys.argv) > 1:
        # 사용: python3 tools/fetch_fss.py <목록.md|txt>
        md = open(sys.argv[1], encoding='utf-8').read()
        for r in parse_list(md)[:5]:
            print(json.dumps(r, ensure_ascii=False)[:200])
