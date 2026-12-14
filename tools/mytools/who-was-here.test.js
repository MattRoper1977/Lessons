// "Who was here": per-pupil room status (In / Late / Left early / Didn't come in / Elsewhere / Out today) and
// work (Done / Part done / Not done) by initials; Didn't come in counts as missed (tally absent), Elsewhere owes
// nothing; unfinished work is flagged at the group's next lesson; evidence in the day pack and sync file as Pupil N.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' -> got ' + JSON.stringify(g) + ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await (await b.newContext({ viewport: { width: 1366, height: 768 } })).newPage(); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-15T08:00:00') });
  await p.goto('file://' + path.resolve(TARGET)); await p.waitForTimeout(600);
  const pair = await p.evaluate(() => {
    const seen = {};
    for (let off = 0; off < 20; off++) {
      const d = new Date(2026, 11, 15 + off, 12);
      for (const sl of schoolSlots(d, times)) {
        if (sl.path === 'ALL') continue;
        const k = sl.path + '|' + sl.subject;
        const at = { y: d.getFullYear(), m: d.getMonth(), d: d.getDate(), t: times.starts[sl.p - 1], p: sl.p };
        if (seen[k] && (seen[k].d !== at.d || seen[k].p !== at.p) && (roster => (roster.groups[sl.path] || []).length >= 3)(buildRoster())) return [seen[k], at];
        if (!seen[k]) seen[k] = at;
      }
    }
    return null;
  });
  check('found two lessons of one subject for one group of 3+', !!pair, true);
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
    document.getElementById('midWhoBtn').click(); await w(30);
    const panel = document.getElementById('midPanel');
    const ns = [...panel.querySelectorAll('[data-who-pupil]')].map(r => +r.dataset.whoPupil);
    const q = (n, sel) => document.querySelector('[data-who-pupil="' + n + '"] ' + sel);
    const ctx = currentActiveSlot(new Date()).slot;
    const tk = n => [ctx.w, ctx.day, ctx.p, n].join('|');
    const tal = n => (JSON.parse(localStorage.getItem('mbm_exit_tally_v1') || '{}')[tk(n)] || {}).state || '';
    const startsIn = q(ns[0], '[data-who-room="in"]').getAttribute('aria-pressed');
    q(ns[0], '[data-who-room="late"]').click(); await w(20);
    q(ns[0], '[data-who-work="part"]').click(); await w(20);
    q(ns[1], '[data-who-work="not"]').click(); await w(20);
    const partTally = tal(ns[0]), notTally = tal(ns[1]);
    q(ns[2], '[data-who-room="notin"]').click(); await w(20);
    const absentAfterNotin = tal(ns[2]);
    const workHidden = !q(ns[2], '[data-who-work]');
    q(ns[2], '[data-who-room="in"]').click(); await w(20);
    const clearedAfterIn = tal(ns[2]);
    q(ns[2], '[data-who-room="notin"]').click(); await w(20);
    q(ns[1], '[data-who-room="elsewhere"]').click(); await w(20);
    const elsewhereTally = tal(ns[1]);
    const elsewhereRoom = Object.values(JSON.parse(localStorage.getItem('mbm_lesson_presence_v1')).lessons)[0].pupils[ns[1]].room;
    q(ns[1], '[data-who-room="in"]').click(); await w(20);
    q(ns[1], '[data-who-out]').click(); await w(40);
    const outLabel = q(ns[1], '[data-who-out]').textContent;
    q(ns[1], '[data-who-out]').click(); await w(40);
    const backLabel = q(ns[1], '[data-who-out]').textContent;
    q(ns[1], '[data-who-work="not"]').click(); await w(20);
    const note = q(ns[0], '[data-who-note]'); note.value = '=came at 11:20'; note.dispatchEvent(new Event('change')); await w(20);
    const rec = Object.values(JSON.parse(localStorage.getItem('mbm_lesson_presence_v1')).lessons)[0];
    return { ns, partTally, notTally, startsIn, absentAfterNotin, workHidden, clearedAfterIn, elsewhereTally, elsewhereRoom, outLabel, backLabel, pupils: rec.pupils, summary: document.getElementById('midWhoSummary').textContent };
  });
  const P = r1.pupils, n = r1.ns;
  check('everyone starts as In', r1.startsIn, 'true');
  check('late + part done saved', [P[n[0]].room, P[n[0]].work], ['late', 'part']);
  check('not done saved', P[n[1]].work, 'not');
  check('part done / not done go into the usual tally as Partly / Not yet', [r1.partTally, r1.notTally], ['nearly', 'again']);
  check('didn\'t come in = missed lesson (tally absent), no work row', [r1.absentAfterNotin, r1.workHidden], ['absent', true]);
  check('back to In undoes the missed mark', r1.clearedAfterIn, '');
  check('elsewhere owes no catch-up (and takes back the Not yet this panel set)', [r1.elsewhereRoom, r1.elsewhereTally], ['elsewhere', '']);
  check('Out today toggles the whole-day mark', [r1.outLabel, r1.backLabel], ['Back in now', 'Out today']);
  check('note saved, cleaned', P[n[0]].note, '=came at 11:20');
  check('summary counts', /1 late · 0 left early · 1 didn’t come in · 0 elsewhere · 0 out today · Work: 0 done, 1 part, 1 not done/.test(r1.summary), true);

  // Done puts back what was there; a stronger mark the teacher made is never lowered or removed.
  const r1b = await p.evaluate(async n0 => {
    const w = ms => new Promise(r => setTimeout(r, ms));
    const q = sel => document.querySelector('[data-who-pupil="' + n0 + '"] ' + sel);
    const ctx = currentActiveSlot(new Date()).slot, eff = ctx.path === 'ALL' ? sharedPath : ctx.path;
    const tal = () => (JSON.parse(localStorage.getItem('mbm_exit_tally_v1') || '{}')[[ctx.w, ctx.day, ctx.p, n0].join('|')] || {}).state || '';
    q('[data-who-work="done"]').click(); await w(20);
    const afterDone = tal();
    setBriefPupilTally(ctx, eff, n0, 'again', undefined, true, false); window.__mbmWhoRedraw?.();
    document.getElementById('midWhoBtn').click(); await w(30); document.getElementById('midWhoBtn').click(); await w(30);
    if (!q('[data-who-work]')) { document.getElementById('midWhoBtn').click(); await w(30); }
    q('[data-who-work="part"]').click(); await w(20);
    const teacherKept = tal();
    q('[data-who-work="done"]').click(); await w(20);
    const teacherKeptAfterDone = tal();
    q('[data-who-work="part"]').click(); await w(20);
    return { afterDone, teacherKept, teacherKeptAfterDone };
  }, n[0]);
  check('Done takes back the Partly this panel set', r1b.afterDone, '');
  check('a teacher\'s Not yet is never lowered by Part done or removed by Done', [r1b.teacherKept, r1b.teacherKeptAfterDone], ['again', 'again']);

  await go(pair[1]);
  const r2 = await p.evaluate(at => {
    aaaRenderNextUpStrip();
    const tr = JSON.parse(localStorage.getItem('mbm_catchup_tracker_v1') || '{}').marks || {};
    const prev = Object.entries(tr).filter(([k, m]) => k.startsWith(at.w + '|' + at.day + '|' + at.p + '|')).map(([, m]) => m.state).sort();
    const plan = window.aaaHooks?.startPlan ? window.aaaHooks.startPlan({ forceAnon: true }) : null;
    return { second: !!document.querySelector('#aaaSinceLastList [data-since-kind="unfinished"]'), prev, planned: !!plan && Array.isArray(plan.rows) };
  }, await p.evaluate(at => { const d = new Date(at.y, at.m, at.d, 12); return { w: schoolWeek(d), day: DAYS[(d.getDay() + 6) % 7], p: at.p }; }, pair[0]));
  check('no second catch-up line at the next lesson (the one Arrival check reads the tally)', r2.second, false);
  // (The test week is in the no-catch-up dates, so Didn't come in leaves no missed mark there, by Matt's rule.)
  check('Not done reaches the tracker the Arrival plan reads (More needed)', r2.prev.includes('more'), true);
  check('Arrival plan runs on it without error', r2.planned, true);

  await go(pair[0]);
  const r3 = await p.evaluate(async n0 => {
    localStorage.setItem('mbm_sync_passthrough_v1', JSON.stringify({ data: { pupilInitials: { [String(n0)]: 'QZ' } } }));
    try { mbmDataVer++; } catch (e) {}
    window.__mbmWho.set(currentActiveSlot(new Date()).slot, (s => s.path === 'ALL' ? sharedPath : s.path)(currentActiveSlot(new Date()).slot), '', n0, { note: 'QZ came at 11:20' });
    const bk = buildFullSafeBackup(buildRoster());
    const keep = { version: 1, lessons: { '2026-01-05|1|BUILD': { path: 'BUILD', subj: 'Science', iso: '2026-01-05', p: 1, pupils: { 1: { room: 'late' } }, updatedAt: '2026-01-05T10:00:00Z' } } };
    localStorage.setItem('mbm_lesson_presence_v1', JSON.stringify(keep));
    window.aaaRestoreSafeBackupObject(JSON.parse(JSON.stringify(bk)), document.createElement('p'));
    const back = JSON.parse(localStorage.getItem('mbm_lesson_presence_v1'));
    // Main's preview mode returns before the status line, so hand the pack to a no-op folder writer instead.
    window.writeArchive = async () => {};
    await saveTodaysPack();
    delete window.writeArchive;
    const txt = new TextDecoder('utf-8').decode(new Uint8Array(await window.aaaLastDayPackFile.arrayBuffer()));
    const st = txt.indexOf('"date","week","day","period","pathway","subject","lesson","pupil","room"');
    const csv = st >= 0 ? txt.slice(st, txt.indexOf('PK', st)) : '';
    return { bk: !!bk.data.presence, inUndo: ALL_BACKUP_UNDO_KEYS.includes('mbm_lesson_presence_v1'), merged: Object.keys(back.lessons).length, file: /Evidence\/attendance_work_2026-\d\d-\d\d\.csv/.test(txt), csv, status: document.getElementById('eodStatus').textContent };
  }, n[0]);
  check('backup/sync file + undo list carry it', [r3.bk, r3.inUndo], [true, true]);
  check('restore merges, keeps this device\'s other lessons', r3.merged, 2);
  check('day pack has the evidence file', r3.file, true);
  check('evidence rows', /"Pupil \d+","Late","Part done","Pupil \d+ came at 11:20"/.test(r3.csv) && /"Didn’t come in"/.test(r3.csv) && /"In","Not done"/.test(r3.csv), true);
  check('no initials in the evidence file', /\bQZ\b/.test(r3.csv), false);
  check('pack status mentions it', /who was here evidence/.test(r3.status), true);
  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
