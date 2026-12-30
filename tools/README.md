# 수집·정제 도구

| 파일 | 하는 일 |
|---|---|
| `fetch_prec.py search` | 국가법령정보센터 판례 검색(`precSc.do`)을 분야별 키워드로 돌아 `data/raw/search_<분야>.json` 생성 |
| `fetch_prec.py detail [N] [targets.json]` | 검색 결과의 `precSeq` 본문을 받아 `data/raw/prec_<seq>.json` 저장 (이미 받은 건 건너뜀) |
| `pick_targets.py` / `pick_targets2.py` / `pick_targets3.py` | 검색 후보에서 카테고리별로 고르게 수집 대상 목록 생성 |
| `disputes.py` | 만화 말풍선(`comic_a` ↔ `comic_b`) — 분야·사건명·쟁점 키워드로 원고 측 주장 대 상대방 반박 다툼 대화 생성 |
| `fetch_detc.py` | 헌법재판소 결정례 수집 — `scan [쪽수]`로 `detcSc.do` 목록을 훑어 `data/raw/detc_list.json`에 저장하고, `fetch [건수] [workers]`로 전원재판부 결정 상세(`detcInfoP.do?detcSeq=…`)의 판시사항·결정요지·주문·이유를 `data/raw/detc_<seq>.json`에 저장(재개 가능) |
| `fetch_adm.py` | 행정심판재결례(국민권익위원회 중앙행정심판위원회) 수집 — `scan [쪽수]`로 `deccSc.do`(menuId=7&subMenuId=53&tabMenuId=249, decOrg=국민권익위원회, 의결일자 내림차순, outmax=100) 목록을 훑어 `data/raw/adm_list.json`에 저장하고, `fetch [건수] [workers]`로 상세(`deccInfoP.do?deccSeq=…`)의 【재결요지】【주문】【청구취지】【이유】와 머리(사건번호·재결일자·재결결과)를 `data/raw/adm_<seq>.json`에 저장(재개 가능). 목록 29,742건 중 최신 15,492건 수집 → 15,405건 수록 |
| `fetch_expc.py` | 법제처 법령해석례 수집 — `scan [쪽수]`로 `expcSc.do`(menuId=7&subMenuId=51&tabMenuId=237, 해석일자 내림차순, outmax=100) 목록 9,009건을 훑어 `data/raw/expc_list.json`에 저장하고, `fetch [건수] [workers]`로 상세(`expcInfoP.do?expcSeq=…`)의 【질의요지】【회답】【이유】와 머리(법제처 안건번호·해석일자·요청기관)를 `data/raw/expc_<seq>.json`에 저장(재개 가능). 최신 8,041건 수록(공통 안내문 제외) |
| `fetch_kca.py` | 한국소비자원 소비자분쟁조정위원회 「품목별 분쟁조정결정사례」 수집 — `scan`으로 `exmplBjItem.do` 목록(1,748건)을 훑어 `data/raw/kca_list.json`에 저장, `cats`로 품목 탭 분류를 붙이고, `fetch`로 상세(`boardsDtl.do`)의 사건개요·당사자주장·판단·결정사항·관련법률을 `data/raw/kca_<seq>.json`에 저장(재개 가능), `pdf`로 첨부 PDF 9건의 원문 텍스트를 추출 |
| `fetch_low.py` | 하급심(1·2심) 판례 수집 — `totals`로 법원별 건수, `scan`으로 `precSc.do` 하급심(`curtKnd=400202`)·법원명(`curtNm`)별 목록을 훑어 `data/raw/low_list.json`에 저장, `select`로 전국 115개 법원에서 서울고법은 최신순 일부·나머지 법원은 전량 후보를 골라 `low_targets.json` 생성(이후 서울고등법원 잔여 후보 5,290건을 같은 파일에 이어 붙여 30,198건 수록 완주), `fetch`로 상세(`precInfoP.do?precSeq=…`)를 받아 `data/raw/low_<seq>.json`에 저장(재개 가능·시간제한), `backfill`로 법원명 보정, `status`로 현황. 같은 사건의 1·2·3심이 한 페이지에 실린 경우 사건번호+선고일이 맞는 대괄호를 골라 헤더를 잡는다 |
| `build.py` | 원문에서 분야·결론 배지·쟁점·요약·말풍선(`disputes.py`)·서식 검색어를 뽑아 가벼운 인덱스 `data/index.json`, 판례별 조각 `data/chunks/*.json`, `data/meta.json` 생성 |
| `deep_generic.py` | 대법원 전용(`curtKnd=400201`) 넓은 검색어의 깊은 페이지 수집 → `data/raw/search4_<분야>.json` (기존 DEEP 검색어가 50쪽 안팎에서 끝나 후보를 넓히려고 추가). 5만 건 확장 때 `전원합의체 판결`·`처분청승소` 등 사건번호 표기와 추가 넓은 검색어 45개를 더했다 |
| `deep_months.py` | 대법원 판례를 선고일자 `YYYY-MM-DD ~ YYYY-MM-DD` 월 단위로 잘라 빈 검색어(전체)로 훑어 `data/raw/search4_<분야>.json`에 합침 — 검색어당 1,000건 페이징 상한을 피해 오래된 판례까지 후보를 넓힌다 (받은 달·쪽은 `data/raw/month_pages_done.json`) |
| `daily_expand.py` | 매일 확장(재개 가능): 후보 선별 → 본문 병렬 수집 → 조각 빌드 → (옵션) 푸시. `data/progress.json`에 목표 50,000건 대비 진행 기록 |
| `test_split.py` | 조각 분할 구조 검수(목록·검색·필터·상세 지연 로딩·변론 도우미·PRO·출처, 콘솔 오류 0) |
| `test_kca.py` | 소비자분쟁조정 통합 검수(출처 필터·분쟁조정 배지·상세 원문·총 건수, Playwright 390×844) |
| `test_low.py` | 1·2심 판례 통합 검수(심급 필터/배지·전국 법원 검색·서울고법 검색·하급심 상세 `이유` 원문·총 건수·캡처, Playwright 390×844) |
| `test_adm.py` | 행정심판재결례 통합 + 오프닝 음성 검수(출처 필터 6종·행정심판 배지·상세 원문/링크·변론 도우미·PRO 숫자·`intro_ko.mp3` 재생/사운드 OFF/자동재생 차단 폴백·캡처, Playwright 390×844) |
| `test_expc.py` | 법령해석례 통합 검수(출처 필터 7종·법령해석례 배지·질의요지/회답/이유 상세·검색·총 109,652건 동적 표시·PRO 숫자·콘솔/HTTP 오류 0·캡처, Playwright 390×844) |
| `audit_comics.py` | 만화·말풍선 전수 점검(v45): 124,862건 구조(파일명=id=index, case_no·name 일치) + v44 템플릿 대화의 본문 겹침 + v45 사실관계 말풍선이 그 사건 요약의 부분문자열인지 검사 |
| `test_v45_truth.py` | v45 검색 랭킹(「사기」 상단이 사기 사건)+키워드 스모크+만화·내용 일치(curated만 양쪽 대화, 나머지는 사실관계 한 줄)·배경 그림 일치 검수(Playwright 390×844) |

가짜 판례는 만들지 않는다. 모든 값은 law.go.kr 응답에서 그대로 추출한다.
정제 규칙(분류·배지)을 바꾸면 `build.py`만 고치고 다시 돌리면 된다.
