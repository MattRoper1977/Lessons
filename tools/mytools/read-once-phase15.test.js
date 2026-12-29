// Saved data is read once per change, not once per pupil row or per lookup. The catch-up list on the Now screen
// used to re-read five stores for every row every 20 s; the slot override lookup re-read its store on every call.
// Checks the reads stay low while the page idles, and that a change (this tab or another tab) is still seen
// straight away. Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 200)); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-08T09:35:00') });
  await p.addInitScript(() => {
    window.__reads = {}; const gi = Storage.prototype.getItem;
    Storage.prototype.getItem = function(k){ window.__reads[k] = (window.__reads[k] || 0) + 1; return gi.call(this, k); };
  });
  await p.goto('file://' + TARGET);
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); });
  await p.reload(); await p.clock.runFor(3000);
  const hooks = await p.evaluate(() => typeof window.aaaHooks?.resolveSlotOverride);
  check('the override lookup is reachable', hooks === 'function', hooks);

  // 1. Many lookups, one read.
  const many = await p.evaluate(() => {
    window.__reads = {};
    for (let i = 0; i < 500; i++) window.aaaHooks.resolveSlotOverride(6, 'Tuesday', 1 + (i % 6));
    return window.__reads['mbm_slot_overrides_v1'] || 0;
  });
  check('500 override lookups read the store at most once', many <= 1, many);

  // 2. A change saved in this tab is seen on the very next lookup.
  const seen = await p.evaluate(() => {
    const before = window.aaaHooks.resolveSlotOverride(6, 'Tuesday', 2);
    localStorage.setItem('mbm_slot_overrides_v1', JSON.stringify({ 'A2|W6|Tuesday|P2': { mode: 'mock', note: 'Hall', updatedAt: '2026-12-08T09:00:00Z' } }));
    const after = window.aaaHooks.resolveSlotOverride(6, 'Tuesday', 2);
    localStorage.removeItem('mbm_slot_overrides_v1');
    const cleared = window.aaaHooks.resolveSlotOverride(6, 'Tuesday', 2);
    return [before, after && after.mode, after && after.note, cleared];
  });
  check('a saved override is seen at once, and gone at once when removed', JSON.stringify(seen[0]) === JSON.stringify(seen[3]) && seen[1] === 'mock' && seen[2] === 'Hall' && (seen[0]?.note !== 'Hall' || seen[0]?.mode !== 'mock'), seen);

  // 3. A change made in another tab (storage event) is seen too.
  const p2 = await ctx.newPage();
  await p2.goto('file://' + TARGET);
  await p.evaluate(() => window.aaaHooks.resolveSlotOverride(6, 'Tuesday', 3));
  await p2.evaluate(() => localStorage.setItem('mbm_slot_overrides_v1', JSON.stringify({ 'A2|W6|Tuesday|*': { mode: 'off', note: '', updatedAt: '2026-12-08T09:00:00Z' } })));
  await p.clock.runFor(300);
  const other = await p.evaluate(() => { const r = window.aaaHooks.resolveSlotOverride(6, 'Tuesday', 3); return r && [r.mode, r.scope]; });
  check('an override saved in another tab is seen', JSON.stringify(other) === JSON.stringify(['off', 'day']), other);
  await p2.evaluate(() => localStorage.removeItem('mbm_slot_overrides_v1')); await p2.close();

  // 4. A minute of the Now screen sitting idle on a school morning stays light on reads.
  await p.evaluate(() => { window.__reads = {}; });
  await p.clock.runFor(60000);
  const idle = await p.evaluate(() => window.__reads);
  const hot = ['mbm_slot_overrides_v1', 'mbm_observations_v1', 'mbm_trials_v1', 'mbm_voice_carry_v1', 'mbm_book_voice_v1'].map(k => idle[k] || 0);
  check('each catch-up store is read at most 8 times in an idle minute', hot.every(n => n <= 8), hot);
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
