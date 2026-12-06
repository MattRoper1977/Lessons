// Same direct result choices in Quick Capture and the seating plan, with Undo,
// and Quick Capture never says "Everyone got it" while pupils have no result.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails=0; const check=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(!ok)fails++; console.log((ok?'PASS ':'FAIL ')+n+' -> '+JSON.stringify(g).slice(0,300)+(ok?'':' want '+JSON.stringify(w)));};
(async () => {
  const b = await chromium.launch(); const errs=[];
  // Quick Capture: 1 got, 3 blank
  const q = await b.newPage(); q.on('pageerror', e=>errs.push('qc '+e.message));
  await q.goto('file://' + path.resolve(__dirname, '../../kits/class_tools/Quick_capture.html')); await q.waitForTimeout(500);
  const qr = await q.evaluate(async () => {
    document.querySelectorAll('dialog[open]').forEach(d=>d.close());
    const w = ms => new Promise(r=>setTimeout(r,ms));
    document.querySelector('.pupil-row .cycle').click(); await w(50);
    const dlg = document.getElementById('choiceDialog').open;
    const choices = [...document.querySelectorAll('#directChoices button')].map(b=>b.textContent);
    document.querySelector('#directChoices button').click(); await w(50);
    document.getElementById('finishLesson').click(); await w(50);
    return { t1: document.getElementById('catchupTags').textContent, dlg, choices, rows: document.querySelectorAll('.pupil-row').length };
  });
  check('QC finish with blanks never says everyone got it', [/Everyone got it/.test(qr.t1), /^Still to check: .*\(no result yet/.test(qr.t1)], [false, true]);
  check('QC tap opens direct choices', [qr.dlg, qr.choices.slice(0,4)], [true, ['✓ Got it','~ Partly','× Not yet','A Absent']]);
  // My tools seating
  const p = await b.newPage({viewport:{width:1366,height:768}}); p.on('pageerror', e=>errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:30:00') });
  await p.goto('file://' + path.resolve(TARGET));
  await p.evaluate(() => { localStorage.setItem('mbm_page_tour_done_v1','1'); localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({pupils:{BUILD:['Pupil 1','Pupil 2','Pupil 3'],GROW:['Pupil 4','Pupil 5','Pupil 6'],LAUNCH:['Pupil 7','Pupil 8']}})); });
  await p.reload(); await p.waitForTimeout(800);
  const r = await p.evaluate(async () => {
    const slot = currentActiveSlot(new Date()).slot; const n = (buildRoster().groups[slot.path]||[])[0];
    aaaHooks && 0;
    document.getElementById('aaaBriefSeatingBtn').click();
    await new Promise(r=>setTimeout(r,200));
    document.querySelector('[data-seat-overlay="tally"]').click();
    await new Promise(r=>setTimeout(r,100));
    const hasDesk = [...document.querySelectorAll('#aaaSeatingGridMount button')].length;
    // place pupil if plan empty: use smart fill
    document.getElementById('aaaSeatingSmartFillBtn').click(); await new Promise(r=>setTimeout(r,200));
    const desk = [...document.querySelectorAll('#aaaSeatingGridMount button')].find(b => /No result yet/.test(b.textContent));
    desk.click(); await new Promise(r=>setTimeout(r,100));
    const pick = document.getElementById('aaaSeatTallyPick');
    const labels = [...pick.querySelectorAll('button')].map(b=>b.textContent);
    const who = +(pick.querySelector('strong').textContent.match(/\d+/)||[0])[0];
    pick.querySelector('[data-desk-choice="again"]').click(); await new Promise(r=>setTimeout(r,100));
    const key = [slot.w, slot.day, slot.p, who].join('|');
    const rec = JSON.parse(localStorage.getItem(KEYS.tally))[key];
    const uid1 = rec && rec.uid;
    const tr = JSON.parse(localStorage.getItem(KEYS.tracker));
    const owed = Object.values(tr.marks||{}).some(m => m && m.reason === 'again');
    document.getElementById('aaaSeatUndoBtn').click(); await new Promise(r=>setTimeout(r,100));
    const after = (JSON.parse(localStorage.getItem(KEYS.tally))||{})[key];
    // after the Undo: a changed record that arrives with no id keeps the id already stored for it
    const m1 = JSON.parse(localStorage.getItem(KEYS.tally) || '{}'); m1['probe|1'] = { state: 'yes' };
    const s1 = mbmBatchWrite('probe: new record', [{ key: KEYS.tally, value: m1 }]); const id1 = (JSON.parse(localStorage.getItem(KEYS.tally))['probe|1'] || {}).uid;
    const m2 = JSON.parse(localStorage.getItem(KEYS.tally)); m2['probe|1'] = { state: 'partly' };
    const s2 = mbmBatchWrite('probe: changed, no id', [{ key: KEYS.tally, value: m2 }]); const id2 = (JSON.parse(localStorage.getItem(KEYS.tally))['probe|1'] || {}).uid;
    const m3 = JSON.parse(localStorage.getItem(KEYS.tally)); delete m3['probe|1']; mbmBatchWrite('probe: removed', [{ key: KEYS.tally, value: m3 }]);
    const resaveOk = s1.ok && s2.ok, uid2 = id1 && id1 === id2 ? uid1 : null;
    return { uid1, uid2, resaveOk, probeId: id1, labels, state: rec && rec.state, support: rec && rec.support || '', path: !!(rec && rec.path), owed, undone: !after || !after.state };
  });
  check('seating offers the same direct choices', r.labels, ['✓ Got it','✓ Got it with support','◐ Partly','↻ Not yet','A Absent','○ Clear','Cancel']);
  check('Not yet in one tap, nothing auto-added', [r.state, r.support, r.path], ['again', '', true]);
  check('seating Not yet opens the catch-up row like Room brief', r.owed, true);
  check('the saved result carries a sync id, and a later save keeps the same one', [/^tly-/.test(r.uid1 || ''), /^tly-/.test(r.probeId || ''), r.resaveOk, r.uid2 === r.uid1], [true, true, true, true]);
  check('immediate Undo removes it', r.undone, true);
  check('no page errors', errs, []);
  console.log(fails?fails+' FAILED':'ALL PASS'); await b.close(); process.exit(fails?1:0);
})();
