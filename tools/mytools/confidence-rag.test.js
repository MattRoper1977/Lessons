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
  const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message)); const warns = []; p.on('console', m => { if (/Teaching day unavailable/.test(m.text())) warns.push(m.text()); });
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
  // The last week of term is off-timetable by default (no last-lesson flags there); mark both slots as the usual lesson.
  await p.evaluate(pr => {
    const st = JSON.parse(localStorage.getItem('mbm_slot_overrides_v1') || '{}'), tc = termCfg.termCode || 'A2';
    pr.forEach(at => { const d = new Date(at.y, at.m, at.d, 12); st[tc + '|W' + schoolWeek(d) + '|' + DAYS[(d.getDay() + 6) % 7] + '|P' + at.p] = { mode: 'normal', note: '', updatedAt: new Date().toISOString() }; });
    localStorage.setItem('mbm_slot_overrides_v1', JSON.stringify(st));
  }, pair);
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
  // In the last week of term both test slots plan the same lesson code; give the first one its own code so the
  // next lesson is a new lesson, not a re-run (the re-run case is checked separately below).
  await p.evaluate(() => { const st = JSON.parse(localStorage.getItem('mbm_confidence_v1')); Object.values(st.lessons)[0].code = 'TEST_EARLIER_LESSON'; localStorage.setItem('mbm_confidence_v1', JSON.stringify(st)); });

  // Next lesson of that subject: the red is flagged with a way to record the action
  await go(pair[1]);
  // Same rule as the one Arrival check: nothing for a pupil out of the room now, nothing when the lesson runs again.
  const rule = await p.evaluate(n => {
    const sl = currentActiveSlot(new Date()).slot, eff = sl.path === 'ALL' ? sharedPath : sl.path;
    const has = () => { aaaRenderNextUpStrip(); return !!document.querySelector('#aaaSinceLastList [data-since-kind="rag"]'); };
    const shown = has();
    setBriefPupilTally(sl, eff, n, 'absent', undefined, true, false);
    const absentHidden = !has();
    setBriefPupilTally(sl, eff, n, '', undefined, true, false);
    const real = window.c1SlotTaughtInfo, prevCode = window.__mbmRag.prevFor(sl, eff).rec.code;
    window.c1SlotTaughtInfo = (...a) => ({ ...real(...a), taughtCode: prevCode });
    const rerunHidden = !has();
    window.c1SlotTaughtInfo = real;
    return { shown, absentHidden, rerunHidden, back: has() };
  }, r1.ns[0]);
  check('red shows at the previous matching lesson', rule.shown, true);
  check('no red flag for a pupil not in the room now', rule.absentHidden, true);
  check('no red flag when this lesson runs the same lesson again', rule.rerunHidden, true);
  check('flag back once those clear', rule.back, true);
  const offTT = await p.evaluate(() => {
    const real = window.mbmOffTimetableSlot;
    window.mbmOffTimetableSlot = () => true; aaaRenderNextUpStrip();
    const hidden = !document.querySelector('#aaaSinceLastList [data-since-kind="rag"]');
    window.mbmOffTimetableSlot = real; aaaRenderNextUpStrip();
    return hidden;
  });
  check('no red flag in an off-timetable slot (it waits for the usual lesson)', offTT, true);
  // Teaching day desk (the default Workload mode): the Confidence check button and the red line are on the desk itself.
  // The test dates fall in the last week of term, which the desk treats as a special timetable (no routine
  // catch-up). Treat them as a usual week here, then redraw the desk with its own Lesson tab.
  await p.evaluate(async () => {
    window.isMockWeekNoCatchupDate = () => false;
    const tab = [...document.querySelectorAll('#teachingDay button')].find(b => b.textContent === 'Lesson'); if (tab) tab.click();
    await new Promise(r => setTimeout(r, 60));
  });
  const desk = await p.evaluate(() => {
    const vis = e => !!e && !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
    const td = document.getElementById('teachingDay');
    const btn = td && [...td.querySelectorAll('button')].find(b => b.textContent === 'Confidence check');
    const flag = td && td.querySelector('[data-rag-flag]');
    return { simple: document.documentElement.classList.contains('td-simple'), deskVis: vis(td), btnVis: vis(btn), flagVis: vis(flag), flagText: flag ? flag.textContent : '',
      chips: flag ? [...flag.querySelectorAll('button')].filter(b => window.__mbmRag.actions().includes(b.textContent)).length : 0, fullBtnVis: vis(document.getElementById('midRagBtn')) };
  });
  check('default view is the Workload desk (Full view controls hidden)', [desk.simple, desk.deskVis, desk.fullBtnVis], [true, true, false]);
  check('desk shows a Confidence check button', desk.btnVis, true);
  check('desk shows the red line with action chips', desk.flagVis && /Felt red at the end of last lesson \(.+ P\d\) · P\d/.test(desk.flagText) && desk.chips >= 4, true);
  const deskOpen = await p.evaluate(async () => {
    const td = document.getElementById('teachingDay');
    [...td.querySelectorAll('button')].find(b => b.textContent === 'Confidence check').click();
    await new Promise(r => setTimeout(r, 60));
    const panel = document.getElementById('midPanel');
    return { mode: panel.dataset.mode, shown: !panel.hidden && !!(panel.offsetWidth || panel.offsetHeight), rows: panel.querySelectorAll('[data-mid-rag-pupil]').length };
  });
  check('desk button opens the same confidence check', [deskOpen.mode, deskOpen.shown, deskOpen.rows > 0], ['rag', true, true]);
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
  check('reds flagged at the next lesson', /Felt red at the end of last lesson \(.+ P\d\): /.test(r2.t) && /1 amber too/.test(r2.t) && /No action recorded yet/.test(r2.t), true);
  check('action chips offered', r2.chips >= 4, true);
  check('chip records the action on last lesson', [r2.action, r2.actionAt], ['Recap at next Arrival', true]);
  check('flag then shows the action taken', /Action taken: Recap at next Arrival\./.test(r2.after), true);
  // Desk again: an action already saved, a chip pressed on the desk, and the privacy shield. The desk must keep
  // its Lesson view (its own script scope: a name from the main script would throw and blank the desk).
  await p.reload(); await p.waitForTimeout(700);
  const deskAfter = await p.evaluate(async () => {
    window.isMockWeekNoCatchupDate = () => false;
    const w = ms => new Promise(r => setTimeout(r, ms));
    const td = () => document.getElementById('teachingDay');
    const flagText = () => td().querySelector('[data-rag-flag]')?.textContent || '';
    const broken = () => /Full view is available/.test(td().textContent);
    const tab = () => [...td().querySelectorAll('button')].find(b => b.textContent === 'Lesson');
    window.mbmTeaching.refresh(); await w(250); tab()?.click(); await w(80);
    const saved = { text: flagText(), broken: broken() };
    const sl = currentActiveSlot(new Date()).slot, eff = sl.path === 'ALL' ? sharedPath : sl.path, f = window.__mbmRag.flagFor(sl, eff);
    window.__mbmRag.setAction(f.prev.id, '', f.rec); window.mbmTeaching.refresh(); await w(250); tab()?.click(); await w(80);
    const chip = [...td().querySelectorAll('[data-rag-flag] button')].find(b => b.textContent === 'One-to-one check-in');
    chip?.click(); await w(120);
    const pressed = { had: !!chip, text: flagText(), broken: broken(), lesson: !!tab(), stored: window.__mbmRag.read().lessons[f.prev.id].action };
    window.__mbmRag.setAction(f.prev.id, 'Paired them with a partner', f.rec);
    document.documentElement.dataset.privacyShield = 'on'; await w(120);
    window.mbmTeaching.refresh(); await w(250);
    document.documentElement.dataset.privacyShield = 'off'; await w(120); tab()?.click(); await w(80);
    const shieldBack = { text: flagText(), broken: broken() };
    window.__mbmRag.setAction(f.prev.id, 'Recap at next Arrival', f.rec);
    return { saved, pressed, shieldBack };
  });
  check('desk shows an action saved before it drew', [deskAfter.saved.broken, /Action taken · Recap at next Arrival/.test(deskAfter.saved.text)], [false, true]);
  check('desk chip saves and the desk keeps its Lesson view', [deskAfter.pressed.had, deskAfter.pressed.broken, deskAfter.pressed.lesson, /Action taken · One-to-one check-in/.test(deskAfter.pressed.text), deskAfter.pressed.stored], [true, false, true, true, 'One-to-one check-in']);
  check('desk survives the privacy shield with a typed action', [deskAfter.shieldBack.broken, /Action taken · Paired them with a partner/.test(deskAfter.shieldBack.text)], [false, true]);
  check('no "Teaching day unavailable" warning logged', warns, []);
  // Full view still has both, visible.
  await p.evaluate(() => localStorage.setItem('mbm_workload_mode_v1', 'false')); await p.reload(); await p.waitForTimeout(700);
  const full = await p.evaluate(() => {
    const vis = e => !!e && !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
    aaaRenderNextUpStrip();
    return { btn: vis(document.getElementById('midRagBtn')), item: vis(document.querySelector('#aaaSinceLastList [data-since-kind="rag"]')) };
  });
  check('Full view: Confidence check button and red line visible', [full.btn, full.item], [true, true]);
  await p.evaluate(() => localStorage.removeItem('mbm_workload_mode_v1')); await p.reload(); await p.waitForTimeout(700);

  const shield = await p.evaluate(async () => {
    const w = ms => new Promise(r => setTimeout(r, ms));
    localStorage.setItem('mbm_sync_passthrough_v1', JSON.stringify({ data: { pupilInitials: { '1': 'QZ', '2': 'QY', '3': 'QX', '4': 'QW', '5': 'QV', '6': 'QU', '7': 'QT', '8': 'QS', '9': 'QR', '10': 'QQ', '11': 'QP', '12': 'QO' } } }));
    try { mbmDataVer++; } catch (e) {}
    const panel = document.getElementById('midPanel');
    if (panel.dataset.mode !== 'rag' || panel.hidden) { document.getElementById('midRagBtn').click(); await w(20); }
    const before = [...panel.querySelectorAll('[data-mid-rag-pupil] strong')].map(x => x.textContent).join(' ');
    document.documentElement.dataset.privacyShield = 'on'; await w(50);
    const after = [...panel.querySelectorAll('[data-mid-rag-pupil] strong')].map(x => x.textContent).join(' ');
    delete document.documentElement.dataset.privacyShield; await w(50);
    localStorage.removeItem('mbm_sync_passthrough_v1'); try { mbmDataVer++; } catch (e) {}
    return { hadInitials: /\bQ[A-Z]\b/.test(before), shieldInitials: /\bQ[A-Z]\b/.test(after) };
  });
  check('panel shows initials, then numbers once the shield is on', [shield.hadInitials, shield.shieldInitials], [true, false]);
  // Free-text action from the panel, then the sync/backup file and the day pack
  const r3 = await p.evaluate(async () => {
    const w = ms => new Promise(r => setTimeout(r, ms));
    document.getElementById('midRagBtn').click(); await w(20);
    if (document.getElementById('midPanel').dataset.mode !== 'rag') { document.getElementById('midRagBtn').click(); await w(20); }
    const rows = [...document.querySelectorAll('[data-mid-rag-pupil]')];
    rows[0].querySelector('[data-rag="R"]').click(); await w(20);
    localStorage.setItem('mbm_sync_passthrough_v1', JSON.stringify({ data: { pupilInitials: { [String(+rows[0].dataset.midRagPupil)]: 'QZ' } } }));
    if (typeof mbmDataVer !== 'undefined') { try { mbmDataVer++; } catch (e) {} }
    const inp = document.getElementById('midRagAction'); inp.value = '\t=Paired them with a partner, QZ chose the partner';
    document.getElementById('midRagSaveAction').click(); await w(20);
    const store = JSON.parse(localStorage.getItem('mbm_confidence_v1'));
    // an action with no colours, in a lesson of its own
    const s0 = currentActiveSlot(new Date()).slot; const eff0 = s0.path === 'ALL' ? sharedPath : s0.path;
    const otherP = s0.p === 1 ? 2 : 1;
    __mbmRag.setAction(__mbmRag.id({ ...s0, p: otherP }, eff0), 'One-to-one check-in', { term: 'A2', w: s0.w, day: s0.day, p: otherP, path: eff0, subj: s0.subject, code: '', iso: dateISO(lessonDate(s0.w, s0.day)), rag: {} });
    const bk = buildFullSafeBackup(buildRoster());
    const inUndo = typeof ALL_BACKUP_UNDO_KEYS !== 'undefined' && ALL_BACKUP_UNDO_KEYS.includes('mbm_confidence_v1');
    const bkLessons = bk.data.confidence ? Object.keys(bk.data.confidence.lessons).length : 0;
    // restore onto a cleared store
    // restore keeps this device's other lessons and never wipes on an unreadable file
    const keepOnly = { version: 1, lessons: { '2026-01-05|1|BUILD': { path: 'BUILD', subj: 'Science', iso: '2026-01-05', p: 1, rag: { 1: 'G' }, updatedAt: '2026-01-05T10:00:00Z' } } };
    localStorage.setItem('mbm_confidence_v1', JSON.stringify(keepOnly));
    window.aaaRestoreSafeBackupObject(JSON.parse(JSON.stringify(bk)), document.createElement('p'));
    const back = JSON.parse(localStorage.getItem('mbm_confidence_v1') || 'null');
    const keptLocal = !!back.lessons['2026-01-05|1|BUILD'];
    const bad = JSON.parse(JSON.stringify(bk)); bad.data.confidence = { version: 1, lessons: { x: 'nonsense' } };
    window.aaaRestoreSafeBackupObject(bad, document.createElement('p'));
    const afterBad = Object.keys(JSON.parse(localStorage.getItem('mbm_confidence_v1')).lessons).length;
    // Main's preview mode returns before the status line, so hand the pack to a no-op folder writer instead.
    window.writeArchive = async () => {};
    await saveTodaysPack();
    delete window.writeArchive;
    const zip = window.aaaLastDayPackFile;
    const txt = zip ? new TextDecoder('latin1').decode(new Uint8Array(await zip.arrayBuffer())) : '';
    const m = txt.match(/Evidence\/confidence_check_2026-\d\d-\d\d\.csv/);
    const csvStart = txt.indexOf('"date","week","day","period","pathway","subject","lesson","pupil","confidence"');
    const csvEnd = txt.indexOf('PK', csvStart); const csv = csvStart >= 0 ? txt.slice(csvStart, csvEnd > 0 ? csvEnd : undefined) : '';
    return { lessons: Object.keys(store.lessons).length, inUndo, bkLessons, restored: back ? Object.keys(back.lessons).length : 0, keptLocal, afterBad, file: !!m, csv, status: document.getElementById('eodStatus')?.textContent || '' };
  });
  check('two lessons stored', r3.lessons, 2);
  check('backup/undo list carries the key', r3.inUndo, true);
  check('backup and sync file carry the records', r3.bkLessons, 3);
  check('restore merges in and keeps this device\'s other lessons', [r3.restored, r3.keptLocal], [4, true]);
  check('an unreadable confidence section changes nothing', r3.afterBad, 4);
  check('day pack has the evidence file', r3.file, true);
  check('evidence rows use Pupil N, colour and action', /"Pupil \d+","Red","'=Paired them with a partner, Pupil \d+ chose the partner"/.test(r3.csv) && /"Recap at next Arrival"/.test(r3.csv), true);
  check('no initials in the evidence file, even inside a sentence', /\bQZ\b/.test(r3.csv), false);
  check('an action with no colours still has a row', /"","none given","One-to-one check-in"/.test(r3.csv), true);
  check('pack status mentions it', /confidence check evidence/.test(r3.status), true);
  check('no page errors', errs, []);
  await b.close();
  process.exit(fails ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
