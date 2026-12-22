// Namma Ration Kadai service worker: app shell cached, shop data always network-first.
// data/index.json and each district file are kept once visited, so a saved shop opens offline.
const CACHE = 'namma-ration-v5';
const SHELL = ['./', './index.html', './manifest.json', './data/index.json', './icons/icon.svg', './icons/icon-192.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  const isData = /\/data\/(index|near|[dg]\/[a-z0-9-]+)\.json$/.test(url.pathname);
  if (isData || e.request.mode === 'navigate') {
    // network first, fall back to last good copy
    const key = isData ? url.origin + url.pathname : './index.html';
    e.respondWith(
      fetch(e.request).then(res => {
        if (res.ok) {
          const copy = res.clone();
          e.waitUntil(caches.open(CACHE).then(c => c.put(key, copy)));
        }
        return res;
      }).catch(() => caches.match(key).then(hit => hit || Response.error()))
    );
    return;
  }
  e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request)));
});
