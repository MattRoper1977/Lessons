// During the lesson: Join us here follows the board stage, Minutes left keeps the rest,
// Pick up where we stopped resumes at the right stage, kept wording and the hinge question.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails=0; const check=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(!ok)fails++; console.log((ok?'PASS ':'FAIL ')+n+' -> '+JSON.stringify(g).slice(0,400)+(ok?'':' want '+JSON.stringify(w)));};
(async () => {
  const b = await chromium.launch(); const errs=[];
  const p = await b.newPage({viewport:{width:1366,height:768}}); p.on('pageerror', e=>errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:50:00') });
  await p.goto('file://' + path.resolve(TARGET));
  await p.evaluate(() => { localStorage.setItem('mbm_page_tour_done_v1','1'); localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({pupils:{BUILD:['Pupil 1','Pupil 2','Pupil 3'],GROW:['Pupil 4','Pupil 5','Pupil 6'],LAUNCH:['Pupil 7','Pupil 8']}})); });
  await p.reload(); await p.waitForTimeout(800);
  const w = ms => p.waitForTimeout(ms);
  // board stage set: We do, step 1 done
  const r1 = await p.evaluate(async () => {
    const sl = new Promise(r=>setTimeout(r,60));
    openBoardDialog();
    document.querySelector('[data-calm-stage="We do"]').click();
    document.querySelector('[data-board-chunk="0"]').click();
    closeBoardDialog();
    await sl;
    const ctx = __mbmMid.ctx();
    document.getElementById('midJoinBtn').click();
    const lines = [...document.querySelectorAll('#midPanel [data-join]')].map(x=>x.textContent);
    return { stage: ctx.stage, lines, code: ctx.code, path: ctx.eff, subj: ctx.subj };
  });
  check('Join us here follows the board stage', [r1.stage, /^We’re on We do: /.test(r1.lines[0]), /^We’ve already done: /.test(r1.lines[1]), /^Start here: /.test(r1.lines[2])], ['we-do', true, true, true]);
  console.log('   ' + r1.lines.join(' | '));
  // minutes left
  const r2 = await p.evaluate(async () => {
    document.getElementById('midShortBtn').click();
    const inp = document.getElementById('midMinutes'); inp.value = '12'; inp.dispatchEvent(new Event('input'));
    const route = document.querySelector('[data-short="route"]').textContent, def = document.querySelector('[data-short="deferred"]').textContent;
    document.getElementById('midShortSaveBtn').click();
    await new Promise(r=>setTimeout(r,50));
    const stop = mbmFindStop(__mbmMid.ctx().eff, __mbmMid.ctx().subj);
    return { route, def, stop };
  });
  console.log('   ' + r2.route + ' | ' + r2.def);
  check('12 minutes: short route with exit question, rest deferred and kept', [/Use the exit question/.test(r2.route), /You do/.test(r2.def), !!r2.stop, r2.stop && r2.stop.stage], [true, true, true, 'you-do']);
  // since-last shows resume, resume opens board at that stage
  const r3 = await p.evaluate(async () => {
    aaaRenderNextUpStrip();
    const li = document.querySelector('#aaaSinceLastList [data-since-kind="resume"]');
    const txt = li ? li.textContent : '';
    li && li.querySelector('button').click();
    await new Promise(r=>setTimeout(r,50));
    const open = document.getElementById('boardDialog').open;
    const pressed = document.querySelector('#boardStageTrack [aria-pressed="true"]')?.textContent;
    closeBoardDialog();
    return { txt, open, pressed };
  });
  check('next time: "Pick up where we stopped" and Resume opens the board at that stage', [/Pick up where we stopped: start at You do/.test(r3.txt), r3.open, r3.pressed], [true, true, 'You do']);
  // keep wording
  const r4 = await p.evaluate(async () => {
    document.getElementById('midWordBtn').click();
    document.getElementById('midWordText').value = 'Put your finger on the dot. Go straight down.';
    document.getElementById('midWordSaveBtn').click();
    aaaRenderNextUpStrip();
    return document.querySelector('#aaaSinceLastList')?.textContent || '';
  });
  check('kept wording shows next time (privately, not on board)', [/Put your finger on the dot/.test(r4)], [true]);
  // hinge
  const r5 = await p.evaluate(async () => {
    document.getElementById('midHingeBtn').click();
    document.querySelector('#midHingeEdit').open = true;
    document.getElementById('hgSlip0').value = 'Used one day as evidence';
    document.getElementById('hgShow0').value = 'That cold day, then thirty years of temperatures.';
    document.getElementById('hgAsk0').value = 'On this new graph, is the trend up or down?';
    document.getElementById('midHingeSaveBtn').click();
    await new Promise(r=>setTimeout(r,50));
    const btn = document.querySelector('#midPanel [data-hinge="0"]');
    btn.click();
    await new Promise(r=>setTimeout(r,50));
    const box = document.getElementById('boardHingeBox');
    const res = { open: document.getElementById('boardDialog').open, hidden: box.hidden, text: box.textContent, log: mbmReadHinges().log.length };
    closeBoardDialog();
    return res;
  });
  check('hinge tap puts the matching picture and fresh question on the board', [r5.open, r5.hidden, /thirty years/.test(r5.text), /trend up or down/.test(r5.text), r5.log], [true, false, true, true, 1]);
  // the pilot lesson ships with its hinge; a saved one replaces it and keeps the question
  const r5b = await p.evaluate(() => {
    const store = localStorage.getItem('mbm_hinge_v1');
    localStorage.removeItem('mbm_hinge_v1');
    const b = mbmHingeFor('GROW_SCI_A2_W04_P2');
    const none = mbmHingeFor('NO_SUCH_LESSON');
    if (store) localStorage.setItem('mbm_hinge_v1', store);
    const fit = b && b.items.every(i => i.slip.length <= 80 && i.show.length <= 200 && i.ask.length <= 200);
    return { n: b ? b.items.length : 0, ask: !!(b && /300 min before, 90 min after/.test(b.ask)), slips: b ? b.items.map(i => i.slip.split(' ')[1]).join(',') : '', fit, none };
  });
  check('GROW Science W04_P2 has its % drop hinge built in (fits the editor)', [r5b.n, r5b.ask, r5b.slips, r5b.fit, r5b.none], [3, true, '30%,233%,210%', true, null]);
  // partly taught save keeps the stop line
  const r6 = await p.evaluate(async () => {
    localStorage.removeItem('mbm_lesson_stops_v1');
    const slot = currentActiveSlot(new Date()).slot;
    c1OpenExitSavePanel();
    await new Promise(r=>setTimeout(r,50));
    document.querySelector('button[data-taught-mode="partly"]').click();
    await new Promise(r=>setTimeout(r,50));
    const line = document.getElementById('c1StopLine')?.value, stage = document.getElementById('c1StopStage')?.value;
    document.getElementById('c1ConfirmExitSaveBtn').click();
    await new Promise(r=>setTimeout(r,80));
    const eff = slot.path === 'ALL' ? sharedPath : slot.path;
    return { line, stage, stop: mbmFindStop(eff, slot.subject) };
  });
  console.log('   suggested: ' + r6.line);
  check('Partly taught offers a stopping line from the board and saves it', [!!r6.line, r6.stage, !!(r6.stop && r6.stop.line)], [true, 'check', true]);
  // cover sheet + TA
  const r7 = await p.evaluate(() => { const m = __mbmObs.cover(); return m.lessons.some(l => /We got to Check/.test(l.resume || '')); });
  check('cover sheet carries the same starting point', r7, true);
  // phone width
  await p.setViewportSize({ width: 412, height: 860 });
  const r8 = await p.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth, openTop: document.getElementById('aaaNextUpOpenBtn').getBoundingClientRect().top }));
  check('412 wide: no side scroll, Open lesson still above the fold', [r8.sw <= r8.cw, r8.openTop < 860], [true, true]);
  check('no page errors', errs, []);
  console.log(fails?fails+' FAILED':'ALL PASS'); await b.close(); process.exit(fails?1:0);
})();
