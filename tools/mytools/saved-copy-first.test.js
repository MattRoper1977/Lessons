// Quick open: once a copy of the page is saved on the device it opens straight away, however slow the network is.
// The newest copy is fetched in the background; if it differs, the open page offers "New version ready · Refresh"
// and never reloads by itself. Runs against a fake site (routes); the real network is cut off.
const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
const SW = path.join(path.dirname(TARGET), 'my_tools_sw.js');
const BASE = 'https://my-tools.test/kits/class_tools/';
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 200)); };
(async () => {
  process.env.PLAYWRIGHT_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS = '1';
  const pageText = fs.readFileSync(TARGET, 'utf8'), swBytes = fs.readFileSync(SW);
  const b = await chromium.launch({ args: ['--proxy-server=http://127.0.0.1:9'] });
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 }, serviceWorkers: 'allow' });
  const site = { ver: 1, delay: 0, offline: false };
  await ctx.route('**/*', async r => {
    const u = r.request().url().split('?')[0];
    if (u === BASE + 'my_tools_sw.js') return r.fulfill({ body: swBytes, contentType: 'text/javascript' });
    if (u === BASE + 'My_tools.html') {
      if (site.offline) return r.abort();
      if (site.delay) await new Promise(x => setTimeout(x, site.delay));
      return r.fulfill({ body: pageText.replace('<title>', '<title>V' + site.ver + ' '), contentType: 'text/html; charset=utf-8' });
    }
    return r.abort();
  });
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  const open = async (settle) => { const t = Date.now(); await p.goto(BASE + 'My_tools.html', { waitUntil: 'domcontentloaded', timeout: 30000 }); const ms = Date.now() - t; await p.waitForTimeout(settle); return ms; };
  const state = () => p.evaluate(() => ({ title: document.title.slice(0, 2), pill: (document.getElementById('offlineReadyPill') || {}).textContent, btn: !!document.getElementById('newCopyReadyBtn') }));

  await open(5000);
  let s = await state();
  check('first visit opens from the network and saves a copy', s.title === 'V1' && s.pill === 'Ready offline' && !s.btn, s);

  site.delay = 6000;
  const slowMs = await open(8000); s = await state();
  check('with a 6 s network the saved copy opens in under 2 s', slowMs < 2000 && s.title === 'V1', [slowMs, s]);
  check('an unchanged page offers no refresh', s.btn === false, s);

  site.delay = 0; site.ver = 2;
  await open(4000); s = await state();
  check('a newer page on the server: the saved copy still opens first', s.title === 'V1', s);
  check('and the page offers "New version ready"', s.btn === true, s);
  const stayed = await p.evaluate(() => document.title.slice(0, 2));
  check('the page did not reload by itself', stayed === 'V1', stayed);
  if (s.btn) await p.click('#newCopyReadyBtn'); else await p.reload();
  await p.waitForTimeout(12000); s = await state();
  check('Refresh opens the new copy, and the offer does not come back', s.title === 'V2' && s.btn === false, s);

  site.offline = true;
  const offMs = await open(2000); s = await state();
  check('with no network the saved copy opens', s.title === 'V2' && offMs < 2000, [offMs, s]);
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
