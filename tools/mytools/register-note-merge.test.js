// A register note edited differently on two devices must not stop sync. The newer edit wins; a same-time tie keeps
// this device's note. Before this, any two different notes for one pupil and day paused sync with no way to clear it.
// Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' -> got ' + JSON.stringify(g) + ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const mk = async () => {
    const p = await b.newPage({ viewport: { width: 1366, height: 768 } }); p.on('pageerror', e => errs.push(e.message));
    await p.clock.install({ time: new Date('2026-12-16T10:05:00') });
    await p.goto('file://' + TARGET); await p.evaluate(() => localStorage.setItem('mbm_page_tour_done_v1', '1'));
    await p.reload(); await p.waitForTimeout(800); return p;
  };
  const A = await mk(), B = await mk();
  const setReg = (p, note, ts) => p.evaluate(([note, ts]) => {
    const v = JSON.parse(localStorage.getItem('mbm_reg_attendance_v1') || '{"version":1,"cfg":{},"days":{}}'); v.days = v.days || {};
    v.days['2026-12-16'] = { '1': { am: '/', note, updatedAt: ts, periods: { '1': '/' } } };
    localStorage.setItem('mbm_reg_attendance_v1', JSON.stringify(v));
  }, [note, ts]);
  const note = p => p.evaluate(() => JSON.parse(localStorage.getItem('mbm_reg_attendance_v1')).days['2026-12-16']['1'].note);
  const imp = (p, t) => p.evaluate(t => window.__mbmApkBridge.importLiveJson(t), t);

  await setReg(A, 'late bus', '2026-12-16T09:00:00Z');
  const fromA = await A.evaluate(() => window.__mbmApkBridge.exportLiveJson());
  await setReg(B, 'dentist at 11', '2026-12-16T09:30:00Z');
  check('a newer local note: sync goes ahead', await imp(B, fromA), true);
  check('a newer local note is kept', await note(B), 'dentist at 11');
  check('sync still goes ahead the second time', await imp(B, fromA), true);

  await setReg(A, 'left early', '2026-12-16T09:45:00Z');
  const newer = await A.evaluate(() => window.__mbmApkBridge.exportLiveJson());
  check('a newer incoming note: sync goes ahead', await imp(B, newer), true);
  check('a newer incoming note wins', await note(B), 'left early');

  await setReg(A, 'tie one', '2026-12-16T09:50:00Z');
  const tie = await A.evaluate(() => window.__mbmApkBridge.exportLiveJson());
  await setReg(B, 'tie two', '2026-12-16T09:50:00Z');
  check('two notes at the same time: sync goes ahead', await imp(B, tie), true);
  check("two notes at the same time: this device's note is kept", await note(B), 'tie two');
  check('importing the same file again still goes ahead and changes nothing', [await imp(B, tie), await note(B)], [true, 'tie two']);

  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
