/* Photo v0.20.0 · 本地应用壳离线缓存。联网检索、图片代理与系统分享的本地流属于实时数据，不写入离线壳缓存。 */
const CACHE = 'photo-shell-v0.20.0';
const ASSETS = [
  './', './index.html', './css/app.css', './css/v07.css', './css/v08.css', './css/v09.css', './css/v10.css', './css/v105.css', './css/v12.css', './css/v13.css', './css/v14.css', './css/tinge.css', './css/android-lite.css', './js/config.js', './js/store.js', './js/media.js', './js/providers.js', './js/app.js', './js/tinge-engine.js', './js/tinge-shell.js', './js/tinge-app.js',
  './manifest.webmanifest', './icons/icon.svg', './icons/icon-192.png', './icons/icon-512.png', './icons/icon-maskable-512.png',
  './assets/demo/p29.jpg', './assets/demo/p250.jpg', './assets/demo/p257.jpg', './assets/demo/p320.jpg', './assets/demo/p433.jpg',
  './assets/demo/p669.jpg', './assets/demo/p743.jpg', './assets/demo/p978.jpg', './assets/demo/p1027.jpg',
];
self.addEventListener('install', (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting())); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // /api/* 是实时网络数据；/incoming/* 是安卓分享/拖放交给网页的一次性本地图片流。二者都不能写入缓存。
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/incoming/')) return;
  e.respondWith(fetch(req).then((res) => { if (res && res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); } return res; }).catch(() => caches.match(req).then((hit) => hit || (req.mode === 'navigate' ? caches.match('./index.html') : undefined))));
});
