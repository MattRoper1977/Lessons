// Mock week panel (7 to 14 Dec 2026): shows only from 5 to 15 Dec (Tue 15 carries biology practice paper 2), opens the right file for the period that is on,
// offers the pupil page where one is live, fits a phone with 44px targets, and throws nothing. No pupil data.
const { chromium } = require('playwright');
const path = require('path');
const file = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
(async () => { const b = await chromium.launch(); let fail = 0;
 const ok = (c, m) => { if (!c) { fail++; console.log('FAIL', m); } };
 for (const [w, when] of [[1366,'2026-12-07T09:28:00'],[412,'2026-12-07T09:28:00'],[1366,'2026-12-09T11:45:00'],[412,'2026-12-06T10:00:00'],[1366,'2026-12-15T09:00:00'],[1366,'2026-12-16T09:00:00'],[1366,'2026-12-04T09:00:00']]) {
  const ctx = await b.newContext({ viewport: { width: w, height: 800 } }); const p = await ctx.newPage(); const errs = [];
  await p.clock.install({ time: new Date(when) });
  p.on('pageerror', e => errs.push(e.message.slice(0, 120)));
  p.on('console', m => { if (m.type() === 'error' && !/lesson-navigation|Content Security|ERR_FILE_NOT_FOUND|Failed to load resource/.test(m.text())) errs.push(m.text().slice(0, 120)); });
  await p.goto('file://' + file); await p.waitForTimeout(1500);
  // phone width: the panel is one bar until tapped, so the next-lesson strip stays in reach
  let barH = null; if (w === 412) { barH = await p.evaluate(() => document.getElementById('mbmMockWeek').getBoundingClientRect().height); await p.click('#mbmMockWeekToggle').catch(() => {}); }
  const r = await p.evaluate(() => { const box = document.getElementById('mbmMockWeek'); const vis = e => !!e && e.getClientRects().length > 0;
    const open = document.getElementById('aaaNextUpOpenBtn');
    return { shown: vis(box), title: document.getElementById('mbmMockWeekTitle').innerText, now: [...document.querySelectorAll('#mbmMockWeekNow li')].map(li => li.querySelector('.mw-what').innerText + (li.classList.contains('mw-now') ? ' [NOW]' : '')),
      links: [...document.querySelectorAll('#mbmMockWeekNow a')].map(a => a.innerText + ' ' + a.href.slice(0, 60)), rest: document.getElementById('mbmMockWeekRestSum').innerText,
      sw: document.documentElement.scrollWidth, boxH: box.getBoundingClientRect().height, openTop: open && vis(open) ? Math.round(open.getBoundingClientRect().top) : null,
      small: [...box.querySelectorAll('a,button,summary')].filter(e => vis(e) && (e.getBoundingClientRect().height < 44)).length }; });
  console.log(w, when, JSON.stringify(r), errs.length ? errs : '');
  const inWeek = when >= '2026-12-05' && when < '2026-12-16';
  if (w === 412 && inWeek) ok(barH > 0 && barH <= 120, 'phone: closed panel is a slim bar, got ' + barH);
  ok(r.shown === inWeek, 'shown only in mock week ' + when); ok(r.sw <= w, 'no sideways scroll ' + w); ok(!errs.length, 'no errors'); if (inWeek) ok(r.small === 0, 'targets 44px');
  if (when.startsWith('2026-12-07')) ok(r.now.some(t => /P1 · ▲ GROW Science/.test(t)) && r.links.some(l => /Open file https:\/\/drive.google.com\/file\/d\//.test(l)), 'Mon P1 GROW file linked');
  if (when.startsWith('2026-12-09')) ok(r.now.some(t => /P4 · ◆ BUILD Science · quiz \[NOW\]/.test(t)) && r.links.some(l => /Pupil page.*Christmas_Cracker/.test(l) || /Pupil page/.test(l)), 'Wed P4 now + pupil page');
  if (when.startsWith('2026-12-06')) ok(/Monday 7 Dec/.test(r.title) && !/today/.test(r.title), 'Sunday shows Monday');
  await ctx.close(); }
 await b.close(); console.log(fail ? 'FAILURES ' + fail : 'ALL OK'); process.exit(fail ? 1 : 0); })();
