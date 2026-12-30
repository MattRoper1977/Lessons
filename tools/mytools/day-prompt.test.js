// One "do this now" line sits at the top of Now and follows the school day: before school, check-in, the end of a
// lesson, the end of the day, and a holiday. It shows counts only, stays quiet in off-timetable lessons, and the
// page opens on Now in the morning. Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + String(JSON.stringify(got)).slice(0, 240)); };
const NAMES = { 1: 'Aria Fenwick', 2: 'Bodhi Castellan', 3: 'Cleo Marchetti', 4: 'Dara Oyelaran', 5: 'Ezra Lindqvist', 6: 'Freya Nakamura', 7: 'Gus Thornbury', 8: 'Hana Vasquez', 9: 'Idris Calloway', 10: 'Juno Pemberton', 11: 'Kit Abernathy', 12: 'Luca Montrose' };
async function open(b, when, extra, viewport){
  const ctx = await b.newContext({ viewport: viewport || { width: 1366, height: 768 } });
  const p = await ctx.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message));
  await p.clock.install({ time: new Date(when) });
  await p.goto('file://' + TARGET);
  await p.evaluate(([names, extra]) => {
    localStorage.clear(); sessionStorage.clear(); localStorage.setItem('mbm_workload_mode_v1', 'false'); localStorage.setItem('mbm_page_tour_done_v1', '1');
    localStorage.setItem('mbm_pupil_key_v1', JSON.stringify(names));
    Object.keys(extra || {}).forEach(k => localStorage.setItem(k, typeof extra[k] === 'string' ? extra[k] : JSON.stringify(extra[k])));
  }, [NAMES, extra || null]);
  await p.reload(); await p.clock.runFor(3000);
  return p;
}
const read = p => p.evaluate(() => { const x = document.getElementById('mbmDayPrompt'); return !x ? null : { hidden: x.hidden, phase: x.dataset.phase || '', text: x.innerText.replace(/\s+/g, ' ').trim(), first: x.parentElement && x.parentElement.id, top: Math.round(x.getBoundingClientRect().top) }; });
const noNames = t => !/Fenwick|Bodhi|Castellan|Juno|Nakamura|Marchetti/.test(t);
(async () => {
  const b = await chromium.launch();
  // Before school on a normal Monday.
  let p = await open(b, '2026-11-30T07:45:00');
  let d = await read(p);
  check('before school it says how many lessons and which is first', d && !d.hidden && d.phase === 'am' && /lessons today\. First: P1 /.test(d.text) && /Morning briefing/.test(d.text), d);
  check('the line sits at the top of the Now screen', d && d.first === 'mbmNowTop' && d.top < 420, d && [d.first, d.top]);
  check('it shows no name', d && noNames(d.text), 0);
  await p.click('#mbmDayPrompt [data-day-prompt-act="0"]'); await p.clock.runFor(600);
  check('its button opens the morning briefing', await p.evaluate(() => !!document.querySelector('dialog[open]')), await p.evaluate(() => (document.querySelector('dialog[open]') || {}).id));
  check('no page errors before school', p.errs.length === 0, p.errs);
  await p.context().close();

  // The page remembers the Tools tab, but a school morning opens on Now.
  p = await open(b, '2026-11-30T07:45:00', { mbm_owl_ui_v1: { tab: 'tools' } });
  const tabs = await p.evaluate(() => ({ now: !document.getElementById('nowCard').hidden, pressed: (document.querySelector('[data-ws-tab][aria-selected="true"],[data-ws-tab].active') || {}).dataset && (document.querySelector('[data-ws-tab][aria-selected="true"],[data-ws-tab].active')).dataset.wsTab }));
  check('a school morning opens on Now', tabs.now, tabs);
  await p.context().close();

  // Check-in time.
  p = await open(b, '2026-11-30T09:05:00');
  d = await read(p);
  check('at check-in it offers the register', d && !d.hidden && d.phase === 'reg' && /Register, then P1 /.test(d.text), d);
  await p.context().close();

  // Last minutes of P1 with nobody marked, then with everyone marked.
  const slot = await (async () => { const q = await open(b, '2026-11-30T09:40:00'); const s = await q.evaluate(() => { const now = new Date(); const s = schoolSlots(now, times).filter(x => now >= x.start && now < x.end)[0]; const r = buildRoster(); return { w: s.w, day: s.day, p: s.p, path: s.path, subject: s.subject, end: s.end.getTime(), members: (s.path === 'ALL' ? PATHWAYS : [s.path]).flatMap(g => r.groups[g] || []) }; }); await q.context().close(); return s; })();
  const nearEnd = new Date(slot.end - 5 * 60000);
  p = await open(b, nearEnd);
  d = await read(p);
  check('near the end of a lesson it counts who is not marked', d && !d.hidden && d.phase === 'exit' + slot.p && new RegExp('^\\d+ min left ' + slot.members.length + ' of ' + slot.members.length + ' not marked yet', 'i').test(d.text) && /Quick tally/.test(d.text), d);
  check('the count shows no name', d && noNames(d.text), 0);
  await p.click('#mbmDayPrompt .dp-x'); await p.clock.runFor(500);
  d = await read(p);
  check('the cross hides it', d && d.hidden, d);
  await p.clock.runFor(25000);
  check('and it stays hidden for that part of the day', (await read(p)).hidden, 0);
  await p.context().close();
  const seed = {}; slot.members.forEach(n => { seed[[slot.w, slot.day, slot.p, n].join('|')] = { state: 'got', support: 'I', path: slot.path, subj: slot.subject, lessonDate: '2026-11-30', termCode: 'A2', ts: '2026-11-30T09:50:00.000Z' }; });
  p = await open(b, nearEnd, { mbm_exit_tally_v1: seed });
  d = await read(p);
  check('with everyone marked it says nothing', d && d.hidden, d);
  await p.context().close();

  // End of the day.
  p = await open(b, '2026-11-30T15:20:00', { mbm_exit_tally_v1: seed });
  d = await read(p);
  check('after the last lesson it points to the end-of-day pack and tomorrow', d && !d.hidden && d.phase === 'eod' && /^End of day 1 of \d+ lessons have marks saved\. Save today’s pack\. Then set up tomorrow\./i.test(d.text) && /End-of-day pack/.test(d.text) && /Prepare next day/.test(d.text), d);
  await p.click('#mbmDayPrompt [data-day-prompt-act="0"]'); await p.clock.runFor(800);
  check('its button opens the end-of-day pack', await p.evaluate(() => { const x = document.getElementById('endOfDayDetails'); return !!x && x.open && x.getClientRects().length > 0; }), 0);
  check('no page errors after school', p.errs.length === 0, p.errs);
  await p.context().close();

  // Off-timetable week: quiet in lessons, and no tally nag after school.
  p = await open(b, '2026-12-15T10:20:00');
  d = await read(p);
  check('it is quiet during an off-timetable lesson', d && d.hidden, d);
  await p.context().close();
  p = await open(b, '2026-12-15T15:20:00');
  d = await read(p);
  check('after an off-timetable day it does not ask for a tally', d && !d.hidden && /Off timetable today, so there is nothing to tally/.test(d.text), d);
  await p.context().close();

  // Weekend and holiday.
  p = await open(b, '2026-12-12T10:00:00');
  d = await read(p);
  check('on a Saturday it names Monday', d && !d.hidden && d.phase === 'off' && /^No lessons today Back on Mon 14 Dec: P1 off timetable at /i.test(d.text), d);
  await p.context().close();
  p = await open(b, '2026-12-22T10:00:00', null, { width: 390, height: 844 });
  d = await read(p);
  check('in a holiday it shows a plain message and no error', d && !d.hidden && (d.phase === 'off' || d.phase === 'none' || d.phase === 'term') && p.errs.length === 0, [d, p.errs]);
  const wide = await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
  check('it fits a phone screen', wide, 0);
  await p.context().close();

  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
