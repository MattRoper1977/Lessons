'use strict';
// Offline helper for the "My tools" pages.
// - Works only inside the folder this file sits in.
// - Network first (newest page when online), saved copy when offline or slow.
// - Never reads or writes localStorage (service workers cannot see it anyway).
// - Makes no requests outside this folder. No analytics.

// ---- Settings -------------------------------------------------------------
// Files in this folder to save for offline use. Files that do not exist are skipped.
const FILES = [
  'My_tools.html',
  'Catch_up_Tracker.html',
  'Class_names.html',
  'Class_record.html',
  'Quick_capture.html',
  'Practical_log.html',
  'Pupil_overview.html',
  'Requests.html',
  'Missed_last_week.html',
  'Award_tracker.html',
  'Coverage_map.html',
  'Lesson_extras.html',
  'Retrieval_builder.html',
  'How_to_use.html',
  'manifest.webmanifest',
  'icon-192.png',
  'icon-512.png',
  'icon-maskable-512.png'
];
const VERSION = 'v4-aaa-1f9f15cdd9'; // auto-stamped by publish_gate.py --sync-pwa
const NETWORK_TIMEOUT_MS = 3000;      // after this, use the saved copy if there is one
// ---------------------------------------------------------------------------

const CACHE_PREFIX = 'my-tools-';
const CACHE_NAME = CACHE_PREFIX + VERSION;
const FOLDER = new URL('./', self.location.href);      // e.g. https://site/Lessons/kits/class_tools/

function inFolder(url) {
  return url.origin === FOLDER.origin && url.pathname.startsWith(FOLDER.pathname);
}

// Saved copies are keyed without ?query or #hash, so one copy per file.
function keyFor(url) {
  return url.origin + url.pathname;
}

// Returns { res, save }: save is true only for a good answer that came from inside this folder.
async function fetchFresh(url) {
  const res = await fetch(url, { cache: 'no-cache', credentials: 'same-origin', redirect: 'follow' });
  const save = res.ok && res.type === 'basic' && inFolder(new URL(res.url || url));
  if (!res.redirected) return { res, save };
  // A redirected response cannot be handed to a page navigation; copy it.
  const body = await res.blob();
  return { res: new Response(body, { status: res.status, statusText: res.statusText, headers: res.headers }), save };
}

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await Promise.all(FILES.map(async name => {
      const url = new URL(name, FOLDER);
      if (!inFolder(url)) return;
      try {
        const { res, save } = await fetchFresh(url.href);
        if (save) await cache.put(keyFor(url), res);
      } catch (e) {
        // Missing or unreachable file: skip it, the rest still install.
      }
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names
      .filter(n => n.startsWith(CACHE_PREFIX) && n !== CACHE_NAME)
      .map(n => caches.delete(n)));
    await self.clients.claim();
  })());
});

function offlinePage() {
  const html = '<!doctype html><html lang="en-GB"><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width, initial-scale=1"><link rel="icon" href="./icon-192.png">' +
    '<title>Not saved yet</title><body style="font:18px/1.45 system-ui,sans-serif;margin:16px">' +
    '<h1>Not saved yet</h1><p>This page has not been saved on this device. ' +
    'Open it once while online, then it will work offline too.</p>' +
    '<p><a href="./My_tools.html">Back to My tools</a></p></body></html>';
  return new Response(html, { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
}

async function networkFirst(event, url) {
  const cache = await caches.open(CACHE_NAME);
  const key = keyFor(url);
  if (/\.(png|webmanifest)$/i.test(url.pathname) || (self.navigator && self.navigator.onLine === false)) {
    const instant = await cache.match(key);
    if (instant) return instant;
  }

  const network = fetchFresh(url.href).then(async ({ res, save }) => {
    if (save) await cache.put(key, res.clone());
    return res;
  });
  // Keep the service worker alive until the fresh copy is saved, even if we answer from cache first.
  event.waitUntil(network.catch(() => {}));

  let timer;
  const timeout = new Promise(resolve => { timer = setTimeout(() => resolve('timeout'), NETWORK_TIMEOUT_MS); });

  try {
    const first = await Promise.race([network, timeout]);
    clearTimeout(timer);
    if (first !== 'timeout') return first;
    const saved = await cache.match(key);
    if (saved) return saved;
    return await network;               // nothing saved yet: keep waiting for the network
  } catch (e) {
    clearTimeout(timer);
    const saved = await cache.match(key);
    if (saved) return saved;
    if (event.request.mode === 'navigate') return offlinePage();
    return Response.error();
  }
}

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;          // leave everything else to the browser
  const url = new URL(req.url);
  if (!inFolder(url)) return;                // outside this folder: not touched, never saved
  event.respondWith(networkFirst(event, url));
});
