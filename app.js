/* 세모판 — 실제 공개 판례(국가법령정보센터) 기반 앱 */
'use strict';

const DOCUHUB = 'https://kiyoung762-design.github.io/docuhub/?q=';
/* 분야별 만화 배경 매핑(CAT_SCENE)은 아래 sceneOf 옆에 있다 — v48 부터 분야마다 전용 웹툰 컷 */
const CATS = [
  ['all', '전체', '⚖️'],
  ['criminal', '형사', '🚨'],
  ['civil', '민사·돈', '💰'],
  ['build', '공사·계약', '🏗️'],
  ['estate', '부동산·임대차', '🏠'],
  ['labor', '산재·노동', '👷'],
  ['traffic', '교통사고', '🚗'],
  ['family', '가사·이혼·상속', '👪'],
  ['medical', '의료사고', '🏥'],
  ['defamation', '명예훼손·악플', '💬'],
  ['insurance', '보험금 분쟁', '🛡️'],
  ['neighbor', '이웃·누수·층간소음', '💧'],
  ['housing', '지주택·분양', '🏢'],
  ['resale', '중고거래·환불', '🛍️'],
  ['admin', '행정·기타', '🏛️']
];
const VGROUPS = [
  ['all', '결론 전체'], ['유죄', '유죄'], ['무죄', '무죄'], ['인용', '인용(승소)'],
  ['기각', '기각'], ['파기', '파기·환송'], ['각하', '각하']
];
const VCLS = { 유죄: 'b-you', 무죄: 'b-mu', 인용: 'b-in', 기각: 'b-gi', 파기: 'b-pa', 각하: 'b-gak', 기타: 'b-etc' };
const SRCGROUPS = [['all', '출처 전체'], ['court', '법원 판례'], ['cc', '헌재 결정례'], ['kca', '소비자분쟁조정'], ['fss', '금융분쟁조정'], ['adm', '행정심판'], ['expc', '법령해석례'], ['tax', '조세심판'], ['ftc', '공정위 결정'], ['rent', '임대차 조정'], ['pipc', '개인정보 조정']];
const IGROUPS = [['all', '심급 전체'], ['1', '1심'], ['2', '2심'], ['3', '3심']];
/* 심급 — 법원명으로 판단 (대법원=3심, 고등법원·특허법원=2심, 그 밖 법원=1심) */
function instOf(it) {
  if (!it || it.cc || it.kca || it.fss || it.adm || it.expc || it.tax || it.ftc || it.pipc || it.rent) return '';
  const c = String(it.court || '');
  if (c === '대법원') return '3';
  if (/고법|고등법원|특허법원/.test(c)) return '2';
  return '1';
}
/* 헌법재판소 결정례 결론(위헌·합헌·각하·인용 등) → 색 그룹 */
function ccGroup(v) {
  const t = String(v || '');
  if (/인용|위헌|헌법불합치/.test(t)) return '인용';
  if (/합헌|기각/.test(t)) return '기각';
  if (/각하/.test(t)) return '각하';
  return '기타';
}
/* 소비자분쟁조정 결정사례 결론(조정결정·조정불성립 등) → 색 그룹 */
function kcaGroup(v) {
  const t = String(v || '');
  if (/기각|불성립/.test(t)) return '기각';
  if (/각하/.test(t)) return '각하';
  return '인용';
}
/* 금융감독원 금융분쟁조정위원회 결정(조정결정·기각·각하·조정사례) → 색 그룹 */
function fssGroup(v) {
  const t = String(v || '');
  if (/기각/.test(t)) return '기각';
  if (/각하/.test(t)) return '각하';
  return '인용';
}
/* 국민권익위원회 중앙행정심판위원회 재결(인용·일부인용·기각·각하·감경·취소) → 색 그룹 */
function admGroup(v) {
  const t = String(v || '');
  if (/각하/.test(t)) return '각하';
  if (/기각/.test(t)) return '기각';
  if (/인용|취소|감경|변경|무효/.test(t)) return '인용';
  return '기타';
}
/* 법제처 법령해석례(회답) → 색 그룹 */
function expcGroup(v) { return '기타'; }
/* 조세심판원 결정례(인용·기각·각하 등) → 색 그룹 */
function taxGroup(v) {
  const t = String(v || '');
  if (/각하/.test(t)) return '각하';
  if (/기각/.test(t)) return '기각';
  if (/인용|취소|경정|감액|환급|무효/.test(t)) return '인용';
  return '기타';
}
/* 공정거래위원회 의결(시정명령·과징금·기각·각하) → 색 그룹 */
function ftcGroup(v) {
  const t = String(v || '');
  if (/각하/.test(t)) return '각하';
  if (/기각/.test(t)) return '기각';
  return '인용';
}
/* 개인정보분쟁조정위원회 판단(손해배상·재발방지·기각·각하) → 색 그룹 */
function pipcGroup(v) {
  const t = String(v || '');
  if (/각하/.test(t)) return '각하';
  if (/기각/.test(t)) return '기각';
  return '인용';
}
/* 임대차분쟁조정위원회 조정(조정·조정불성립) → 색 그룹 */
function rentGroup(v) {
  const t = String(v || '');
  if (/불성립|기각/.test(t)) return '기각';
  return '인용';
}
function srcMatch(it, k) {
  if (k === 'all') return true;
  if (k === 'court') return !(it.cc || it.kca || it.fss || it.adm || it.expc || it.tax || it.ftc || it.pipc || it.rent);
  return !!it[k];
}
/* 출처·심급 배지 — 헌재 결정 / 분쟁조정 / 행정심판 / 법령해석례 / 1심·2심 */
function srcTags(it) {
  const ins = instOf(it);
  const itag = (ins === '1' || ins === '2') ? `<span class="inst-tag i${ins}">${ins}심</span>` : '';
  return (it.cc ? '<span class="cc-tag">헌재 결정</span>' : '') +
    (it.kca ? '<span class="kca-tag">분쟁조정</span>' : '') +
    (it.fss ? '<span class="fss-tag">금감원 조정</span>' : '') +
    (it.adm ? '<span class="adm-tag">행정심판</span>' : '') +
    (it.expc ? '<span class="expc-tag">법령해석례</span>' : '') +
    (it.tax ? '<span class="tax-tag">조세심판</span>' : '') +
    (it.ftc ? '<span class="ftc-tag">공정위 결정</span>' : '') +
    (it.rent ? '<span class="rent-tag">임대차 조정</span>' : '') +
    (it.pipc ? '<span class="pipc-tag">개인정보 조정</span>' : '') + itag;
}

const DATA_VER = '20261230-v45';
const CATNM = {};
CATS.forEach(([k, n]) => { CATNM[k] = n; });
/* 판결 이름 → 색 그룹 (도구 build.py 의 VGROUP 과 같다) */
const VGROUP_OF = {
  '유죄': '유죄', '무죄': '무죄', '인용': '인용', '일부인용': '인용',
  '청구기각': '기각', '상고기각': '기각', '항소기각': '기각', '기각': '기각',
  '파기·환송': '파기', '각하': '각하', '기타': '기타'
};
const EV = {
  criminal: ['진단서·상해 사진', '카카오톡·문자 대화 내역', '목격자 진술·연락처', '수사기관 접수·사건번호'],
  civil: ['차용증·계약서 원본', '계좌이체 내역(거래명세)', '독촉 문자·내용증명', '보증인·증인 연락처'],
  build: ['도급계약서·변경 합의서', '기성고 확인서·검수 조서', '현장 사진·시공 전후 기록', '하자 통지·보수 요구 문서'],
  estate: ['임대차계약서·등기사항전부증명서', '보증금 이체 내역', '내용증명·해지 통지서', '전입세대·확정일자 확인'],
  labor: ['근로계약서·급여명세서', '출퇴근·업무 지시 기록', '재해 경위서·진단서', '동료 진술·산재 신청서'],
  traffic: ['교통사고 사실확인원', '블랙박스·CCTV 영상', '진단서·치료비 영수증', '보험사 접수번호·과실비율 심의'],
  family: ['혼인관계증명서·가족관계증명서', '재산 목록·계좌 내역', '양육·교섭 관련 기록', '상담·폭력 신고 기록'],
  medical: ['진료기록부 사본(초진·경과·간호기록)', '수술·시술 동의서', 'CT·MRI 등 영상 CD',
            '진료비 세부내역서', '의료분쟁조정중재원 감정 안내'],
  defamation: ['문제된 게시글·댓글 캡처(주소·작성 시각)', '카카오톡·문자 원본(삭제 금지)',
               '조회수·공유 등 전파 범위 자료', '삭제·반박 요청 내역', '정신과 진료·상담 기록(위자료)'],
  insurance: ['보험증권·약관 원본', '보험사 청구 접수번호·진행 내역', '진단서·입퇴원 확인서',
              '보험사 부지급(거절) 통지서', '보험설계사 설명·상담 기록'],
  neighbor: ['누수·소음 사진과 발생 일시 기록', '관리사무소·입주자대표 회의 기록', '수리 견적서·영수증',
             '층간소음 측정 앱 기록', '반려견 목줄·입마개 등 관리 자료'],
  housing: ['조합가입계약서·안심보장증서', '분담금 납입 영수증·계좌이체 내역', '모집 홍보물·설명회 자료',
            '조합총회 결의서·통지문', '분양계약서·해제 통보 내용증명'],
  resale: ['판매글·거래 대화 캡처', '입금·송금 내역(계좌이체)', '물품·하자 부위 사진',
           '반품·환불 요구 내역', '택배 송장·수령 확인'],
  admin: ['처분서 원본·송달 확인', '처분 사유 설명서', '행정심판·이의신청 접수증', '관련 고시·조례 사본']
};
const FORM = {
  criminal: '고소장', civil: '지급명령신청서', build: '공사대금 청구서',
  estate: '임대차보증금 반환 청구서', labor: '산업재해보험 청구서',
  traffic: '교통사고 사실확인원', family: '이혼소장',
  medical: '진료기록', defamation: '고소장', insurance: '보험금 청구서',
  neighbor: '손해배상 청구서', housing: '분담금 반환 청구서', resale: '물품대금 청구서',
  admin: '행정심판청구서'
};

/* 질문 주제별 증거 목록 (분야 기본 목록보다 우선) */
const EV_TOPIC = [
  [/협박|공갈|강요|갈취|돈\s*뜯|해코지/, ['협박 문자·카톡 원본(삭제 금지)', '통화 녹음 파일',
    '112 신고·접수증', '고소장(서식왕에서 작성)', '목격자·주변인 진술']],
  [/사칭|보이스피싱|피싱|명의도용/, ['상대가 보낸 문자·카톡·통화 기록', '송금·이체 내역(상대 계좌번호)',
    '112·금융감독원 신고 접수증', '발신번호·계좌 명의 확인 자료', '해당 기관 대표번호로 한 확인 통화 기록']],
  [/명예훼손|모욕|악플|댓글|게시글|비방/, ['문제된 게시글·댓글 캡처(주소·작성 시각)', '카카오톡·문자 원본(삭제 금지)',
    '조회수·공유 등 전파 범위 자료', '삭제·반박 요청 내역', '정신과 진료·상담 기록(위자료)']],
  [/보험금|보험사|고지의무|면책|약관/, ['보험증권·약관 원본', '보험사 청구 접수번호·진행 내역',
    '진단서·입퇴원 확인서', '보험사 부지급(거절) 통지서', '보험설계사 설명·상담 기록']],
  [/반려견|개에게\s*물|개한테\s*물|동물의\s*점유자/, ['반려견 관리(목줄·입마개) 자료',
    '동물 등록증·예방접종 기록', '물린 상처 사진·진료비 영수증', '목격자 진술·CCTV']],
  [/누수|층간소음|윗집|아래집|곰팡이|소음/, ['누수·소음 사진과 발생 일시 기록',
    '관리사무소·입주자대표 회의 기록', '수리 견적서·영수증', '층간소음 측정 앱 기록']],
  [/지역주택조합|지주택|분담금|조합원|안심보장증서|분양/, ['조합가입계약서·안심보장증서',
    '분담금 납입 영수증·계좌이체 내역', '모집 홍보물·설명회 자료', '조합총회 결의서·통지문',
    '분양계약서·해제 통보 내용증명']],
  [/중고|당근|환불|반품|청약철회|물품대금|택배|쇼핑몰|인터넷\s*구매/, ['판매글·거래 대화 캡처',
    '입금·송금 내역(계좌이체)', '물품·하자 부위 사진', '반품·환불 요구 내역', '택배 송장·수령 확인']],
  [/병원|수술|진료|의사|마취|오진|의료사고|부작용|치료/, ['진료기록부 사본(초진·경과·간호기록)',
    '수술·시술 동의서', 'CT·MRI 등 영상 CD', '진료비 세부내역서', '의료분쟁조정중재원 감정 안내']]
];

const S = { all: [], view: 'feed', cat: 'all', vg: 'all', src: 'all', inst: 'all', q: '', page: 1, per: 24,
            featured: [], kinds: {}, total: 0, ccCount: 0, kcaCount: 0, expcCount: 0, modalId: null };
const $ = (s, r) => (r || document).querySelector(s);
const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmtDate = (d) => {
  const s2 = String(d || '');
  let m = s2.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (m) return `${m[1]}. ${+m[2]}. ${+m[3]}.`;
  m = s2.match(/(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})/);
  return m ? `${m[1]}. ${+m[2]}. ${+m[3]}.` : s2;
};
/* ── 만화 배경 (2027-01-02 v48 — 분야별 전용 웹툰 컷) ─────────────
   v47 까지는 공용 4컷(scene_court·money·work·traffic)을 돌려 썼다.
   v48 부터는 판례 분야(cat)마다 그 분야 전용 한국 웹툰 일러스트(cat_*.webp)를 띄운다.
   · 산업재해·교통사고처럼 사건명이 확실한 것은 분야보다 사건명을 먼저 본다(v45 사실 우선 유지)
   · 형사 중 사기·횡령·금융범죄는 cat_criminal_fraud(금전 사기 컷), 그 밖의 형사는 cat_criminal(폭행·협박 대립 컷)
   · 노동 중 산업재해는 현장 사고 컷(scene_work) · 민사 중 상표·특허는 법정(scene_court)
   · 분야를 모르면 법정(scene_court) */
const CAT_SCENE = {
  criminal: 'cat_criminal', civil: 'cat_civil', build: 'cat_build', estate: 'cat_estate',
  labor: 'cat_labor', traffic: 'cat_traffic', family: 'cat_family', medical: 'cat_medical',
  defamation: 'cat_defamation', insurance: 'cat_insurance', neighbor: 'cat_neighbor',
  housing: 'cat_housing', resale: 'cat_resale', admin: 'cat_admin'
};
/* [정규식, 그림, 적용 분야(null 이면 분야 무관)] — 위에서부터 먼저 맞는 규칙 하나만 */
const SCENE_RULES = [
  [/(산업재해|업무상재해|중대재해|산업안전|산재(?!개)|과로사|직업병|공무상재해|공무상요양)/, 'scene_work', null],
  [/(교통사고|음주운전|뺑소니|도주치상|교통사고처리)/, 'cat_traffic', null],
  [/(?:^|[^수조검])사기|횡령|배임|유사수신|방문판매|다단계|특정경제범죄|특경법/, 'cat_criminal_fraud', 'criminal'],   /* '수사기관'의 '사기'는 제외 */
  [/(상표|특허|디자인|실용신안|거절사정|거절결정|등록무효|권리범위)/, 'scene_court', 'civil']
];
function sceneOf(it) {
  if (!it._scene) {
    const n = it.name || '', cat = it.cat || '';
    let sc = CAT_SCENE[cat] || 'scene_court';
    for (const [re, name, only] of SCENE_RULES) {
      if (only && only !== cat) continue;
      if (re.test(n)) { sc = name; break; }
    }
    it._scene = `assets/comics/${sc}.webp`;
  }
  return it._scene;
}
/* ── 만화 말풍선 (2026-12-30 v45, 사실 우선) ──────────────
   v44 까지는 분야·사건명 키워드 템플릿 대화(disputes.py)를 모든 사건에 붙여,
   '석유사업법위반'에 교통사고 대화, '상표 거절사정'에 '신청을 거절만…' 같은
   만화↔본문 불일치가 났다. 이제
   · 손으로 검수한 CURATED_COMICS 6건만 양쪽 다툼 대화를 보여 주고
   · 나머지 사건은 그 사건의 '쉬운 3줄 요약'에서만 뽑은 사실관계 한 줄을 위 말풍선에 넣는다
     (요약 1줄이 분야 빈 문장이면 2줄의 쟁점을 ‘쟁점: …’으로). 지어낸 대화는 쓰지 않는다. */
const CURATED_COMICS = {
  '614389': ['빈대가 득실거리는 고시텔을 숨기고 권리금 1억을 받았어요', '빈대가 그렇게 심한 줄은 정말 몰랐어요'],
  '241771': ['돈을 빌려주고 갚으라고 했더니 다른 빚 갚은 거래요', '그 돈은 예전에 빌린 다른 빚을 갚은 거예요'],
  '622955': ['협력업체 근로자가 현장에서 숨졌는데 책임을 피해요', '현장 지휘와 관리는 우리가 맡지 않았어요'],
  '620367': ['유턴하던 차가 보행자를 들이받아 다치게 했어요', '거긴 보도가 아니어서 제 잘못이 아니에요'],
  '630219': ['27년 동안 소방관으로 일했는데 병을 재해로 안 봐줘요', '소방 업무와 관련 있다는 증거가 없어요'],
  '626207': ['거짓 신고로 저를 범인으로 몰아 놓고 있어요', '그냥 사실이라고 믿어서 신고했을 뿐이에요']
};
function isTmplLine1(s) {
  return /다툰 사건입니다\.?$/.test(s) || /다투다가 재판까지 간 사안/.test(s) ||
    s === '말다툼이 몸싸움으로 번져 폭행 사건이 됐어요' || s === '관공서 처분이 부당하다며 소송을 냈어요';
}
function captionOf(d) {
  const sm = d.summary || [];
  const s0 = String(sm[0] || '').trim();
  const s1 = String(sm[1] || '').trim();
  let txt = '';
  if (s0 && !isTmplLine1(s0)) txt = s0;
  else {
    let t = s1.replace(/^.{0,24}?(따진 것은|따진 점은)\s+/, '').trim().replace(/[. ]+$/, '');
    if (!t) t = String(d.key_point || '').trim().replace(/[. ]+$/, '');
    txt = t ? ('쟁점: ' + t) : '';
  }
  if (txt.length > 92) {
    let cut = txt.slice(0, 90);
    const sp = cut.lastIndexOf(' ');
    if (sp >= 60) cut = cut.slice(0, sp);
    txt = cut.replace(/[ ,·]+$/, '') + '…';
  }
  return txt;
}
function comicPair(d, id) {
  const cur = CURATED_COMICS[String(id)];
  if (cur) return cur;
  return [captionOf(d), ''];
}
const badge = (it) => `<span class="badge ${VCLS[it.vgroup] || 'b-etc'}">${esc(it.verdict)}</span>`;

/* ── 데이터 ───────────────────────────── */
/* 5만 건 대응 조각 분할 구조:
   data/index.json  = 사건번호·제목·법원·선고일·결론·한줄요약·키워드만 (가벼운 목록 인덱스)
   data/chunks/<id>.json = 판결요지·판시사항·주문·3줄요약 (상세 모달을 열 때만 받아 온다) */
const COLS = ['id', 'cat', 'name', 'court', 'date', 'case_no', 'verdict', 'form', 'snip', 'tags'];
const CHUNK_CACHE = new Map();
let TAGDICT = [];
let CCSET = new Set();

function rowToItem(row, d) {
  const verdict = d.verdict[row[6]] || '기타';
  const id = row[0];
  const cc = CCSET.has(id);
  const kca = String(id).indexOf('kca') === 0;
  const fss = String(id).indexOf('fss') === 0;
  const adm = String(id).indexOf('adm') === 0;
  const expc = String(id).indexOf('expc') === 0;
  const tax = String(id).indexOf('tax') === 0;
  const ftc = String(id).indexOf('ftc') === 0;
  const pipc = String(id).indexOf('pipc') === 0;
  const rent = String(id).indexOf('rent') === 0 || String(id).indexOf('reb') === 0;
  const detcSeq = cc ? String(id).replace(/^d/, '') : '';
  const kcaSeq = kca ? String(id).slice(3) : '';
  const admSeq = adm ? String(id).slice(3) : '';
  const expcSeq = expc ? String(id).slice(4) : '';
  return {
    id: id,
    cat: row[1],
    catnm: CATNM[row[1]] || '기타',
    name: row[2],
    court: d.court[row[3]] || (tax ? '조세심판원' : (ftc ? '공정거래위원회' : (pipc ? '개인정보분쟁조정위원회' : (rent ? '임대차분쟁조정위원회' : (expc ? '법제처' : (adm ? '국민권익위원회' : (fss ? '금융분쟁조정위원회' : (kca ? '소비자분쟁조정위원회' : (cc ? '헌법재판소' : '법원'))))))))),
    date: row[4],
    case_no: row[5],
    verdict: verdict,
    vgroup: tax ? taxGroup(verdict) : (ftc ? ftcGroup(verdict) : (pipc ? pipcGroup(verdict) : (rent ? rentGroup(verdict) : (expc ? expcGroup(verdict) : (adm ? admGroup(verdict) : (fss ? fssGroup(verdict) : (kca ? kcaGroup(verdict) : (cc ? ccGroup(verdict) : (VGROUP_OF[verdict] || '기타'))))))))),
    form_q: d.form[row[7]] || '고소장',
    snip: row[8] || '',
    /* 검색 꼬리표는 번호로만 저장돼 있다 → 여기서 낱말로 편다 */
    kw: String(row[9] || '').split(' ').filter(Boolean).map(i => TAGDICT[+i] || '').join(' '),
    nl: String(row[2] || '').toLowerCase(),
    cl: String(row[5] || '').toLowerCase(),
    sl: String(row[8] || '').toLowerCase(),
    kl: String(row[9] || '').split(' ').filter(Boolean).map(i => TAGDICT[+i] || '').join(' ').toLowerCase(),
    kind: (d.kinds && d.kinds[id]) || (cc ? '결정' : (kca ? '조정결정' : (fss ? '조정결정' : (adm ? '행정심판' : (expc ? '법령해석례' : '판결'))))),
    cc: cc,
    kca: kca,
    fss: fss,
    adm: adm,
    expc: expc,
    tax: tax,
    ftc: ftc,
    pipc: pipc,
    rent: rent,
    source: tax ? '조세심판원' : (ftc ? '공정거래위원회' : (pipc ? '개인정보분쟁조정위원회' : (rent ? '임대차분쟁조정위원회' : (expc ? '법제처 법령해석례' : (adm ? '국민권익위원회 중앙행정심판위원회' : (fss ? '금융감독원 금융분쟁조정위원회' : (kca ? '한국소비자원 소비자분쟁조정위원회' : (cc ? '헌법재판소' : '법원')))))))),
    src: tax
      ? 'https://www.law.go.kr/LSW/specialDeccInfoP.do?specialDeccSeq=' + String(id).slice(3) + '&trbClsCd=360101'
      : (ftc
      ? 'https://www.law.go.kr/LSW/ftcInfoP.do?ftcSeq=' + String(id).slice(3) + '&cmtClsCd=460101'
      : (pipc
      ? 'https://kopico.go.kr/mng/exammngMain.do#AC=/mng/exammngDetail.do?seq_no=' + String(id).slice(4) + '&VA=content'
      : (rent
      ? (String(id).indexOf('reb') === 0
        ? 'https://adrhome.reb.or.kr/adrhome/reb/LO010100/bbs/View.do?Key=10307000000002022101716&boardIdx=' + String(id).slice(3) + '&boardNo=11'
        : 'https://www.hldcc.or.kr/hp/li/arrCaseDetail.do?bbsSn=' + String(id).slice(4))
      : (expc
      ? 'https://www.law.go.kr/LSW/expcInfoP.do?expcSeq=' + expcSeq
      : (adm
      ? 'https://www.law.go.kr/LSW/deccInfoP.do?deccSeq=' + admSeq
      : (fss
        ? ((d.fss_src && d.fss_src[id]) || 'https://www.fss.or.kr/fss/bbs/B0000390/list.do?menuNo=201192')
        : (kca
          ? 'https://www.kca.go.kr/odr/cm/cm/boardsDtl.do?seq=' + kcaSeq + '&brdId=00000007'
          : (cc
            ? 'https://www.law.go.kr/LSW/detcInfoP.do?detcSeq=' + detcSeq
            : 'https://www.law.go.kr/LSW/precInfoP.do?precSeq=' + id + '&viewCls=precInfoP'))))))))
  };
}

async function load() {
  const r = await fetch('data/index.json?v=' + DATA_VER);
  const d = await r.json();
  TAGDICT = d.tags || [];
  CCSET = new Set(d.cc || []);
  S.all = d.items.map(row => rowToItem(row, d));
  S.kinds = d.kinds || {};
  S.total = d.total || S.all.length;
  S.ccCount = (d.cc || []).length;
  S.kcaCount = d.kca_total || S.all.filter(x => x.kca).length;
  S.fssCount = d.fss_total || S.all.filter(x => x.fss).length;
  S.admCount = d.adm_total || S.all.filter(x => x.adm).length;
  S.expcCount = d.expc_total || S.all.filter(x => x.expc).length;
  S.taxCount = d.tax_total || S.all.filter(x => x.tax).length;
  S.ftcCount = d.ftc_total || S.all.filter(x => x.ftc).length;
  S.pipcCount = d.pipc_total || S.all.filter(x => x.pipc).length;
  S.rentCount = d.rent_total || S.all.filter(x => x.rent).length;
  window.SEMOTOTAL = S.total;
  try { window.dispatchEvent(new CustomEvent('semototal', { detail: S.total })); } catch (e) {}
  S.featured = pickFeatured(d.feat || []);
  renderChips();
  renderFeed();
  renderRail();
  renderMeta();
  renderTeaserUI();
  maybeShowTrialEnd();
  /* ?q=검색어 링크로 들어오면 검색창에 채우고 바로 검색한다 (범죄의 유형 등 다른 앱 연계) */
  try {
    const q0 = String(new URLSearchParams(location.search).get('q') || '').trim();
    if (q0) {
      const si0 = $('#q');
      if (si0) {
        si0.value = q0;
        S.q = q0;
        S.page = 1;
        const qc = $('#qClear'); if (qc) qc.classList.add('on');
        renderFeed();
      }
    }
  } catch (e) {}
}

/* 상세 조각 한 건 — 한 번 받으면 메모리에 남긴다 */
async function getChunk(id) {
  if (CHUNK_CACHE.has(id)) return CHUNK_CACHE.get(id);
  const p = fetch('data/chunks/' + id + '.json?v=' + DATA_VER)
    .then(r => r.json())
    .catch(() => null);
  CHUNK_CACHE.set(id, p);
  const d = await p;
  if (!d) CHUNK_CACHE.delete(id);
  return d;
}

async function renderMeta() {
  await ensureSit();
  const el = $('#sitMeta');
  const n = SIT.types.length, m = SIT.mods.length, c = n * m;
  if (el) el.textContent = `실제 판례·헌재결정·분쟁조정·행정심판·법령해석례 ${S.all.length.toLocaleString()}건에서 근거를 찾아 · 내 상황에 딱 맞는 변론을 정리합니다`;
}

function pickFeatured(order) {
  const byId = new Map(S.all.map(it => [it.id, it]));
  const marked = order.map(id => byId.get(id)).filter(Boolean);
  if (marked.length) return marked;
  const pref = [
    ['criminal', /사기|횡령|보이스피싱/],
    ['civil', /대여금|차용금|약정금|구상금/],
    ['labor', /업무상재해|산업재해|임금|해고/],
    ['traffic', /교통사고|도주|손해배상\(자\)/]
  ];
  const out = [];
  for (const [cat, re] of pref) {
    const pool = S.all.filter(it => it.cat === cat);
    const hit = pool.find(it => re.test(it.name)) || pool.find(it => re.test(it.kw)) || pool[0];
    if (hit && !out.includes(hit)) out.push(hit);
  }
  return out.slice(0, 4);
}

/* ── 필터 ─────────────────────────────── */
function tokens(q) {
  return String(q).toLowerCase().split(/[^0-9a-z가-힣]+/).filter(t => t.length > 1);
}
/* '전세사기'처럼 붙여 쓴 말이 자료에 '전세'와 '사기'로 나뉘어 있어도 찾도록
   짧은 낱말이 둘 다 들어 있으면 맞는 것으로 본다. */
function hitToken(hay, t) {
  if (hay.includes(t)) return true;
  if (t.length > 2 && hay.includes(t.slice(0, -1))) return true;
  if (t.length >= 4) {
    for (let i = 2; i <= t.length - 2; i++) {
      if (hay.includes(t.slice(0, i)) && hay.includes(t.slice(i))) return true;
    }
  }
  return false;
}
/* ── 검색 랭킹 — 사건명(제목) 일치를 최우선으로 ─────────────
   예전에는 가중치 없이 인덱스 순서대로 보여 줘서, '사기'를 찾으면 제목에 '사기'가 없는
   법령해석례·조세심판(꼬리표·본문에 우연히 '사기'가 든 것)이 먼저 떴다.
   이제는 ①사건명 완전일치 ②사건명 낱말일치 ③사건명 포함 ④사건번호·한줄요약·꼬리표 순으로
   점수를 매겨 높은 순(같은 점수면 최신순)으로 보여 준다. */
function hayOf(it) {
  if (it._hay) return it._hay;
  const ct = String(it.court || '');
  const ctFull = ct.replace(/지법/g, '지방법원').replace(/고법/g, '고등법원').replace(/행법/g, '행정법원');
  const ins = instOf(it);
  const insKw = ins === '1' ? ' 1심 제1심 지방법원' : (ins === '2' ? ' 2심 제2심 고등법원 항소심' : (ins === '3' ? ' 3심 제3심 대법원 상고심' : ''));
  it._hay = (it.name + ' ' + it.case_no + ' ' + it.snip + ' ' + it.kw + ' ' + it.catnm + ' ' + it.court + ' ' + ctFull + insKw + (it.cc ? ' 헌재 헌법재판소 헌재결정 헌법재판소 결정례' : '') + (it.kca ? ' 소비자분쟁조정 소비자원 한국소비자원 분쟁조정 결정사례 조정결정' : '') + (it.fss ? ' 금융감독원 금융분쟁조정 금융분쟁 조정결정 결정례 분쟁조정사례 금감원' : '') + (it.adm ? ' 행정심판 행정심판재결례 재결례 중앙행정심판위원회 국민권익위원회 재결' : '') + (it.expc ? ' 법령해석례 법제처 해석례 법령해석 유권해석' : '') + (it.tax ? ' 조세심판 조세심판원 세금 세무 양도소득세 종합부동산세 상속세 증여세 부가가치세 법인세 재산세 취득세 관세 심판청구' : '') + (it.ftc ? ' 공정거래위원회 공정위 의결서 결정문 심결 불공정거래 담합 과징금 시정명령 시정권고 표시광고 하도급 가맹' : '') + (it.pipc ? ' 개인정보 개인정보분쟁조정위원회 개인정보보호위원회 유출 동의 없는 수집 위자료 손해배상 조정' : '') + (it.rent ? ' 임대차 임대차분쟁조정위 임대차보호법 보증금 권리금 계약갱신 수선 원상회복 상가건물' : '')).toLowerCase();
  return it._hay;
}
function matchQ(it, q) {
  if (!q) return true;
  const tk = tokens(q);
  if (!tk.length) return true;
  const hay = hayOf(it);
  return tk.every(t => hitToken(hay, t));
}
function fieldScore(t, it) {
  const n = it.nl, cs = it.cl, sn = it.sl, kw = it.kl, ct = String(it.catnm || '').toLowerCase();
  if (n === t) return 3000;
  if ((it._parts || (it._parts = n.split(/[^0-9a-z가-힣]+/))).includes(t)) return 1800;
  if (n.startsWith(t)) return 1400;
  if (n.includes(t)) return 900;
  if (cs.includes(t)) return 220;
  if (sn.includes(t)) return 180;
  if (kw.includes(t)) return 150;
  if (ct.includes(t)) return 40;
  return hitToken(hayOf(it), t) ? 50 : 0;
}
function tokenScore(t, it) {
  const n = it.nl;
  if (n.includes(t)) return fieldScore(t, it);
  if (t.length >= 4) {
    const hay = hayOf(it);
    let best = 0;
    for (let i = 2; i <= t.length - 2; i++) {
      const a = t.slice(0, i), b = t.slice(i);
      if (hitToken(hay, a) && hitToken(hay, b)) {
        const sa = fieldScore(a, it), sb = fieldScore(b, it);
        if (sa > 0 && sb > 0) best = Math.max(best, sa + sb);
      }
    }
    if (best) return Math.min(720, Math.round(best * 0.4));
  }
  return fieldScore(t, it);
}
function searchScore(it, tk) {
  const hay = hayOf(it);
  for (let i = 0; i < tk.length; i++) if (!hitToken(hay, tk[i])) return -1;
  let sc = 0;
  for (let i = 0; i < tk.length; i++) sc += tokenScore(tk[i], it);
  return sc;
}
function filtered() {
  const base = S.all.filter(it =>
    (S.cat === 'all' || it.cat === S.cat) &&
    (S.vg === 'all' || it.vgroup === S.vg) &&
    (S.src === 'all' || srcMatch(it, S.src)) &&
    (S.inst === 'all' || instOf(it) === S.inst));
  const tk = tokens(S.q);
  if (!tk.length) return base;
  const scored = [];
  for (let i = 0; i < base.length; i++) {
    const sc = searchScore(base[i], tk);
    if (sc >= 0) scored.push([sc, i, base[i]]);
  }
  scored.sort((a, b) => (b[0] - a[0]) || String(b[2].date || '').localeCompare(String(a[2].date || '')) || (a[1] - b[1]));
  return scored.map(x => x[2]);
}

/* ── 렌더 ─────────────────────────────── */
function renderChips() {
  const c = $('#catChips');
  /* 분야 '전체' 칩은 사용자 요청으로 비활성화(눌러도 동작하지 않음). 기본 목록은 여전히 전체(S.cat='all')로 보인다. */
  c.innerHTML = CATS.map(([k, n, e]) => {
    const dis = k === 'all' ? ' disabled aria-disabled="true"' : '';
    return `<button class="chip${S.cat === k ? ' on' : ''}" data-cat="${k}"${dis}>${e} ${n}</button>`;
  }).join('');
  const v = $('#vChips');
  v.innerHTML = VGROUPS.map(([k, n]) => `<button class="chip${S.vg === k ? ' on' : ''}" data-vg="${k}">${n}</button>`).join('');
  const sc = $('#sChips');
  if (sc) sc.innerHTML = SRCGROUPS.map(([k, n]) => `<button class="chip${S.src === k ? ' on' : ''}" data-src="${k}">${n}</button>`).join('');
  const ic = $('#iChips');
  if (ic) ic.innerHTML = IGROUPS.map(([k, n]) => `<button class="chip${S.inst === k ? ' on' : ''}" data-inst="${k}">${n}</button>`).join('');
}
function cardHTML(it) {
  const snip = it.snip || it.name;
  const st = proTeaserState();
  const locked = st.enabled && st.comicLocked;   // 72시간 무료 체험 종료 뒤에는 만화·3줄 요약도 PRO 전용
  return `<button class="card" data-id="${it.id}">
    <div class="head">
      <img class="thumb" src="${sceneOf(it)}" alt="" loading="lazy" decoding="async">
      <div class="hcol">
        <div class="rowtop"><span class="cat">${esc(it.catnm)}</span>${srcTags(it)}${badge(it)}</div>
        <h3>${esc(it.name)}</h3>
        <p class="meta">${esc(it.court)} · ${fmtDate(it.date)} · ${esc(it.case_no)}</p>
      </div>
    </div>
    <p class="snip">${esc(snip)}</p>
    <div class="foot"><span class="tag">🎨 만화로 보기</span><span class="tag">📄 ${esc(it.form_q)}</span>${locked ? '<span class="tag lock">🔒 PRO 맛보기 종료</span>' : ''}</div>
  </button>`;
}
function renderFeed() {
  const items = filtered();
  const list = $('#list');
  const shown = items.slice(0, S.page * S.per);
  $('#count').innerHTML = `<span class="cnt"><b>${items.length.toLocaleString()}</b> 건</span> · 국가법령정보센터(law.go.kr) 공개 판례(1·2·3심)·헌재결정례·행정심판재결례·법령해석례·조세심판원 결정례·공정거래위원회 결정문 · 한국소비자원·금융감독원·개인정보분쟁조정위원회·임대차분쟁조정위원회 분쟁조정 사례 원문 기준`;
  list.innerHTML = shown.length
    ? shown.map(cardHTML).join('')
    : `<div class="empty"><b>해당하는 판례가 없습니다</b>검색어나 필터를 바꿔 보세요.</div>`;
  const more = $('#more');
  more.hidden = shown.length >= items.length;
  more.textContent = `더 보기 (${Math.max(0, items.length - shown.length)}건 남음)`;
  return items.length;
}

/* ── 검색 완료 알림 — 엔터·검색 버튼으로 명시적으로 찾았을 때만 잠깐 띄운다 ── */
let searchToastTimer = 0;
function showSearchToast(q, n) {
  const t = $('#searchToast');
  if (!t) return;
  t.textContent = n > 0
    ? '✅ 「' + q + '」 검색되었습니다 (' + n.toLocaleString('ko-KR') + '건)'
    : '「' + q + '」 검색 결과가 없습니다';
  t.classList.remove('on');
  void t.offsetWidth;
  t.classList.add('on');
  clearTimeout(searchToastTimer);
  searchToastTimer = setTimeout(() => t.classList.remove('on'), 2500);
}
function runSearch() {
  const si = $('#q');
  const q = si.value.trim();
  if (!q) { si.focus(); return; }
  S.q = q; S.page = 1;
  $('#qClear').classList.toggle('on', !!S.q);
  const n = renderFeed();
  showSearchToast(q, n);
  si.blur();
  setTimeout(() => {
    const anchor = $('#count');
    if (!anchor) return;
    const st = $('.sticky');
    const off = Math.min(st ? st.offsetHeight : 0, 240) + 8;
    const y = anchor.getBoundingClientRect().top + window.scrollY - off;
    window.scrollTo({ top: Math.max(0, y), behavior: 'smooth' });
  }, 80);
}
function renderRail() {
  const rail = $('#rail');
  rail.innerHTML = S.featured.map(it => `
    <button class="comiccard" data-id="${it.id}">
      <div class="shot">
        <img src="${sceneOf(it)}" alt="" loading="lazy" decoding="async">
        <div class="bub a" data-bub="a"></div>
        <div class="bub b" data-bub="b"></div>
      </div>
      <div class="txt">
        <div class="cat">${esc(it.catnm)} · ${esc(it.verdict)}</div>
        <div class="nm">${esc(it.name)}</div>
        <div class="mt">${esc(it.court)} ${esc(it.case_no)}</div>
      </div>
    </button>`).join('');
  // 말풍선 문구는 상세 조각에서 채운다(4건뿐이라 가볍다)
  S.featured.forEach(async it => {
    const d = await getChunk(it.id);
    if (!d) return;
    const card = $(`.comiccard[data-id="${it.id}"]`);
    if (!card) return;
    const a = $('[data-bub="a"]', card), b = $('[data-bub="b"]', card);
    const pair = comicPair(d, it.id);
    if (a && pair[0]) a.textContent = pair[0];
    if (b && pair[1]) b.textContent = pair[1];
    else if (b) b.style.display = 'none';
    if (a && !pair[1]) a.classList.add('solo');
    card.classList.add('ready');
  });
}

/* ── 만화 3일 무료 체험 → PRO 구독 유도 (pro.js 의 SEMOPRO 와 연동) ─────
   · 첫 방문부터 72시간(3일): 만화 컷(공용 만화 4컷 + 양쪽 다툼 말풍선) + 3줄 요약 + 목록/검색/필터
     건수 제한 없이 무제한 무료
   · 판례 원문 전문·핵심 쟁점·서식과 내 사건 변론 도우미는 체험 중에도 PRO 유료 전용
   · 72시간 종료: 「🔒 PRO 맛보기 종료」 잠금 카드 + PRO 구독 안내 모달로 유도 */
function proTeaserState() {
  try { if (window.SEMOPRO && SEMOPRO.teaserState) return SEMOPRO.teaserState(); } catch (e) {}
  return { enabled: false, sub: false, active: false, expired: false, promo: false, locked: false,
           comicFree: true, comicLocked: false, proLocked: false, dayNum: 1, daysLeft: 0, totalDays: 3 };
}
function totalCountTxt() {
  return (S.total || 0) ? S.total.toLocaleString('ko-KR') + '건' : '전체';
}
function openPro(reason) {
  if (window.SEMOPRO && SEMOPRO.openPlans) SEMOPRO.openPlans({ reason: reason || 'info' });
}
function teaserReason() {
  const st = proTeaserState();
  return st.expired ? 'expired' : 'proonly';
}

let LAST_LOCKED = null;
function renderTeaserUI() {
  const st = proTeaserState();
  const locked = !!(st.enabled && st.comicLocked);
  /* 🎁 홍보·테스트 기간 전체 무료 오픈(PROMO_FREE_OPEN) — 구독 UI를 모두 숨긴다:
     헤더 💎 PRO 버튼 · 「🔒 PRO 전용」 배지 · 상한/하단 체험 배너(아래 !st.enabled 분기) · 변론 도우미 잠금 카드 */
  const promo = !!st.promo;
  const proBtn = $('#proBtn');
  if (proBtn) proBtn.hidden = promo;
  $$('.prob').forEach(el => { el.hidden = promo; });
  const bar = $('#teaserBar'), foot = $('#teaserFoot');
  if (bar) {
    if (!st.enabled) { bar.hidden = true; }
    else {
      let tx, cls = 'teaserbar';
      if (st.sub) { tx = `💎 세모판 PRO 이용 중 (${totalCountTxt()} 전문 · 변론 도우미 무제한)`; cls += ' is-pro'; }
      else if (st.expired) { tx = `🔒 PRO 맛보기 종료 — PRO 구독 시 ${totalCountTxt()} 만화·전문·변론 도우미 무제한`; cls += ' is-locked'; }
      else { tx = `🎁 3일 무료 체험 ${st.dayNum}일차 · 만화 컷·3줄 요약 무제한 무료 · 판례 전문·변론 도우미는 PRO 전용`; }
      bar.hidden = false;
      bar.className = cls;
      bar.setAttribute('aria-label', tx + ' — PRO 구독 안내 보기');
      bar.innerHTML = `<span class="tb-tx">${esc(tx)}</span><span class="tb-go">${st.sub ? 'PRO ›' : 'PRO 보기 ›'}</span>`;
    }
  }
  if (foot) {
    if (!st.enabled) { foot.hidden = true; }
    else {
      foot.hidden = false;
      if (st.sub) foot.textContent = `💎 세모판 PRO 이용 중 · ${totalCountTxt()} 전문 무제한`;
      else if (st.expired) foot.textContent = `🔒 PRO 맛보기 종료 · PRO 구독 시 ${totalCountTxt()} 만화·전문·변론 도우미 무제한`;
      else foot.textContent = `🎁 3일 무료 체험 ${st.dayNum}일차 · 만화 컷·3줄 요약 무제한 · 판례 전문·변론 도우미는 PRO 전용`;
    }
  }
  renderChatLock();
  if (LAST_LOCKED !== null && LAST_LOCKED !== locked) renderFeed();
  LAST_LOCKED = locked;
}
/* 잠금 카드 — ① 변론 도우미(체험 중에도 🔒 PRO 전용)
              ② 판례 원문 전문(🔒 PRO로 전문 보기)
              ③ 72시간 체험 종료 뒤 만화·3줄 요약(🔒 PRO 맛보기 종료) */
function lockCardHTML(reason, opts) {
  opts = opts || {};
  const st = proTeaserState();
  const tot = totalCountTxt();
  let main, items, sub;
  if (opts.chat) {
    main = `🔒 PRO 전용 — 내 사건 변론 도우미는 <b>PRO 구독</b>에서 열려요`;
    items = ['🗣️ 법정 변론 포인트 — 내 상황에 딱 맞는 유리한 주장',
             '↩️ 상대방 예상 반박 & 대응 논리',
             '📎 지금 챙겨야 할 증거 목록 & 바로 쓸 서식'];
    sub = st.expired
      ? '3일 무료 체험이 종료됐어요 · PRO 구독 시 만화·전문·변론 도우미 무제한'
      : '만화 컷·3줄 요약은 체험 3일 동안 무제한 무료 · 변론 도우미는 PRO 전용이에요';
  } else if (reason === 'expired') {
    main = `🔒 PRO 맛보기 종료 — 3일 무료 체험이 끝났어요`;
    items = [`🎨 ${tot} 만화 컷 · 양쪽 말풍선 · 3줄 요약`,
             '📄 판례·결정 원문 — 판결요지 · 판시사항 · 이유 · 주문',
             '🗣️ 내 사건 변론 도우미 — 변론 포인트 · 상대방 반박 · 증거·서식'];
    sub = '검색·목록은 계속 볼 수 있어요 · PRO 구독 시 전부 무제한';
  } else {
    main = `🔒 PRO로 전문 보기 — 판례 원문 전문과 핵심 쟁점은 PRO 전용`;
    items = ['📄 판례·결정 원문 — 판결요지 · 판시사항 · 이유 · 주문',
             '⚖️ 상세 법리 쟁점',
             '🗣️ 변론 도우미 · 서식왕 서식 바로 받기'];
    sub = `만화 컷 · 양쪽 말풍선 · 3줄 요약은 지금 무제한 무료예요 · PRO 구독 시 ${tot} 전문 무제한`;
  }
  const r = esc(reason || 'info');
  return `<div class="teaserlock${opts.chat ? ' inchat' : ''}"${opts.id ? ` id="${opts.id}"` : ''} data-pro-open="${r}">
    <p class="tl-main">${main}</p>
    <ul class="tl-list">${items.map(x => `<li>${esc(x)}</li>`).join('')}</ul>
    <button type="button" class="btn gold tl-cta" data-pro-open="${r}">💎 PRO 구독 안내 보기 · 월 2,500원 / 연 25,000원</button>
    <p class="tl-sub">${esc(sub)}</p>
  </div>`;
}
function renderChatLock() {
  const box = $('#chatLock');
  if (!box) return;
  const st = proTeaserState();
  const show = st.enabled && !st.sub;     // 변론 도우미는 체험 중에도 PRO 유료 전용
  if (show) {
    box.hidden = false;
    box.innerHTML = lockCardHTML(st.expired ? 'expired' : 'proonly', { chat: true, id: 'chatLockCard' });
  } else {
    box.hidden = true;
    box.innerHTML = '';
  }
  const ci = $('#chatInput');
  if (ci) ci.placeholder = show ? '🔒 변론 도우미는 PRO 전용 — 눌러서 PRO 구독 안내 보기' : '예: 공사하고 대금을 못 받았어요';
}
window.refreshTeaserUI = renderTeaserUI;

/* ── 원문 핵심문장 하이라이트 ─────────────── */
/* 실제 판결문(판결요지·판시사항·주문)에서 결론·법리에 해당하는 구절만 골라
   금색 굵은 글씨로 표시한다. 판례당 최대 3곳. */
const HL_RULES = [
  // 실질적인 판단 이유 · 법리 문장 (이게 핵심)
  ['기망(?:하였|한\\s*것으로|행위)', 14],
  ['주의의무(?:를)?\\s*(?:위반|게을리|다하지)', 14],
  ['(?:고지|통지)의무(?:가|를)?\\s*(?:있다|부담|위반)', 13],
  ['(?:손해배상)?책임이\\s*(?:인정|성립)|책임을\\s*(?:부담|면할\\s*수\\s*없다)', 13],
  ['과실이\\s*(?:인정|있다)|과실을\\s*인정', 12],
  ['위법성을\\s*(?:인정|조각)|위법하다|위법하지\\s*않다', 12],
  ['봄이\\s*(?:타당|상당)하다|보는\\s*것이\\s*타당|판단함이\\s*타당', 12],
  ['라고\\s*할\\s*것이다|라고\\s*판단된다', 11],
  ['라고\\s*(?:본|한|판단한)\\s*사례', 11], ['한\\s*사례', 9],
  ['여부\\s*\\((?:원칙적\\s*)?(?:적극|소극)\\)', 12],
  ['이유가?\\s*있다', 11], ['이유가?\\s*없다', 11],
  ['성립하지\\s*않는다', 11], ['성립할\\s*수\\s*없다', 11], ['성립한다', 11],
  ['인정하지\\s*아니한다', 10], ['인정되지\\s*않는다', 10],
  ['인정하기\\s*어렵다', 10], ['인정할\\s*수\\s*없다', 10], ['인정된다', 10],
  ['타당하지\\s*않다', 9], ['봄이\\s*상당하다', 9], ['타당하다', 9], ['보아야\\s*한다', 8],
  ['무효이다', 9], ['무효라고', 9], ['유효하다', 9], ['적법하다', 9],
  ['할\\s*수\\s*없다', 6], ['하여야\\s*한다', 6]
];
const HL_RE = new RegExp(HL_RULES.map(r => '(' + r[0] + ')').join('|'), 'g');
const HL_HARD = /[.!?…\n]/;
const HL_SOFT = /[,;:()\[\]{}‘’“”"'·\/]/;

function hlExpand(text, s, e, maxLen) {
  let i = s;
  while (i > 0 && s - i < maxLen && !HL_HARD.test(text[i - 1]) && !HL_SOFT.test(text[i - 1])) i--;
  if (s - i >= maxLen) {
    let j = i;
    while (j < s && text[j] !== ' ') j++;
    if (j < s) i = j + 1;
  }
  if (e - i < 14) {                    // 너무 짧으면 쉼표를 한 번 넘어 조금 넓힌다
    let k = i;
    while (k > 0 && s - k < 26 && !HL_HARD.test(text[k - 1])) k--;
    if (s - k < 26) i = k;
  }
  if (e - i >= 26 && text[i] !== ' ') {  // 단어 중간에서 시작하면 단어 경계로
    let j = i;
    while (j < s && text[j] !== ' ') j++;
    if (j < s) i = j + 1;
  }
  while (i < s && text[i] === ' ') i++;
  // 강조가 단어 중간에서 끊기지 않게 그 단어 끝까지
  while (e < text.length && e - s < 22 && /[가-힣]/.test(text[e])) e++;
  // 끝에 홀로 남은 조사는 떼어낸다 (…기망하였다는 → …기망하였다)
  if (e - i >= 8 && /[는은이가을를의에]/.test(text[e - 1]) && /[가-힣]/.test(text[e - 2] || '')) e--;
  return [i, e];
}

function hlCands(text) {
  const out = [];
  HL_RE.lastIndex = 0;
  let m;
  while ((m = HL_RE.exec(text))) {
    if (!m[0].length) { HL_RE.lastIndex++; continue; }
    let w = 5;
    for (let i = 0; i < HL_RULES.length; i++) if (m[i + 1] != null) { w = HL_RULES[i][1]; break; }
    const [s, e] = hlExpand(text, m.index, m.index + m[0].length, 56);
    out.push({ s, e, w, rel: m.index / Math.max(1, text.length) });
    if (out.length > 60) break;
  }
  return out;
}

function hlPick(text, n, weight, minRel) {
  weight = weight == null ? 10 : weight;
  minRel = minRel == null ? 0 : minRel;
  const all = hlCands(text).map(c => ({ s: c.s, e: c.e, sc: c.w + c.rel * weight, rel: c.rel }));
  const cs = all.filter(c => c.rel >= minRel).sort((a, b) => b.sc - a.sc);
  const out = [];
  for (const c of cs) {
    if (out.length >= n) break;
    if (out.some(o => !(c.e + 40 < o.s || c.s > o.e + 40))) continue;
    out.push(c);
  }
  return out.sort((a, b) => a.s - b.s);
}

function hlSpans(d) {
  /* 주문(피고인을 벌금 …에 처한다 / 상고를 기각한다)은 위 '법원의 결론' 박스에 이미 있으므로
     원문 볼드에서는 뺀다. 판결요지·판시사항에서 '왜 그렇게 판단했는지' 문장만 1~2곳. */
  const sp = { holding: [], issues: [] };
  const key = (t) => String(t).replace(/\s/g, '').slice(-24);
  const holding = String(d.holding || '');
  const issues = String(d.issues || '');
  sp.holding = hlPick(holding, 2, 12, holding.length > 400 ? 0.3 : 0);
  if (sp.holding.length < 2 && issues && key(issues) !== key(holding)) {
    const used = sp.holding.map(x => key(holding.slice(x.s, x.e)));
    const fresh = hlPick(issues, 1, 12).filter(x => {
      const k = key(issues.slice(x.s, x.e));
      return !used.some(u => k.endsWith(u.slice(-16)) || u.endsWith(k.slice(-16)));
    });
    sp.issues = fresh.slice(0, 1);
  }
  return sp;
}

function hlMark(text, spans) {
  let out = '', i = 0;
  for (const x of spans.slice().sort((a, b) => a.s - b.s)) {
    if (x.s < i || x.e <= x.s) continue;
    out += esc(text.slice(i, x.s)) + '<strong class="hl">' + esc(text.slice(x.s, x.e)) + '</strong>';
    i = x.e;
  }
  return out + esc(text.slice(i));
}

function rawHTML(d) {
  const part = (label, text, spans) => {
    if (!text) return '';
    return `<div class="rsec"><b class="rl">【${label}】</b><p class="rp">${hlMark(text, spans)}</p></div>`;
  };
  const see = (label, text, spans) => {
    if (!text) return '';
    return `<div class="rsec"><b class="rl">【${label}】</b><p class="rp">${hlMark(text, spans)}</p></div>`;
  };
  if (d.tax) {
    /* 조세심판원 결정례 — 세목·재결요지·주문·청구취지·이유·관련법령 */
    const gs = String(d.gist || '');
    const ord = String(d.order || '');
    const rsn = String(d.reason || '');
    const spG = gs ? hlPick(gs, 2, 12, gs.length > 500 ? 0.3 : 0) : [];
    const spO = ord ? hlPick(ord, 1, 12, 0) : [];
    const spR = rsn ? hlPick(rsn, 2, 12, rsn.length > 500 ? 0.3 : 0) : [];
    return (d.tax_item ? `<div class="rsec"><b class="rl">【세목】</b><p class="rp">${esc(d.tax_item)}</p></div>` : '') +
      see('재결요지', gs, spG) +
      see('주문', ord, spO) +
      see('청구취지', d.claim || '', []) +
      see('이유', rsn, spR) +
      (d.law ? see('관련법령', d.law, []) : '') +
      (d.ref_dec ? see('참조결정', d.ref_dec, []) : '') +
      '<p class="rawhint">※ 원문이 길어 앞부분을 실었습니다. 전문은 아래 출처 링크에서 확인하세요.</p>';
  }
  if (d.ftc) {
    /* 공정거래위원회 결정문 — 결정요지·주문·신청취지·이유 */
    const gs = String(d.gist || '');
    const ord = String(d.order || '');
    const rsn = String(d.reason || '');
    const spG = gs ? hlPick(gs, 1, 12, 0) : [];
    const spO = ord ? hlPick(ord, 1, 12, 0) : [];
    const spR = rsn ? hlPick(rsn, 2, 12, rsn.length > 500 ? 0.3 : 0) : [];
    return see('결정요지', gs, spG) +
      see('주문', ord, spO) +
      see('신청취지', d.claim || '', []) +
      see('이유', rsn, spR) +
      (d.extra ? see('그 밖의 결정 내용', d.extra, []) : '') +
      '<p class="rawhint">※ 원문이 길어 앞부분을 실었습니다. 전문은 아래 출처 링크에서 확인하세요.</p>';
  }
  if (d.pipc) {
    /* 개인정보 분쟁조정 사례 — 사건개요·위원회 판단 */
    const jd = String(d.judgment || '');
    const spJ = jd ? hlPick(jd, 2, 12, jd.length > 500 ? 0.3 : 0) : [];
    return see('사건개요', d.synopsis || '', []) +
      (d.result ? `<div class="rsec"><b class="rl">【위원회 판단】</b><p class="rp"><strong class="hl">${esc(d.result)}</strong></p></div>` : '') +
      (jd ? `<div class="rsec"><b class="rl">【판단 이유】</b><p class="rp">${hlMark(jd, spJ)}</p></div>` : '');
  }
  if (d.rent) {
    /* 임대차 분쟁조정 사례 — 공개 원문 본문 */
    const txt = String(d.text || '');
    const spT = txt ? hlPick(txt, 2, 12, txt.length > 500 ? 0.3 : 0) : [];
    return `<div class="rsec"><b class="rl">【조정사례 원문】</b><p class="rp">${hlMark(txt, spT)}</p></div>` +
      '<p class="rawhint">※ 원문이 길어 앞부분을 실었습니다. 전문은 아래 출처 링크에서 확인하세요.</p>';
  }
  if (d.expc) {
    /* 법제처 법령해석례 — 질의요지·회답·이유(원문) */
    const see = (label, text, spans) => {
      if (!text) return '';
      return `<div class="rsec"><b class="rl">【${label}】</b><p class="rp">${hlMark(text, spans)}</p></div>`;
    };
    const qq = String(d.question || '');
    const aa = String(d.answer || '');
    const rsn = String(d.reason || '');
    const spQ = qq ? hlPick(qq, 2, 12, qq.length > 500 ? 0.3 : 0) : [];
    const spA = aa ? hlPick(aa, 1, 12, 0) : [];
    const spR = rsn ? hlPick(rsn, 2, 12, rsn.length > 500 ? 0.3 : 0) : [];
    return (qq ? see('질의요지', qq, spQ) : '') +
      see('회답', aa, spA) +
      see('이유', rsn, spR) +
      (d.ref_prec ? see('참조판례', d.ref_prec, []) : '');
  }
  if (d.adm) {
    /* 국민권익위원회 중앙행정심판위원회 — 행정심판재결례: 주문·청구취지·이유 */
    const see = (label, text, spans) => {
      if (!text) return '';
      return `<div class="rsec"><b class="rl">【${label}】</b><p class="rp">${hlMark(text, spans)}</p></div>`;
    };
    const ord = String(d.order || '');
    const rsn = String(d.reason || '');
    const spO = ord ? hlPick(ord, 1, 12, 0) : [];
    const spR = rsn ? hlPick(rsn, 2, 12, rsn.length > 500 ? 0.3 : 0) : [];
    return see('주문', ord, spO) +
      see('청구취지', d.claim || '', []) +
      see('이유', rsn, spR);
  }
  if (d.fss) {
    /* 금융감독원 금융분쟁조정위원회 — 결정례: 주문·청구취지·이유 / 분쟁조정사례: 민원내용·쟁점·처리결과·유의사항 */
    const see = (label, text, spans) => {
      if (!text) return '';
      return `<div class="rsec"><b class="rl">【${label}】</b><p class="rp">${hlMark(text, spans)}</p></div>`;
    };
    if (d.type === 'case') {
      const res = String(d['처리결과'] || '');
      const spR = res ? hlPick(res, 2, 12, res.length > 500 ? 0.3 : 0) : [];
      return see('민원내용', d['민원내용'] || '', []) +
        see('쟁점', d['쟁점'] || '', []) +
        see('처리결과', res, spR) +
        (d['유의사항'] ? see('소비자 유의사항', d['유의사항'], []) : '');
    }
    const ord = String(d.order || '');
    const rsn = String(d.reason || '');
    const spO = ord ? hlPick(ord, 1, 12, 0) : [];
    const spR = rsn ? hlPick(rsn, 2, 12, rsn.length > 500 ? 0.3 : 0) : [];
    return see('주문', ord, spO) +
      see('청구취지', d.claim || '', []) +
      see('이유', rsn, spR);
  }
  if (d.kca) {
    /* 소비자분쟁조정위원회 결정사례 — 사건개요 · 당사자주장 · 판단 · 결정사항 · 관련법률(원문) */
    const jud = String(d.judgment || '');
    const dec = String(d.decision || '');
    const spJ = jud ? hlPick(jud, 2, 12, jud.length > 500 ? 0.3 : 0) : [];
    const spD = dec ? hlPick(dec, 1, 12, 0) : [];
    const see = (label, text, spans) => {
      if (!text) return '';
      return `<div class="rsec"><b class="rl">【${label}】</b><p class="rp">${hlMark(text, spans)}</p></div>`;
    };
    return see('사건개요', d.synopsis || '', []) +
      see('당사자주장', d.claim || '', []) +
      see('판단', jud, spJ) +
      see('결정사항', dec, spD) +
      (d.law ? see('관련법률', d.law, []) : '');
  }
  if (d.cc) {
    /* 헌법재판소 결정례 — 판시사항 · 결정요지 · 주문 · 이유(원문) */
    const hold = String(d.holding || '');
    const reason = String(d.reason || '');
    const spH = hold ? hlPick(hold, 2, 12, hold.length > 400 ? 0.3 : 0) : [];
    const spI = d.issues ? hlPick(String(d.issues), 1, 12) : [];
    const spR = reason ? hlPick(reason, hold ? 1 : 2, 12, reason.length > 400 ? 0.3 : 0) : [];
    return part('판시사항', d.issues || '', spI) +
      part('결정요지', hold, spH) +
      part('주문', d.order || '', []) +
      part('이유', reason, spR);
  }
  const sp = hlSpans(d);
  const rsn = String(d.reason || '');
  const spR = rsn ? hlPick(rsn, 2, 12, rsn.length > 400 ? 0.3 : 0) : [];
  return part('판결요지', d.holding || '', sp.holding) +
    part('판시사항', d.issues || '', sp.issues) +
    part('이유', rsn, spR) +
    part('주문', d.order || '', []);
}

/* ── 모달 ─────────────────────────────── */
/* 목록 인덱스만으로는 바로 그린다 → 원문 조각(data/chunks/<id>.json)을 받아
    3줄 요약·핵심 쟁점·판결요지·서식 버튼을 채운다.
   2026-12-22 만화 3일 무료 체험 정책:
   · 체험 중(72시간): 만화 컷 + 양쪽 다툼 말풍선 + 3줄 요약을 무제한 무료(건수 제한 없음).
     판례 원문 전문·핵심 쟁점·서식은 「🔒 PRO로 전문 보기」 잠금 카드(PRO 유료 전용).
   · 체험 종료: 「🔒 PRO 맛보기 종료」 잠금 카드.
   · PRO 구독: 원문 전문까지 전부 열람. */
async function openModal(id) {
  const it = S.all.find(x => x.id === id);
  if (!it) return;
  let gate = { full: true, comic: true, reason: 'off', state: proTeaserState() };
  try { if (window.SEMOPRO && SEMOPRO.teaserRead) gate = SEMOPRO.teaserRead(id); } catch (e) {}
  const comicOpen = gate.comic !== false;
  const fullOpen = !!gate.full;
  renderTeaserUI();
  S.modalId = id;

  const m = $('#modal');
  const rawHead = it.tax ? '📄 실제 조세심판원 결정례 원문' : (it.ftc ? '📄 실제 공정거래위원회 결정문 원문' : (it.pipc ? '📄 실제 개인정보 분쟁조정 사례 원문' : (it.rent ? '📄 실제 임대차 분쟁조정 사례 원문' : (it.expc ? '📄 실제 법령해석례 원문' : (it.adm ? '📄 실제 행정심판 재결례 원문' : (it.fss ? (it.kind === '분쟁조정사례' ? '📄 실제 분쟁조정사례 원문' : '📄 실제 조정결정 원문') : (it.kca ? '📄 실제 조정결정 원문' : (it.cc ? '📄 실제 결정문 원문' : (instOf(it) && it.court !== '대법원' ? '📄 실제 판결문 원문' : '📄 실제 판결요지')))))))));
  const previewHTML = `
      <div class="comic">
        <img src="${sceneOf(it)}" alt="판례 상황 만화">
        <div class="bub a" id="bubA"></div>
        <div class="bub b" id="bubB"></div>
        <div class="badge-comic">🎨 만화로 보는 ${it.tax ? '조세심판' : (it.ftc ? '공정위 결정' : (it.pipc ? '개인정보 조정' : (it.rent ? '임대차 조정' : (it.expc ? '법령해석례' : (it.adm ? '행정심판 재결례' : (it.fss ? (it.kind === '분쟁조정사례' ? '분쟁조정사례' : '조정결정') : (it.kca ? '결정사례' : (it.cc ? '결정례' : '판례'))))))))}</div>
      </div>

      <div class="bigv">
        <div><div class="k">${it.tax ? '조세심판원의 결정' : (it.ftc ? '공정거래위원회의 의결' : (it.pipc ? '개인정보분쟁조정위원회의 판단' : (it.rent ? '임대차분쟁조정위원회의 조정' : (it.expc ? '법제처의 회답' : (it.adm ? '중앙행정심판위원회의 재결' : (it.fss ? '금융분쟁조정위원회의 결정' : (it.kca ? '소비자분쟁조정위원회의 결정' : (it.cc ? '헌법재판소의 결정' : '법원의 결론'))))))))}</div><div class="v">${esc(it.verdict)}</div></div>
        <div class="o" id="orderBox">${esc(it.snip)}</div>
      </div>

      <div class="blk" id="sumBlk"><h3>📌 쉬운 3줄 요약</h3>
        <ul class="steps"><li><b>1</b><span class="loadline">불러오는 중…</span></li></ul>
      </div>`;
  const detailHTML = fullOpen
    ? `<div class="blk"><h3>⚖️ 핵심 쟁점</h3><p class="kp" id="kpBox">불러오는 중…</p></div>

      <div class="blk"><h3>${rawHead} <em>${it.tax ? '조세심판원 원문' : (it.ftc ? '공정거래위원회 원문' : (it.pipc ? '개인정보보호위원회 원문' : (it.rent ? '임대차분쟁조정위원회 원문' : (it.fss ? '금융감독원 원문' : (it.kca ? '한국소비자원 원문' : (it.expc ? '법제처 국가법령정보센터 원문' : '국가법령정보센터 원문'))))))}</em></h3>
        <p class="rawhint">✍️ <b>금색 굵은 글씨</b>가 이 사건의 핵심 판단 부분입니다</p>
        <div class="raw" id="rawBox">불러오는 중…</div>
      </div>

      <div class="acts" id="actsBox"></div>`
    : lockCardHTML(gate.reason || (comicOpen ? 'proonly' : 'expired'), { id: 'teaserLock' });

  m.innerHTML = `<div class="dim" data-close></div>
  <div class="sheet">
    <div class="bar"><i></i></div>
    <button class="x" data-close>✕</button>
    <div class="pad">
      <div class="mhead">
        <div class="rowtop"><span class="cat">${esc(it.catnm)}</span>${srcTags(it)}${badge(it)}</div>
        <h2>${esc(it.name)}</h2>
        <p class="meta"><b>${esc(it.court)}</b> ${fmtDate(it.date)} ${esc(it.kind)} · ${esc(it.case_no)}</p>
      </div>

      ${comicOpen ? previewHTML : ''}
      ${detailHTML}

      <div class="srcbox" data-case-no="${esc(it.case_no)}">
        <div class="srcl"><span aria-hidden="true">🏛️</span><b>출처</b> ${it.tax ? '법제처 국가법령정보센터(law.go.kr) 조세심판원 특별행정심판재결례(조세심판 결정례)' : (it.ftc ? '법제처 국가법령정보센터(law.go.kr) 공정거래위원회 결정문' : (it.pipc ? '개인정보보호위원회 개인정보분쟁조정위원회 분쟁조정 사례 (kopico.go.kr)' : (it.rent ? '주택·상가건물 임대차분쟁조정위원회 조정사례 (hldcc.or.kr · adrhome.reb.or.kr)' : (it.expc ? '법제처 국가법령정보센터(law.go.kr) 법제처 법령해석례' : (it.adm ? '법제처 국가법령정보센터(law.go.kr) 국민권익위원회 중앙행정심판위원회 행정심판재결례' : (it.fss ? '금융감독원 금융분쟁조정위원회 결정례·분쟁조정사례 (fss.or.kr)' : (it.kca ? '한국소비자원 소비자분쟁조정위원회 결정사례 (kca.go.kr · 품목별 분쟁조정결정사례)' : (it.cc ? '법제처 국가법령정보센터(law.go.kr) 헌법재판소 결정례' : '법제처 국가법령정보센터(law.go.kr) 대법원·고등법원·지방법원 등 1·2·3심 공개 판례 · 헌법재판소 결정례'))))))))}</div>
        <p class="srcp">${it.tax ? `결정례 <b>${esc(it.case_no)}</b> · 조세심판원 공개 결정례` : (it.ftc ? `사건번호 <b>${esc(it.case_no)}</b> · 공정거래위원회 공개 결정문` : (it.pipc ? `조정사례 <b>${esc(it.case_no)}</b> · 개인정보분쟁조정위원회 공개 조정결정사례` : (it.rent ? `조정사례 <b>${esc(it.case_no)}</b> · ${esc(it.court)} 공개 조정사례` : (it.expc ? `법령해석례 <b>${esc(it.case_no)}</b> · 법제처 공개 법령해석례` : (it.adm ? `재결례 <b>${esc(it.case_no)}</b> · 국민권익위원회 중앙행정심판위원회 공개 재결례` : (it.fss ? (it.kind === '분쟁조정사례' ? `분쟁조정사례 <b>${esc(it.case_no)}</b> · 금융감독원 공개 사례` : `결정번호 <b>${esc(it.case_no)}</b> · 금융감독원 금융분쟁조정위원회 공개 결정문`) : (it.kca ? `결정사례 <b>${esc(it.case_no)}</b> · 한국소비자원 소비자분쟁조정위원회 공개 결정문` : `사건번호 <b>${esc(it.case_no)}</b> 기준 원문 확인 가능`)))))))}${it.kca ? ' · 한국소비자원 누리집 저작권정책에 따라 출처를 표시합니다' : ''}</p>
        <a class="btn ghost" href="${esc(it.src)}" target="_blank" rel="noopener">🔗 ${it.tax ? '국가법령정보센터에서 조세심판 결정례 원문 보기' : (it.ftc ? '국가법령정보센터에서 공정위 결정문 원문 보기' : (it.pipc ? '개인정보보호위원회에서 조정사례 원문 보기' : (it.rent ? '조정위원회에서 조정사례 원문 보기' : (it.expc ? '국가법령정보센터에서 해석례 원문 보기' : (it.adm ? '국가법령정보센터에서 재결례 원문 보기' : (it.fss ? '금융감독원에서 원문 보기' : (it.kca ? '한국소비자원에서 결정사례 원문 보기' : `국가법령정보센터에서 ${it.cc ? '결정례' : '판례'} 원문 보기`)))))))}</a>
      </div>

      <p class="note">요약·해설은 참고용입니다. 개별 사안의 최종 판단은 변호사 상담을 권합니다.</p>
    </div>
  </div>`;
  m.classList.add('on');
  document.body.style.overflow = 'hidden';
  m.scrollTop = 0;
  const sheet = $('.sheet', m);
  sheet.scrollTop = 0;
  try { if (window.SemoV44) SemoV44.attachSheet(sheet); } catch (e) {}

  if (!comicOpen) return;   // 72시간 체험 종료 — 「🔒 PRO 맛보기 종료」 잠금 카드만 (누르면 PRO 구독 안내)

  const d = await getChunk(it.id);
  if (S.modalId !== id || !$('#modal').classList.contains('on')) return;   // 그새 닫혔다
  const sum = document.getElementById('sumBlk');
  if (!d) {
    if (sum) sum.innerHTML = `<h3>📌 쉬운 3줄 요약</h3><p class="rawhint">요약을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.</p>`;
    const rb = document.getElementById('rawBox');
    if (rb) rb.textContent = '원문을 불러오지 못했습니다. 아래 「국가법령정보센터」 링크에서 확인해 주세요.';
    return;
  }
  if (sum && d.summary) {
    sum.innerHTML = `<h3>📌 쉬운 3줄 요약</h3>
      <ul class="steps">${d.summary.map((s, i) => `<li><b>${i + 1}</b><span>${esc(s)}</span></li>`).join('')}</ul>`;
  }
  const ba = document.getElementById('bubA'), bb = document.getElementById('bubB');
  const pair = comicPair(d, id);
  if (ba && pair[0]) ba.textContent = pair[0];
  if (bb) {
    if (pair[1]) bb.textContent = pair[1];
    else { bb.style.display = 'none'; if (ba) ba.classList.add('solo'); }
  }
  if (!fullOpen) return;   // 체험 중 — 만화 말풍선 + 3줄 요약까지. 원문 전문·쟁점·서식은 「🔒 PRO로 전문 보기」 뒤
  const kp = document.getElementById('kpBox');
  if (kp && d.key_point) kp.textContent = d.key_point;
  const ob = document.getElementById('orderBox');
  if (ob && d.order) ob.textContent = d.order.length > 92 ? d.order.slice(0, 92) + '…' : d.order;
  const acts = document.getElementById('actsBox');
  if (acts) {
    const formQ = d.form_q || it.form_q;
    acts.innerHTML = `<a class="btn gold" href="${DOCUHUB + encodeURIComponent(formQ)}" target="_blank" rel="noopener">📝 서식왕에서 「${esc(formQ)}」 찾기</a>`;
  }
  const rb = document.getElementById('rawBox');
  if (rb) {
    rb.innerHTML = rawHTML(d);
    // 핵심 문장이 접힌 영역 밖에 있으면 그 문장이 바로 보이도록 스크롤
    const first = $('strong.hl', rb);
    if (first) {
      const top = first.offsetTop - rb.offsetTop;
      if (top > rb.clientHeight - 46) rb.scrollTop = top - 14;
    }
  }
}
function closeModal() {
  const wasOn = $('#modal').classList.contains('on');
  $('#modal').classList.remove('on');
  S.modalId = null;
  if (!document.querySelector('.spp-ov')) document.body.style.overflow = '';
  /* 목록의 잠금 꼬리표(🔒 PRO 맛보기 종료) 갱신 */
  if (wasOn && proTeaserState().enabled) renderFeed();
}

/* ── 탭 ───────────────────────────────── */
function setView(v) {
  S.view = v;
  $('#view-feed').hidden = v !== 'feed';
  $('#view-chat').hidden = v !== 'chat';
  $$('.tabbar button').forEach(b => b.classList.toggle('on', b.dataset.view === v));
  window.scrollTo({ top: 0 });
}

/* ── 변론 도우미 ──────────────────────── */
const SCENARIO = [
  { re: /(돈|금전).*(빌려|빌려줬|빌려주|대여|차용|꿔)|갚지|안\s*갚|떼먹|사채|이자|보증서|보증해/, cat: 'civil',
    pre: /(대여금|차용금|약정금|금전소비대차)/, neg: /(중복제소|파산|회생|주주|어음|수표)/,
    kw: ['대여금', '차용금', '약정금', '구상금', '부당이득', '보증금'] },
  { re: /공사|도급|하도급|시공|기성|공사비|공사대금|하자|보수|철거|설비|장비|자재|현장/, cat: 'build',
    pre: /(공사대금|하도급|도급|하자|지체상금)/,
    kw: ['공사대금', '도급', '하도급', '하자', '지체상금', '시공'] },
  { re: /전세|보증금|집주인|임대|월세|상가|권리금|명도|퇴거|계약갱신|재계약|관리비|누수|층간/, cat: 'estate',
    pre: /(임대차|보증금|건물인도|전세|권리금|소유권이전등기)/,
    kw: ['임대차', '보증금', '건물인도', '전세', '권리금', '소유권이전등기'] },
  { re: /산재|다쳤|다쳐|부상|업무상|재해|요양|장해|현장에서|떨어져|깔려|과로|직업병/, cat: 'labor',
    pre: /(산업재해|업무상재해|업무상|산재|요양|장해|평균임금|과로)/, neg: /(재해위로금|보훈|국가유공자|군인)/,
    kw: ['업무상재해', '산업재해', '재해', '장해', '요양', '평균임금'] },
  { re: /해고|임금|월급|퇴직금|야근|수당|최저임금|부당|징계|권고사직|실업급여/, cat: 'labor',
    pre: /(해고|임금|퇴직금|근로|징계)/, neg: /(재해위로금|보훈)/,
    kw: ['해고', '임금', '퇴직금', '근로'] },
  { re: /교통사고|접촉사고|뺑소니|음주운전|과실|차대|후미|추돌|신호위반|보험금|운전/, cat: 'traffic',
    pre: /(교통사고|손해배상\(자\)|도주|자동차)/, neg: /(부정경쟁|영업비밀|특허)/,
    kw: ['교통사고', '손해배상(자)', '도주', '보험금', '구상금', '과실'] },
  { re: /이혼|재산분할|양육|위자료|상속|유언|유류분|친권|면접교섭|혼인|배우자|외도|가정폭력/, cat: 'family',
    pre: /(이혼|재산분할|양육|유류분|상속|친권|면접교섭)/,
    kw: ['이혼', '재산분할', '양육', '유류분', '상속', '친권', '위자료'] },
  { re: /사기|고소|횡령|배임|폭행|협박|명예훼손|모욕|성추행|성폭력|절도|보이스피싱|도박|마약|스토킹|무고|사문서/, cat: 'criminal',
    pre: /(사기|횡령|배임|폭행|명예훼손|모욕|성폭력|유사수신|음주운전)/,
    kw: ['사기', '횡령', '배임', '폭행', '명예훼손', '성폭력', '유사수신'] },
  { force: /병원|수술|마취|오진|의료사고|분만|입원/, re: /병원|수술|진료|의사|마취|오진|의료사고|부작용|수술대|분만|치료\s*(과실|중)/, cat: 'medical',
    pre: /(손해배상\(의\)|의료법위반|업무상과실치상|업무상과실치사)/,
    kw: ['손해배상(의)', '의료법위반', '업무상과실치상', '업무상과실치사', '설명의무', '진료'] },
  { force: /명예훼손|모욕|악플|비방|허위사실/, re: /명예훼손|모욕|악플|댓글|게시글|비방|허위사실|카페에\s*올|인터넷에\s*올/, cat: 'defamation',
    pre: /(명예훼손|모욕|정보통신망)/,
    kw: ['명예훼손', '모욕', '정보통신망', '공연성', '비방'] },
  { force: /보험금|보험사|고지의무|면책|상해보험|실손/, re: /보험금|보험사|고지의무|면책|약관|상해보험|질병보험|실손/, cat: 'insurance',
    pre: /(보험금|보험)/, kw: ['보험금', '고지의무', '약관', '면책', '상해보험'] },
  { force: /누수|층간소음|윗집|아래집|반려견|개에게\s*물|곰팡이/, re: /누수|층간소음|윗집|아래집|곰팡이|반려견|개에게\s*물|개한테\s*물|소음/, cat: 'neighbor',
    pre: /(손해배상\(기\)|누수|층간소음|공작물)/,
    kw: ['누수', '층간소음', '공작물', '점유자', '소음'] },
  { force: /지역주택조합|지주택|분담금|안심보장증서/, re: /지역주택조합|지주택|분담금|조합원|안심보장증서|분양\s*(계약|대금|해제)/, cat: 'housing',
    pre: /(지역주택조합|분담금|분양|조합원)/,
    kw: ['지역주택조합', '분담금', '분양대금', '조합원', '안심보장증서'] },
  { force: /중고|당근|환불|반품|청약철회|쇼핑몰|택배/, re: /중고|당근|환불|반품|청약철회|물품대금|택배|쇼핑몰/, cat: 'resale',
    pre: /(물품대금|매매대금|청약철회|환불|하자)/,
    kw: ['물품대금', '매매대금', '청약철회', '환불', '하자담보'] },
  { re: /협박|공갈|강요|갈취|돈\s*뜯/, cat: 'criminal',
    pre: /(협박|공갈|강요)/, neg: /(성폭력|촬영물)/,
    kw: ['협박', '공갈', '강요', '특수협박', '공갈미수'] },
  { re: /사칭|보이스피싱|피싱|명의도용/, cat: 'criminal',
    pre: /(사칭|사기|전기통신금융사기)/,
    kw: ['사칭', '사기', '전기통신금융사기', '공무원자격사칭'] },
  { re: /영업정지|과징금|세금|과세|국세|지방세|면허|행정|처분|구제|인허가|벌금|취소/, cat: 'admin',
    pre: /(처분|부과|과징금|영업정지|허가|취소|징수)/,
    kw: ['처분', '부과', '과징금', '영업정지', '허가', '조세', '취소'] }
];

function detect(text) {
  const t = text.replace(/\s+/g, ' ');
  let best = null, bestScore = 0, kws = [], pre = null, neg = null;
  const hit = [];
  for (const sc of SCENARIO) {
    const ms = t.match(new RegExp(sc.re.source, 'g'));
    if (ms) {
      hit.push(sc);
      const sc2 = ms.length * 3 + (ms[0] || '').length;
      if (sc2 > bestScore) { bestScore = sc2; best = sc.cat; pre = sc.pre || null; neg = sc.neg || null; }
      kws = kws.concat(sc.kw);
    }
  }
  // '중고거래', '누수', '지역주택조합'처럼 분야를 확정하는 말이 있으면 그 분야로
  for (const sc of hit) {
    if (sc.force) { best = sc.cat; pre = sc.pre || null; neg = sc.neg || null; break; }
  }
  return { cat: best, kws, pre, neg };
}

function scoreItems(text, cat, kws, pre, neg, extra) {
  const tk = tokens(text).concat(kws).concat(extra || []);
  const strict = !!(extra && extra.length);   // 상황 키워드가 있으면 그 낱말이 걸린 판례 우선
  const scored = S.all.map(it => {
    let s = 0, nameHits = 0, otherHits = 0;
    const nm = it.name.toLowerCase(), kp = it.snip.toLowerCase(), kw = it.kw.toLowerCase();
    for (const t of tk) {
      if (!t || t.length < 2) continue;
      const t2 = t.length > 2 ? t.slice(0, -1) : t;
      if (nm.includes(t) || nm.includes(t2)) { s += 12; nameHits++; }
      else if (kp.includes(t) || kp.includes(t2)) { s += 4; otherHits++; }
      else if (kw.includes(t) || kw.includes(t2)) { s += 1; otherHits += 0.5; }
    }
    const inCat = !!(cat && it.cat === cat);
    if (strict && !nameHits && !inCat) return { it, s: 0 };
    if (inCat) s += 8;
    if (pre && inCat && pre.test(it.name)) s += 13;
    if (neg && neg.test(it.name)) s -= 22;
    else if (neg && neg.test(it.snip || '')) s -= 12;         // 이름은 맞지만 쟁점이 다른 판례
    return { it, s };
  }).filter(x => x.s > 0);
  scored.sort((a, b) => b.s - a.s || (a.it.date < b.it.date ? 1 : -1));
  return scored.slice(0, 3).map(x => x.it);
}

const MARK_POS = /(인정된다|성립한다|해당한다|타당하다|위법하다|무효|책임이 있다|지급하여야|받아들일 수 없다|받아들이기 어렵다|파기|기각|취소|인용|유죄|무죄|보장|구제)/;
function sentences(text, n, pref) {
  const parts = String(text || '').split(/(?<=[.?!])\s+/)
    .map(s => s.trim().replace(/^\[\d+\]\s*/, '').replace(/^[-·•]\s*/, ''))
    .filter(s => s.length >= 26 && s.length <= 118);
  const pick = [];
  for (const p of parts) {
    if (pref && pref.test(p)) pick.push(p);
    if (pick.length >= n) break;
  }
  for (const p of parts) {
    if (pick.length >= n) break;
    if (!pick.includes(p)) pick.push(p);
  }
  return pick.slice(0, n);
}

/* ── 준비서류: 말씀하신 "없는 서류"는 대체 증거로 ─────────── */
/* 의뢰인이 "차용증이 없다"처럼 이미 없는 자료를 말하면, 그 서류를 준비물로 다시
   띄우지 않고 같은 사실을 증명할 수 있는 다른 증거로 바꿔 안내한다. */
const DOC_ALT = [
  ['차용증', [
    '계좌이체 내역서(입금 확인증)',
    '카카오톡·문자 대화 내역 — 「언제 갚겠다」 등 채무 인정 문구',
    '통화 녹음 내역(채무를 인정하는 발언)',
    '내용증명 발송 기록(최고 증거)'
  ]],
  ['각서', [
    '채무를 인정하는 문자·카톡 대화',
    '계좌이체 내역서(입금 확인증)',
    '통화 녹음 내역'
  ]],
  ['계약서', [
    '견적서·발주 내역',
    '세금계산서·계좌이체 내역',
    '카톡·문자 작업 지시/합의 내역',
    '현장 사진·납품 기록'
  ]],
  ['영수증', ['계좌이체·카드 승인 내역', '거래명세서·거래처 장부', '카톡·문자 주문 내역']],
  ['진단서', ['진료비 영수증·진료기록 사본', '병원 진료확인서', '사고 현장 사진·목격자 진술']],
  ['내용증명', ['등기우편 접수증', '발송 사실을 알 수 있는 문자·카톡 내역', '통화 녹음 내역']],
  ['녹음', ['카카오톡·문자 대화 내역', '주변 목격자 연락처', 'CCTV·블랙박스 영상 확보 요청']],
  ['사진', ['CCTV·블랙박스 영상', '목격자 연락처·진술', '현장 임장 기록·시정 요구 문서']],
  ['통장', ['거래 은행 발급 거래내역서', '모바일뱅킹·ATM 이체 확인 캡처', '상대방의 채무 인정 문자']],
  ['목격자', ['CCTV·블랙박스 영상', '현장 사진', '주변 상가·관리사무소 협조 요청 기록']],
  ['증거', ['상대방과의 통화·문자·카톡 기록 전부', '목격자·지인의 연락처와 진술', '계좌이체·카드 사용 내역(시간·장소 확인)', '상대방이 한 말·행동을 적어 둔 메모나 녹취']]
];
const MISS_RE = DOC_ALT.map(([doc]) => [doc, doc === '증거'
  ? /(?:증거|증빙|자료|서류)\s*(?:가|이|은|는|도)?\s*(?:없|안\s*있)/
  : new RegExp(doc + '\\s*(?:이|가|은|는|도|을|를)?\\s*(?:없|안\\s*있|못\\s*(?:받|구|챙|쓰|작성|남)|분실|잃어|빠져|안\\s*(?:받|썼))')]);

function missingDocs(text) {
  const t = String(text || '');
  const out = [];
  for (const [doc, re] of MISS_RE) if (re.test(t) && !out.includes(doc)) out.push(doc);
  return out;
}

function evPlan(text, cat, top) {
  const topic = EV_TOPIC.find(([re]) => re.test(String(text || '')));
  const base = (topic ? topic[1] : ((cat && EV[cat]) ? EV[cat] : (top.evidence || []))).slice();
  const miss = missingDocs(text);
  if (!miss.length) return { base, miss, alt: [] };
  const keep = [];
  for (const item of base) {
    const segs = item.split('·').map(s => s.trim()).filter(Boolean);
    const hit = segs.some(s => miss.some(d => s.includes(d)));
    if (!hit) { keep.push(item); continue; }
    const rest = segs.filter(s => !miss.some(d => s.includes(d)) && s.length >= 4);
    if (rest.length) keep.push(rest.join('·'));   // 「차용증·계약서 원본」에서 계약서 원본만 남김
  }
  const alt = [];
  for (const d of miss) {
    const row = DOC_ALT.find(r => r[0] === d);
    if (row) for (const a of row[1]) if (!alt.includes(a)) alt.push(a);
  }
  return { base: keep, miss, alt };
}

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

function el(html) {
  const d = document.createElement('div');
  d.innerHTML = html.trim();
  return d.firstElementChild;
}
function scrollChat() {
  const box = $('#chatlog');
  window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' });
}
function pushMsg(html, mine) {
  const m = el(`<div class="msg${mine ? ' me' : ''}">
    <div class="ava">${mine ? '🙋' : '⚖️'}</div>
    <div class="bubble">${html}</div></div>`);
  $('#chatlog').appendChild(m);
  scrollChat();
  return m;
}
function pushTyping() {
  const m = el(`<div class="msg"><div class="ava">⚖️</div><div class="bubble typing"><i></i><i></i><i></i></div></div>`);
  $('#chatlog').appendChild(m);
  scrollChat();
  return m;
}
/* 맛보기 잠금 카드 — 변론 도우미 한도 소진/3일 종료 때 결과 대신 띄우는 CTA */
function pushLockMsg(html) {
  const m = el(`<div class="msg msg-lock"><div class="bubble bubble-lock">${html}</div></div>`);
  $('#chatlog').appendChild(m);
  scrollChat();
  return m;
}

/* ── 상황별 변론 템플릿 (data/sit.json) ─────────────── */
/* 서버 없이 브라우저에서 매칭한다. 상황 유형(types) × 쟁점 변형(mods) 조합. */
let SIT = null;
async function ensureSit() {
  if (SIT) return SIT;
  try {
    const r = await fetch('data/sit.json?v=' + DATA_VER);
    SIT = await r.json();
  } catch (e) {
    SIT = { types: [], mods: [], combos: 0, cats: {} };
  }
  return SIT;
}
const NQ = (s) => String(s || '').toLowerCase().replace(/\s+/g, '');
/* 어디에나 나오는 흔한 낱말은 가볍게만 본다(예: '카톡', '피해') */
const GENERIC_K = new Set(['카톡', '문자', '돈', '집', '사고', '계약', '보험', '회사', '피해',
  '신고', '가족', '소송', '합의', '경찰', '이혼', '영상', '사진', '자료', '내용', '상대', '문제']);
function sitMatch(q) {
  const nq = NQ(q);
  const tk = tokens(q);
  const out = [];
  for (const t of (SIT.types || [])) {
    let s = 0, hit = 0, strong = 0;
    for (const k of t.k) {
      const kk = NQ(k);
      if (kk.length < 2 || !nq.includes(kk)) continue;
      if (GENERIC_K.has(kk)) { s += 3; hit++; }
      else { s += 8 + Math.min(10, kk.length * 1.2); hit++; strong++; }
    }
    for (const w of tk) if (NQ(t.t).includes(w)) s += 3;
    if (strong) s += 2;
    if (s > 0) out.push({ t, s, strong });
  }
  out.sort((a, b) => b.s - a.s || b.strong - a.strong);
  return out;
}
function modMatch(q) {
  const s = String(q || '');
  const out = [];
  for (const m of (SIT.mods || [])) {
    try { if (new RegExp(m.re).test(s)) out.push(m); } catch (e) { /* 잘못된 패턴은 건너뜀 */ }
  }
  return out;
}
const uniqList = (arr, cap) => {
  const o = [];
  for (const x of arr) {
    const k = String(x).replace(/\s/g, '');
    if (!k) continue;
    const head = k.slice(0, 14);
    if (o.some(y => {
      const yk = String(y).replace(/\s/g, '');
      return yk === k || (head.length >= 8 && yk.slice(0, 14) === head);
    })) continue;
    o.push(x);
    if (cap && o.length >= cap) break;
  }
  return o;
};

async function ask(text) {
  const q = String(text || '').trim();
  if (!q) return;
  /* 변론 도우미는 체험 중에도 PRO 유료 전용 — PRO가 아니면 🔒 PRO 전용 잠금 카드 + 구독 안내 모달 */
  let gate = { full: true, reason: 'off' };
  try { if (window.SEMOPRO && SEMOPRO.teaserChat) gate = SEMOPRO.teaserChat(); } catch (e) {}
  renderTeaserUI();
  if (!gate.full) {
    pushMsg(esc(q), true);
    $('#chatInput').value = '';
    pushLockMsg(lockCardHTML(gate.reason, { chat: true }));
    openPro(gate.reason || 'proonly');
    return;
  }
  pushMsg(esc(q), true);
  $('#chatInput').value = '';
  await ensureSit();
  const det = detect(q);
  const ranked = sitMatch(q);
  const mods = modMatch(q).slice(0, 3);
  const hit = ranked[0] && ranked[0].s >= 13 && ranked[0].strong ? ranked[0].t : null;
  const cat = hit ? hit.cat : det.cat;
  const extra = hit ? String(hit.q || '').split(/\s+/).filter(Boolean) : [];
  let matches = scoreItems(q, cat, det.kws, det.pre, det.neg, extra);
  if (hit && extra.length) {
    // 분야 안 판례 + 낱말이 이름에 걸린 판례를 함께 본다(분야 안에 자료가 적을 때 대비)
    const wide = scoreItems(q, null, det.kws, null, null, extra);
    const seen = new Set(matches.map(x => x.id));
    for (const it of wide) {
      if (matches.length >= 3) break;
      if (!seen.has(it.id)) { matches.push(it); seen.add(it.id); }
    }
  }

  let t = pushTyping();
  await sleep(450);

  if (!hit && !matches.length) {
    t.remove();
    pushMsg(`<h4>세모판 변론 도우미</h4>
      <p>말씀하신 사안을 바로 분류하지 못했습니다. 누가·무엇을·어떻게 했는지 조금만 더 적어 주세요.</p>
      <ul><li>예: “돈을 빌려줬는데 갚지 않아요”</li><li>예: “공사 대금을 못 받았습니다”</li><li>예: “일하다 다쳤는데 산재가 될까요”</li></ul>`);
    return;
  }

  // ── ① 어떤 상황으로 봤는지 + 유사 실제 판례
  const top = matches[0] || null;
  const cards = matches.slice(0, 3).map(it => `<button class="mcard" data-id="${it.id}">
      <img src="${sceneOf(it)}" alt="">
      <div class="t"><b>${esc(it.name)}</b><span>${esc(it.court)} · ${esc(it.case_no)} · ${esc(it.verdict)}</span></div>
    </button>`).join('');
  t.remove();
  pushMsg(`<h4>${hit ? '이렇게 정리했습니다' : '비슷한 실제 판례를 찾았습니다'}</h4>
    ${hit ? `<p class="sitchip">📌 <b>${esc(hit.t)}</b></p>` : ''}
    <p>${hit ? `「${esc(hit.t)}」 상황으로 보고 <b>변론 포인트 · 예상 반박 · 증거</b>를 짜 봤습니다.` : '말씀하신 사안과 가까운 판례로 변론을 정리했습니다.'}
    ${top ? `<br>가장 가까운 판례는 「${esc(top.court)} ${esc(top.case_no)}」입니다.` : ''}</p>
    ${cards}`);
  await sleep(600);

  // 상세 본문(있으면 실제 판단 문장 인용)
  let full = null;
  if (top) {
    try {
      full = await getChunk(top.id);
    } catch (e) { /* 오프라인이면 요약본으로 */ }
  }
  const holdTxt = (full && (full.holding || full.answer || full.order)) || (top ? top.kw : '');
  const issTxt = (full && (full.issues || full.question)) || (top ? top.snip : '');

  // ── ② 변론 포인트
  t = pushTyping(); await sleep(520); t.remove();
  const points = [];
  if (hit) points.push(...hit.p);
  for (const m of mods) points.push(...(m.p || []));
  if (!hit && top) {
    const hs = sentences(holdTxt, 2, MARK_POS);
    if (hs[0]) points.push(`내 편에 유리한 판시 — ${hs[0]}`);
    if (hs[1]) points.push(`한 번 더 밀어붙일 근거 — ${hs[1]}`);
    const tkp = (full && full.key_point) || (top && top.snip) || '';
    if (tkp) points.push(`이 사건의 핵심 쟁점 — ${tkp}`);
  }
  if (top) points.push(`${top.expc ? '법제처 법령해석' : (top.adm ? '중앙행정심판위원회 재결' : (top.fss ? '금융분쟁조정위원회 결정' : (top.kca ? '소비자분쟁조정위원회 결정' : (top.cc ? '헌법재판소 결정' : '법원이 내린 결론'))))} — ${top.verdict}${(full && full.key_point) ? ` (쟁점: ${full.key_point})` : ''}`);
  pushMsg(`<h4>① 법정 변론 포인트</h4>
    ${mods.length ? `<p class="modline">🔎 함께 살핀 쟁점: ${mods.map(m => `<b>${esc(m.t)}</b>`).join(' · ')}</p>` : ''}
    <ul>${uniqList(points, 6).map(x => `<li>${esc(x)}</li>`).join('')}</ul>`);
  await sleep(650);

  // ── ③ 상대방 예상 반박 & 대응
  t = pushTyping(); await sleep(560); t.remove();
  const rSay = hit ? hit.r[0] : '';
  const rAns = hit ? hit.r[1] : '';
  const modR = mods.map(m => m.r).filter(Boolean);
  const law = (top && (sentences(holdTxt, 1, MARK_POS)[0] || (full && full.key_point) || top.snip)) || '';
  pushMsg(`<h4>② 상대방 예상 반박 &amp; 대응</h4>
    ${rSay ? `<p><b>상대는 이렇게 나옵니다.</b> ${esc(rSay)}</p><p><b>이렇게 받아치세요.</b> ${esc(rAns)}</p>` : ''}
    ${law ? `<p><b>판례가 뒷받침합니다.</b> ${top ? `「${esc(top.court)} ${esc(top.case_no)}」는 “${esc(String(law).slice(0, 150))}”라고 판단했습니다.` : esc(law)}</p>` : ''}
    ${modR.map(x => `<p>➕ ${esc(x)}</p>`).join('')}
    ${matches[1] ? `<p><b>보강 판례.</b> 「${esc(matches[1].court)} ${esc(matches[1].case_no)}」도 함께 인용하면 주장이 단단해집니다.</p>` : ''}`);
  await sleep(650);

  // ── ④ 증거 & 서식
  t = pushTyping(); await sleep(500); t.remove();
  const evp = evPlan(q, cat, top || { evidence: [] });
  const formQ = (hit && hit.f) ? hit.f : (cat && FORM[cat] ? FORM[cat] : (top ? top.form_q : '고소장'));
  const extraEv = hit ? hit.e : [];
  const modEv = mods.flatMap(m => m.e || []);
  const ev = uniqList([...extraEv, ...evp.base, ...modEv], 7);
  const alt = evp.alt.map(e => `<li>${esc(e)}</li>`).join('');
  const missLine = evp.miss.length
    ? `<p class="missnote">✅ <b>${esc(evp.miss.join('·'))}</b>이(가) 없어도 괜찮습니다. 아래처럼 같은 사실을 증명하는 자료로 대신하세요 — 오히려 결정적인 증거가 되는 경우가 많습니다.</p>
    <p class="altcap">🔁 대체 증거</p><ul class="altlist">${alt}</ul>
    ${ev.length ? `<p class="altcap">➕ 그 밖에 함께 챙길 것</p><ul>${ev.map(e => `<li>${esc(e)}</li>`).join('')}</ul>` : ''}`
    : `<ul>${ev.map(e => `<li>${esc(e)}</li>`).join('') || '<li>계약서·대화 내역·이체 내역 등 기본 자료</li>'}</ul>`;
  pushMsg(`<h4>③ 지금 챙겨야 할 증거 &amp; 바로 쓸 서식</h4>
    ${missLine}
    <p style="margin-top:8px">증거는 <b>시간순</b>으로 정리하고, 원본은 보관하면서 사본을 제출하세요.</p>
    <a class="btn gold" style="margin-top:10px" href="${DOCUHUB + encodeURIComponent(formQ)}" target="_blank" rel="noopener">📝 서식왕에서 「${esc(formQ)}」 찾기</a>
    ${top ? `<button class="btn ghost" style="margin-top:8px" data-id="${top.id}">📄 「${esc(top.case_no)}」 ${top.expc ? '법령해석례' : (top.adm ? '행정심판 재결례' : (top.fss ? (top.kind === '분쟁조정사례' ? '분쟁조정사례' : '조정결정') : (top.kca ? '결정사례' : (top.cc ? '헌재 결정' : '판례'))))} 원문·만화로 보기</button>` : ''}
    <p class="note" style="margin-top:10px">참고용 정리입니다. 구체적 소송은 변호사 상담이 필요합니다.</p>`);
  scrollChat();
}

/* 3일 무료 체험 종료 — 첫 진입에 한 번 「PRO 맛보기 종료」 안내와 함께 PRO 구독 모달을 띄운다 */
function maybeShowTrialEnd() {
  try {
    const st = proTeaserState();
    if (!(st.enabled && !st.sub && st.expired)) return;
    if (sessionStorage.getItem('semopan_trial_end_v1') === '1') return;
    const fire = () => {
      if (sessionStorage.getItem('semopan_trial_end_v1') === '1') return;
      const s2 = proTeaserState();
      if (!(s2.enabled && !s2.sub && s2.expired)) return;
      sessionStorage.setItem('semopan_trial_end_v1', '1');
      openPro('expired');
    };
    const sp = document.getElementById('splash');
    if (sp && !document.documentElement.classList.contains('splash-skip')) {
      let done = false;
      const go = () => { if (done) return; done = true; setTimeout(fire, 700); };
      window.addEventListener('semopan:splash-closed', go, { once: true });
      setTimeout(go, 6500);   // 표지가 안 닫히는 경우 대비
    } else {
      setTimeout(fire, 400);
    }
  } catch (e) {}
}

/* ── 이벤트 ───────────────────────────── */
function bind() {
  $('#catChips').addEventListener('click', e => {
    const b = e.target.closest('[data-cat]'); if (!b || b.disabled) return;
    S.cat = b.dataset.cat; S.page = 1; renderChips(); renderFeed();
  });
  $('#vChips').addEventListener('click', e => {
    const b = e.target.closest('[data-vg]'); if (!b) return;
    S.vg = b.dataset.vg; S.page = 1; renderChips(); renderFeed();
  });
  const sch = $('#sChips');
  if (sch) sch.addEventListener('click', e => {
    const b = e.target.closest('[data-src]'); if (!b) return;
    S.src = b.dataset.src; S.page = 1; renderChips(); renderFeed();
  });
  const ich = $('#iChips');
  if (ich) ich.addEventListener('click', e => {
    const b = e.target.closest('[data-inst]'); if (!b) return;
    S.inst = b.dataset.inst; S.page = 1; renderChips(); renderFeed();
  });
  const si = $('#q');
  si.addEventListener('input', () => {
    S.q = si.value.trim(); S.page = 1;
    $('#qClear').classList.toggle('on', !!S.q);
    renderFeed();
  });
  si.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); runSearch(); }
  });
  const qgo = $('#qGo');
  if (qgo) qgo.addEventListener('click', runSearch);
  $('#qClear').addEventListener('click', () => {
    si.value = ''; S.q = ''; S.page = 1; $('#qClear').classList.remove('on'); renderFeed(); si.focus();
  });
  $('#more').addEventListener('click', () => { S.page++; renderFeed(); });
  const tb = $('#teaserBar'), tf = $('#teaserFoot');
  if (tb) tb.addEventListener('click', () => openPro(teaserReason()));
  if (tf) tf.addEventListener('click', () => openPro(teaserReason()));
  document.addEventListener('click', e => {
    const po = e.target.closest('[data-pro-open]');
    if (po) { e.preventDefault(); openPro(po.dataset.proOpen || 'info'); return; }
    const card = e.target.closest('[data-id]');
    if (card) { openModal(card.dataset.id); return; }
    if (e.target.closest('[data-close]')) closeModal();
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !document.querySelector('.spp-ov')) closeModal(); });
  $$('.tabbar button').forEach(b => b.addEventListener('click', () => {
    const v = b.dataset.view;
    setView(v);
    /* 변론 도우미는 체험 중에도 PRO 유료 전용 — 누르면 잠금 카드 + PRO 구독 안내 모달 */
    if (v === 'chat') {
      const st = proTeaserState();
      if (st.enabled && !st.sub) openPro(st.expired ? 'expired' : 'proonly');
    }
  }));
  $('#chatForm').addEventListener('submit', e => { e.preventDefault(); ask($('#chatInput').value); });
  $('#samples').addEventListener('click', e => {
    const b = e.target.closest('[data-q]'); if (b) ask(b.dataset.q);
  });
  $('#openChat').addEventListener('click', () => {
    setView('chat');
    const st = proTeaserState();
    if (st.enabled && !st.sub) openPro(st.expired ? 'expired' : 'proonly');
  });
}

/* ── 오늘 방문자 수 — 무료 경량 카운터(하루 1회 +1, 이후 조회). 실패해도 앱은 그대로 동작 ── */
const VISIT_API = 'https://abacus.jasoncameron.dev';
const VISIT_NS = 'semopan-app';
function kstDayKey() {
  try {
    return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
  } catch (e) {
    const d = new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }
}
async function initTodayVisitors() {
  const pill = $('#todayVisitors'), num = $('#todayCount');
  if (!pill || !num) return;
  try {
    if (typeof navigator !== 'undefined' && navigator.onLine === false) return;
    const day = kstDayKey();
    const key = 'semopan-daily-' + day;
    const seenKey = 'semopan_visit_' + day;
    let seen = false;
    try { seen = localStorage.getItem(seenKey) === '1'; } catch (e) {}
    if (!seen) { try { seen = sessionStorage.getItem(seenKey) === '1'; } catch (e) {} }
    let ctl = null, timer = null;
    try {
      if (typeof AbortController !== 'undefined') {
        ctl = new AbortController();
        timer = setTimeout(() => { try { ctl.abort(); } catch (e) {} }, 4500);
      }
    } catch (e) {}
    let r;
    try {
      r = await fetch(VISIT_API + '/' + (seen ? 'get' : 'hit') + '/' + VISIT_NS + '/' + encodeURIComponent(key),
        { method: 'GET', cache: 'no-store', keepalive: true, signal: ctl ? ctl.signal : undefined });
    } finally {
      if (timer) clearTimeout(timer);
    }
    if (!r || !r.ok) return;
    const d = await r.json();
    const n = Number(d && (d.value !== undefined ? d.value : d.count));
    if (!isFinite(n) || n < 0) return;
    num.textContent = n.toLocaleString('ko-KR');
    pill.hidden = false;
    if (!seen) {
      try { localStorage.setItem(seenKey, '1'); } catch (e) {}
      try { sessionStorage.setItem(seenKey, '1'); } catch (e) {}
    }
  } catch (e) { /* 오프라인·차단·실패 시에는 조용히 표시하지 않음 */ }
}

/* ── 오프닝 음성 (v44: 여판사 선고 「다음과 같이 선고한다. 모르는 것은 죄가 아니나, 알 수 있는데 찾지 않는 것은 손해다. 지금, 판례를 확인하라.」)
   · 법원 대문 영상 0.5초(문이 열리기 직전, 금빛 틈새가 번지는 순간) semopan:voice-cue → 9.5초 음성이 10초 영상 안에 딱 끝난다.
   · 헤더의 🔊/🔇 토글이 OFF(localStorage semopan_sound='0')면 재생하지 않는다.
   · 탭·건너뛰기로 닫으면 제스처 안에서 바로 재생, 자동으로 문이 열릴 때 브라우저가 자동재생을 막으면
     (NotAllowedError) 조용히 삼키고 직후 첫 터치·클릭·키 입력에서 1회 자연스럽게 재생한다(콘솔 오류 0). */
const INTRO_SRC = 'assets/audio/judge_verdict_ko.mp3?v=1';
const SOUND_KEY = 'semopan_sound';
let introAudio = null, introPlayed = false, introFallbackArmed = false, introFallbackHandler = null, introDoorFired = false, introVoiceCued = false;
function soundOn() {
  try { return localStorage.getItem(SOUND_KEY) !== '0'; } catch (e) { return true; }
}
function ensureIntroAudio() {
  if (introAudio) return introAudio;
  try {
    introAudio = new Audio();
    introAudio.preload = 'auto';
    introAudio.volume = 0.9;
    introAudio.setAttribute('playsinline', '');
    introAudio.src = INTRO_SRC;
    introAudio.load();
  } catch (e) { introAudio = null; }
  return introAudio;
}
function disarmIntroFallback() {
  if (!introFallbackArmed) return;
  introFallbackArmed = false;
  if (introFallbackHandler) {
    ['pointerdown', 'touchstart', 'touchend', 'click', 'keydown'].forEach(ev => document.removeEventListener(ev, introFallbackHandler, true));
    introFallbackHandler = null;
  }
}
function armIntroFallback() {
  if (introFallbackArmed) return;
  introFallbackArmed = true;
  introFallbackHandler = (e) => {
    if (!soundOn()) { disarmIntroFallback(); return; }
    const tg = e && e.target;
    if (tg && tg.closest && tg.closest('#soundBtn')) { disarmIntroFallback(); return; }
    disarmIntroFallback();
    playIntro(false);
  };
  ['pointerdown', 'touchstart', 'touchend', 'click', 'keydown'].forEach(ev => document.addEventListener(ev, introFallbackHandler, true));
}
function playIntro(allowFallback) {
  if (introPlayed || !soundOn()) { disarmIntroFallback(); return; }
  const a = ensureIntroAudio();
  if (!a) return;
  try {
    a.pause();
    a.currentTime = 0;
    const p = a.play();
    if (p && typeof p.then === 'function') {
      p.then(() => { introPlayed = true; disarmIntroFallback(); }).catch(() => {
        /* 자동재생 정책으로 막혀도 조용히 삼킨다 — 첫 터치·클릭 때 한 번 재생 */
        if (allowFallback) armIntroFallback();
      });
    } else {
      introPlayed = true;
    }
  } catch (e) {
    if (allowFallback) armIntroFallback();
  }
}
function updateSoundUI() {
  const b = $('#soundBtn'); if (!b) return;
  const on = soundOn();
  b.setAttribute('aria-pressed', on ? 'true' : 'false');
  b.setAttribute('aria-label', on ? '오프닝 음성 끄기' : '오프닝 음성 켜기');
  b.title = on ? '오프닝 음성 켜짐' : '오프닝 음성 꺼짐';
  const ic = $('#soundIco'); if (ic) ic.textContent = on ? '🔊' : '🔇';
}
function initIntroSound() {
  const b = $('#soundBtn');
  if (b) {
    updateSoundUI();
    b.addEventListener('click', () => {
      const on = !soundOn();
      try { localStorage.setItem(SOUND_KEY, on ? '1' : '0'); } catch (e) {}
      if (!on) disarmIntroFallback();
      updateSoundUI();
    });
  }
  window.addEventListener('semopan:voice-cue', () => {
    introVoiceCued = true;
    if (soundOn()) ensureIntroAudio();
    playIntro(true);            // 영상 0.5초 — 문 열림 직전 선고 음성 시작
  });
  window.addEventListener('semopan:doors-open', (ev) => {
    introDoorFired = true;
    const tap = !!(ev && ev.detail && ev.detail.tap);
    if (introVoiceCued && introPlayed) return;   // 이미 선고 음성이 재생 중
    if (soundOn()) ensureIntroAudio();
    playIntro(!tap);            // 큐 전에 탭으로 닫았거나 자동재생이 막혔으면 이 제스처에서 재생
  });
  window.addEventListener('semopan:splash-closed', (ev) => {
    if (introDoorFired) return; // 문 열림 이벤트에서 이미 처리됨
    const tap = !!(ev && ev.detail && ev.detail.tap);
    if (soundOn()) ensureIntroAudio();
    playIntro(!tap);            // 탭 닫힘=제스처 안에서 바로 재생 / 자동 닫힘=막히면 첫 터치 때 1회
  });
}

/* ── 첫 진입 특수기능 소개 슬라이드 배너 (4장) ───────────
   · 4.5초마다 자동 넘김 — 손가락으로 누르고 있는 동안·탭이 가려진 동안·모달이 열린 동안 멈춤
   · prefers-reduced-motion 이면 자동 넘김 없음 (스와이프·점 클릭은 그대로)
   · ✕ 닫기 → localStorage semopan_feature_banner_dismissed_v1 = '1' (이 기기에서 다시 안 보임)
   · 주소에 ?banner=1 이 있으면 닫은 기기에서도 다시 보여 준다 */
const FB_KEY = 'semopan_feature_banner_dismissed_v1';
const FB_MS = 4500;
let fbTimer = 0, fbIdx = 0, fbHold = false, fbScrollT = 0;
function fbReduced() {
  try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; }
}
function fbSetActive(i) {
  const dots = $$('#fbDots .fb-dot');
  fbIdx = Math.max(0, Math.min(dots.length - 1, i));
  dots.forEach((d, n) => {
    d.classList.toggle('on', n === fbIdx);
    if (n === fbIdx) d.setAttribute('aria-current', 'true'); else d.removeAttribute('aria-current');
  });
}
function fbStopAuto() { clearTimeout(fbTimer); fbTimer = 0; }
function fbSchedule() {
  fbStopAuto();
  const b = $('#fbanner');
  if (!b || fbHold || fbReduced() || document.documentElement.classList.contains('banner-skip')) return;
  fbTimer = setTimeout(() => {
    if (fbHold || fbReduced()) return;
    const feed = $('#view-feed');
    const modal = $('#modal');
    /* 홈이 가려졌거나(변론 도우미 탭) 상세 모달이 열려 있으면 넘기지 않고 다음 틱을 기다린다 */
    if (document.hidden || (feed && feed.hidden) || (modal && modal.classList.contains('on'))) { fbSchedule(); return; }
    fbGo(fbIdx + 1);
    fbSchedule();
  }, FB_MS);
}
function fbGo(i, instant) {
  const tr = $('#fbTrack'); if (!tr || !tr.clientWidth) return;
  const n = $$('.fb-slide', tr).length || 1;
  const k = ((i % n) + n) % n;
  const left = k * tr.clientWidth;
  fbSetActive(k);
  try { tr.scrollTo({ left: left, behavior: (instant || fbReduced()) ? 'auto' : 'smooth' }); }
  catch (e) { tr.scrollLeft = left; }
}
function fbOnScroll() {
  clearTimeout(fbScrollT);
  fbScrollT = setTimeout(() => {
    const tr = $('#fbTrack'); if (!tr || !tr.clientWidth) return;
    fbSetActive(Math.round(tr.scrollLeft / tr.clientWidth));
    fbSchedule();          /* 스와이프·점으로 옮긴 뒤 4.5초를 다시 센다 */
  }, 140);
}
function fbFlash(el, cls, ms) {
  if (!el) return;
  el.classList.add(cls);
  setTimeout(() => el.classList.remove(cls), ms || 1400);
}
function fbAct(kind) {
  if (kind === 'search') {
    /* ① 검색 — 홈 맨 위로 올라가 검색창에 포커스 (모바일 키보드 열립니다) */
    const q = $('#q');
    window.scrollTo({ top: 0, behavior: fbReduced() ? 'auto' : 'smooth' });
    if (q) { try { q.focus({ preventScroll: true }); } catch (e) { q.focus(); } }
    fbFlash($('.searchbar'), 'fb-flash', 1400);
  } else if (kind === 'comic') {
    /* ② 만화로 보는 판례 — 고정 검색줄 아래로 만화 레일 제목이 딱 보이게 스크롤 */
    const sec = $('#view-feed .sect');
    const secEl = sec || $('#rail');
    if (!secEl) return;
    const st = $('.sticky');
    const off = Math.min(st ? st.offsetHeight : 0, 240) + 10;
    const y = secEl.getBoundingClientRect().top + window.scrollY - off;
    window.scrollTo({ top: Math.max(0, y), behavior: fbReduced() ? 'auto' : 'smooth' });
    fbFlash(sec, 'fb-hl', 1500);
  } else if (kind === 'chat') {
    /* ③ 대화형 변론 도우미 — 변론 도우미 탭으로 이동 (잠금 상태면 탭바와 똑같이 구독 안내) */
    setView('chat');
    const st = proTeaserState();
    if (st.enabled && !st.sub) openPro(st.expired ? 'expired' : 'proonly');
    const ci = $('#chatInput');
    if (ci) setTimeout(() => { try { ci.focus({ preventScroll: true }); } catch (e) {} }, 140);
  } else if (kind === 'raw') {
    /* ④ 원문·핵심 쟁점 한눈에 — 실제 대표 판례 상세(핵심 쟁점 · 원문 금빛 강조)를 바로 연다 */
    const it = (S.featured && S.featured[0]) || S.all[0];
    if (!it) return;
    openModal(it.id);
  }
}
function fbDismiss(save) {
  document.documentElement.classList.add('banner-skip');
  const b = $('#fbanner'); if (b) b.hidden = true;
  fbStopAuto();
  if (save) { try { localStorage.setItem(FB_KEY, '1'); } catch (e) {} }
}
function initFeatureBanner() {
  const b = $('#fbanner'), tr = $('#fbTrack');
  if (!b || !tr) return;
  if (document.documentElement.classList.contains('banner-skip')) { b.hidden = true; return; }
  $$('.fb-slide', tr).forEach(s => s.addEventListener('click', () => fbAct(s.dataset.fb)));
  $$('#fbDots .fb-dot').forEach((d, n) => d.addEventListener('click', () => { fbGo(n); fbSchedule(); }));
  const cl = $('#fbClose');
  if (cl) cl.addEventListener('click', e => { e.stopPropagation(); fbDismiss(true); });
  tr.addEventListener('scroll', fbOnScroll, { passive: true });
  tr.addEventListener('pointerdown', () => { fbHold = true; fbStopAuto(); });
  ['pointerup', 'pointercancel'].forEach(ev => window.addEventListener(ev, () => {
    if (fbHold) { fbHold = false; fbSchedule(); }
  }));
  document.addEventListener('visibilitychange', () => { if (document.hidden) fbStopAuto(); else fbSchedule(); });
  window.addEventListener('resize', () => { if (!$('#view-feed').hidden) fbGo(fbIdx, true); });
  try {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (mq.addEventListener) mq.addEventListener('change', fbSchedule);
  } catch (e) {}
  window.addEventListener('semototal', ev => {
    const n = ev && ev.detail; if (!n) return;
    $$('.js-fb-total').forEach(el => { el.textContent = Number(n).toLocaleString('ko-KR'); });
  });
  fbSetActive(0);
  fbSchedule();
}

/* ── 시작 ─────────────────────────────── */
load().catch(err => {
  $('#list').innerHTML = `<div class="empty"><b>판례 데이터를 불러오지 못했습니다</b>${esc(err.message)}</div>`;
});
bind();
initFeatureBanner();
initIntroSound();
/* 첫 화면이 그려진 뒤 잠시 뒤에 방문자 수를 불러온다 — 페이지 이동으로 요청이 중간에 끊기지 않게 */
(function scheduleTodayVisitors() {
  const run = () => setTimeout(() => { initTodayVisitors(); }, 3000);
  if (document.readyState === 'complete') run();
  else window.addEventListener('load', run, { once: true });
})();
try {
  if (new URLSearchParams(location.search).get('tab') === 'chat') setView('chat');
} catch (e) {}
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => navigator.serviceWorker.register('sw.js').catch(() => {}));
}

/* ══ v44 금박 천칭 · 법전 문장 회전 아우라 (홈·표지·판례 상세 배경 레이어) ══════════
   · 극세 금박 헤어라인(#dab25c · #f3d38f) SVG 2겹 —
     바깥 링: 동심원 · 48눈금 · JUSTITIA/法 각인 · 월계관 · 천칭(위) · 펼친 법전(아래) · 기둥 문장(좌우) — 22s 순회전
     안쪽 링: 동심원 · 24눈금 · 正義公平衡律誠實信賴約束 각인 · 法 — 30s 역회전
   · 배경 레이어(z-index 0 · 본문은 1) · pointer-events none → 글자·검색창·버튼 가림 0
   · prefers-reduced-motion: reduce → 회전 정지(정적 아우라만)
   · 홈(#v44Aura, fixed) · 오프닝 표지(#splash 안, 타이틀과 함께 페이드인) · 판례 상세(.sheet 안) */
(function () {
  'use strict';
  var SERIF = 'Noto Serif KR, Noto Serif CJK KR, Nanum Myeongjo, Georgia, serif';
  function r1(n) { return Math.round(n * 10) / 10; }
  function px(a, r) { var t = a * Math.PI / 180; return [r1(300 + r * Math.sin(t)), r1(300 - r * Math.cos(t))]; }

  function scalesSVG(cx, cy) {
    return '<g transform="translate(' + cx + ' ' + cy + ')" fill="none" stroke="#f3d38f" stroke-width="1.05" stroke-linecap="round" stroke-linejoin="round" opacity=".82">'
      + '<path d="M0 25 V-21"/><path d="M0 -21 V-26"/>'
      + '<circle cx="0" cy="-28.6" r="2.1" fill="#f3d38f" stroke="none"/>'
      + '<path d="M-23 -15 H23"/>'
      + '<circle cx="-23" cy="-15" r="1.7" fill="#f3d38f" stroke="none"/><circle cx="23" cy="-15" r="1.7" fill="#f3d38f" stroke="none"/>'
      + '<path d="M-23 -15 L-29 2 M-23 -15 L-17 2"/><path d="M-29 2 H-17"/><path d="M-29 2 a6 6 0 0 0 12 0"/>'
      + '<path d="M23 -15 L17 2 M23 -15 L29 2"/><path d="M17 2 H29"/><path d="M17 2 a6 6 0 0 0 12 0"/>'
      + '<path d="M-9 25 H9"/></g>';
  }
  function bookSVG(cx, cy) {
    return '<g transform="translate(' + cx + ' ' + cy + ') scale(.62) translate(-80 -107)" fill="none" stroke="#f3d38f" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" opacity=".82">'
      + '<path d="M80 103 C69.8 98 59 96 47.5 98 L47.5 109.6 C59 107.6 69.8 109.8 80 116.4 C90.2 109.8 101 107.6 112.5 109.6 L112.5 98 C101 96 90.2 98 80 103 Z" fill="#dab25c" fill-opacity=".10"/>'
      + '<path d="M80 103 V116.4"/>'
      + '<path d="M53.6 100.8 C60.8 99.4 68 100.4 74.6 103.4 M106.4 100.8 C99.2 99.4 94 100.4 87.4 103.4" stroke-width=".9" opacity=".5"/></g>';
  }
  function pillarSVG(cx, cy) {
    return '<g transform="translate(' + cx + ' ' + cy + ')" fill="none" stroke="#dab25c" stroke-width="1" stroke-linecap="round" opacity=".72">'
      + '<path d="M-9 -20 H9 M-6.5 -16 H6.5 M-6 -16 V15 M-2 -16 V15 M2 -16 V15 M6 -16 V15 M-6.5 15 H6.5 M-9 19 H9 M-11 22 H11"/></g>';
  }
  function laurel() {
    var s = '', sides = [1, -1];
    for (var si = 0; si < 2; si++) {
      for (var a = 14; a <= 166; a += 6) {
        if (Math.abs(a - 90) < 13) continue; /* 좌우 기둥 문장 자리 비움 */
        var deg = sides[si] > 0 ? a : (360 - a);
        var rr = 196 + ((a / 6) % 2 === 0 ? -5 : 5);
        var p = px(deg, rr);
        s += '<ellipse cx="' + p[0] + '" cy="' + p[1] + '" rx="7.4" ry="2.2" fill="#dab25c" fill-opacity=".10" stroke="#dab25c" stroke-width=".6" opacity="' + (si ? '.40' : '.50') + '" transform="rotate(' + deg + ' ' + p[0] + ' ' + p[1] + ')"/>';
      }
    }
    return s;
  }
  function outerSVG(uid) {
    var s = '<svg class="v44-svg" viewBox="0 0 600 600" aria-hidden="true" focusable="false">';
    s += '<defs><path id="' + uid + '-tp" d="M300 300 m0 -246 a246 246 0 1 1 0 492 a246 246 0 1 1 0 -492"/></defs>';
    s += '<circle cx="300" cy="300" r="292" fill="none" stroke="#dab25c" stroke-width=".9" opacity=".5"/>';
    s += '<circle cx="300" cy="300" r="284" fill="none" stroke="#f3d38f" stroke-width=".55" stroke-dasharray="1 4.2" opacity=".4"/>';
    s += '<circle cx="300" cy="300" r="262" fill="none" stroke="#dab25c" stroke-width=".7" opacity=".38"/>';
    for (var k = 0; k < 48; k++) {
      var a = k * 7.5, maj = (k % 4 === 0);
      var p1 = px(a, maj ? 254 : 263), p2 = px(a, 281);
      s += '<line x1="' + p1[0] + '" y1="' + p1[1] + '" x2="' + p2[0] + '" y2="' + p2[1] + '" stroke="#e8c67e" stroke-width="' + (maj ? 1.05 : 0.55) + '" opacity="' + (maj ? '.62' : '.34') + '"/>';
    }
    s += '<circle cx="300" cy="300" r="224" fill="none" stroke="#dab25c" stroke-width=".65" opacity=".34"/>';
    s += '<text font-family="' + SERIF + '" font-size="15" font-weight="600" fill="#dab25c" opacity=".5" textLength="1520" lengthAdjust="spacing"><textPath href="#' + uid + '-tp" startOffset="0">JUSTITIA · AEQUITAS · LEX · 法 · 律 · 正義 · 公平 · 判決 · 衡平 · 約束 · 信賴 · JUSTITIA · AEQUITAS · LEX · 法 · 律 · 正義 · 公平 · 判決 · 衡平 · 約束 · 信賴 · </textPath></text>';
    s += laurel();
    s += scalesSVG(300, 300 - 196);
    s += bookSVG(300, 300 + 196);
    s += pillarSVG(300 - 196, 300);
    s += pillarSVG(300 + 196, 300);
    s += '</svg>';
    return s;
  }
  function innerSVG() {
    var s = '<svg class="v44-svg" viewBox="0 0 600 600" aria-hidden="true" focusable="false">';
    s += '<circle cx="300" cy="300" r="152" fill="none" stroke="#dab25c" stroke-width=".85" opacity=".46"/>';
    s += '<circle cx="300" cy="300" r="143" fill="none" stroke="#f3d38f" stroke-width=".55" stroke-dasharray="1.2 4" opacity=".38"/>';
    s += '<circle cx="300" cy="300" r="112" fill="none" stroke="#dab25c" stroke-width=".6" opacity=".34"/>';
    for (var k = 0; k < 24; k++) {
      var a = k * 15, maj = (k % 2 === 0);
      var p1 = px(a, maj ? 135 : 140), p2 = px(a, 152);
      s += '<line x1="' + p1[0] + '" y1="' + p1[1] + '" x2="' + p2[0] + '" y2="' + p2[1] + '" stroke="#e8c67e" stroke-width="' + (maj ? 0.95 : 0.55) + '" opacity="' + (maj ? '.56' : '.34') + '"/>';
    }
    var chars = ['正', '義', '公', '平', '衡', '律', '誠', '實', '信', '賴', '約', '束'];
    for (var b = 0; b < 12; b++) {
      var p = px(b * 30, 127);
      s += '<text x="' + p[0] + '" y="' + p[1] + '" text-anchor="middle" dominant-baseline="central" font-family="' + SERIF + '" font-size="15" font-weight="700" fill="#dab25c" opacity=".56" transform="rotate(' + (b * 30) + ' ' + p[0] + ' ' + p[1] + ')">' + chars[b] + '</text>';
    }
    s += '<circle cx="300" cy="300" r="88" fill="none" stroke="#dab25c" stroke-width=".55" stroke-dasharray="0.8 5" opacity=".36"/>';
    s += '<text x="300" y="300" text-anchor="middle" dominant-baseline="central" font-family="' + SERIF + '" font-size="74" font-weight="700" fill="#dab25c" opacity=".24">法</text>';
    s += '</svg>';
    return s;
  }
  var seq = 0;
  function auraNode(kind) {
    seq++;
    var uid = 'v44a' + seq;
    var el = document.createElement('div');
    el.className = 'v44-aura v44-aura-' + kind;
    el.setAttribute('aria-hidden', 'true');
    if (kind === 'home') el.id = 'v44Aura';
    el.innerHTML = '<div class="v44-glow"></div>'
      + '<div class="v44-stage"><div class="v44-rot v44-rot-a">' + outerSVG(uid) + '</div>'
      + '<div class="v44-rot v44-rot-b">' + innerSVG() + '</div></div>';
    return el;
  }
  function initAura() {
    try {
      if (!document.getElementById('v44Aura')) {
        var home = auraNode('home');
        document.body.insertBefore(home, document.body.firstChild);
      }
      var sp = document.getElementById('splash');
      if (sp && !sp.querySelector('.v44-aura-splash')) sp.appendChild(auraNode('splash'));
    } catch (e) {}
  }
  window.SemoV44 = {
    auraNode: auraNode,
    initAura: initAura,
    attachSheet: function (sheet) {
      if (!sheet || sheet.querySelector('.v44-aura-sheet')) return;
      sheet.insertBefore(auraNode('sheet'), sheet.querySelector('.pad') || null);
    },
    state: function () {
      function rot(sel) { var e = document.querySelector(sel); if (!e) return null; var cs = getComputedStyle(e); return { anim: cs.animationName, dur: cs.animationDuration, tf: cs.transform }; }
      return {
        home: !!document.getElementById('v44Aura'), splash: !!document.querySelector('#splash .v44-aura-splash'),
        sheet: !!document.querySelector('#modal .v44-aura-sheet'),
        outer: rot('#v44Aura .v44-rot-a'), inner: rot('#v44Aura .v44-rot-b'),
        reduce: window.matchMedia('(prefers-reduced-motion: reduce)').matches
      };
    }
  };
  initAura();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initAura);
})();
