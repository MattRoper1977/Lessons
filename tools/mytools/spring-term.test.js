// Starting a new term. Week numbers start again each term, so autumn marks must not show up as spring ones.
// "Start Spring 1" saves a backup, files every week-numbered entry under Autumn 2 (nothing deleted), and opens the
// spring timetable: Thursday Period 6, carried autumn lessons first in subjects taught more than once a week, spring Start here lines, and
// the order agreed for LAUNCH RSE, which two teachers share between two weekly slots. "Open Autumn 2 again"
// puts everything back exactly. The autumn term itself is unchanged. The built-in board never asks pupils to choose a level,
// and a spring lesson never shows an autumn lesson's steps. Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + String(JSON.stringify(got)).slice(0, 260)); };
const NAMES = { 1: 'Aria Fenwick', 2: 'Bodhi Castellan', 3: 'Cleo Marchetti', 4: 'Dara Oyelaran', 5: 'Ezra Lindqvist', 6: 'Freya Nakamura', 7: 'Gus Thornbury', 8: 'Hana Vasquez', 9: 'Idris Calloway', 10: 'Juno Pemberton', 11: 'Kit Abernathy', 12: 'Luca Montrose' };
const TALLY = {};
[1, 4, 7, 9, 12].forEach(n => { TALLY['5|Tuesday|1|' + n] = { state: 'absent', path: 'BUILD', subj: 'Creative Arts', code: 'ART_BUILD_A2_W04_P2', lessonDate: '2026-12-01', termCode: 'A2', ts: '2026-12-01T10:05:00.000Z' }; });
TALLY['1|Tuesday|2|2'] = { state: 'got', support: 'I', path: 'LAUNCH', subj: 'Humanities' }; // an old record with no term or date on it
const OTHER = { mbm_iedp_targets_v1: { 1: { t: 'kept' } }, mbm_subject_queue_v1: { v: 1, slots: { '2026-12-03|1|LAUNCH|DT': { iso: '2026-12-03', p: 1, path: 'LAUNCH', subj: 'DT', code: 'DT_LAUNCH_A2_W05', verdict: 'moved', src: 'manual' } } } };
async function page(b, when){
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 }, acceptDownloads: true });
  const p = await ctx.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message));
  await p.clock.install({ time: new Date(when) });
  await p.goto('file://' + TARGET);
  return p;
}
const seed = async p => { await p.evaluate(([names, tally, other]) => {
  localStorage.clear(); sessionStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1');
  localStorage.setItem('mbm_pupil_key_v1', JSON.stringify(names)); localStorage.setItem('mbm_exit_tally_v1', JSON.stringify(tally));
  Object.keys(other).forEach(k => localStorage.setItem(k, JSON.stringify(other[k])));
}, [NAMES, TALLY, OTHER]); await p.reload(); await p.clock.runFor(3000); };
const prompt = p => p.evaluate(() => { const x = document.getElementById('mbmDayPrompt'); return x.hidden ? '' : x.innerText.replace(/\s+/g, ' ').trim(); });
const dayCodes = p => p.evaluate(() => schoolSlots(new Date(), times).map(s => { const path = s.path === 'ALL' ? sharedPath : s.path; return 'P' + s.p + ' ' + s.path + ' ' + s.subject + ' ' + lessonCode(s.w, path, s.subject, s.lesson); }));
(async () => {
  const b = await chromium.launch();
  // Autumn is unchanged.
  let p = await page(b, '2026-12-17T09:35:00'); await seed(p);
  const a2 = await p.evaluate(() => ({ thu: TT.Thursday.length, voc: !!QQ['LAUNCH|Vocational'], sci: QQ['BUILD|Science'].join(','), term: termCfg.termCode, slots: schoolSlots(new Date(), times).length, box: (document.getElementById('mbmTermBox') || {}).innerText || '' }));
  check('in autumn Thursday still has five lessons and the lists are the autumn ones', a2.thu === 5 && !a2.voc && a2.slots === 5 && a2.term === 'A2' && !/S1/.test(a2.sci), a2);
  const a2rse = await p.evaluate(() => [QQ['LAUNCH|RSE'].join(), c1PlainTitle('RSE_LAUNCH_A2_W06'), (c1CardMeta('RSE_LAUNCH_S2_W02') || {}).t]);
  check('in autumn LAUNCH RSE keeps its autumn list and titles', !/_S[12]_/.test(a2rse[0]) && /RSE_LAUNCH_A2_W06,RSE_LAUNCH_A2_W07$/.test(a2rse[0]) && a2rse[1] === 'Help people take part with respect' && a2rse[2] === 'LAUNCH RSHE · separate lesson', a2rse);
  check('in term time the day prompt does not offer a new term', !/New term/i.test(await prompt(p)), await prompt(p));
  check('Term dates has a Start Spring 1 button', /Start Spring 1/.test(a2.box), a2.box);
  await p.context().close();

  // In the holiday the prompt offers Spring 1.
  p = await page(b, '2026-12-21T10:00:00'); await seed(p);
  const pr = await prompt(p);
  check('Workload mode shows the Christmas break and training date',await p.evaluate(()=>{const s=document.getElementById('teachingDay').textContent;return s.includes('Christmas break') && s.includes('Monday 4 January is staff training') && !s.includes('Attendance check')}),pr);
  check('after the last day the prompt offers Spring 1', /^New term Spring 1 starts Tue 5 Jan\./i.test(pr) && /Start Spring 1/.test(pr), pr);
  await p.click('#mbmDayPrompt [data-day-prompt-act="0"]'); await p.clock.runFor(400);
  const dlg = await p.evaluate(() => { const d = document.getElementById('mbmTermDialog'); return d && d.open ? d.innerText.replace(/\s+/g, ' ') : ''; });
  check('the dialog says what will happen, in plain words', /backup file is saved/.test(dlg) && /6 Autumn 2 lesson marks/.test(dlg) && /Nothing is deleted/.test(dlg), dlg.slice(0, 200));
  check('and that LAUNCH RSE follows its agreed order', /LAUNCH RSE follows the order agreed for its two weekly slots\./.test(dlg), dlg.slice(-260));
  await p.click('#mbmTermNo'); await p.clock.runFor(300);
  check('Not now changes nothing', await p.evaluate(() => termCfg.termCode === 'A2' && Object.keys(JSON.parse(localStorage.getItem('mbm_exit_tally_v1'))).length === 6 && !localStorage.getItem('mbm_term_archive_v1')), 0);
  await p.click('#mbmDayPrompt [data-day-prompt-act="0"]'); await p.clock.runFor(400);
  const dl = p.waitForEvent('download', { timeout: 15000 }).catch(() => null);
  await p.evaluate(() => { window.beforeTheSwitch = true; });
  await p.click('#mbmTermGo'); await p.clock.runFor(800);
  const got = await dl;
  check('a safe backup is saved first', !!got && /^MY_TOOLS_SAFE_BACKUP_/.test(got.suggestedFilename()), got && got.suggestedFilename());
  await p.clock.runFor(2500);
  // The page reloads here. It refuses eval, and Playwright's own waitForFunction needs it for every look after the first,
  // so a slow reload showed up as a page error. Look afresh each time instead; a look that lands mid-reload just tries again.
  // The page marked above is the one from before the reload. It can already say S1 for a moment, so wait until that page is gone.
  const ready = () => p.evaluate(() => !window.beforeTheSwitch && !!window.mbmDayPrompt && document.readyState === 'complete' && termCfg.termCode === 'S1').catch(() => false);
  for (const end = Date.now() + 20000; !(await ready()); await new Promise(r => setTimeout(r, 50))) if (Date.now() > end) throw new Error('Waited 20 seconds for Spring 1 to open');
  await p.clock.runFor(3000);
  const s1 = await p.evaluate(() => { const a = JSON.parse(localStorage.getItem('mbm_term_archive_v1') || 'null'); return { term: termCfg, live: Object.keys(JSON.parse(localStorage.getItem('mbm_exit_tally_v1'))).length, filed: a && a.terms.A2 ? Object.keys(a.terms.A2.stores.mbm_exit_tally_v1[0].entries).length : -1, names: Object.keys(JSON.parse(localStorage.getItem('mbm_pupil_key_v1'))).length, targets: localStorage.getItem('mbm_iedp_targets_v1'), queue: !!JSON.parse(localStorage.getItem('mbm_subject_queue_v1')).slots['2026-12-03|1|LAUNCH|DT'] }; });
  check('Teaching starts Tue 5 Jan, Monday is a training day and Week 2 starts on time', s1.term.termCode === 'S1' && s1.term.w1Monday === '2027-01-04' && s1.term.weeksCount === 6 && s1.term.skipW1Mon === true, s1.term);
  check('every autumn mark is filed, none left live, none lost', s1.live === 0 && s1.filed === 6, [s1.live, s1.filed]);
  check('names, targets and the subject lists are untouched', s1.names === 12 && s1.targets === JSON.stringify(OTHER.mbm_iedp_targets_v1) && s1.queue, [s1.names, s1.queue]);
  check('the holiday prompt now names the first spring day', /Back on Tue 5 Jan: P1 BUILD Creative Arts at 09:30, 6 lessons/i.test(await prompt(p)), await prompt(p));
  const store = await p.evaluate(() => Object.fromEntries(Object.keys(localStorage).map(k => [k, localStorage.getItem(k)])));
  check('no page errors through the switch', p.errs.length === 0, p.errs);
  await p.context().close();

  // Spring days on the same saved data.
  const spring = async when => { const q = await page(b, when); await q.evaluate(s => { localStorage.clear(); Object.keys(s).forEach(k => localStorage.setItem(k, s[k])); }, store); await q.reload(); await q.clock.runFor(3000); return q; };
  p = await spring('2027-01-04T09:35:00');
  let codes = await dayCodes(p);
  check('4 January is training without any teaching slots', codes.length === 0 && /staff training/i.test(await prompt(p)), [codes, await prompt(p)]);
  const front = await p.evaluate(() => ({text:document.getElementById('teachingDay').textContent,hidden:document.getElementById('dayTabBadge').hidden}));
  check('training appears on the opening screen with no outstanding register badge',front.hidden && /Staff training/.test(front.text) && /Teaching starts Tuesday 5 January/.test(front.text) && !/Attendance check|Before you finish/.test(front.text),front);
  const training = await p.evaluate(() => ({assigned: Object.values(qqPlan('LAUNCH','Vocational').byWN).some(r => r.iso === '2027-01-04'), saved: Object.keys(qqReadStore().slots).some(id => id.startsWith('2027-01-04|'))}));
  check('training neither consumes a lesson nor creates absence history', !training.assigned && !training.saved, training);
  await p.context().close();
  p = await spring('2027-01-05T09:35:00');
  codes = await dayCodes(p);
  check('Tuesday is the first teaching day', codes.length === 6 && codes[0].includes('P1 BUILD Creative Arts'), codes);
  await p.context().close();
  p = await spring('2027-01-11T09:35:00');
  codes = await dayCodes(p);
  check('Monday 11 January starts with the first untaught lesson when no teaching was logged', codes.length === 6 && codes[0] === 'P1 LAUNCH Vocational HOSP_LAUNCH_S1_W01_L1', codes);
  check('a carried autumn lesson comes before the spring ones', codes[4] === 'P5 BUILD Creative Arts ART_BUILD_A2_W05_P1', codes[4]);
  const history = await p.evaluate(() => {
    const wed = schoolSlots(new Date(2027,0,6,13,40),times).find(r=>r.subject==='Vocational');
    const mon = schoolSlots(new Date(2027,0,11,9,35),times)[0];
    const planned = () => lessonCode(mon.w,mon.path,mon.subject,mon.lesson);
    const initial = planned();
    qqSetManual(wed,wed.path,'moved');
    const afterTeaching = planned();
    qqSetManual(wed,wed.path,'stay');
    const afterRepeat = planned();
    qqSetManual(wed,wed.path,'');
    return {initial, afterTeaching, afterRepeat, week:mon.w};
  });
  check('the Monday plan follows what was taught on Wednesday, including a repeat',history.week===2 && history.initial==='HOSP_LAUNCH_S1_W01_L1' && history.afterTeaching==='HOSP_LAUNCH_S1_W01_L2' && history.afterRepeat===history.initial,history);
  const lists = await p.evaluate(() => ({ art: QQ['BUILD|Creative Arts'].slice(0, 5), dt: lessonCode(1, 'LAUNCH', 'DT', 1), dtKept: Object.hasOwn(MBM_S1_BANK, 'DT_LAUNCH_A2_W07') && !QQ['LAUNCH|DT'].some(c => /_A2_/.test(c)), title: c1PlainTitle('HOSP_LAUNCH_S1_W01_L1'), bank: Object.keys(MBM_S1_BANK).length, start: !!(MBM_S1_BANK.SCI_GROW_S1_W01_P1 && MBM_S1_BANK.SCI_GROW_S1_W01_P1.start), parse: c1ParseCode('SCI_LAUNCH_S1_W03_L2') }));
  check('lists hold carried lessons then spring lessons in order', lists.art.join() === 'ART_BUILD_A2_W05_P1,ART_BUILD_A2_W06_P2,ART_BUILD_A2_W07_P1,ART_BUILD_S1_W01_P1,ART_BUILD_S1_W01_P2', lists.art);
  check('a once-a-week subject starts on its first spring lesson, and its carried lessons stay in the packs list', lists.dt === 'DT_LAUNCH_S1_W01' && lists.dtKept, [lists.dt, lists.dtKept]);
  const onceAWeek = await p.evaluate(() => { const n = {}; DAYS.forEach(d => TT[d].forEach(l => { const k = l[1] + '|' + l[2]; n[k] = (n[k] || 0) + 1; })); return Object.keys(QQ_S1).filter(k => n[k] === 1).map(k => [k, QQ[k].join() === QQ_S1[k].join()]); });
  // LAUNCH RSE is the one once-a-week subject with an agreed order: another teacher's slot takes the odd-numbered lessons.
  const AGREED = ['RSE_LAUNCH_A2_W06', 'RSE_LAUNCH_S1_W02', 'RSE_LAUNCH_S1_W04', 'RSE_LAUNCH_S2_W02', 'RSE_LAUNCH_S2_W04', 'RSE_LAUNCH_S1_W06'];
  const others = onceAWeek.filter(r => r[0] !== 'LAUNCH|RSE');
  check('the other 12 once-a-week subjects run their spring lessons only, in order', onceAWeek.length === 13 && others.length === 12 && others.every(r => r[1]), onceAWeek);
  const rse = await p.evaluate(() => {
    const withIt = JSON.parse(JSON.stringify(QQ)), saved = window.MBM_S1_AGREED_ORDER;
    if (!saved) return { list: withIt['LAUNCH|RSE'], back: false, keys: 0, same: false, changed: [], plain: false, agreed: [] };
    MBM_S1_AGREED_ORDER = {}; mbmApplyTermData();
    const without = JSON.parse(JSON.stringify(QQ));
    MBM_S1_AGREED_ORDER = saved; mbmApplyTermData();
    const keys = Object.keys(withIt), changed = keys.filter(k => withIt[k].join() !== (without[k] || []).join());
    return { list: withIt['LAUNCH|RSE'], back: QQ['LAUNCH|RSE'].join() === withIt['LAUNCH|RSE'].join(), keys: keys.length, same: keys.length === Object.keys(without).length, changed, plain: without['LAUNCH|RSE'].join() === QQ_S1['LAUNCH|RSE'].join(), agreed: Object.keys(saved) };
  });
  check('LAUNCH RSE runs the order agreed for this slot', rse.list.join() === AGREED.join() && rse.back, rse.list);
  check('and the agreed order changes no other subject', rse.agreed.join() === 'LAUNCH|RSE' && rse.same && rse.keys >= 19 && rse.changed.join() === 'LAUNCH|RSE' && rse.plain, [rse.agreed, rse.keys, rse.changed, rse.plain]);
  // Six Thursdays, each logged as taught on the day: Period 4 walks the six agreed lessons in order.
  const walk = await p.evaluate(() => {
    const saved = localStorage.getItem('mbm_subject_queue_v1'), out = [];
    for (let i = 0; i < 6; i++) {
      const slot = schoolSlots(new Date(2027, 0, 7 + 7 * i, 11, 45), times).find(r => r.p === 4);
      out.push([slot.day, slot.path, slot.subject, lessonCode(slot.w, slot.path, slot.subject, slot.lesson), c1PlainTitle(lessonCode(slot.w, slot.path, slot.subject, slot.lesson))]);
      qqSetManual(slot, slot.path, 'moved');
    }
    localStorage.setItem('mbm_subject_queue_v1', saved); qqCache = null;
    return out;
  });
  check('Thursday Period 4 teaches the six agreed lessons in order, week by week', walk.length === 6 && walk.every(r => r[0] === 'Thursday' && r[1] === 'LAUNCH' && r[2] === 'RSE') && walk.map(r => r[3]).join() === AGREED.join(), walk.map(r => r[3]));
  check('and each one has a plain title, never a holding line', walk.every(r => r[4] && !/separate lesson|RSE_LAUNCH/.test(r[4])) && walk[0][4] === 'Ask, adjust, review' && walk[3][4] === 'What the portrait leaves out' && walk[4][4] === 'Recognising exploitation and getting help', walk.map(r => r[4]));
  const ticked = await p.evaluate(() => {
    const before = QQ['BUILD|Creative Arts'][0], saved = localStorage.getItem('mbm_subject_queue_v1'), s = qqReadStore();
    s.slots['2026-12-15|1|BUILD|Creative Arts'] = { iso: '2026-12-15', p: 1, path: 'BUILD', subj: 'Creative Arts', code: before, verdict: 'moved', src: 'manual' };
    localStorage.setItem('mbm_subject_queue_v1', JSON.stringify(s)); qqCache = null;
    const after = lessonCode(2, 'BUILD', 'Creative Arts', 1);
    localStorage.setItem('mbm_subject_queue_v1', saved); qqCache = null;
    return [before, after, lessonCode(2, 'BUILD', 'Creative Arts', 1)];
  });
  check('a carried lesson marked taught in autumn stays ticked off', ticked.join() === 'ART_BUILD_A2_W05_P1,ART_BUILD_A2_W06_P2,ART_BUILD_A2_W05_P1', ticked);
  check('spring lessons have a plain title and a Start here line', !!lists.title && !/HOSP_|_S1_/.test(lists.title) && lists.bank >= 200 && lists.start, [lists.title, lists.bank]);
  check('spring codes are read as week and lesson', lists.parse.week === 3 && lists.parse.lesson === 2 && lists.parse.path === 'LAUNCH', lists.parse);
  check('no page errors on the first spring day', p.errs.length === 0, p.errs);
  await p.context().close();

  p = await spring('2027-01-07T13:35:00');
  codes = await dayCodes(p);
  check('Thursday has Period 6, the Challenge award for all groups', codes.length === 6 && /^P6 ALL Challenge award CHALLENGE_ALL_S1_W01$/.test(codes[5]) && /^P5 ALL Community Projects COMMUNITY_GROW_S1_W01_L1$/.test(codes[4]), codes.slice(4));
  check('the Now screen shows it', /Period 6, 13:30 to 14:10, All groups Challenge award/.test(await p.evaluate(() => document.getElementById('nowCard').innerText.replace(/\s+/g, ' '))), 0);
  check('no page errors on a spring Thursday', p.errs.length === 0, p.errs);
  await p.context().close();

  // The built-in board, which is what Open lesson shows while a lesson is running. The teacher gives each pupil a card,
  // so no step asks pupils to choose a level. A lesson shows its own saved steps or the general ones, never another lesson's.
  const board = q => q.evaluate(() => { openBoardDialog(); const code = activeSlotLessonCode(new Date()); const r = { code, saved: Object.hasOwn(readBoardPresets(), code), loaded: owlState.loadedPresetCode || '', steps: [...document.querySelectorAll('#boardChunkList [data-board-chunk]')].map(x => x.textContent), words: document.getElementById('boardKeyWordsBox').textContent, boxes: [0, 1, 2, 3].map(i => document.getElementById('aidChunk' + i).value) }; document.getElementById('boardDialog').close(); return r; });
  const GENERAL = ['1. Read the box or listen to the model', '2. Start the task on your card', '3. Complete the task one step at a time', '4. Check in the same colour, on the same page'];
  const noLevel = r => r.steps.length === 4 && !r.steps.concat(r.boxes).some(t => /route|Supported|Independent|Aspire|[◆▲★]/.test(t));
  const general = r => r.steps.join('|') === GENERAL.join('|') && r.loaded === '' && /Ready · Safe · One step at a time/.test(r.words) && r.boxes.join('|') === GENERAL.map(t => t.slice(3)).join('|');
  const boardErrs = [];
  p = await page(b, '2026-12-03T09:35:00'); await seed(p);
  const aut = await board(p);
  check('in autumn a lesson shows its own saved steps, and the second one says to start the task on the card', aut.saved && aut.loaded === aut.code && aut.steps[1] === GENERAL[1] && aut.steps[0] !== GENERAL[0] && !/Ready · Safe/.test(aut.words) && noLevel(aut), aut);
  // The board as a device saved it before this rule: the old line is still in the saved steps.
  const held = await p.evaluate(() => { const o = JSON.parse(localStorage.getItem('mbm_owl_aids_v1')); const old = readBoardPresets()[o.loadedPresetCode].chunks[1]; o.chunks[1] = old; return { o, old, first: o.chunks[0] }; });
  check('the saved steps themselves are left as they were, for the other parts of the page that read them', /^Choose your route: /.test(held.old), held.old);
  boardErrs.push(...p.errs); await p.context().close();
  p = await page(b, '2026-12-03T10:15:00'); await seed(p);
  await p.evaluate(o => localStorage.setItem('mbm_owl_aids_v1', JSON.stringify(o)), held.o); await p.reload(); await p.clock.runFor(3000);
  const next = await board(p);
  check('in autumn the board still follows on to the next lesson\'s own steps', next.saved && next.code !== aut.code && next.loaded === next.code && next.steps[0] !== '1. ' + held.first && noLevel(next), next);
  boardErrs.push(...p.errs); await p.context().close();
  const withBoard = async (when, o) => { const q = await spring(when); await q.evaluate(x => localStorage.setItem('mbm_owl_aids_v1', JSON.stringify(x)), o); await q.reload(); await q.clock.runFor(3000); return q; };
  p = await withBoard('2027-01-05T10:55:00', held.o);
  let bd = await board(p);
  check('a Spring 1 lesson has no saved steps, so the board shows the general steps, not the last autumn lesson\'s', /_S1_/.test(bd.code) && !bd.saved && general(bd) && noLevel(bd), bd);
  boardErrs.push(...p.errs); await p.context().close();
  p = await withBoard('2027-01-05T09:35:00', held.o);
  bd = await board(p);
  const opens = await p.evaluate(c => window.mbmLocalLessonPath(c), bd.code);
  check('a leftover lesson that opens a rebuilt board shows the general steps, not the steps saved for its old page', /_A2_/.test(bd.code) && bd.saved && /_Board\.html$/.test(opens) && general(bd) && noLevel(bd), [bd, opens]);
  boardErrs.push(...p.errs); await p.context().close();
  p = await withBoard('2027-01-05T10:55:00', { ...held.o, boardLocked: true });
  bd = await board(p);
  check('a locked board keeps its steps, with the old line read as the card step', bd.steps[0] === '1. ' + held.first && bd.steps[1] === GENERAL[1] && bd.loaded === aut.code && noLevel(bd), bd);
  boardErrs.push(...p.errs); await p.context().close();
  p = await withBoard('2027-01-05T10:55:00', { ...held.o, chunks: ['My own first step', held.old, held.o.chunks[2], held.o.chunks[3]] });
  bd = await board(p);
  check('steps the teacher typed are kept', bd.steps[0] === '1. My own first step' && bd.steps[1] === GENERAL[1] && bd.steps[2] === '3. ' + held.o.chunks[2] && noLevel(bd), bd);
  boardErrs.push(...p.errs); await p.context().close();
  // Only the old level line is reworded. A step the teacher writes that happens to start the same way is their own words:
  // typed into the settings box and saved with the real button, it is still there after a reload.
  p = await spring('2027-01-05T10:55:00');
  const OWN = ['Choose your route from the station to the shop', 'Choose your route: A or B', 'Choose your route: independently, with a partner'];
  await p.evaluate(own => { own.forEach((t, i) => { document.getElementById('aidChunk' + (i + 1)).value = t; }); document.getElementById('saveBoardScaffoldsBtn').click(); }, OWN);
  await p.reload(); await p.clock.runFor(3000);
  bd = await board(p);
  const kept = await p.evaluate(() => JSON.parse(localStorage.getItem('mbm_owl_aids_v1')).chunks);
  check('a step the teacher types that starts "Choose your route" is kept word for word through saving and a reload', bd.steps.slice(1).join('|') === OWN.map((t, i) => (i + 2) + '. ' + t).join('|') && bd.boxes.slice(1).join('|') === OWN.join('|') && kept.slice(1).join('|') === OWN.join('|') && bd.steps[0] === GENERAL[0], [bd.steps, bd.boxes, kept]);
  boardErrs.push(...p.errs); await p.context().close();
  // Steps the teacher imports for a rebuilt lesson are their own, so they are used. Only the steps built into this page are set aside.
  p = await withBoard('2027-01-05T09:35:00', held.o);
  await p.evaluate(old => { write('mbm_board_presets_v1', { [activeSlotLessonCode(new Date())]: { title: 'Mine', chunks: ['Look at the model', old, 'Make your part', 'Show an adult'], keyWords: 'tone · shade', stem: 'I used ___ to show ___.' } }); }, held.old); await p.reload(); await p.clock.runFor(3000);
  bd = await board(p);
  check('steps imported for a rebuilt lesson are used, and the old level line in them is read as the card step', /_A2_/.test(bd.code) && bd.loaded === bd.code && bd.steps.join('|') === '1. Look at the model|2. Start the task on your card|3. Make your part|4. Show an adult' && /tone · shade/.test(bd.words) && noLevel(bd), bd);
  boardErrs.push(...p.errs); await p.context().close();
  // The board has always followed the lesson that is on now or up next, so before school it is already set for the first lesson.
  p = await withBoard('2027-01-05T08:00:00', held.o);
  bd = await board(p);
  check('before school the board is already set for the first lesson of the day', /_A2_/.test(bd.code) && general(bd) && noLevel(bd), bd);
  boardErrs.push(...p.errs); await p.context().close();
  // The Now, Next, Then strip offered the same choice. A device that had picked it keeps that place on the strip, reworded.
  p = await spring('2027-01-05T10:55:00');
  await p.evaluate(() => { const o = JSON.parse(localStorage.getItem('mbm_board_timer_v1') || '{}'); localStorage.setItem('mbm_board_timer_v1', JSON.stringify({ ...o, nnt: ['Arrival strip', 'Choose route: ◆ ▲ ★', 'Exit check'] })); }); await p.reload(); await p.clock.runFor(3000);
  const strip = await p.evaluate(() => { openBoardDialog(); const r = { shown: [0, 1, 2].map(i => document.getElementById('nntText' + i).textContent), picked: [0, 1, 2].map(i => document.getElementById('nntSelect' + i).value), options: [...document.getElementById('nntSelect1').options].map(x => x.value) }; document.getElementById('boardDialog').close(); return r; });
  check('the Now, Next, Then strip keeps a saved choice in its place and reads it as the card step', strip.shown.join('|') === 'Arrival strip|Start the task on your card|Exit check' && strip.picked.join('|') === strip.shown.join('|') && strip.options.includes('Start the task on your card') && !strip.options.some(t => /route|[◆▲★]/.test(t)), strip);
  boardErrs.push(...p.errs); await p.context().close();
  check('no page errors on the built-in board', boardErrs.length === 0, boardErrs);

  // Tue 2 Feb is week 5 Tuesday, the same week number as the autumn absences that were seeded.
  p = await spring('2027-02-02T09:35:00');
  await p.click('[data-ws-tab="now"]'); await p.clock.runFor(800);
  const feb = await p.evaluate(() => ({ live: Object.keys(mbmReadCached(KEYS.tally, {}) || {}).length, text: (document.querySelector('main') || document.body).innerText }));
  check('autumn absences do not show up in spring week 5', feb.live === 0 && !/Run it again|Nobody was in|bridge first/.test(feb.text), feb.live);
  // Open Autumn 2 again: everything comes back exactly.
  const back = await p.evaluate(() => { const r = mbmTerm.switchTo('A2'); return { r, tally: localStorage.getItem('mbm_exit_tally_v1'), term: termCfg.termCode, w1: termCfg.w1Monday, thu: TT.Thursday.length, voc: !!QQ['LAUNCH|Vocational'] }; });
  // Every seeded record is back with every field it had (the page may add its own record id).
  const same = (a, c) => Object.keys(a).length === Object.keys(c).length && Object.keys(c).every(k => a[k] && Object.keys(c[k]).every(f => a[k][f] === c[k][f]));
  check('Open Autumn 2 again brings every mark back unchanged', back.r.ok && back.r.restored === 6 && same(JSON.parse(back.tally), TALLY), back.r);
  check('and the autumn dates, timetable and lists', back.term === 'A2' && back.w1 === '2026-11-02' && back.thu === 5 && !back.voc, [back.term, back.w1, back.thu]);
  check('no page errors', p.errs.length === 0, p.errs);
  await p.context().close();

  // The filed term is in every later safe backup (Pupil N only), and comes back after a wipe and restore.
  p = await page(b, '2026-12-21T10:00:00'); await seed(p);
  const made = await p.evaluate(() => {
    const r = buildRoster(), t = ensureTrackerState(r), label = r.trackerRefByNum[1];
    t.marks['5|Tuesday|1|' + label] = { state: 'missed', reason: 'absent', note: 'Aria Fenwick left early' };
    write(KEYS.tracker, t);
    const tl = JSON.parse(localStorage.getItem('mbm_exit_tally_v1')); tl['5|Tuesday|1|1'].note = 'Fenwick at the dentist'; localStorage.setItem('mbm_exit_tally_v1', JSON.stringify(tl));
    const sw = mbmTerm.switchTo('S1');
    const bk = buildFullSafeBackup(buildRoster());
    return { label, sw, bk };
  });
  const ta = made.bk.data.termArchive, a2b = ta && ta.terms && ta.terms.A2;
  check('the switch filed the tracker mark too', made.sw.ok && made.sw.filed === 7, made.sw);
  check('a safe backup made in spring holds the autumn marks', !!a2b && Object.keys(a2b.tally).length === 6 && Object.keys(a2b.trackerMarks).length === 1 && a2b.w1Monday === '2026-11-02', a2b && [Object.keys(a2b.tally).length, Object.keys(a2b.trackerMarks)]);
  check('with no name in it', !/Fenwick|Aria/.test(JSON.stringify(made.bk)) && Object.keys(a2b.trackerMarks)[0] === '5|Tuesday|1|Pupil 1', Object.keys(a2b.trackerMarks));
  await p.evaluate(names => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); localStorage.setItem('mbm_pupil_key_v1', JSON.stringify(names)); }, NAMES);
  await p.reload(); await p.clock.runFor(3000);
  const wiped = await p.evaluate(() => ({ arch: localStorage.getItem('mbm_term_archive_v1'), term: termCfg.termCode }));
  const rest = await p.evaluate(bk => { window.aaaRestoreSafeBackupObject(bk, null); const a = JSON.parse(localStorage.getItem('mbm_term_archive_v1') || 'null'); const r = { term: termCfg.termCode, has: !!(a && a.terms && a.terms.A2), live: Object.keys(JSON.parse(localStorage.getItem('mbm_exit_tally_v1') || '{}')).length }; r.back = mbmTerm.switchTo('A2'); r.tally = Object.keys(JSON.parse(localStorage.getItem('mbm_exit_tally_v1'))).length; r.marks = Object.keys(JSON.parse(localStorage.getItem('mbm_catchup_tracker_v1')).marks); r.t1 = JSON.parse(localStorage.getItem('mbm_exit_tally_v1'))['5|Tuesday|1|4']; return r; }, made.bk);
  check('after a wipe and a restore the autumn marks are still filed', wiped.arch === null && rest.term === 'S1' && rest.has && rest.live === 0, [wiped, rest.term, rest.has, rest.live]);
  check('and Open Autumn 2 again brings them back', rest.back.ok && rest.back.restored === 7 && rest.tally === 6 && rest.marks.length === 1 && /^5\|Tuesday\|1\|/.test(rest.marks[0]) && rest.t1 && rest.t1.state === 'absent', [rest.back, rest.marks]);
  check('no page errors through backup and restore', p.errs.length === 0, p.errs);
  await p.context().close();

  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
