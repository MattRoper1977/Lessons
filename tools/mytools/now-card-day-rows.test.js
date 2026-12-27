// Now screen: the lesson box, the P1-P6 strip and the Now card (Quick capture, Room brief) sit together at the top
// (the Mock week panel keeps its place under the lesson box while it shows), above the radar and Start my day, and the lesson title is shown once. Day: the catch-up row list is only built
// while Morning check-in is open. Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 220)); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-11-24T09:35:00') }); // a Tuesday in term, period 1 running
  await p.goto('file://' + TARGET);
  await p.evaluate(() => {
    localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1');
    // Fictional catch-up marks: 3 pupils, 4 missed lessons each.
    const marks = {};
    for (const n of [1, 2, 3]) for (const pd of [1, 2, 3, 4]) marks['3|Monday|' + pd + '|Pupil ' + n] = { state: 'missed', ts: '2026-11-16T10:00:00Z' };
    localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: { BUILD: ['Pupil 1', 'Pupil 2', 'Pupil 3'], GROW: ['Pupil 4', 'Pupil 5', 'Pupil 6'], LAUNCH: ['Pupil 7', 'Pupil 8'] }, marks }));
  });
  await p.reload(); await p.clock.runFor(3000);
  const tops = () => p.evaluate(() => ['aaaNextUpStrip', 'periodTimeline', 'nowCard', 'mbmCockpitRadarStrip', 'dayLauncher'].map(id => { const e = document.getElementById(id); const r = e.getBoundingClientRect(); return r.height > 0 ? Math.round(r.top + scrollY) : null; }));
  const t = await tops();
  check('Now: lesson box, period strip, Now card come first, in that order', t[1] !== null && t[2] !== null && (t[0] === null || t[0] < t[1]) && t[1] < t[2] && (t[3] === null || t[2] < t[3]) && (t[4] === null || t[2] < t[4]), t);
  check('Now: the Now card starts on the first screen', t[2] !== null && t[2] < 768, t[2]);
  const dup = await p.evaluate(() => { const strip = document.getElementById('aaaNextUpStrip'); const l = document.getElementById('nowLesson').getBoundingClientRect(); return { stripShown: !strip.hidden, titleBox: [Math.round(l.width), Math.round(l.height)], text: document.getElementById('nowLesson').textContent.length > 0 }; });
  check('Now: with the lesson box showing, the card does not repeat the title on screen (it stays for screen readers)', !dup.stripShown || (dup.titleBox[0] <= 1 && dup.titleBox[1] <= 1 && dup.text), dup);
  await p.evaluate(() => { window.scrollTo(0, 900); document.querySelector('[data-ws-tab="day"]').click(); }); await p.clock.runFor(600);
  await p.evaluate(() => document.querySelector('[data-ws-tab="now"]').click()); await p.clock.runFor(600);
  check('Now: the tab goes back to the top of the page', await p.evaluate(() => scrollY) < 60, await p.evaluate(() => scrollY));
  for (const id of ['nowCapture', 'nowNextDay', 'roomBriefSummary']) check('Now: ' + id + ' is still reachable', await p.evaluate(id => { const e = document.getElementById(id); return !!e && e.getBoundingClientRect().height > 0; }, id), id);

  await p.evaluate(() => document.querySelector('[data-ws-tab="day"]').click()); await p.clock.runFor(800);
  await p.evaluate(() => { document.getElementById('morningCheckinDetails').open = false; });
  await p.clock.runFor(300);
  await p.evaluate(() => { localStorage.setItem('mbm_catchup_tracker_v1', localStorage.getItem('mbm_catchup_tracker_v1') + ' '); if (typeof renderAll === 'function') renderAll(); });
  await p.clock.runFor(500);
  const whileClosed = await p.evaluate(() => ({ open: document.getElementById('morningCheckinDetails').open, rows: document.querySelectorAll('#morningReadyList [data-cu-row]').length, summary: document.querySelector('#morningCheckinDetails summary').textContent.replace(/\s+/g, ' ').trim() }));
  check('Day: while Morning check-in is closed no catch-up rows are built', whileClosed.open === false && whileClosed.rows === 0, whileClosed);
  check('Day: the closed section still shows its summary counts', /Morning check-in/.test(whileClosed.summary) && /\d/.test(whileClosed.summary), whileClosed.summary);
  await p.evaluate(() => { document.querySelector('#morningCheckinDetails summary').click(); }); await p.clock.runFor(500);
  const opened = await p.evaluate(() => ({ open: document.getElementById('morningCheckinDetails').open, rows: document.querySelectorAll('#morningReadyList [data-cu-row]').length }));
  check('Day: opening it builds the rows', opened.open === true && opened.rows >= 1, opened);
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
