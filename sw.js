// Namma Ration Kadai service worker: app shell cached, shop data always network-first.
const CACHE = 'namma-ration-v2';
const SHELL = ['./', './index.html', './manifest.json', './icons/icon.svg', './icons/icon-192.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  const isData = url.pathname.endsWith('/data/shops.json');
  if (isData || e.request.mode === 'navigate') {
    // network first, fall back to last good copy
    e.respondWith(
      fetch(e.request).then(res => {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(isData ? './data/shops.json' : './index.html', copy));
        return res;
      }).catch(() => caches.match(isData ? './data/shops.json' : './index.html'))
    );
    return;
  }
  e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request)));
});
