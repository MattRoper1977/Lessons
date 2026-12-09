// A device that knows pupils by initials only (from a sync file, no full names typed there) must still
// turn those initials into "Pupil N" in every public export, while the sync file keeps the initials
// themselves so the next device can show them. Fictional initials.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' -> got ' + JSON.stringify(g) + ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await (await b.newContext()).newPage(); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-15T10:00:00') });
  await p.addInitScript(() => {
    if (!localStorage.getItem('mbm_sync_passthrough_v1')) localStorage.setItem('mbm_sync_passthrough_v1', JSON.stringify({ data: { pupilInitials: { '3': 'QZ', '4': 'XQ' } } }));
  });
  await p.goto('file://' + path.resolve(TARGET)); await p.waitForTimeout(600);
  const r = await p.evaluate(() => {
    const roster = buildRoster();
    const sentence = redactPublic('Check in with QZ, then XQ’s book. qz stays lower case.', roster);
    const priv = redactPrivateInitials('QZ did well', roster);
    const tallies = { ['1|Tuesday|1|3']: { state: 'got', path: 'BUILD', subj: 'Science', note: 'QZ explained it to XQ' } };
    const csv = buildLessonTallyCSV({ w: 1, d: 'Tuesday', p: 1, path: 'BUILD', subj: 'Science', code: 'X', date: '2026-12-15' }, tallies, roster);
    const bk = buildFullSafeBackup(roster);
    return { ini: [roster.initialsByNum[3], roster.initialsByNum[4]], sentence, priv, csv, keepIni: bk.data.profilePublic.pupils[3]?.initials || '' };
  });
  check('initials-only roster loaded', r.ini, ['QZ', 'XQ']);
  check('initials inside a sentence become Pupil N', r.sentence, 'Check in with Pupil 3, then Pupil 4’s book. qz stays lower case.');
  check('private (on-screen) view keeps initials', r.priv, 'QZ did well');
  check('tally CSV note has no initials', [/QZ|XQ/.test(r.csv), /Pupil 3 explained it to Pupil 4/.test(r.csv)], [false, true]);
  check('sync file still carries the initials themselves', r.keepIni, 'QZ');
  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
