/* Lifeforge service worker
   - App shell: stale-while-revalidate, so the game opens offline and updates quietly.
   - Card art from *.scryfall.io: cache-first (Scryfall's file hosts have no rate limit; art for a printing never changes).
   - Google Fonts: stale-while-revalidate.
   - api.scryfall.com is never intercepted; the page caches API results itself (24 h) in IndexedDB. */
const SHELL_CACHE = 'lifeforge-shell-v3.5.1';
const ART_CACHE = 'lifeforge-art-v1';
const FONT_CACHE = 'lifeforge-fonts-v1';
const ART_LIMIT = 150; // keep the art cache small: oldest entries are dropped past this
const SHELL = ['./', './index.html', './manifest.webmanifest', './icons/icon-192.png', './icons/icon-512.png', './icons/maskable-512.png', './icons/apple-touch-icon.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(SHELL_CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  const keep = [SHELL_CACHE, ART_CACHE, FONT_CACHE];
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => !keep.includes(k)).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

async function trim(cacheName, max) {
  const c = await caches.open(cacheName);
  const keys = await c.keys();
  for (let i = 0; i < keys.length - max; i++) await c.delete(keys[i]);
}

async function staleWhileRevalidate(req, cacheName, fallbackUrl) {
  const cache = await caches.open(cacheName);
  const hit = await cache.match(req, { ignoreSearch: req.mode === 'navigate' }) || (fallbackUrl && await cache.match(fallbackUrl));
  const net = fetch(req).then(res => {
    if (res && (res.ok || res.type === 'opaque')) cache.put(req, res.clone());
    return res;
  }).catch(() => null);
  if (hit) { net.catch(() => {}); return hit; }
  const res = await net;
  return res || new Response('Offline', { status: 503, headers: { 'Content-Type': 'text/plain' } });
}

async function cacheFirst(req, cacheName) {
  const cache = await caches.open(cacheName);
  const hit = await cache.match(req);
  // an opaque copy (from an <img> tag) can't answer a CORS fetch; refetch with CORS and replace it
  if (hit && !(req.mode === 'cors' && hit.type === 'opaque')) return hit;
  try {
    const res = await fetch(req);
    if (res && (res.ok || res.type === 'opaque')) { cache.put(req, res.clone()); trim(cacheName, ART_LIMIT); }
    return res;
  } catch (err) {
    if (hit && req.mode !== 'cors') return hit;
    return new Response('', { status: 504 });
  }
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin === self.location.origin) {
    e.respondWith(staleWhileRevalidate(req, SHELL_CACHE, req.mode === 'navigate' ? './index.html' : null));
    return;
  }
  if (url.hostname === 'scryfall.io' || url.hostname.endsWith('.scryfall.io')) {
    e.respondWith(cacheFirst(req, ART_CACHE));
    return;
  }
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    e.respondWith(staleWhileRevalidate(req, FONT_CACHE));
  }
  // everything else (including api.scryfall.com) goes straight to the network
});
