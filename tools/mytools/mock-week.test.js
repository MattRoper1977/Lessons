// Mock week panel (7 to 14 Dec 2026): shows only from 5 to 14 Dec, opens the right file for the period that is on,
// offers the pupil page where one is live, fits a phone with 44px targets (closed until asked for, with its opener bar under the next-lesson strip),
// and throws nothing. No pupil data.
const { chromium } = require('playwright');
const path = require('path');
const file = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
(async () => { const b = await chromium.launch(); let fail = 0;
 const ok = (c, m) => { if (!c) { fail++; console.log('FAIL', m); } };
 for (const [w, when] of [[1366,'2026-12-07T09:28:00'],[412,'2026-12-07T09:28:00'],[1366,'2026-12-09T11:45:00'],[412,'2026-12-06T10:00:00'],[1366,'2026-12-15T09:00:00'],[1366,'2026-12-04T09:00:00']]) {
  const ctx = await b.newContext({ viewport: { width: w, height: 800 } }); const p = await ctx.newPage(); const errs = [];
  await p.clock.install({ time: new Date(when) });
  p.on('pageerror', e => errs.push(e.message.slice(0, 120)));
  p.on('console', m => { if (m.type() === 'error' && !/lesson-navigation|Content Security|ERR_FILE_NOT_FOUND|Failed to load resource/.test(m.text())) errs.push(m.text().slice(0, 120)); });
  await p.goto('file://' + file); await p.waitForTimeout(1500);
  // phone width: until asked for, the panel takes no room and its opener is one bar UNDER the next-lesson strip,
  // so Open lesson stays where it would be without the panel
  let barH = null, closed = null; if (w === 412) {
    closed = await p.evaluate(() => { const g = i => document.getElementById(i).getBoundingClientRect(); const bar = document.getElementById('mbmMockWeekPhone');
      return { boxH: g('mbmMockWeek').height, barH: g('mbmMockWeekPhone').height, under: g('mbmMockWeekPhone').top >= g('aaaNextUpStrip').bottom, title: bar.innerText, btnH: g('mbmMockWeekPhoneBtn').height }; });
    barH = closed.barH; await p.click('#mbmMockWeekPhoneBtn').catch(() => {}); }
  const r = await p.evaluate(() => { const box = document.getElementById('mbmMockWeek'); const vis = e => !!e && e.getClientRects().length > 0;
    const open = document.getElementById('aaaNextUpOpenBtn');
    return { shown: vis(box), title: document.getElementById('mbmMockWeekTitle').innerText, now: [...document.querySelectorAll('#mbmMockWeekNow li')].map(li => li.querySelector('.mw-what').innerText + (li.classList.contains('mw-now') ? ' [NOW]' : '')),
      links: [...document.querySelectorAll('#mbmMockWeekNow a')].map(a => a.innerText + ' ' + a.href.slice(0, 60)), rest: document.getElementById('mbmMockWeekRestSum').innerText,
      sw: document.documentElement.scrollWidth, boxH: box.getBoundingClientRect().height, openTop: open && vis(open) ? Math.round(open.getBoundingClientRect().top) : null,
      above: !!(box.compareDocumentPosition(document.getElementById('aaaNextUpStrip')) & 4),
      small: [...box.querySelectorAll('a,button,summary')].filter(e => vis(e) && (e.getBoundingClientRect().height < 44)).length }; });
  console.log(w, when, JSON.stringify(r), errs.length ? errs : '');
  const inWeek = when >= '2026-12-05' && when < '2026-12-15';
  if (w === 412 && inWeek) ok(barH > 0 && barH <= 120, 'phone: the opener is a slim bar, got ' + barH);
  ok(r.shown === inWeek, 'shown only in mock week ' + when); ok(r.sw <= w, 'no sideways scroll ' + w); ok(!errs.length, 'no errors'); if (inWeek) ok(r.small === 0, 'targets 44px');
  if (w === 412 && inWeek) { ok(closed.boxH === 0 && closed.under && closed.btnH >= 44 && /Mock week · /.test(closed.title), 'phone: closed panel takes no room, opener under the strip: ' + JSON.stringify(closed));
    const o = await p.evaluate(() => { const hd = document.querySelector('.app-header'), st = hd && /sticky|fixed/.test(getComputedStyle(hd).position), t = document.getElementById('mbmMockWeekTitle').getBoundingClientRect();
      return { exp: document.getElementById('mbmMockWeekPhoneBtn').getAttribute('aria-expanded'), txt: document.getElementById('mbmMockWeekPhoneBtn').innerText, focus: document.activeElement.id,
        headingClear: t.top >= (st ? hd.getBoundingClientRect().bottom : 0) && t.bottom <= innerHeight }; });
    ok(o.exp === 'true' && o.txt === 'Hide files' && o.focus === 'mbmMockWeekToggle' && r.above && o.headingClear, 'phone: opener opens the panel above the strip, heading clear of the top bar, focus moved into it: ' + JSON.stringify(o)); }
  if (w !== 412 && inWeek) ok(r.above && await p.evaluate(() => document.getElementById('mbmMockWeekPhone').getClientRects().length === 0), 'desk: panel above the strip, no phone opener');
  if (w === 1366 && when.startsWith('2026-12-07')) {      // narrowed after load, read at once (no wait): CSS alone must hold it
    await p.setViewportSize({ width: 412, height: 860 });
    const narrow = await p.evaluate(() => ({ boxH: document.getElementById('mbmMockWeek').getBoundingClientRect().height, bar: document.getElementById('mbmMockWeekPhone').getClientRects().length }));
    await p.setViewportSize({ width: 1366, height: 800 });
    const wide = await p.evaluate(() => ({ boxH: document.getElementById('mbmMockWeek').getBoundingClientRect().height, bar: document.getElementById('mbmMockWeekPhone').getClientRects().length, rows: document.querySelectorAll('#mbmMockWeekNow li').length }));
    ok(narrow.boxH === 0 && narrow.bar === 1 && wide.boxH > 0 && wide.bar === 0 && wide.rows > 0, 'narrowing after load closes the panel at once, widening brings it back: ' + JSON.stringify([narrow, wide]));
  }
  if (when.startsWith('2026-12-15') || when.startsWith('2026-12-04')) ok(await p.evaluate(() => document.getElementById('mbmMockWeekPhone').hidden), 'outside mock week the phone opener is hidden too');
  if (when.startsWith('2026-12-07')) ok(r.now.some(t => /P1 · ▲ GROW Science/.test(t)) && r.links.some(l => /Open file https:\/\/drive.google.com\/file\/d\//.test(l)), 'Mon P1 GROW file linked');
  if (when.startsWith('2026-12-09')) ok(r.now.some(t => /P4 · ◆ BUILD Science · quiz \[NOW\]/.test(t)) && r.links.some(l => /Pupil page.*Christmas_Cracker/.test(l) || /Pupil page/.test(l)), 'Wed P4 now + pupil page');
  if (when.startsWith('2026-12-06')) ok(/Monday 7 Dec/.test(r.title) && !/today/.test(r.title), 'Sunday shows Monday');
  await ctx.close(); }
 await b.close(); console.log(fail ? 'FAILURES ' + fail : 'ALL OK'); process.exit(fail ? 1 : 0); })();
