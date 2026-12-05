// Fair chance: a practical step that ran out of time for some pupils (Release 23). Everyone keeps
// the evidence they made, the rest go first next lesson, the TA knows whose to set out, Friday says it plainly.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails=0; const check=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(!ok)fails++; console.log((ok?'PASS ':'FAIL ')+n+' -> '+JSON.stringify(g).slice(0,400)+(ok?'':' want '+JSON.stringify(w)));};
(async () => {
  const b = await chromium.launch(); const errs=[];
  const p = await b.newPage({viewport:{width:1366,height:768}}); p.on('pageerror', e=>errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:50:00') });
  const url = 'file://' + path.resolve(TARGET);
  await p.goto(url);
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1','1'); localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({pupils:{BUILD:['Pupil 1','Pupil 2','Pupil 3'],GROW:['Pupil 4','Pupil 5','Pupil 6'],LAUNCH:['Pupil 7','Pupil 8']}})); });
  await p.reload(); await p.waitForTimeout(800);
  const r1 = await p.evaluate(async () => {
    const wait = ms => new Promise(r=>setTimeout(r,ms));
    const slot = currentActiveSlot(new Date()).slot, eff = slot.path === 'ALL' ? sharedPath : slot.path;
    const group = buildRoster().groups[eff].map(Number);
    document.getElementById('roomBriefDetails').open = true;
    c1OpenExitSavePanel(); await wait(50);
    document.getElementById('c1DeferToggle').click(); await wait(30);
    const fields = !!document.getElementById('c1DeferStep') && !!document.getElementById('c1DeferEveryone');
    { const c = document.querySelector('button[data-defer-n="' + group[0] + '"]'); c.focus(); c.click(); } await wait(30);
    const line = document.getElementById('c1DeferLine').textContent;
    const focusKept = document.activeElement && document.activeElement.dataset.deferN === String(group[0]);
    document.getElementById('c1ConfirmExitSaveBtn').click(); await wait(80);
    const store = JSON.parse(localStorage.getItem('mbm_deferred_steps_v1'));
    return { eff, subj: slot.subject, group, fields, line, focusKept, status: document.getElementById('briefStatus').textContent, item: store.items[0] };
  });
  console.log('   ' + r1.line);
  check('Finish lesson: step and "everyone did" fields, chip keeps focus', [r1.fields, r1.focusKept], [true, true]);
  const n = r1.group.length;
  check('plain line counts who had the chance', r1.line.startsWith(['', 'One', 'Two', 'Three', 'Four'][n] + ' did the design; one had the chance to test.'), true);
  check('saved: everyone present kept, the rest waiting', [r1.item.present, r1.item.done, r1.item.waiting, r1.item.step, r1.item.iso], [n, [r1.group[0]], r1.group.slice(1), 'test', '2026-12-07']);
  check('save message says it plainly', /had the chance to test \(the rest go first next time\)/.test(r1.status), true);
  // Not shown again for the same sitting
  const same = await p.evaluate(() => { const s = currentActiveSlot(new Date()).slot; const m = __mbmSinceLast(s, s.path === 'ALL' ? sharedPath : s.path); return m ? m.items.filter(i => i.kind === 'defer').length : 0; });
  check('same lesson does not ask itself to set out first', same, 0);
  // Next week, same group, same subject
  await p.clock.setSystemTime(new Date('2026-12-14T09:50:00'));
  const r2 = await p.evaluate(async () => {
    const s = currentActiveSlot(new Date()).slot;
    window.aaaRenderNextUpStrip();
    const li = document.querySelector('#aaaSinceLastList [data-since-kind="defer"]');
    return { s: [s.path, s.subject], text: li ? li.textContent : '', btns: li ? li.querySelectorAll('[data-defer-done]').length : 0 };
  });
  check('next lesson, same group: same group and subject', r2.s, [r1.eff, r1.subj]);
  check('"Set out first" at the top with one tap per waiting pupil', [/^Set out first: test for /.test(r2.text), r2.btns], [true, n - 1]);
  // TA card says whose to set out first
  const r3 = await p.evaluate(async () => {
    document.getElementById('roomBriefDetails').open = true;
    document.querySelector('[data-brief-pane="handover"]').click();
    await new Promise(r=>setTimeout(r,50));
    __mbmTa.fill();
    const who = document.getElementById('taMomentWho'); who.value = who.options[1].value;
    document.getElementById('taMomentShowBtn').click();
    await new Promise(r=>setTimeout(r,50));
    const d = document.getElementById('taCardDefer');
    return d.hidden ? '' : d.textContent;
  });
  console.log('   ' + r3);
  check('TA card: set out first', /^Set out first: .+'s design for the test\./.test(r3), true);
  // Ticking off clears it
  const r4 = await p.evaluate(async () => {
    let guard = 0;
    while (document.querySelector('[data-defer-done]') && guard++ < 20) { document.querySelector('[data-defer-done]').click(); await new Promise(r=>setTimeout(r,30)); }
    const it = JSON.parse(localStorage.getItem('mbm_deferred_steps_v1')).items[0];
    return { left: !!document.querySelector('#aaaSinceLastList [data-since-kind="defer"]'), waiting: it.waiting.length, cleared: !!it.cleared, later: it.later.length };
  });
  check('tapping each one done clears it', [r4.left, r4.waiting, r4.cleared], [false, 0, true]);
  // Friday follow-up for leaders
  const fri = await p.evaluate(() => obsFridayText(+JSON.parse(localStorage.getItem('mbm_deferred_steps_v1')).items[0].w));
  check('Friday follow-up has the plain line', /Practical steps that ran out of time:\n· .+ did the design; one had the chance to test\. Everyone has now had the chance to test\./.test(fri), true);
  // R24: the pupil's own line
  await p.clock.setSystemTime(new Date('2026-12-07T09:50:00'));
  const v = await p.evaluate(async () => {
    const wait = ms => new Promise(r=>setTimeout(r,ms));
    const d = document.getElementById('obsDetails'); d.open = true; d.dispatchEvent(new Event('toggle')); await wait(30);
    document.getElementById('bvBox').open = true;
    const sel = document.getElementById('bvPupil'); sel.value = sel.options[1].value; sel.dispatchEvent(new Event('change'));
    const n = +sel.value;
    document.getElementById('bvText').value = 'I can explain the method out loud even when I cannot write it';
    document.getElementById('bvShowBtn').click(); await wait(20);
    const quote = document.getElementById('bvQuote').textContent, shown = !document.getElementById('bvReadBack').hidden;
    const before = __mbmVoiceLine.read().items.length;
    document.getElementById('bvYesBtn').click(); await wait(20);
    const saved = __mbmVoiceLine.read().items.slice(-1)[0];
    // a second one kept out of review
    document.querySelector('[data-bv-how="scribed"]').click();
    document.getElementById('bvText').value = 'my drawing shows more than my sentences';
    document.getElementById('bvShowBtn').click(); await wait(20);
    document.getElementById('bvKeepBtn').click(); await wait(20);
    // pass saves nothing
    document.querySelector('[data-bv-how="pass"]').click();
    const cnt = __mbmVoiceLine.read().items.length;
    document.getElementById('bvShowBtn').click(); await wait(20);
    return { n, quote, shown, before, saved, cntAfterPass: __mbmVoiceLine.read().items.length, cnt, passMsg: document.getElementById('bvStatus').textContent,
      review: __mbmVoiceLine.review(n, '2026-12-01', '2026-12-31'), listed: document.querySelectorAll('#bvList [data-bv-toggle]').length };
  });
  check('pupil sees their exact wording before anything is saved', [v.shown, v.quote, v.before], [true, '"What my book doesn\'t show is I can explain the method out loud even when I cannot write it."', 0]);
  check('they choose: one line in their review, one kept out', [v.saved.review, v.saved.how, v.review.length, /typed it themselves/.test(v.review[0] || ''), v.listed], [true, 'typed', 1, true, 2]);
  check('Pass saves nothing', [v.cntAfterPass, v.cnt, /Nothing saved/.test(v.passMsg)], [2, 2, true]);
  // R26: trial adjustment, looked at again after three attended lessons
  const t1 = await p.evaluate(async () => {
    const wait = ms => new Promise(r=>setTimeout(r,ms));
    document.getElementById('trialBox').open = true; __mbmTrial.fill();
    const sel = document.getElementById('trPupil'); sel.value = sel.options[1].value;
    const n = +sel.value, subj = document.getElementById('trSubj').value;
    document.getElementById('trWhat').value = 'Draw it first, then label';
    document.getElementById('trStartBtn').click(); await wait(20);
    document.getElementById('trWhat').value = 'Reader for long questions';
    document.getElementById('trEstBtn').click(); await wait(20);
    const items = __mbmTrial.read().items;
    return { n, subj, statuses: items.map(x => x.status), due: items.map(__mbmTrial.due) };
  });
  check('trial and established recorded; nothing due yet', [t1.statuses, t1.due], [['trial', 'established'], [false, false]]);
  const t2 = await p.evaluate(async ({ n, subj }) => {
    const t = JSON.parse(localStorage.getItem(KEYS.tally) || '{}');
    [['8', 'Monday', 2, '2026-12-14', 'got', 'WS'], ['8', 'Wednesday', 2, '2026-12-16', 'absent', ''], ['9', 'Monday', 2, '2026-12-21', 'nearly', ''], ['9', 'Tuesday', 3, '2026-12-22', 'got', 'I']]
      .forEach(([w, d, pp, iso, st, sup]) => { t[[w, d, pp, n].join('|')] = { code: 'X', subj, state: st, support: sup, lessonDate: iso, ts: iso + 'T10:00:00Z' }; });
    localStorage.setItem(KEYS.tally, JSON.stringify(t));
    __mbmObs && __mbmObs.read && null;
    const x = __mbmTrial.read().items[0];
    return { due: __mbmTrial.due(x), ev: __mbmTrial.evidence(x), estDue: __mbmTrial.due(__mbmTrial.read().items[1]) };
  }, t1);
  console.log('   ' + t2.ev.join(' | '));
  check('due after three ATTENDED lessons (the absence does not count), with dated evidence', [t2.due, t2.ev.length >= 3, t2.estDue], [true, true, false]);
  const t3 = await p.evaluate(async () => {
    const wait = ms => new Promise(r=>setTimeout(r,ms));
    __mbmTrial.fill(); await wait(10);
    const q = document.querySelector('#trList .tr-q');
    const since = (() => { const s = currentActiveSlot(new Date()).slot; const m = __mbmSinceLast(s, s.path === 'ALL' ? sharedPath : s.path); return m ? m.items.filter(i => i.kind === 'trial').map(i => i.title) : []; })();
    document.querySelector('#trList [data-trial-act="kept"]').click(); await wait(20);
    return { q: q ? q.textContent : '', since, after: __mbmTrial.read().items.map(x => x.status), est: !!document.querySelector('#trList .tr-item') && /established, stays/.test(document.getElementById('trList').textContent) };
  });
  check('"Did this help enough to keep?" in the panel and in Since you last taught', [t3.q, t3.since.length === 1 && /^Did this help enough to keep\? .+: Draw it first, then label$/.test(t3.since[0])], ['Did this help enough to keep?', true]);
  check('Keep it: kept; the established one stays and is never asked', [t3.after, t3.est], [['kept', 'established'], true]);
  // R27: kit clash on tomorrow's prep list
  const k = await p.evaluate(() => {
    const slot = { w: 6, day: 'Tuesday', p: 5, path: 'ALL', subject: 'Community', lesson: 1 };
    const roster = buildRoster();
    let code = ''; try { code = activeLessonCode(slot, sharedPath); } catch (e) {}
    localStorage.setItem('mbm_kit_v1', JSON.stringify({ version: 1, have: { tape: 6 }, need: { [code]: { tape: 8 } } }));
    const nd = { date: new Date(2026, 11, 8), slots: [slot] };
    const box = document.createElement('div'); document.body.append(box);
    const lines = ['Copier list'];
    kcRenderInto(box, nd, roster, lines);
    const warn = [...box.querySelectorAll('[data-kit-clash]')].map(x => x.textContent);
    box.querySelector('[data-kit-not-needed]').click();
    const after = kcModel(nd, roster).clashes.length;
    box.remove();
    localStorage.setItem('mbm_kit_v1', JSON.stringify({ version: 1, have: {}, need: {} }));
    const unset = (() => { const b2 = document.createElement('div'); kcRenderInto(b2, nd, roster, []); return b2.textContent; })();
    return { warn, lines, after, start: kcTime(5), unset };
  });
  console.log('   ' + k.warn.join(' | '));
  check('kit clash line on tomorrow\'s list and copier text', [k.warn.length, /^⚠ Two tape measures short at \d{1,2}:\d{2}\. BUILD and GROW measure first while LAUNCH sketches, then swap\.$/.test(k.warn[0] || ''), /^Kit clash: Two tape measures short/.test(k.lines[1] || '')], [1, true, true]);
  check('"Not needed" clears it', k.after, 0);
  // backup round trip keeps it
  const bk = await p.evaluate(() => ALL_BACKUP_UNDO_KEYS.includes('mbm_deferred_steps_v1'));
  console.log('   sync list has key: ' + bk);
  check('no page errors', errs, []);
  console.log(fails?fails+' FAILED':'ALL PASS'); await b.close(); process.exit(fails?1:0);
})();
