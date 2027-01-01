/* 세모판 서비스워커
   - 앱 코드(HTML·CSS·JS·판례 목록): 네트워크 우선 → 항상 최신, 오프라인이면 캐시
   - 이미지·판례 원문 상세: 캐시 우선 → 한 번 받으면 오프라인에서도 즉시
   - semopan-v49: 2027-01-02 앱 업데이트 안내 표준 — daon-update.js?v=20270102a + version.json(latestVersion 1.0.0 · com.daonsoft.semopan) · version.json은 캐시하지 않고 네트워크에서 새로 읽는다 */
const VER = 'semopan-v49';
const SHELL = [
  './',
  'index.html',
  'styles.css',
  'app.js',
  'pro.js',
  'daon-update.js',
  'privacy.html',
  'manifest.webmanifest',
  'data/index.json',
  'data/sit.json',
  'assets/comics/scene_court.webp',
  'assets/comics/scene_work.webp',
  /* v48 분야별 전용 웹툰 일러스트 15컷 */
  'assets/comics/cat_criminal.webp',
  'assets/comics/cat_criminal_fraud.webp',
  'assets/comics/cat_civil.webp',
  'assets/comics/cat_build.webp',
  'assets/comics/cat_estate.webp',
  'assets/comics/cat_labor.webp',
  'assets/comics/cat_traffic.webp',
  'assets/comics/cat_family.webp',
  'assets/comics/cat_medical.webp',
  'assets/comics/cat_defamation.webp',
  'assets/comics/cat_insurance.webp',
  'assets/comics/cat_neighbor.webp',
  'assets/comics/cat_housing.webp',
  'assets/comics/cat_resale.webp',
  'assets/comics/cat_admin.webp',
  'assets/audio/judge_verdict_ko.mp3?v=1',
  'assets/audio/intro_ko.mp3?v=2',
  'assets/video/court-door.mp4',
  'assets/video/court-door-poster.jpg',
  'assets/icons/icon-192.png',
  'assets/icons/icon-512.png'
];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VER).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()).catch(() => {}));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== VER).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

/* 이미지·영상·판례 원문 조각: 캐시 우선 → 한 번 연 판례는 오프라인에서도 바로 열린다 */
const STALE_OK = /\/(assets\/comics\/|assets\/icons\/|assets\/audio\/|assets\/video\/|data\/chunks\/)/;

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  // 앱 업데이트 안내 기준(version.json)은 캐시하지 않고 항상 네트워크에서 새로 읽는다
  if (/\/version\.json$/i.test(url.pathname)) return;

  // 이미지·판례 원문 조각: 캐시 우선
  if (STALE_OK.test(url.pathname)) {
    e.respondWith(
      caches.match(req, { ignoreSearch: true }).then(hit => hit || fetch(req).then(res => {
        if (res && res.status === 200) {
          const copy = res.clone();
          caches.open(VER).then(c => c.put(req, copy));
        }
        return res;
      }))
    );
    return;
  }

  // 그 외(HTML·CSS·JS·판례 목록): 네트워크 우선
  e.respondWith(
    fetch(req).then(res => {
      if (res && res.status === 200) {
        const copy = res.clone();
        caches.open(VER).then(c => c.put(req, copy));
      }
      return res;
    }).catch(() => caches.match(req, { ignoreSearch: true })
      .then(hit => hit || (req.mode === 'navigate' ? caches.match('index.html') : undefined)))
  );
});
