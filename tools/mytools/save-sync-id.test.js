// A result must still be kept when the sync journal is on. The journal gives every result record a stable id
// ("uid") as it is stored; the all-or-nothing save reads back what it wrote, so the id has to be given before the
// write, or the save undoes itself. Checks: a tapped result in seating is kept and carries an id, a new record
// saves, a changed record that arrives with no id keeps the id already stored for it, and Undo still works.
// Fictional data only ("Pupil 1" ...).
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(g).slice(0, 300) + (ok ? '' : ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await b.newPage({ viewport: { width: 1366, height: 768 } }); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:30:00') });
  await p.goto('file://' + TARGET);
  await p.evaluate(() => { localStorage.setItem('mbm_page_tour_done_v1', '1'); localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: { BUILD: ['Pupil 1', 'Pupil 2', 'Pupil 3'], GROW: ['Pupil 4', 'Pupil 5', 'Pupil 6'], LAUNCH: ['Pupil 7', 'Pupil 8'] } })); });
  await p.reload(); await p.waitForTimeout(800);
  const r = await p.evaluate(async () => {
    const w = ms => new Promise(r => setTimeout(r, ms)); const read = () => JSON.parse(localStorage.getItem(KEYS.tally) || '{}');
    const slot = currentActiveSlot(new Date()).slot;
    // 1. the real route: seating, tally overlay, one tap on a desk
    document.getElementById('aaaBriefSeatingBtn').click(); await w(200);
    document.querySelector('[data-seat-overlay="tally"]').click(); await w(100);
    document.getElementById('aaaSeatingSmartFillBtn').click(); await w(200);
    [...document.querySelectorAll('#aaaSeatingGridMount button')].find(x => /No result yet/.test(x.textContent)).click(); await w(100);
    const pick = document.getElementById('aaaSeatTallyPick'); const who = +(pick.querySelector('strong').textContent.match(/\d+/) || [0])[0];
    pick.querySelector('[data-desk-choice="again"]').click(); await w(100);
    const key = [slot.w, slot.day, slot.p, who].join('|'); const rec = read()[key] || null;
    document.getElementById('aaaSeatUndoBtn').click(); await w(100);
    const undone = !(read()[key] || {}).state;
    // 2. the save itself: new record, then the same record changed and arriving with no id
    const m1 = read(); m1['probe|1'] = { state: 'yes' }; const s1 = mbmBatchWrite('probe: new record', [{ key: KEYS.tally, value: m1 }]); const id1 = (read()['probe|1'] || {}).uid;
    const m2 = read(); m2['probe|1'] = { state: 'partly' }; const s2 = mbmBatchWrite('probe: changed, no id', [{ key: KEYS.tally, value: m2 }]); const after2 = read()['probe|1'] || {};
    const m3 = read(); const s3 = mbmBatchWrite('probe: nothing changed', [{ key: KEYS.tally, value: m3 }]);
    delete m3['probe|1']; const s4 = mbmBatchWrite('probe: removed', [{ key: KEYS.tally, value: m3 }]);
    return { kept: !!rec && rec.state, uid: rec && rec.uid, undone, s: [s1.ok, s2.ok, s3.ok, s4.ok], id1, sameId: !!id1 && after2.uid === id1, changed: after2.state, gone: !('probe|1' in read()) };
  });
  check('a result tapped in seating is kept', r.kept, 'again');
  check('it carries a sync id', /^tly-[0-9a-z]+-[0-9a-f]{12}$/.test(r.uid || ''), true);
  check('immediate Undo still removes it', r.undone, true);
  check('new, changed, unchanged and removed records all save', r.s, [true, true, true, true]);
  check('a changed record that arrives with no id keeps the stored one', [/^tly-/.test(r.id1 || ''), r.sameId, r.changed], [true, true, 'partly']);
  check('a removed record is gone', r.gone, true);
  check('no page errors', errs, []);
  await b.close(); console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
