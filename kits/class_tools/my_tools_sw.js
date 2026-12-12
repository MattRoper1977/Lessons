/* Open the last verified My Tools page immediately, then check for updates.
   Only this worker's adjacent My_tools.html is cached. Links, pupil records
   and URL parameters are outside this helper. A saved update never reloads
   an open classroom page automatically. */
'use strict';
const PAGE = new URL('My_tools.html', self.location.href).href;
const inScope = self.registration.scope === PAGE;
// Distinct from the old prefix so an older worker cannot delete this copy.
const CACHE = 'mbm-tools-offline-v2:' + new URL(PAGE).pathname;
const LEGACY = 'mbm-my-tools-page-v1';

function isPage(address) {
  try {
    const u = new URL(address);
    u.search = u.hash = '';
    return inScope && u.href === PAGE;
  } catch (_) { return false; }
}

function isPageResponse(res) {
  return !!res && res.status === 200 && res.type === 'basic' && !res.redirected &&
    res.url === PAGE && /^text\/html\s*(?:;|$)/i.test(res.headers.get('Content-Type') || '');
}

// A server can answer 200 with a sign-in page, maintenance page or a
// truncated download. Check markers from both ends of the actual app.
function isComplete(bytes) {
  const text = new TextDecoder().decode(bytes);
  return /<title>[^<]*\bMy tools\s*<\/title>/i.test(text.slice(0, 8192)) &&
    text.includes('id="offlineReadyPill"') &&
    text.includes('<script id="myToolsQuickOpen">') &&
    /<\/body>\s*<\/html>\s*$/i.test(text);
}

// Only the v2 cache is trusted on the fast path. Validate older copies in
// full before migrating. Leave the shared legacy cache and other apps alone.
async function savedPage() {
  if (!inScope) return null;
  try {
    const saved = await caches.match(PAGE, { cacheName: CACHE });
    if (isPageResponse(saved)) return saved;
    const old = await caches.match(PAGE, { cacheName: LEGACY });
    if (!isPageResponse(old) || !isComplete(await old.clone().arrayBuffer())) return null;
    try {
      const cache = await caches.open(CACHE);
      if (!await cache.match(PAGE)) await cache.put(PAGE, old.clone());
    } catch (_) { /* a verified legacy copy is still usable at quota */ }
    return old;
  } catch (_) { return null; }
}

function sameVersion(prev, next) {
  const etag = next.headers.get('ETag');
  // Weak validators and dates alone cannot guarantee byte identity.
  return !!etag && /^"[^"]*"$/.test(etag) && etag === prev.headers.get('ETag');
}

async function equalBytes(previous, bytes) {
  const left = new Uint8Array(await previous.arrayBuffer());
  const right = new Uint8Array(bytes);
  if (left.length !== right.length) return false;
  for (let i = 0; i < left.length; i++) if (left[i] !== right[i]) return false;
  return true;
}

async function keep(res) {
  if (!inScope || !isPageResponse(res)) return false;
  try {
    const cache = await caches.open(CACHE);
    const before = await cache.match(PAGE);
    const hasCopy = isPageResponse(before);
    if (hasCopy && sameVersion(before, res)) return false;
    const bytes = await res.clone().arrayBuffer();
    if (!isComplete(bytes)) return false;
    if (hasCopy && await equalBytes(before, bytes)) return false;
    // A single replacement, never delete-then-add. A rejected put leaves
    // the saved page intact and must not trigger a refresh notification.
    await cache.put(PAGE, res.clone());
    return hasCopy;
  } catch (_) { return false; }
}

// Concurrent tabs share one fetch and cache write. The canonical request
// never sends navigation query parameters to the background update.
let pending = null;
function update() {
  if (!pending) {
    pending = fetch(PAGE, { cache: 'no-cache', credentials: 'same-origin', redirect: 'error' })
      .then(page => ({ page, changed: keep(page) }));
    const clear = () => { pending = null; };
    pending.then(v => v.changed.then(clear, clear), clear);
  }
  return pending;
}

async function saveFirstCopy() {
  if (!inScope) return false;
  try {
    if (await savedPage()) return true;
    await (await update()).changed;
    return !!(await savedPage());
  } catch (_) { return false; }
}

self.addEventListener('install', event => {
  event.waitUntil(Promise.all([self.skipWaiting(), saveFirstCopy()]));
});
self.addEventListener('message', event => {
  if (!event.data || event.data.type !== 'save-page') return;
  const port = event.ports && event.ports[0];
  event.waitUntil(saveFirstCopy().then(ok => { if (port) port.postMessage({ ok }); }));
});
self.addEventListener('activate', event => {
  if (inScope) event.waitUntil(self.clients.claim());
});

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
        targets = (await self.clients.matchAll({ type: 'window' }));
      }
      targets.filter(c => isPage(c.url)).forEach(c => c.postMessage({ type: 'page-updated' }));
    } catch (e) { /* nothing to tell */ }
  }
}

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET' || req.mode !== 'navigate' || !isPage(req.url)) return;
  const clientId = event.resultingClientId || event.clientId || '';
  const answer = savedPage().then(async saved => {
    const fresh = update();
    if (!saved) {
      // No cached page yet. Give the browser a response while validation
      // runs in the background, even when device storage is blocked.
      const result = await fresh;
      return { page: result.page.clone(), later: result.changed };
    }
    const later = fresh.then(r => r.changed)
      .then(changed => changed ? tellPage(clientId) : undefined)
      .catch(() => {}); // offline or server unavailable, keep the saved copy
    return { page: saved, later };
  });
  event.respondWith(answer.then(a => a.page));
  event.waitUntil(answer.then(a => a.later, () => {}));
});
