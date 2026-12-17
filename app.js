/* 판례ON — 실제 공개 판례(국가법령정보센터) 기반 앱 */
'use strict';

const DOCUHUB = 'https://kiyoung762-design.github.io/docuhub/?q=';
const SCENE = {
  criminal: 'court', admin: 'court', family: 'court',
  civil: 'money', build: 'money', estate: 'money',
  labor: 'work', traffic: 'traffic'
};
const CATS = [
  ['all', '전체', '⚖️'],
  ['criminal', '형사', '🚨'],
  ['civil', '민사·돈', '💰'],
  ['build', '공사·계약', '🏗️'],
  ['estate', '부동산·임대차', '🏠'],
  ['labor', '산재·노동', '👷'],
  ['traffic', '교통사고', '🚗'],
  ['family', '가사·이혼·상속', '👪'],
  ['admin', '행정·기타', '🏛️']
];
const VGROUPS = [
  ['all', '결론 전체'], ['유죄', '유죄'], ['무죄', '무죄'], ['인용', '인용(승소)'],
  ['기각', '기각'], ['파기', '파기·환송'], ['각하', '각하']
];
const VCLS = { 유죄: 'b-you', 무죄: 'b-mu', 인용: 'b-in', 기각: 'b-gi', 파기: 'b-pa', 각하: 'b-gak', 기타: 'b-etc' };

const DATA_VER = '20261217-12';
const EV = {
  criminal: ['진단서·상해 사진', '카카오톡·문자 대화 내역', '목격자 진술·연락처', '수사기관 접수·사건번호'],
  civil: ['차용증·계약서 원본', '계좌이체 내역(거래명세)', '독촉 문자·내용증명', '보증인·증인 연락처'],
  build: ['도급계약서·변경 합의서', '기성고 확인서·검수 조서', '현장 사진·시공 전후 기록', '하자 통지·보수 요구 문서'],
  estate: ['임대차계약서·등기사항전부증명서', '보증금 이체 내역', '내용증명·해지 통지서', '전입세대·확정일자 확인'],
  labor: ['근로계약서·급여명세서', '출퇴근·업무 지시 기록', '재해 경위서·진단서', '동료 진술·산재 신청서'],
  traffic: ['교통사고 사실확인원', '블랙박스·CCTV 영상', '진단서·치료비 영수증', '보험사 접수번호·과실비율 심의'],
  family: ['혼인관계증명서·가족관계증명서', '재산 목록·계좌 내역', '양육·교섭 관련 기록', '상담·폭력 신고 기록'],
  admin: ['처분서 원본·송달 확인', '처분 사유 설명서', '행정심판·이의신청 접수증', '관련 고시·조례 사본']
};
const FORM = {
  criminal: '고소장', civil: '지급명령신청서', build: '공사대금 청구서',
  estate: '임대차보증금 반환 청구서', labor: '산업재해보험 청구서',
  traffic: '교통사고 사실확인원', family: '이혼소장', admin: '행정심판청구서'
};

const S = { all: [], view: 'feed', cat: 'all', vg: 'all', q: '', page: 1, per: 24, featured: [] };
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
const sceneOf = (it) => `assets/comics/scene_${SCENE[it.cat] || 'court'}.webp`;
const badge = (it) => `<span class="badge ${VCLS[it.vgroup] || 'b-etc'}">${esc(it.verdict)}</span>`;

/* ── 데이터 ───────────────────────────── */
async function load() {
  const r = await fetch('data/precedents.json?v=' + DATA_VER);
  S.all = await r.json();
  S.featured = pickFeatured();
  renderChips();
  renderFeed();
  renderRail();
}

function pickFeatured() {
  const marked = S.all.filter(it => it.feat).sort((a, b) => a.feat - b.feat);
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
function matchQ(it, q) {
  if (!q) return true;
  const tk = tokens(q);
  if (!tk.length) return true;
  const hay = (it.name + ' ' + it.case_no + ' ' + it.key_point + ' ' + it.kw + ' ' + it.catnm).toLowerCase();
  return tk.every(t => hay.includes(t) || (t.length > 2 && hay.includes(t.slice(0, -1))));
}
function filtered() {
  return S.all.filter(it =>
    (S.cat === 'all' || it.cat === S.cat) &&
    (S.vg === 'all' || it.vgroup === S.vg) &&
    matchQ(it, S.q));
}

/* ── 렌더 ─────────────────────────────── */
function renderChips() {
  const c = $('#catChips');
  c.innerHTML = CATS.map(([k, n, e]) => `<button class="chip${S.cat === k ? ' on' : ''}" data-cat="${k}">${e} ${n}</button>`).join('');
  const v = $('#vChips');
  v.innerHTML = VGROUPS.map(([k, n]) => `<button class="chip${S.vg === k ? ' on' : ''}" data-vg="${k}">${n}</button>`).join('');
}
function cardHTML(it) {
  let snip = String(it.o || '').replace(/^\d+\.\s*/, '').trim();
  if (snip.length < 24) snip = it.key_point || snip;
  return `<button class="card" data-id="${it.id}">
    <div class="head">
      <img class="thumb" src="${sceneOf(it)}" alt="" loading="lazy" decoding="async">
      <div class="hcol">
        <div class="rowtop"><span class="cat">${esc(it.catnm)}</span>${badge(it)}</div>
        <h3>${esc(it.name)}</h3>
        <p class="meta">${esc(it.court)} · ${fmtDate(it.date)} · ${esc(it.case_no)}</p>
      </div>
    </div>
    <p class="snip">${esc(snip)}</p>
    <div class="foot"><span class="tag">🎨 만화로 보기</span><span class="tag">📄 ${esc(it.form_q)}</span></div>
  </button>`;
}
function renderFeed() {
  const items = filtered();
  const list = $('#list');
  const shown = items.slice(0, S.page * S.per);
  $('#count').innerHTML = `<b>${items.length.toLocaleString()}</b> 건 · 실제 판례 원문 기준`;
  list.innerHTML = shown.length
    ? shown.map(cardHTML).join('')
    : `<div class="empty"><b>해당하는 판례가 없습니다</b>검색어나 필터를 바꿔 보세요.</div>`;
  const more = $('#more');
  more.hidden = shown.length >= items.length;
  more.textContent = `더 보기 (${Math.max(0, items.length - shown.length)}건 남음)`;
}
function renderRail() {
  const rail = $('#rail');
  rail.innerHTML = S.featured.map(it => `
    <button class="comiccard" data-id="${it.id}">
      <div class="shot">
        <img src="${sceneOf(it)}" alt="" loading="lazy" decoding="async">
        <div class="bub a">${esc(it.comic_a)}</div>
        <div class="bub b">${esc(it.comic_b)}</div>
      </div>
      <div class="txt">
        <div class="cat">${esc(it.catnm)} · ${esc(it.verdict)}</div>
        <div class="nm">${esc(it.name)}</div>
        <div class="mt">${esc(it.court)} ${esc(it.case_no)}</div>
      </div>
    </button>`).join('');
}

/* ── 모달 ─────────────────────────────── */
async function openModal(id) {
  const it = S.all.find(x => x.id === id);
  if (!it) return;
  const m = $('#modal');
  const form = DOCUHUB + encodeURIComponent(it.form_q);
  m.innerHTML = `<div class="dim" data-close></div>
  <div class="sheet">
    <div class="bar"><i></i></div>
    <button class="x" data-close>✕</button>
    <div class="pad">
      <div class="mhead">
        <div class="rowtop"><span class="cat">${esc(it.catnm)}</span>${badge(it)}</div>
        <h2>${esc(it.name)}</h2>
        <p class="meta"><b>${esc(it.court)}</b> ${fmtDate(it.date)} ${esc(it.kind)} · ${esc(it.case_no)}</p>
      </div>

      <div class="comic">
        <img src="${sceneOf(it)}" alt="판례 상황 만화">
        <div class="bub a">${esc(it.comic_a)}</div>
        <div class="bub b">${esc(it.comic_b)}</div>
        <div class="badge-comic">🎨 만화로 보는 판례</div>
      </div>

      <div class="bigv">
        <div><div class="k">법원의 결론</div><div class="v">${esc(it.verdict)}</div></div>
        <div class="o" id="orderBox"></div>
      </div>

      <div class="blk"><h3>📌 쉬운 3줄 요약</h3>
        <ul class="steps">${(it.summary || []).map((s, i) => `<li><b>${i + 1}</b><span>${esc(s)}</span></li>`).join('')}</ul>
      </div>

      <div class="blk"><h3>⚖️ 핵심 쟁점</h3><p class="kp">${esc(it.key_point)}</p></div>

      <div class="blk"><h3>📄 실제 판결요지 <em>국가법령정보센터 원문</em></h3>
        <div class="raw" id="rawBox">불러오는 중…</div>
      </div>

      <div class="acts">
        <a class="btn gold" href="${form}" target="_blank" rel="noopener">📝 서식왕에서 「${esc(it.form_q)}」 찾기</a>
        <a class="btn ghost" href="${esc(it.src)}" target="_blank" rel="noopener">🔗 국가법령정보센터에서 판례 원문 보기</a>
      </div>
      <p class="note">표시된 사건번호·법원·선고일·판결요지는 국가법령정보센터에 공개된 실제 판례 원문에서 가져왔습니다. 개별 사안의 최종 판단은 변호사 상담을 권합니다.</p>
    </div>
  </div>`;
  m.classList.add('on');
  document.body.style.overflow = 'hidden';
  m.scrollTop = 0;
  const sheet = $('.sheet', m);
  sheet.scrollTop = 0;
  try {
    const r = await fetch(`data/p/${it.id}.json?v=${DATA_VER}`);
    const d = await r.json();
    const ob = document.getElementById('orderBox');
    if (ob && d.order) ob.textContent = d.order.length > 92 ? d.order.slice(0, 92) + '…' : d.order;
    const rb = document.getElementById('rawBox');
    if (rb) {
      rb.textContent = `【판결요지】\n${d.holding || ''}` +
        (d.issues ? `\n\n【판시사항】\n${d.issues}` : '') +
        (d.order ? `\n\n【주문】\n${d.order}` : '');
    }
  } catch (e) {
    const rb = document.getElementById('rawBox');
    if (rb) rb.textContent = '원문을 불러오지 못했습니다. 아래 「국가법령정보센터」 링크에서 확인해 주세요.';
  }
}
function closeModal() {
  $('#modal').classList.remove('on');
  document.body.style.overflow = '';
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
  { re: /(돈|금전).*(빌려|빌려줬|빌려주|대여|차용|꿔)|갚지|안\s*갚|못\s*받|떼먹|사채|이자|보증서|보증해/, cat: 'civil',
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
  { re: /영업정지|과징금|세금|과세|국세|지방세|면허|행정|처분|구제|인허가|벌금|취소/, cat: 'admin',
    pre: /(처분|부과|과징금|영업정지|허가|취소|징수)/,
    kw: ['처분', '부과', '과징금', '영업정지', '허가', '조세', '취소'] }
];

function detect(text) {
  const t = text.replace(/\s+/g, ' ');
  let best = null, bestScore = 0, kws = [], pre = null, neg = null;
  for (const sc of SCENARIO) {
    const m = t.match(sc.re);
    if (m) {
      const sc2 = (m[0] || '').length + 2;
      if (sc2 > bestScore) { bestScore = sc2; best = sc.cat; pre = sc.pre || null; neg = sc.neg || null; }
      kws = kws.concat(sc.kw);
    }
  }
  return { cat: best, kws, pre, neg };
}

function scoreItems(text, cat, kws, pre, neg) {
  const tk = tokens(text).concat(kws);
  const scored = S.all.map(it => {
    let s = 0;
    if (cat && it.cat === cat) s += 9;
    if (pre && it.cat === cat && pre.test(it.name)) s += 13;
    if (neg && neg.test(it.name)) s -= 22;
    for (const t of tk) {
      if (!t || t.length < 2) continue;
      const nm = it.name.toLowerCase(), kp = it.key_point.toLowerCase(), kw = it.kw.toLowerCase();
      const t2 = t.length > 2 ? t.slice(0, -1) : t;
      if (nm.includes(t) || nm.includes(t2)) s += 12;
      if (kp.includes(t) || kp.includes(t2)) s += 4;
      if (kw.includes(t) || kw.includes(t2)) s += 1;
    }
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

async function ask(text) {
  const q = String(text || '').trim();
  if (!q) return;
  pushMsg(esc(q), true);
  $('#chatInput').value = '';
  const { cat, kws, pre, neg } = detect(q);
  const matches = scoreItems(q, cat, kws, pre, neg);

  let t = pushTyping();
  await sleep(500);

  if (!matches.length) {
    t.remove();
    pushMsg(`<h4>판례ON 변론 도우미</h4>
      <p>말씀하신 사안과 딱 맞는 판례를 찾지 못했습니다. 사건 분야를 조금 더 구체적으로 알려 주세요.</p>
      <ul><li>예: “돈을 빌려줬는데 갚지 않아요”</li><li>예: “공사 대금을 못 받았습니다”</li><li>예: “일하다 다쳤는데 산재가 될까요”</li></ul>`);
    return;
  }

  const top = matches[0];
  t.remove();

  // ① 어떤 판례와 유사한지
  const cards = matches.map(it => `<button class="mcard" data-id="${it.id}">
      <img src="${sceneOf(it)}" alt="">
      <div class="t"><b>${esc(it.name)}</b><span>${esc(it.court)} · ${esc(it.case_no)} · ${esc(it.verdict)}</span></div>
    </button>`).join('');
  pushMsg(`<h4>의뢰인님, 이 사안은 아래 실제 판례와 유사합니다</h4>
    <p>「${esc(top.court)} ${esc(top.case_no)}」 판례가 말씀하신 상황과 가장 가깝습니다.${matches.length > 1 ? ` 함께 볼 만한 판례 ${matches.length - 1}건도 아래에 붙여 두었습니다.` : ''}</p>
    ${cards}`);
  await sleep(650);

  // 상세 본문(있으면 더 정확한 문장 인용)
  let full = null;
  try {
    const r = await fetch(`data/p/${top.id}.json`);
    full = await r.json();
  } catch (e) { /* 오프라인이면 요약본으로 */ }
  const holdTxt = (full && full.holding) || top.kw;
  const issTxt = (full && full.issues) || top.key_point;

  // ② 변론 포인트
  const holdS = sentences(holdTxt, 2, MARK_POS);
  const issueS = sentences(issTxt, 1);
  t = pushTyping(); await sleep(600); t.remove();
  const seenKey = [];
  const uniq = [];
  const addPoint = (label, txt) => {
    if (!txt) return;
    const k = String(txt).replace(/\s/g, '').slice(0, 26);
    if (seenKey.some(x => x === k)) return;
    seenKey.push(k);
    uniq.push(`<li><b>${label}</b> — ${esc(txt)}</li>`);
  };
  addPoint('내 편에 유리한 판시', holdS[0]);
  addPoint('한 번 더 밀어붙일 근거', holdS[1]);
  addPoint('이 사건의 핵심 쟁점', top.key_point);
  uniq.push(`<li><b>법원이 내린 결론</b> — ${esc(top.verdict)}</li>`);
  pushMsg(`<h4>① 법정 변론 포인트</h4><ul>${uniq.join('')}</ul>`);
  await sleep(700);

  // ③ 반박 & 대응
  t = pushTyping(); await sleep(650); t.remove();
  const issDup = String(issueS[0] || '').replace(/\s/g, '').slice(0, 26) ===
                 String(holdS[0] || '').replace(/\s/g, '').slice(0, 26);
  const rebut = issDup
    ? '사실관계가 다르고 증거가 부족하다고 다투거나, 상대방에게도 책임이 있다고 맞설 수 있습니다.'
    : `“${esc(issueS[0] || top.key_point)}” 같은 점을 문제 삼으며, 사실관계가 다르다고 다툴 수 있습니다.`;
  pushMsg(`<h4>② 상대방 예상 반박 &amp; 대응</h4>
    <p><b>상대방은 이렇게 나올 수 있습니다.</b> ${issDup ? '' : ''}${rebut}</p>
    <p><b>대응 논리.</b> 위 판례는 같은 쟁점에서 “${esc((issDup ? (holdS[1] || holdS[0]) : holdS[0]) || top.key_point)}”라고 판단했습니다. 같은 사실관계라면 이 법리를 그대로 원용할 수 있습니다.</p>
    ${matches[1] ? `<p><b>보강 판례.</b> 「${esc(matches[1].court)} ${esc(matches[1].case_no)}」도 함께 인용하면 주장이 단단해집니다.</p>` : ''}`);
  await sleep(700);

  // ④ 증거 & 서식
  t = pushTyping(); await sleep(550); t.remove();
  const evList = (cat && EV[cat]) ? EV[cat] : (top.evidence || []);
  const formQ = (cat && cat !== top.cat && FORM[cat]) ? FORM[cat] : top.form_q;
  const ev = evList.map(e => `<li>${esc(e)}</li>`).join('');
  pushMsg(`<h4>③ 지금 챙겨야 할 증거 &amp; 바로 쓸 서식</h4>
    <ul>${ev || '<li>계약서·대화 내역·이체 내역 등 기본 자료</li>'}</ul>
    <p style="margin-top:8px">증거는 <b>시간순</b>으로 정리하고, 원본은 보관하면서 사본을 제출하세요.</p>
    <a class="btn gold" style="margin-top:10px" href="${DOCUHUB + encodeURIComponent(formQ)}" target="_blank" rel="noopener">📝 서식왕에서 「${esc(formQ)}」 찾기</a>
    <button class="btn ghost" style="margin-top:8px" data-id="${top.id}">📄 「${esc(top.case_no)}」 판례 원문·만화로 보기</button>`);
  scrollChat();
}

/* ── 이벤트 ───────────────────────────── */
function bind() {
  $('#catChips').addEventListener('click', e => {
    const b = e.target.closest('[data-cat]'); if (!b) return;
    S.cat = b.dataset.cat; S.page = 1; renderChips(); renderFeed();
  });
  $('#vChips').addEventListener('click', e => {
    const b = e.target.closest('[data-vg]'); if (!b) return;
    S.vg = b.dataset.vg; S.page = 1; renderChips(); renderFeed();
  });
  const si = $('#q');
  si.addEventListener('input', () => {
    S.q = si.value.trim(); S.page = 1;
    $('#qClear').classList.toggle('on', !!S.q);
    renderFeed();
  });
  $('#qClear').addEventListener('click', () => {
    si.value = ''; S.q = ''; S.page = 1; $('#qClear').classList.remove('on'); renderFeed(); si.focus();
  });
  $('#more').addEventListener('click', () => { S.page++; renderFeed(); });
  document.addEventListener('click', e => {
    const card = e.target.closest('[data-id]');
    if (card) { openModal(card.dataset.id); return; }
    if (e.target.closest('[data-close]')) closeModal();
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });
  $$('.tabbar button').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
  $('#chatForm').addEventListener('submit', e => { e.preventDefault(); ask($('#chatInput').value); });
  $('#samples').addEventListener('click', e => {
    const b = e.target.closest('[data-q]'); if (b) ask(b.dataset.q);
  });
  $('#openChat').addEventListener('click', () => setView('chat'));
}

/* ── 시작 ─────────────────────────────── */
load().catch(err => {
  $('#list').innerHTML = `<div class="empty"><b>판례 데이터를 불러오지 못했습니다</b>${esc(err.message)}</div>`;
});
bind();
try {
  if (new URLSearchParams(location.search).get('tab') === 'chat') setView('chat');
} catch (e) {}
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => navigator.serviceWorker.register('sw.js').catch(() => {}));
}
