/* My tools quick-open helper.
   Scope: My_tools.html only. Nothing else on the site passes through this file.
   The page is fetched from the network as usual. If the network has not answered
   within a few seconds (slow or still-waking Wi-Fi), the last good copy saved on
   this device opens instead, and the fresh copy is saved for next time.
   The first copy is saved when the helper installs, on the first visit.
   Stores one page copy in the browser cache. No pupil data, no uploads. */
'use strict';
const CACHE = 'mbm-my-tools-page-v1';
const WAIT_MS = 3500;

// Save the page on the first visit, not on a later navigation, so it reopens
// offline straight away. The page asks again ('save-page') if the copy is missing.
async function saveFirstCopy() {
  try {
    const url = self.registration.scope;
    if (!/\/My_tools\.html$/.test(new URL(url).pathname)) return false;
    const cache = await caches.open(CACHE);
    const key = pageKey(new Request(url));
    if (await cache.match(key)) return true;
    const res = await fetch(url, { cache: 'no-cache', credentials: 'same-origin' });
    if (!res || !res.ok || res.type !== 'basic') return false;
    await cache.put(key, res);
    return true;
  } catch (e) { return false; }
}

self.addEventListener('install', event => {
  self.skipWaiting();
  event.waitUntil(saveFirstCopy());
});
self.addEventListener('message', event => {
  if (!event.data || event.data.type !== 'save-page') return;
  const port = event.ports && event.ports[0];
  event.waitUntil(saveFirstCopy().then(ok => { if (port) port.postMessage({ ok }); }));
});
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter(n => n.startsWith('mbm-my-tools-page-') && n !== CACHE).map(n => caches.delete(n)));
    await self.clients.claim();
  })());
});

function pageKey(request) {
  const url = new URL(request.url);
  url.search = '';
  url.hash = '';
  return url.href;
}

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET' || req.mode !== 'navigate') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin || !/\/My_tools\.html$/.test(url.pathname)) return;

  const key = pageKey(req);
  const fromNetwork = fetch(req).then(async res => {
    if (res && res.ok && res.type === 'basic') {
      try { const cache = await caches.open(CACHE); await cache.put(key, res.clone()); } catch (e) { /* storage full or blocked: page still opens */ }
    }
    return res;
  });

  event.respondWith((async () => {
    let saved = null;
    try { saved = await caches.match(key, { cacheName: CACHE }); } catch (e) { saved = null; }
    if (!saved) return fromNetwork;
    const timer = new Promise(resolve => setTimeout(() => resolve(null), WAIT_MS));
    const fresh = await Promise.race([fromNetwork.catch(() => null), timer]);
    if (fresh && fresh.ok) return fresh;
    return saved;
  })());
  event.waitUntil(fromNetwork.then(() => {}, () => {}));
});
