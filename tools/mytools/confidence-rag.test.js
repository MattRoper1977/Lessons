// Optional end-of-lesson confidence check (red / amber / green) by initials, the action taken on it,
// the reds flagged at the start of that group's next lesson, and the evidence in the day pack and
// the sync/backup file (Pupil N only). Fictional pupils.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' -> got ' + JSON.stringify(g) + ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-15T08:00:00') });
  await p.goto('file://' + path.resolve(TARGET)); await p.waitForTimeout(600);
  // Two lessons of the same subject for the same group, after mock week
  const pair = await p.evaluate(() => {
    const seen = {};
    for (let off = 0; off < 20; off++) {
      const d = new Date(2026, 11, 15 + off, 12);
      for (const sl of schoolSlots(d, times)) {
        if (sl.path === 'ALL') continue;
        const k = sl.path + '|' + sl.subject;
        const at = { y: d.getFullYear(), m: d.getMonth(), d: d.getDate(), t: times.starts[sl.p - 1], p: sl.p, path: sl.path, subj: sl.subject };
        if (seen[k] && (seen[k].d !== at.d || seen[k].p !== at.p)) return [seen[k], at];
        if (!seen[k]) seen[k] = at;
      }
    }
    return null;
  });
  check('found two lessons of one subject for one group', !!pair, true);
  const go = async at => { const [hh, mm] = at.t.split(':').map(Number); await p.clock.setFixedTime(new Date(at.y, at.m, at.d, hh, mm + 2)); await p.reload(); await p.waitForTimeout(700); };
  await go(pair[0]);
  const r1 = await p.evaluate(async () => {
    const w = ms => new Promise(r => setTimeout(r, ms));
    document.querySelectorAll('dialog[open]').forEach(d => d.close());
    document.getElementById('midRagBtn').click(); await w(30);
    const panel = document.getElementById('midPanel');
    const rows = [...panel.querySelectorAll('[data-mid-rag-pupil]')];
    const ns = rows.slice(0, 3).map(r => +r.dataset.midRagPupil);
    rows[0].querySelector('[data-rag="R"]').click(); await w(20);
    document.querySelector('[data-mid-rag-pupil="' + ns[1] + '"] [data-rag="A"]').click(); await w(20);
    document.querySelector('[data-mid-rag-pupil="' + ns[2] + '"] [data-rag="G"]').click(); await w(20);
    const label = document.querySelector('[data-mid-rag-pupil="' + ns[0] + '"] strong').textContent;
    const summary = document.getElementById('midRagSummary').textContent;
    const store = JSON.parse(localStorage.getItem('mbm_confidence_v1'));
    const rec = Object.values(store.lessons)[0];
    return { ns, open: !panel.hidden && panel.dataset.mode === 'rag', rows: rows.length, label, summary, rag: rec.rag, action: rec.action, hasCode: !!rec.subj && !!rec.path && !!rec.iso };
  });
  check('panel opens from the lesson box', r1.open, true);
  check('one row per pupil, shown by tag and number', [r1.rows > 2, /P\d+\)?$/.test(r1.label)], [true, true]);
  check('taps save red, amber, green', r1.rag, { [r1.ns[0]]: 'R', [r1.ns[1]]: 'A', [r1.ns[2]]: 'G' });
  check('summary counts', /^1 red · 1 amber · 1 green/.test(r1.summary), true);
  check('record carries the lesson', r1.hasCode, true);
  // Tapping the same colour again clears it
  const cleared = await p.evaluate(async n => {
    document.querySelector('[data-mid-rag-pupil="' + n + '"] [data-rag="G"]').click(); await new Promise(r => setTimeout(r, 20));
    const v = Object.values(JSON.parse(localStorage.getItem('mbm_confidence_v1')).lessons)[0].rag[n];
    document.querySelector('[data-mid-rag-pupil="' + n + '"] [data-rag="G"]').click(); await new Promise(r => setTimeout(r, 20));
    return v === undefined;
  }, r1.ns[2]);
  check('second tap clears', cleared, true);

  // Next lesson of that subject: the red is flagged with a way to record the action
  await go(pair[1]);
  const r2 = await p.evaluate(async () => {
    aaaRenderNextUpStrip();
    const li = document.querySelector('#aaaSinceLastList [data-since-kind="rag"]');
    const t = li ? li.textContent : '';
    const chips = li ? li.querySelectorAll('[data-rag-action]').length : 0;
    li.querySelector('[data-rag-action="Recap at next Arrival"]').click();
    await new Promise(r => setTimeout(r, 30));
    const li2 = document.querySelector('#aaaSinceLastList [data-since-kind="rag"]');
    const rec = Object.values(JSON.parse(localStorage.getItem('mbm_confidence_v1')).lessons)[0];
    return { t, chips, after: li2 ? li2.textContent : '', action: rec.action, actionAt: !!rec.actionAt };
  });
  check('reds flagged at the next lesson', /Felt red last lesson:/.test(r2.t) && /1 amber too/.test(r2.t) && /No action recorded yet/.test(r2.t), true);
  check('action chips offered', r2.chips >= 4, true);
  check('chip records the action on last lesson', [r2.action, r2.actionAt], ['Recap at next Arrival', true]);
  check('flag then shows the action taken', /Action taken: Recap at next Arrival\./.test(r2.after), true);

  // Free-text action from the panel, then the sync/backup file and the day pack
  const r3 = await p.evaluate(async () => {
    const w = ms => new Promise(r => setTimeout(r, ms));
    document.getElementById('midRagBtn').click(); await w(20);
    if (document.getElementById('midPanel').dataset.mode !== 'rag') { document.getElementById('midRagBtn').click(); await w(20); }
    const rows = [...document.querySelectorAll('[data-mid-rag-pupil]')];
    rows[0].querySelector('[data-rag="R"]').click(); await w(20);
    const inp = document.getElementById('midRagAction'); inp.value = '=Paired them with a partner'; 
    document.getElementById('midRagSaveAction').click(); await w(20);
    const store = JSON.parse(localStorage.getItem('mbm_confidence_v1'));
    const bk = buildFullSafeBackup(buildRoster());
    const inUndo = typeof ALL_BACKUP_UNDO_KEYS !== 'undefined' && ALL_BACKUP_UNDO_KEYS.includes('mbm_confidence_v1');
    const bkLessons = bk.data.confidence ? Object.keys(bk.data.confidence.lessons).length : 0;
    // restore onto a cleared store
    localStorage.removeItem('mbm_confidence_v1');
    window.aaaRestoreSafeBackupObject(JSON.parse(JSON.stringify(bk)), document.createElement('p'));
    const back = JSON.parse(localStorage.getItem('mbm_confidence_v1') || 'null');
    window.aaaSkipPackDownload = true;
    await saveTodaysPack();
    const zip = window.aaaLastDayPackFile;
    const txt = zip ? new TextDecoder('latin1').decode(new Uint8Array(await zip.arrayBuffer())) : '';
    const m = txt.match(/Evidence\/confidence_check_2026-\d\d-\d\d\.csv/);
    const csvStart = txt.indexOf('"date","week","day","period","pathway","subject","lesson","pupil","confidence"');
    const csv = csvStart >= 0 ? txt.slice(csvStart, csvStart + 1500) : '';
    return { lessons: Object.keys(store.lessons).length, inUndo, bkLessons, restored: back ? Object.keys(back.lessons).length : 0, file: !!m, csv, status: document.getElementById('eodStatus')?.textContent || '' };
  });
  check('two lessons stored', r3.lessons, 2);
  check('backup/undo list carries the key', r3.inUndo, true);
  check('backup and sync file carry the records', r3.bkLessons, 2);
  check('restore brings them back', r3.restored, 2);
  check('day pack has the evidence file', r3.file, true);
  check('evidence rows use Pupil N, colour and action', /"Pupil \d+","Red","'=Paired them with a partner"/.test(r3.csv) && /"Recap at next Arrival"/.test(r3.csv), true);
  check('no initials in the evidence file', /"[A-Z]{2}"/.test(r3.csv.replace(/"(BUILD|GROW|LAUNCH|RE|DT|ICT|Red)"/g, '')), false);
  check('pack status mentions it', /confidence check evidence/.test(r3.status), true);
  check('no page errors', errs, []);
  await b.close();
  process.exit(fails ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
