/* ============================================================================
 * 세모판 구독·결제 + 3일 맛보기(Teaser) → PRO 구독 유도 퍼널
 * ----------------------------------------------------------------------------
 * 2026-12-19 개편: 「3일 완전 무료」 대신 「3일 맛보기 → PRO 구독 유도」.
 *   · 첫 방문부터 3일(TEASER_DAYS): 검색·목록은 전체(판례·헌재결정·분쟁조정) 무료.
 *     하루 TEASER_DAILY_LIMIT(2)건까지 판례 전문(판결요지·핵심 쟁점) 또는
 *     변론 도우미 결과를 무료로 열람한다.
 *   · 한도를 다 쓰거나 3일이 지나면 잠금 상태 — 만화 + 3줄 요약 미리보기만 보이고,
 *     판결문 전문·상세 법리 쟁점·변론 도우미 심층 결과는 잠금 카드 뒤에 둔다.
 *     잠금 카드/전문 열기를 누르면 이 파일의 구독 안내 모달(월 2,500원 / 연 25,000원)이 뜬다.
 *   · 결제는 아직 열지 않는다 — TOSS_CLIENT_KEY 가 비어 있으면
 *     "정식 결제 오픈 준비 중입니다 (결제 심사 완료 후 바로 이용 가능)" 만 보여 준다.
 *   · 키를 꽂으면 beginPayment() 가 토스페이먼츠 SDK 로 넘어간다(아래 3단계 주석).
 *
 * ▣ 앱 파일에서 부탁하는 일
 *   1) 진입점: 헤더의 PRO 버튼/맛보기 표시줄 → SEMOPRO.openPlans()
 *   2) 잠금 판단: SEMOPRO.teaserRead(id) · SEMOPRO.teaserChat() · SEMOPRO.teaserState()
 *   3) 막고 싶은 요소에 data-pro-gate 속성을 붙이면 잠금 상태에서 클릭 시 구독 안내가 뜬다.
 * ==========================================================================*/
(function () {
  "use strict";

  /* ════════════════════════════════════════════════════════════════════
   * ▣ 설정 — 사업자 등록·PG 계약 뒤에 바꾸는 곳 (README 「구독·결제 뼈대」)
   * ════════════════════════════════════════════════════════════════════ */
  var CONFIG = {
    // 토스페이먼츠 클라이언트 키. 지금은 비어 있다(심사 전).
    // PG 계약 후 개발자 센터(https://developers.tosspayments.com) → API 키 에서
    //   라이브 키 "live_ck_..." 를 넣으면 이 화면의 결제 버튼이 실제 결제창으로 넘어간다.
    //   자동결제(정기과금)는 결제위젯 키(gck)가 아니라 API 개별 연동 키(ck)를 쓴다.
    TOSS_CLIENT_KEY: "",

    PRICE_MONTHLY: 2500,          // 월 구독료(원) — 기영님이 정한 가격
    PRICE_YEARLY: 25000,          // 연 구독료(원) — 월 2,500원 × 10개월(2개월 무료)
    PRODUCT_NAME: "세모판 PRO",
    TRIAL_HOURS: 0,               // 옛 '3일 완전 무료 체험' — 비활성(0). 이제 3일 맛보기(TEASER_*)로 대신한다.
    BILLING_CYCLE_DAYS: 30,

    // 3일 맛보기 → PRO 구독 유도 퍼널 (2026-12-19)
    TEASER_ENABLED: true,
    TEASER_DAYS: 3,               // 첫 방문부터 3일
    TEASER_DAILY_LIMIT: 2,        // 하루 무료 열람 2건 (판례 전문 열기 또는 변론 도우미 질문 1건 = 1건)

    // 열람 게이트 — 잠금 상태(3일 종료 또는 오늘 한도 소진)에서 전문/변론 도우미를 막는다.
    PAYWALL_ENABLED: true,
    TEST_MODE: false              // PG 계약 전에는 테스트 문구도 쓰지 않는다
  };

  /* ════════════════════════════════════════════════════════════════════
   * ▣ 요금제·결제수단 정의 (화면과 결제 함수가 같은 표를 본다)
   * ════════════════════════════════════════════════════════════════════ */
  var PLANS = {
    monthly: { id: "monthly", name: "월간", price: CONFIG.PRICE_MONTHLY, per: "월", note: "매월 자동결제" },
    yearly:  { id: "yearly",  name: "연간", price: CONFIG.PRICE_YEARLY,  per: "년", note: "2개월 무료" }
  };

  /* method: 토스페이먼츠 결제창에 넘길 결제수단. 삼성페이·애플페이는 카드 결제창(CARD) 안에서
     기기가 지원할 때 선택된다 — 그래서 값은 CARD 로 두고 안내 문구로 구분한다. */
  var METHODS = [
    { id: "tosspay", label: "토스페이",     sub: "토스 간편결제",    toss: "TOSSPAY",       badge: "toss" },
    { id: "card",    label: "신용·체크카드", sub: "모든 카드",       toss: "CARD",          badge: "card" },
    { id: "samsung", label: "삼성페이",     sub: "안드로이드",       toss: "CARD",          badge: "samsung" },
    { id: "apple",   label: "애플페이",     sub: "아이폰·사파리",    toss: "CARD",          badge: "apple" },
    { id: "phone",   label: "휴대폰 결제",   sub: "통신사 요금 합산", toss: "MOBILE_PHONE",  badge: "phone" }
  ];

  var selectedPlan = "monthly";
  var selectedMethod = "tosspay";
  try {
    var savedPlan = localStorage.getItem("semopan_plan");
    var savedMethod = localStorage.getItem("semopan_pay");
    if (PLANS[savedPlan]) selectedPlan = savedPlan;
    if (METHODS.filter(function (m) { return m.id === savedMethod; }).length) selectedMethod = savedMethod;
  } catch (e) {}

  /* ── 상태 ───────────────────────────────────────────────────────────
     출시 후에는 서버(또는 계정)에서 구독 상태를 받아 doc 에 채운다.
     지금은 비어 있고, 게이트가 꺼져 있어 누구나 통과한다. */
  var doc = null;
  var overlay = null;

  function now() { return Date.now(); }
  function won(n) { return n.toLocaleString("ko-KR") + "원"; }
  function keyReady() { return !!(CONFIG.TOSS_CLIENT_KEY && CONFIG.TOSS_CLIENT_KEY.length > 10); }

  /* ════════════════════════════════════════════════════════════════════
   * ▣ 3일 맛보기 상태 — 첫 방문 시각 + 오늘 사용량 (localStorage)
   *   · 검색·목록·만화·3줄 요약 미리보기는 기간과 무관하게 계속 무료
   *   · 하루 2건은 판례 전문 열기 또는 변론 도우미 질문에 쓴다
   *   · 날짜가 바뀌면(KST 자정) 사용량은 자동으로 0/2 로 돌아온다
   * ════════════════════════════════════════════════════════════════════ */
  var TKEY = "semopan_teaser_v1";      // { start: 첫 방문 시각(ms) }
  var DKEY = "semopan_teaser_day_v1";  // { day: 'YYYY-MM-DD'(KST), used: n, ids: [...] }
  var teaser = { loaded: false, startAt: 0, dayKey: "", used: 0, ids: [] };

  function kstKey(ts) {
    try {
      return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(ts));
    } catch (e) {
      var d = new Date(ts);
      return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
    }
  }
  function readStore(key) {
    try { var s = localStorage.getItem(key); return s ? JSON.parse(s) : null; } catch (e) { return null; }
  }
  function writeStore(key, val) {
    try { localStorage.setItem(key, JSON.stringify(val)); } catch (e) {}
  }
  function teaserLoad() {
    if (teaser.loaded) return;
    teaser.loaded = true;
    var t = readStore(TKEY);
    if (!t || !t.start || !isFinite(t.start) || t.start <= 0) {
      t = { start: now() };
      writeStore(TKEY, t);
    }
    teaser.startAt = t.start;
    var k = kstKey(now());
    var d = readStore(DKEY);
    if (!d || d.day !== k) { d = { day: k, used: 0, ids: [] }; writeStore(DKEY, d); }
    teaser.dayKey = k;
    teaser.used = Math.max(0, +d.used || 0);
    teaser.ids = Array.isArray(d.ids) ? d.ids.map(String) : [];
  }
  function teaserRollDay() {
    var k = kstKey(now());
    if (teaser.dayKey !== k) {
      teaser.dayKey = k; teaser.used = 0; teaser.ids = [];
      writeStore(DKEY, { day: k, used: 0, ids: [] });
    }
  }
  function teaserSave() {
    writeStore(DKEY, { day: teaser.dayKey, used: teaser.used, ids: teaser.ids });
  }
  function isSubscribed() { return !!(doc && doc.status === "active"); }
  function nextKstMidnight() {
    var d = new Date(now());
    // KST 자정 = 그 전날 UTC 15:00
    return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() + 1, 15, 0, 0);
  }
  function teaserState() {
    teaserLoad(); teaserRollDay();
    var limit = CONFIG.TEASER_DAILY_LIMIT;
    var endAt = teaser.startAt + CONFIG.TEASER_DAYS * 86400000;
    var leftMs = endAt - now();
    var active = CONFIG.TEASER_ENABLED && leftMs > 0;
    var expired = CONFIG.TEASER_ENABLED && leftMs <= 0;
    var sub = isSubscribed();
    var used = Math.min(teaser.used, limit);
    var remaining = active ? Math.max(0, limit - used) : 0;
    var dayNum = Math.min(CONFIG.TEASER_DAYS, Math.max(1, Math.floor((now() - teaser.startAt) / 86400000) + 1));
    return {
      enabled: CONFIG.TEASER_ENABLED, sub: sub, active: active, expired: expired,
      dayNum: dayNum, daysLeft: active ? Math.max(1, Math.ceil(leftMs / 86400000)) : 0, totalDays: CONFIG.TEASER_DAYS,
      used: used, limit: limit, remaining: sub ? limit : remaining,
      locked: !sub && (!active || remaining <= 0),
      startAt: teaser.startAt, endAt: endAt, dayKey: teaser.dayKey, resetAt: nextKstMidnight()
    };
  }
  function teaserHas(id) {
    teaserLoad(); teaserRollDay();
    return teaser.ids.indexOf(String(id)) >= 0;
  }
  /* 판례 상세 열기 — 오늘 한도가 남아 있으면 1건 차감하고 전문 공개 */
  function teaserRead(id) {
    var st = teaserState();
    if (!st.enabled || st.sub) return { full: true, reason: st.sub ? "sub" : "off", state: st };
    var sid = String(id);
    if (teaser.ids.indexOf(sid) >= 0) return { full: true, reason: "already", state: st };
    if (st.active && teaser.used < st.limit) {
      teaser.used++; teaser.ids.push(sid); teaserSave();
      return { full: true, reason: "teaser", state: teaserState() };
    }
    return { full: false, reason: st.expired ? "expired" : "quota", state: st };
  }
  /* 변론 도우미 질문 — 같은 하루 한도를 1건 쓴다 */
  function teaserChat() {
    var st = teaserState();
    if (!st.enabled || st.sub) return { full: true, reason: st.sub ? "sub" : "off", state: st };
    if (st.active && teaser.used < st.limit) {
      teaser.used++; teaserSave();
      return { full: true, reason: "teaser", state: teaserState() };
    }
    return { full: false, reason: st.expired ? "expired" : "quota", state: st };
  }

  /* 판례 총 건수 — data/index.json 을 읽은 앱의 S.total(또는 data/meta.json 의 total)을 그대로 쓴다.
     매일 새벽 확장으로 건수가 늘어도 구독 안내 숫자가 저절로 따라간다(하드코딩 금지). */
  var metaTotal = 0;
  function totalCount() {
    try { if (typeof S !== "undefined" && S && S.total) return S.total; } catch (e) {}
    if (window.SEMOTOTAL) return window.SEMOTOTAL;
    return metaTotal;
  }
  function totalTxt() {
    var n = totalCount();
    return n ? n.toLocaleString("ko-KR") + "건" : "전체";
  }
  function loadMetaTotal() {
    try {
      fetch("data/meta.json").then(function (r) { return r.json(); }).then(function (d) {
        if (d && d.total) { metaTotal = d.total; if (overlay) render(); }
      }).catch(function () {});
    } catch (e) {}
  }

  function trialEndsAt() {
    if (!CONFIG.TRIAL_HOURS || !doc || !doc.trialStartedAt) return 0;
    return doc.trialStartedAt + CONFIG.TRIAL_HOURS * 3600 * 1000;
  }

  /* 'trialing' | 'active' | 'none' — 출시 후 게이트가 쓰는 값 */
  function status() {
    if (doc && doc.status === "active") return "active";
    if (doc && doc.trialStartedAt && trialEndsAt() && now() < trialEndsAt()) return "trialing";
    return "none";
  }
  /* 게이트가 닫혀 있으면(출시 전) 누구나 통과. 3일 맛보기 중에는 한도가 남아 있으면 통과 */
  function allowed() {
    if (!CONFIG.PAYWALL_ENABLED && !CONFIG.TEASER_ENABLED) return true;
    if (isSubscribed()) return true;
    var st = teaserState();
    return st.enabled ? !st.locked : true;
  }

  function remember(planId, methodId) {
    try {
      if (planId) localStorage.setItem("semopan_plan", planId);
      if (methodId) localStorage.setItem("semopan_pay", methodId);
    } catch (e) {}
  }

  /* ════════════════════════════════════════════════════════════════════
   * ▣ 화면 — 요금제 안내 + 결제수단 선택
   * ════════════════════════════════════════════════════════════════════ */
  function badge(kind) {
    if (kind === "toss")    return '<span class="spp-bd spp-bd-toss">T</span>';
    if (kind === "card")    return '<span class="spp-bd spp-bd-card">💳</span>';
    if (kind === "samsung") return '<span class="spp-bd spp-bd-samsung">S</span>';
    if (kind === "apple")   return '<span class="spp-bd spp-bd-apple">🍎</span>';
    return '<span class="spp-bd spp-bd-phone">📱</span>';
  }

  function planCard(id) {
    var p = PLANS[id];
    if (!p) return "";
    var price = p.id === "monthly" ? "월 " + won(CONFIG.PRICE_MONTHLY) : "연 " + won(CONFIG.PRICE_YEARLY);
    var sub = p.id === "monthly"
      ? "매월 자동결제"
      : "월 " + won(Math.round(CONFIG.PRICE_YEARLY / 12)) + "꼴 · 2개월 무료";
    var on = selectedPlan === id;
    return '<button type="button" class="spp-plan is-pro' + (on ? " is-on" : "") + '" data-plan="' + id + '" aria-pressed="' + (on ? "true" : "false") + '">' +
      '<span class="spp-plan-t">PRO ' + p.name + '</span>' +
      '<span class="spp-plan-p">' + price + '</span>' +
      '<span class="spp-plan-s">' + sub + '</span>' +
      (on ? '<span class="spp-plan-ck">✓</span>' : '') +
      '</button>';
  }

  function methodRow(m) {
    var on = selectedMethod === m.id;
    return '<button type="button" class="spp-m' + (on ? " is-on" : "") + '" data-method="' + m.id + '" role="radio" aria-checked="' + (on ? "true" : "false") + '">' +
      badge(m.badge) +
      '<span class="spp-m-tx"><span class="spp-m-n">' + m.label + '</span><span class="spp-m-s">' + m.sub + '</span></span>' +
      '<span class="spp-m-dot" aria-hidden="true">' + (on ? '✓' : '') + '</span>' +
      '</button>';
  }

  /* 지금 상태에 맞는 맨 위 안내 — 맛보기 중 / 한도 소진 / 3일 종료 / PRO 이용 중 */
  function contextNoteHTML() {
    var st = teaserState();
    var tot = totalTxt();
    if (st.sub) return '<p class="spp-ready is-ok"><span>💎</span><span><b>세모판 PRO 이용 중</b> — ' + tot + ' 전문과 변론 도우미를 무제한으로 이용 중이에요.</span></p>';
    if (!st.enabled) return '<p class="spp-ready"><span>ⓘ</span><span>정식 결제 <b>오픈 준비 중</b> — PG 심사가 끝나면 이 화면에서 바로 결제할 수 있어요.</span></p>';
    if (st.expired) return '<p class="spp-ready"><span>⏳</span><span><b>3일 맛보기 종료</b> — PRO 구독으로 ' + tot + ' 전문 + 변론 도우미 무제한. 검색·만화·3줄 요약 미리보기는 계속 무료예요.</span></p>';
    if (st.remaining <= 0) return '<p class="spp-ready"><span>🎁</span><span><b>오늘의 무료 열람 ' + st.limit + '건을 모두 사용했어요</b> — 내일 0시에 다시 ' + st.limit + '건 충전! PRO 구독 시 ' + tot + ' 전문 + 변론 도우미 무제한.</span></p>';
    return '<p class="spp-ready"><span>🎁</span><span><b>3일 맛보기 ' + st.dayNum + '일차</b> — 오늘 무료 열람 ' + st.used + '/' + st.limit + '건 사용 · ' + st.remaining + '건 남음. PRO 구독 시 ' + tot + ' 전문 + 변론 도우미 무제한.</span></p>';
  }

  function freeCardHTML() {
    var st = teaserState();
    var sub = st.sub ? "PRO 이용 중" : (st.enabled ? (st.expired ? "3일 맛보기 종료" : "3일 맛보기 · 하루 " + st.limit + "건") : "지금 그대로");
    var nowBadge = (!st.sub && (!st.enabled || st.active)) ? '<span class="spp-plan-now">이용 중</span>' : '';
    return '<div class="spp-plan is-free">' +
      '<span class="spp-plan-t">무료</span>' +
      '<span class="spp-plan-p">0원</span>' +
      '<span class="spp-plan-s">' + sub + '</span>' +
      nowBadge +
      '</div>';
  }

  function bodyHTML() {
    var p = PLANS[selectedPlan];
    var m = METHODS.filter(function (x) { return x.id === selectedMethod; })[0] || METHODS[0];
    var tot = totalTxt();
    return '' +
      contextNoteHTML() +
      '<p class="spp-note" style="margin:0 0 12px;font-size:11px">ⓘ 정식 결제 <b style="color:#dbe5f4">오픈 준비 중</b> — PG 심사가 끝나면 이 화면에서 바로 결제할 수 있어요.</p>' +

      '<p class="spp-label">요금제</p>' +
      '<div class="spp-plans">' +
        freeCardHTML() +
        planCard(selectedPlan) +
      '</div>' +

      '<div class="spp-toggle" role="group" aria-label="결제 주기">' +
        '<button type="button" data-cycle="monthly" class="' + (selectedPlan === "monthly" ? "is-on" : "") + '">월간 <b>' + won(CONFIG.PRICE_MONTHLY) + '</b></button>' +
        '<button type="button" data-cycle="yearly" class="' + (selectedPlan === "yearly" ? "is-on" : "") + '">연간 <b>' + won(CONFIG.PRICE_YEARLY) + '</b> · 2개월 무료</button>' +
      '</div>' +

      '<div class="spp-feats">' +
        '<span><i>✓</i> 실제 1·2·3심 판례·헌재결정·분쟁조정·행정심판·법령해석례 ' + tot + ' 무제한 열람 — 원문·판시사항·결정요지·결정사항·질의요지·회답</span>' +
        '<span><i>✓</i> 변론 도우미 상황·쟁점 조합 전부 — 1·2·3심 판례·헌재결정·분쟁조정·행정심판·법령해석례 ' + tot + '에서 근거 검색</span>' +
        '<span><i>✓</i> 판례별 서식왕 서식 바로 받기(예정)</span>' +
        '<span><i>✓</i> 광고 없이 빠른 화면</span>' +
        '<span><i>✓</i> 언제든 해지</span>' +
        '<span><i>✓</i> 무료로도 검색 · 만화 · 3줄 요약 미리보기는 계속</span>' +
      '</div>' +

      '<p class="spp-label">결제수단</p>' +
      '<div class="spp-methods" role="radiogroup" aria-label="결제수단">' +
        METHODS.map(methodRow).join("") +
      '</div>' +
      '<p class="spp-note">📱 구글플레이 결제는 앱 출시 후 안드로이드 앱에서 지원할 예정이에요.</p>' +
      '<p class="spp-note">삼성페이·애플페이는 카드 결제창에서 기기가 지원할 때 선택돼요.</p>' +

      '<p class="spp-status" id="spp-status" role="status" aria-live="polite" hidden></p>' +
      '<button type="button" class="spp-cta" id="spp-cta">' + m.label + '로 구독 시작 · PRO ' + p.name + ' ' + won(p.price) + '</button>' +
      '<p class="spp-fine">결제는 토스페이먼츠를 통해 이뤄집니다 · 구독은 언제든 해지할 수 있어요</p>';
  }

  function render() {
    if (!overlay) return;
    var body = overlay.querySelector(".spp-body");
    if (body) body.innerHTML = bodyHTML();
    bindBody();
  }

  function bindBody() {
    var body = overlay.querySelector(".spp-body");
    if (!body) return;

    Array.prototype.forEach.call(body.querySelectorAll("[data-plan]"), function (b) {
      b.addEventListener("click", function () {
        selectedPlan = b.getAttribute("data-plan");
        remember(selectedPlan, null);
        render();
      });
    });
    Array.prototype.forEach.call(body.querySelectorAll("[data-cycle]"), function (b) {
      b.addEventListener("click", function () {
        selectedPlan = b.getAttribute("data-cycle");
        remember(selectedPlan, null);
        render();
      });
    });
    Array.prototype.forEach.call(body.querySelectorAll("[data-method]"), function (b) {
      b.addEventListener("click", function () {
        selectedMethod = b.getAttribute("data-method");
        remember(null, selectedMethod);
        render();
      });
    });
    var cta = body.querySelector("#spp-cta");
    if (cta) cta.addEventListener("click", function () { beginPayment(selectedPlan, selectedMethod); });
  }

  var prevOverflow = null;

  function openPlans(opts) {
    opts = opts || {};
    if (opts.cycle && PLANS[opts.cycle]) selectedPlan = opts.cycle;
    closeSheet();

    overlay = document.createElement("div");
    overlay.className = "spp-ov";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-labelledby", "spp-title");
    overlay.innerHTML =
      '<div class="spp-sheet">' +
        '<div class="spp-head">' +
          '<div>' +
            '<p class="spp-eyebrow">💎 세모판 PRO</p>' +
            '<h2 class="spp-title" id="spp-title">구독 안내</h2>' +
          '</div>' +
          '<button type="button" class="spp-x" aria-label="닫기">✕</button>' +
        '</div>' +
        '<div class="spp-body"></div>' +
      '</div>';
    document.body.appendChild(overlay);
    prevOverflow = document.body.style.overflow;   // 판례 상세 모달 위에 겹쳐 열렸을 때 닫고 나면 원래 상태로
    document.body.style.overflow = "hidden";

    overlay.addEventListener("click", function (e) { if (e.target === overlay) closeSheet(); });
    overlay.querySelector(".spp-x").addEventListener("click", closeSheet);
    document.addEventListener("keydown", onKey);
    render();
    var x = overlay.querySelector(".spp-x");
    if (x) { try { x.focus({ preventScroll: true }); } catch (e) {} }
  }

  function onKey(e) { if (e.key === "Escape") closeSheet(); }

  function closeSheet() {
    var had = !!overlay;
    if (overlay && overlay.parentNode) overlay.parentNode.removeChild(overlay);
    overlay = null;
    document.removeEventListener("keydown", onKey);
    if (had) {
      document.body.style.overflow = prevOverflow == null ? "" : prevOverflow;
      prevOverflow = null;
    }
  }

  function showStatus(kind, title, sub) {
    var el = overlay && overlay.querySelector("#spp-status");
    if (!el) { showToast(title); return; }
    el.className = "spp-status" + (kind === "ok" ? " is-ok" : "");
    el.hidden = false;
    el.innerHTML = '<b>' + title + '</b>' + (sub ? '<span>' + sub + '</span>' : "");
    try { el.scrollIntoView({ block: "nearest", behavior: "smooth" }); } catch (e) {}
  }

  /* ════════════════════════════════════════════════════════════════════
   * ▣ 결제 진입 — 키가 없으면 안내만, 있으면 토스페이먼츠 결제창
   *    1) loadToss() → window.TossPayments(CONFIG.TOSS_CLIENT_KEY)
   *    2) payment({ customerKey }) → requestBillingAuth({ method, successUrl, failUrl })
   *       (정기과금 = 빌링키 발급. 단건 결제로 열려면 requestPayment 로 바꾼다)
   *    3) successUrl 로 돌아온 authKey → 서버(Functions, 시크릿 키)에서 빌링키 발급·매월 승인
   * ════════════════════════════════════════════════════════════════════ */
  function beginPayment(planId, methodId) {
    var plan = PLANS[planId] || PLANS.monthly;
    var method = METHODS.filter(function (x) { return x.id === methodId; })[0] || METHODS[0];

    if (!keyReady()) {
      showStatus(
        "warn",
        "정식 결제 오픈 준비 중입니다 (결제 심사 완료 후 바로 이용 가능)",
        "지금은 " + method.label + "를 골라도 결제가 이뤄지지 않아요. PG 심사가 끝나면 선택하신 PRO " + plan.name + " " + won(plan.price) + " 요금제로 바로 구독할 수 있어요."
      );
      return;
    }

    showStatus("ok", "결제창을 여는 중…", method.label + " · PRO " + plan.name + " " + won(plan.price));
    loadToss().then(function () {
      try {
        var tp = window.TossPayments(CONFIG.TOSS_CLIENT_KEY);
        var pay = tp.payment({ customerKey: "semopan_" + Math.random().toString(36).slice(2, 10) });
        var base = location.origin + location.pathname;
        var req = pay.requestBillingAuth({
          method: method.toss,
          successUrl: base + "?sppay=success&plan=" + plan.id,
          failUrl: base + "?sppay=fail&plan=" + plan.id
        });
        if (req && typeof req.catch === "function") req.catch(function (err) {
          showStatus("warn", "결제창이 열리지 않았어요",
            ((err && (err.message || err.code)) || "키·계약 상태를 확인해 주세요"));
        });
      } catch (err) {
        showStatus("warn", "결제창을 열지 못했어요", (err && err.message) || "키·계약 상태를 확인해 주세요");
      }
    }).catch(function () {
      showStatus("warn", "결제 모듈을 불러오지 못했어요", "인터넷 연결을 확인한 뒤 다시 시도해 주세요.");
    });
  }

  function loadToss() {
    return new Promise(function (res, rej) {
      if (window.TossPayments) return res();
      var s = document.createElement("script");
      s.src = "https://js.tosspayments.com/v2/standard";
      s.onload = res;
      s.onerror = function () { rej(new Error("SDK 로드 실패")); };
      document.head.appendChild(s);
    });
  }

  /* 결제창에서 돌아왔을 때 (?sppay=success / fail) */
  function handleRedirect() {
    var q = new URLSearchParams(location.search);
    var r = q.get("sppay");
    if (!r) return;
    var base = location.origin + location.pathname;
    history.replaceState(null, "", base);
    if (r === "success") {
      // 실제 청구는 서버가 authKey 로 빌링키를 발급한 뒤 매월 승인한다.
      // 클라이언트는 등록 성공만 기록하고, 서버 붙기 전에는 active 로 두지 않는다.
      doc = { subscription: "pending", status: "pending", billingAuthAt: now() };
      showToast("카드 등록이 접수됐어요 — 확인 후 구독이 시작됩니다");
    } else {
      var code = q.get("code");
      showToast("카드 등록이 취소됐어요" + (code ? " (" + code + ")" : "") + " — 나중에 다시 할 수 있어요");
      if (q.get("message")) console.warn("[세모판 결제] 실패:", code, q.get("message"));
    }
  }

  /* ── 출시 후 켜는 열람 게이트 (지금은 꺼져 있음) ─────────────────────── */
  document.addEventListener("click", function (e) {
    if (!CONFIG.PAYWALL_ENABLED) return;                 // 게이트 꺼짐: 아무것도 막지 않는다
    var el = e.target && e.target.closest ? e.target.closest("[data-pro-gate]") : null;
    if (!el || allowed()) return;
    e.preventDefault();
    e.stopPropagation();
    openPlans();
  }, true);

  /* ── 무료 체험 — 사용자 요청으로 비활성화(TRIAL_HOURS = 0). 켜기 전에는 시작하지 않는다. ── */
  function startTrial() {
    if (!CONFIG.TRIAL_HOURS) { showToast("3일 맛보기는 첫 방문부터 자동으로 시작됩니다"); return; }
    var t = now();
    doc = { subscription: "trialing", status: "trialing", trialStartedAt: t, trialEndsAt: t + CONFIG.TRIAL_HOURS * 3600 * 1000 };
    showToast("무료 체험 시작! " + (CONFIG.TRIAL_HOURS / 24) + "일 동안 모든 판례가 열려 있어요");
  }

  /* ── 토스트 ─────────────────────────────────────────────────────────── */
  function showToast(msg) {
    try {
      var t = document.createElement("div");
      t.className = "spp-toast";
      t.textContent = msg;
      document.body.appendChild(t);
      setTimeout(function () { t.remove(); }, 2800);
    } catch (e) {}
  }

  /* ── 스타일 (앱의 네이비·골드에 맞춤) ─────────────────────────────────── */
  function injectCSS() {
    if (document.getElementById("spp-css")) return;
    var st = document.createElement("style");
    st.id = "spp-css";
    st.textContent = [
      /* 헤더 PRO 버튼 */
      ".toprow{display:flex;align-items:center;justify-content:space-between;gap:10px}",
      ".pro-chip{display:inline-flex;align-items:center;gap:5px;flex:none;padding:6px 11px 6px 9px;border-radius:999px;",
      "border:1px solid rgba(246,189,74,.42);background:linear-gradient(180deg,rgba(246,189,74,.16),rgba(246,189,74,.06));",
      "color:var(--gold);font-size:11.5px;font-weight:800;letter-spacing:.02em;line-height:1}",
      ".pro-chip:active{transform:scale(.97)}",
      ".pro-chip .gem{font-size:12px;line-height:1}",
      /* 시트 */
      ".spp-ov{position:fixed;inset:0;z-index:90;background:rgba(3,7,14,.74);backdrop-filter:blur(3px);display:flex;align-items:flex-end;justify-content:center}",
      "@media(min-width:640px){.spp-ov{align-items:center;padding:16px}}",
      ".spp-sheet{width:100%;max-width:460px;max-height:90vh;display:flex;flex-direction:column;overflow:hidden;color:var(--text);",
      "background:linear-gradient(180deg,#131f34,#0a1220);border-top:1px solid rgba(246,189,74,.24);border-radius:22px 22px 0 0;",
      "box-shadow:0 -18px 48px rgba(0,0,0,.55);animation:sppUp .26s cubic-bezier(.2,.9,.25,1)}",
      "@media(min-width:640px){.spp-sheet{border:1px solid rgba(255,255,255,.08);border-radius:18px;box-shadow:0 18px 48px rgba(0,0,0,.6)}}",
      "@keyframes sppUp{from{transform:translateY(18px);opacity:.6}to{transform:none;opacity:1}}",
      ".spp-head{display:flex;align-items:flex-start;justify-content:space-between;gap:8px;flex:none;padding:16px 18px 12px;border-bottom:1px solid var(--line);background:#131f34}",
      ".spp-eyebrow{margin:0;font-size:10.5px;font-weight:800;letter-spacing:.04em;color:var(--gold)}",
      ".spp-title{margin:3px 0 0;font-size:17px;font-weight:800;letter-spacing:-.02em;color:#fff}",
      ".spp-x{flex:none;width:30px;height:30px;border-radius:50%;background:rgba(255,255,255,.06);color:var(--muted);font-size:12px;font-weight:800}",
      ".spp-body{overflow-y:auto;-webkit-overflow-scrolling:touch;padding:14px 18px calc(18px + env(safe-area-inset-bottom));text-align:left}",
      ".spp-ready{display:flex;gap:8px;margin:0 0 12px;padding:10px 12px;border:1px solid rgba(246,189,74,.34);background:rgba(246,189,74,.09);",
      "border-radius:10px;font-size:11.5px;font-weight:600;line-height:1.55;color:#f2d79a}",
      ".spp-ready b{font-weight:800;color:#ffe6b0}",
      ".spp-ready.is-ok{border-color:rgba(87,209,138,.42);background:rgba(87,209,138,.1);color:#a9ecc9}",
      ".spp-ready.is-ok b{color:#c8f7dd}",
      ".spp-label{margin:15px 0 7px;font-size:11px;font-weight:800;color:var(--muted);letter-spacing:.01em}",
      ".spp-plans{display:grid;grid-template-columns:1fr 1fr;gap:8px}",
      ".spp-plan{position:relative;display:flex;flex-direction:column;gap:2px;text-align:left;padding:11px 12px;border-radius:12px;",
      "border:1px solid rgba(255,255,255,.09);background:rgba(255,255,255,.04);cursor:pointer}",
      ".spp-plan.is-on{border-color:rgba(246,189,74,.72);background:rgba(246,189,74,.1);box-shadow:0 0 0 2px rgba(246,189,74,.14)}",
      ".spp-plan.is-free{background:rgba(255,255,255,.02);cursor:default}",
      ".spp-plan-t{font-size:11.5px;font-weight:800;color:#cfe0ff;letter-spacing:.01em}",
      ".spp-plan.is-pro .spp-plan-t{color:var(--gold)}",
      ".spp-plan-p{font-size:16px;font-weight:900;color:#fff;letter-spacing:-.02em}",
      ".spp-plan-s{font-size:10px;font-weight:600;color:var(--muted);line-height:1.4}",
      ".spp-plan-now{position:absolute;right:9px;top:10px;font-size:9px;font-weight:800;color:#8ef0c4;background:rgba(87,209,138,.14);",
      "border:1px solid rgba(87,209,138,.35);border-radius:999px;padding:1px 6px}",
      ".spp-plan-ck{position:absolute;right:8px;top:8px;width:16px;height:16px;border-radius:50%;background:var(--gold);color:#22160a;",
      "font-size:10px;font-weight:900;display:grid;place-items:center}",
      ".spp-toggle{display:flex;gap:4px;margin-top:9px;padding:3px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08);border-radius:10px}",
      ".spp-toggle button{flex:1;padding:8px 4px;border-radius:7px;font-size:11.5px;font-weight:800;color:#a9b8d0}",
      ".spp-toggle button.is-on{background:rgba(255,255,255,.1);color:#fff;box-shadow:0 1px 3px rgba(0,0,0,.35)}",
      ".spp-toggle button b{color:var(--gold);font-size:10.5px;font-weight:800}",
      ".spp-feats{display:flex;flex-direction:column;gap:4px;margin-top:11px}",
      ".spp-feats span{font-size:11.5px;font-weight:600;color:#c3d2e8;line-height:1.5}",
      ".spp-feats i{display:inline-block;width:14px;color:var(--gold);font-style:normal;font-weight:900;margin-right:4px}",
      ".spp-methods{display:flex;flex-direction:column;gap:6px}",
      ".spp-m{display:flex;align-items:center;gap:9px;width:100%;padding:9px 11px;border-radius:11px;text-align:left;",
      "border:1px solid rgba(255,255,255,.09);background:rgba(255,255,255,.035)}",
      ".spp-m.is-on{border-color:rgba(246,189,74,.62);background:rgba(246,189,74,.09);box-shadow:0 0 0 2px rgba(246,189,74,.1)}",
      ".spp-m-tx{display:flex;flex-direction:column;min-width:0;flex:1}",
      ".spp-m-n{font-size:12.5px;font-weight:700;color:#eef3fb;line-height:1.35}",
      ".spp-m-s{font-size:10px;font-weight:600;color:var(--muted);line-height:1.35}",
      ".spp-m-dot{flex:none;width:18px;text-align:center;font-size:11px;font-weight:900;color:var(--gold)}",
      ".spp-bd{flex:none;display:inline-flex;align-items:center;justify-content:center;width:27px;height:27px;border-radius:8px;font-size:12px;font-weight:900;color:#fff}",
      ".spp-bd-toss{background:#3182f6}",
      ".spp-bd-card{background:#1e3a8a;font-size:13px}",
      ".spp-bd-samsung{background:#1428a0}",
      ".spp-bd-apple{background:#e8edf6;font-size:13px}",
      ".spp-bd-phone{background:#475569;font-size:12px}",
      ".spp-note{margin:8px 0 0;font-size:10.5px;font-weight:600;color:#8195b1;line-height:1.55}",
      ".spp-status{margin:12px 0 0;padding:10px 12px;border-radius:10px;border:1px solid rgba(246,189,74,.4);background:rgba(246,189,74,.1);",
      "font-size:11.5px;font-weight:600;line-height:1.55;color:#f2d79a}",
      ".spp-status b{display:block;margin-bottom:3px;font-size:12px;font-weight:800;color:#ffe6b0}",
      ".spp-status.is-ok{border-color:rgba(87,209,138,.42);background:rgba(87,209,138,.1);color:#a9ecc9}",
      ".spp-status.is-ok b{color:#c8f7dd}",
      ".spp-cta{display:block;width:100%;margin-top:13px;padding:14px 12px;border-radius:13px;",
      "background:linear-gradient(145deg,#f9d071,#d98f1c);color:#22160a;font-size:13.5px;font-weight:900;letter-spacing:-.01em;",
      "box-shadow:0 6px 20px rgba(230,163,42,.28)}",
      ".spp-cta:active{transform:scale(.99)}",
      ".spp-fine{margin:9px 0 0;font-size:10px;font-weight:600;color:#7c8ca6;line-height:1.55;text-align:center}",
      ".spp-toast{position:fixed;left:50%;bottom:86px;transform:translateX(-50%);z-index:2147483001;max-width:86vw;",
      "background:#16233a;color:#eef3fb;border:1px solid rgba(246,189,74,.34);padding:11px 16px;border-radius:12px;",
      "font:600 12.5px/1.45 sans-serif;box-shadow:0 10px 30px rgba(0,0,0,.5);text-align:center}"
    ].join("\n");
    document.head.appendChild(st);
  }

  /* ── 시작 ───────────────────────────────────────────────────────────── */
  function init() {
    injectCSS();
    teaserLoad();
    handleRedirect();
    loadMetaTotal();
    window.addEventListener("semototal", function () { if (overlay) render(); });
    var btn = document.getElementById("proBtn");
    if (btn) btn.addEventListener("click", function () { openPlans(); });
    try { if (typeof window.refreshTeaserUI === "function") window.refreshTeaserUI(); } catch (e) {}
  }

  window.SEMOPRO = {
    openPlans: openPlans,            // 진입점 — 요금제·결제수단 화면
    beginPayment: beginPayment,      // 결제 진입(키 없으면 안내)
    status: status,                  // 'trialing' | 'active' | 'none'
    allowed: allowed,
    startTrial: startTrial,
    close: closeSheet,
    CONFIG: CONFIG,
    METHODS: METHODS,
    PLANS: PLANS,
    keyReady: keyReady,
    /* 3일 맛보기 → PRO 퍼널 */
    teaserState: teaserState,        // 현재 맛보기 상태(남은 한도·종료 여부·잠금 여부)
    teaserHas: teaserHas,            // 오늘 이미 무료로 연 판례인지
    teaserRead: teaserRead,          // 판례 상세 열기 — 한도 차감 후 { full, reason }
    teaserChat: teaserChat           // 변론 도우미 질문 — 한도 차감 후 { full, reason }
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
