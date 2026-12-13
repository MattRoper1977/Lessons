// Phone top bar when the Sync button shows a count of edits not yet saved. "Sync (48)" was too wide for the
// one-row bar on a phone and pushed Sync, Shield and Jump out of their boxes. On a narrow screen the button now
// shows the dot and the number only, with the full meaning in its label. A laptop keeps the longer wording.
// Fictional data only (a made-up count in the sync receipt).
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 220)); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const b = await chromium.launch();
  const errs = [];
  const measure = async (w, count) => {
    const p = await (await b.newContext({ viewport: { width: w, height: 844 } })).newPage();
    p.on('pageerror', e => errs.push(e.message));
    await p.clock.install({ time: new Date('2026-12-14T09:40:00') });
    await p.goto('file://' + TARGET);
    await p.evaluate(n => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); if (n) localStorage.setItem('mbm_sync_receipt_v1', JSON.stringify({ unsyncedEdits: n })); }, count);
    await p.reload(); await sleep(800); await p.clock.runFor(3000); await sleep(200);
    const r = await p.evaluate(() => {
      const hdr = document.querySelector('header.app-header'), btn = document.getElementById('headerLiveSyncBtn');
      const kids = [...hdr.querySelectorAll('button, a')].filter(x => x.checkVisibility());
      const clipped = kids.filter(x => x.getBoundingClientRect().right > innerWidth + 0.5 || x.scrollWidth > x.clientWidth + 1).map(x => x.innerText.trim().slice(0, 14));
      return { text: btn.textContent, label: btn.getAttribute('aria-label') || '', title: btn.title, head: Math.round(hdr.getBoundingClientRect().height), sw: document.documentElement.scrollWidth, iw: innerWidth, clipped };
    });
    await p.context().close();
    return r;
  };
  for (const w of [390, 375, 360, 320]) {
    const r = await measure(w, 48);
    check(w + 'px, 48 edits waiting: the button shows the count', /48/.test(r.text), r.text);
    check(w + 'px, 48 edits waiting: no top bar button is clipped', r.clipped.length === 0, r.clipped);
    check(w + 'px, 48 edits waiting: the bar stays on one row and the page does not scroll sideways', r.head <= 110 && r.sw <= r.iw, [r.head, r.sw, r.iw]);
    check(w + 'px, 48 edits waiting: the label still says what the number means', /Sync/.test(r.label) && /48/.test(r.label), r.label);
  }
  const big = await measure(390, 1234);
  check('390px, 1234 edits waiting: still nothing clipped', big.clipped.length === 0 && /1234/.test(big.text), [big.text, big.clipped]);
  const none = await measure(390, 0);
  check('390px, fresh page: nothing clipped and the button keeps its usual label', none.clipped.length === 0 && /sync/i.test(none.label), [none.text, none.clipped, none.label]);
  const p412 = await measure(412, 48);
  check('412px, 48 edits waiting: nothing clipped', p412.clipped.length === 0, [p412.text, p412.clipped]);
  const lap = await measure(1366, 48);
  check('laptop, 48 edits waiting: keeps "Sync (48)"', /Sync \(48\)/.test(lap.text) && lap.clipped.length === 0, [lap.text, lap.clipped]);
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
