// Quick start cards: the Next lesson box lists who was out last time for THIS group and subject, prints the
// authored card at the adult's marker, hides in the projector-safe view, and closes the mark quietly.
// Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails=0; const check=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(!ok)fails++; console.log((ok?'PASS ':'FAIL ')+n+' -> '+JSON.stringify(g).slice(0,400)+(ok?'':' want '+JSON.stringify(w)));};
(async () => {
  const b = await chromium.launch(); const errs=[];
  const p = await b.newPage({viewport:{width:1366,height:768}}); p.on('pageerror', e=>errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-01T09:50:00') });
  await p.goto('file://' + path.resolve(TARGET));
  await p.evaluate(() => { localStorage.setItem('mbm_page_tour_done_v1','1'); localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({pupils:{BUILD:['Pupil 1','Pupil 2','Pupil 3'],GROW:['Pupil 4','Pupil 5','Pupil 6'],LAUNCH:['Pupil 7','Pupil 8']}})); });
  await p.reload(); await p.waitForTimeout(800);
  // set-up: one pupil of the next lesson's group was out for that subject the week before
  const s0 = await p.evaluate(() => {
    window.print = () => { window.__printed = (window.__printed || 0) + 1; };
    const c = currentActiveSlot(new Date()), s = c.slot, eff = s.path === 'ALL' ? sharedPath : s.path;
    const roster = buildRoster(), n = roster.groups[eff][0], other = roster.groups[eff][1];
    let prev = null;
    for (const d of DAYS) for (const x of slotsOnDay(s.w - 1, d, times)) if (!prev && x.subject === s.subject && (x.path === s.path)) prev = x;
    markPupilOutToday(n, prev.w, prev.day, 'brief');
    const snaps = aaaHooks.compileArrivalCatchupSnapshots({ source: 'tracker' }).filter(z => z.pupilNum === n && z.subj === s.subject);
    const code = snaps[0].code;
    const data = {}; data[code] = { title: 'Reading a tide table', missed: 'Last lesson we read the Harbour Nine tide table.', pts: ['High water comes twice a day.', 'Read across the row, then down the column.'], words: ['tide', 'row', 'column'], pic: '<svg viewBox="0 0 10 10"><rect width="10" height="10" fill="#fff"/></svg>', check: { q: 'Which row do you read first?', choices: ['The row for the day', 'The row for the port', 'The row for the hour'], right: 'A', clue: 'Start with when, then where.', push: 'Say why the order matters.', ans: 'Day first.' }, then: "join today's task with your card" };
    document.getElementById('mbmSnapData').textContent = JSON.stringify(data);
    aaaRenderNextUpStrip();
    const bar = document.getElementById('mbmQuickStartBar');
    return { n, other, subj: s.subject, marks: snaps.length, hidden: bar.hidden, btn: document.getElementById('mbmQuickStartPrintBtn')?.textContent, rows: [...bar.querySelectorAll('[data-qs-row]')].map(x => x.dataset.qsRow), otherSubjects: aaaHooks.compileArrivalCatchupSnapshots({ source: 'tracker' }).filter(z => z.pupilNum === n).length };
  });
  check('bar lists only the pupil who missed this subject', [s0.hidden, s0.btn, s0.rows, s0.otherSubjects > s0.marks], [false, 'Print quick starts (1)', [String(s0.n)], true]);
  // print with no marker recorded: middle card, flagged on the staff list
  const r1 = await p.evaluate(() => {
    document.getElementById('mbmQuickStartPrintBtn').click();
    const sh = document.getElementById('printEodPackSheet');
    return { printed: window.__printed, cards: sh.querySelectorAll('.mbm-qs-card').length, clue: /Clue:/.test(sh.querySelector('.mbm-qs-card').textContent), circle: /Circle one/.test(sh.querySelector('.mbm-qs-card').textContent), head: sh.querySelector('.mbm-qs-card .qs-head b').textContent.trim(), staff: sh.querySelector('.mbm-qs-staff').textContent, pupilText: sh.querySelector('.mbm-qs-card').textContent, pic: !!sh.querySelector('.mbm-qs-card svg[viewBox]'), mode: document.body.classList.contains('print-eod-pack') };
  });
  check('print: one card, middle version, plain heading, picture kept', [r1.printed, r1.cards, r1.clue, r1.circle, r1.head, r1.pic, r1.mode], [1, 1, true, false, 'Quick start', true, true]);
  check('staff list flags the missing marker and holds the answer', [/no marker recorded/.test(r1.staff), /Day first\./.test(r1.staff), /STAFF ONLY/.test(r1.staff)], [true, true, true]);
  check('pupil card never says level, tier, pathway or catch-up', [/level|tier|BASE|TRACK|SUMMIT|BUILD|GROW|LAUNCH|catch-?up|Day first/i.test(r1.pupilText)], [false]);
  // the adult sets the marker: circle version prints, saved for next time
  const r2 = await p.evaluate(async (n) => {
    document.querySelector('[data-qs-mark="' + n + ':0"]').click();
    await new Promise(r => setTimeout(r, 60));
    const pressed = document.querySelector('[data-qs-mark="' + n + ':0"]').getAttribute('aria-pressed');
    document.getElementById('mbmQuickStartPrintBtn').click();
    const sh = document.getElementById('printEodPackSheet');
    return { pressed, circle: /Circle one/.test(sh.querySelector('.mbm-qs-card').textContent), opts: sh.querySelectorAll('.mbm-qs-card .qs-opt').length, flag: /no marker recorded/.test(sh.querySelector('.mbm-qs-staff').textContent), saved: JSON.parse(localStorage.getItem('mbm_card_marker_v1'))[String(n)] };
  }, s0.n);
  check('marker set by the adult: circle card with three options, remembered', [r2.pressed, r2.circle, r2.opts, r2.flag, r2.saved], ['true', true, 3, false, 0]);
  // a lesson with no card written yet falls back to the plain slip: no pathway badge, no pick-your-start
  const r3 = await p.evaluate(() => {
    document.getElementById('aaaOpenArrivalStudioFromDrawerBtn')?.click();
    document.getElementById('aaaArrivalSourceSel').value = 'tracker'; document.getElementById('aaaArrivalSourceSel').dispatchEvent(new Event('change'));
    document.getElementById('aaaArrivalPrintBtn').click();
    const t = document.getElementById('printEodPackSheet').textContent;
    document.getElementById('aaaArrivalCatchupDialog').close();
    return { slips: document.getElementById('printEodPackSheet').querySelectorAll('.aaa-arrival-slip').length, bad: /Pick how you want to start|Arrival-Replacement|◆ BASE|▲ TRACK|★ SUMMIT/.test(t), head: /Quick start ·/.test(t) };
  });
  check('older slip: plain heading, no pathway badge, no pick-your-start', [r3.slips > 0, r3.bad, r3.head], [true, false, true]);
  // projector-safe view hides both lists
  const r4 = await p.evaluate(async () => {
    aaaHooks.setPrivacyShieldState(true, 'test'); aaaRenderNextUpStrip();
    const on = [document.getElementById('mbmQuickStartBar').hidden, document.getElementById('aaaNextUpStarts').hidden];
    aaaHooks.setPrivacyShieldState(false, 'test'); aaaRenderNextUpStrip();
    return { on, off: [document.getElementById('mbmQuickStartBar').hidden, document.getElementById('aaaNextUpStarts').hidden] };
  });
  check('shield on hides who-needs-what; off shows it again', [r4.on, r4.off], [[true, true], [false, false]]);
  // Snapshot done closes that subject's mark only, quietly
  const r5 = await p.evaluate(async (a) => {
    const before = aaaHooks.compileArrivalCatchupSnapshots({ source: 'tracker' }).filter(z => z.pupilNum === a.n);
    let alerts = 0; window.alert = () => { alerts++; };
    document.querySelector('[data-qs-done="' + a.n + '"]').click();
    await new Promise(r => setTimeout(r, 80));
    const after = aaaHooks.compileArrivalCatchupSnapshots({ source: 'tracker' }).filter(z => z.pupilNum === a.n);
    return { before: before.length, after: after.length, subjLeft: after.filter(z => z.subj === a.subj).length, barHidden: document.getElementById('mbmQuickStartBar').hidden, alerts };
  }, s0);
  check('Snapshot done: this subject closed, other subjects left open, bar gone, nothing announced', [r5.before - r5.after, r5.subjLeft, r5.barHidden, r5.alerts], [s0.marks, 0, true, 0]);
  // mock week stray mark: listed for review, removed only on the adult's tap
  const r6 = await p.evaluate(async (a) => {
    const roster = buildRoster(), tr = ensureTrackerState(roster);
    const k = Object.keys(tr.marks)[0].split('|'); const who = k.slice(3).join('|');
    const key = ['6', 'Monday', '3', who].join('|');
    tr.marks[key] = { path: 'BUILD', subj: 'Art', reason: 'absent', state: 'missed', done: false };
    write(KEYS.tracker, tr); renderAll(); aaaRenderNextUpStrip();
    await new Promise(r => setTimeout(r, 60));
    const btn = document.getElementById('mbmQuickStartReviewBtn'); const label = btn?.textContent; btn?.click();
    await new Promise(r => setTimeout(r, 60));
    const still = !!ensureTrackerState(buildRoster()).marks[key];
    document.querySelector('[data-qs-stray]')?.click();
    await new Promise(r => setTimeout(r, 60));
    return { label, still, gone: !ensureTrackerState(buildRoster()).marks[key], btnAfter: !!document.getElementById('mbmQuickStartReviewBtn') };
  }, s0);
  check('mock week mark: shown for review, kept until tapped, then removed', [r6.label, r6.still, r6.gone, r6.btnAfter], ['1 mock week mark to review', true, true, false]);
  check('no page errors', errs, []);
  console.log(fails?fails+' FAILED':'ALL PASS'); await b.close(); process.exit(fails?1:0);
})();
