/* My tools quick-open helper.
   Scope: My_tools.html only. Nothing else on the site passes through this file.
   Once a copy of the page is saved on this device, that copy opens straight away.
   The fresh copy is fetched in the background and saved for next time; if it is
   different, the open page is told ('page-updated') so it can offer a refresh.
   With no saved copy yet, the page is fetched from the network as usual.
   The first copy is saved when the helper installs, on the first visit.
   Stores one page copy in the browser cache. No pupil data, no uploads. */
'use strict';
const CACHE = 'mbm-my-tools-page-v1';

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

async function sameBytes(a, b) {
  const [x, y] = await Promise.all([a.arrayBuffer(), b.arrayBuffer()]);
  if (x.byteLength !== y.byteLength) return false;
  const u = new Uint8Array(x), v = new Uint8Array(y);
  for (let i = 0; i < u.length; i++) if (u[i] !== v[i]) return false;
  return true;
}

// Tell the page that just opened that a newer copy is saved (every open copy, if the browser did not say which page asked).
// The page may still be starting up, so the note is sent again a few times; the page shows it once.
async function tellPage(clientId) {
  for (const waitMs of [0, 1500, 4000, 9000]) {
    if (waitMs) await new Promise(resolve => setTimeout(resolve, waitMs));
    try {
      let targets = [];
      if (clientId) {
        const one = await self.clients.get(clientId);
        if (!one) { if (waitMs) return; continue; } // that page has gone (closed or refreshed): nothing to tell
        targets = [one];
      } else {
        targets = (await self.clients.matchAll({ type: 'window' })).filter(c => /\/My_tools\.html$/.test(new URL(c.url).pathname));
      }
      targets.forEach(c => c.postMessage({ type: 'page-updated' }));
    } catch (e) { /* nothing to tell */ }
  }
}

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET' || req.mode !== 'navigate') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin || !/\/My_tools\.html$/.test(url.pathname)) return;

  const key = pageKey(req);
  const clientId = event.resultingClientId || event.clientId || '';

  // Saves a good answer; says whether it differs from the copy that was saved before.
  async function keep(res) {
    if (!res || !res.ok || res.type !== 'basic') return false;
    try {
      const cache = await caches.open(CACHE);
      const before = await cache.match(key);
      const changed = before ? !(await sameBytes(before, res.clone())) : false;
      await cache.put(key, res.clone());
      return changed;
    } catch (e) { return false; /* storage full or blocked: page still opens */ }
  }

  const answer = (async () => {
    let saved = null;
    try { saved = await caches.match(key, { cacheName: CACHE }); } catch (e) { saved = null; }
    if (!saved) {
      // No copy on this device yet: open from the network as any page would, and save it.
      const res = await fetch(req);
      await keep(res);
      return { page: res, later: null };
    }
    // A copy is saved: open it now. Ask the server for the newest copy in the background
    // ('no-cache' so the browser's own cache cannot hand back an old one).
    const later = fetch(req.url, { cache: 'no-cache', credentials: 'same-origin' })
      .then(keep)
      .then(changed => { if (changed) return tellPage(clientId); })
      .catch(() => {});
    return { page: saved, later };
  })();

  event.respondWith(answer.then(a => a.page));
  event.waitUntil(answer.then(a => a.later, () => {}));
});

