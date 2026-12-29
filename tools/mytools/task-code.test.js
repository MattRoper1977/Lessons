// One task code: readable short code, the typed help address, cards with a QR, and typing/scanning
// the code opens "record against this task" with the lesson and task already chosen. Fictional pupils.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails=0; const check=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(!ok)fails++; console.log((ok?'PASS ':'FAIL ')+n+' -> '+JSON.stringify(g).slice(0,400)+(ok?'':' want '+JSON.stringify(w)));};
(async () => {
  const b = await chromium.launch(); const errs=[];
  const p = await b.newPage({viewport:{width:1366,height:768}, acceptDownloads:true}); p.on('pageerror', e=>errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:10:00') });
  await p.goto('file://' + path.resolve(TARGET));
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1','1'); localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({pupils:{BUILD:['Pupil 1','Pupil 2','Pupil 3'],GROW:['Pupil 4','Pupil 5','Pupil 6'],LAUNCH:['Pupil 7','Pupil 8']}})); });
  await p.reload(); await p.waitForTimeout(800);
  const r1 = await p.evaluate(() => ({
    a: __mbmTask.short('GROW_SCI_A2_W04_P2', 1), b: __mbmTask.short('VOC_LAUNCH_HOSP_A2_W05_L2', 2), c: __mbmTask.short('COMMUNITY_A2_W05', 1), d: __mbmTask.short('SCI_BUILD_A2_W04_L2', 3)
  }));
  check('short codes are readable and stable', r1, { a: 'G-SCI-A2-W4P2-T1', b: 'L-VOCHOS-A2-W5L2-T2', c: 'C-COMMUN-A2-W5-T1', d: 'B-SCI-A2-W4L2-T3' });
  const legacy = await p.evaluate(() => {
    const ambiguous = 'G-SCI-W4P2-T1';
    document.getElementById('tcCodeInput').value = ambiguous;
    document.getElementById('tcCodeGo').click();
    const choices = [...document.querySelectorAll('[data-tc-choice]')].map(b => b.dataset.tcChoice);
    const blocked = [ambiguous, 'g sci w4p2 t1', 'GSCIW4P2T1', '?t=' + ambiguous + '#tw-3']
      .every(raw => __mbmTask.resolve(raw) === null);
    const bothTerms = ['GROW_SCI_A1_W04_P2.T1', 'GROW_SCI_A2_W04_P2.T1'].every(code => choices.includes(code));
    return [blocked, __mbmTask.resolve('C-COMMUN-W5-T1')?.code, bothTerms, !!document.querySelector('[data-tc-pupil]')];
  });
  check('ambiguous old codes require a term choice before recording, unique ones still work', legacy,
    [true, 'COMMUNITY_A2_W05', true, false]);
  const r2 = await p.evaluate(() => {
    const ok = x => { const r = __mbmTask.resolve(x); return r ? r.code + '.' + r.t : null; };
    return [ok('G-SCI-A2-W4P2-T1'), ok('g sci a2 w4p2 t1'), ok('GSCIA2W4P2T1'), ok('https://madebymatt.uk/Lessons/help/answer/?t=G-SCI-A2-W4P2-T1#tw-3'), ok('GROW_SCI_A2_W04_P2.T1'), ok('X-NOPE-T9')];
  });
  check('typed, squashed, scanned or full codes all find the task', r2, ['GROW_SCI_A2_W04_P2.1','GROW_SCI_A2_W04_P2.1','GROW_SCI_A2_W04_P2.1','GROW_SCI_A2_W04_P2.1','GROW_SCI_A2_W04_P2.1', null]);
  const r3 = await p.evaluate(() => { const r = __mbmTask.resolve('G-SCI-A2-W4P2-T1'); return [__mbmTask.helpUrl(r, false), __mbmTask.helpUrl(r, true)]; });
  check('pupil types the existing help address; the QR carries the task code', r3, ['madebymatt.uk/Lessons/help/answer/', 'https://madebymatt.uk/Lessons/help/answer/?t=GROW_SCI_A2_W04_P2.T1']);
  const scanned = await p.evaluate(url => __mbmTask.resolve(url)?.short, r3[1]);
  check('the generated QR resolves to the same term and task', scanned, 'G-SCI-A2-W4P2-T1');
  // Open the evidence screen from the typed code and record
  const r4 = await p.evaluate(async () => {
    document.getElementById('obsDetails').open = true;
    document.getElementById('tcCodeInput').value = 'g-sci-a2-w4p2-t1';
    document.getElementById('tcCodeGo').click();
    await new Promise(r=>setTimeout(r,30));
    const head = document.querySelector('[data-tc-open]')?.textContent || '';
    const pupils = [...document.querySelectorAll('[data-tc-pupil]')].map(x => x.textContent);
    document.querySelector('[data-tc-pupil]').click();
    document.getElementById('tcSaw').value = 'Divided by the before value first time';
    document.querySelector('[data-tc-how="indep"]').click();
    const ob = __mbmObs.read().items.slice(-1)[0];
    const undo = !!document.getElementById('tcUndoBtn');
    return { head, pupils: pupils.length, ob: { code: ob.code, task: ob.task, taskCode: ob.taskCode, how: ob.how, saw: ob.saw, iso: ob.iso, path: ob.path }, undo };
  });
  check('code opens the lesson and task already chosen, GROW pupils only', [/G-SCI-A2-W4P2-T1 · GROW .*Independent task/.test(r4.head), r4.pupils], [true, 3]);
  check('tap pupil, tap what you saw: dated observation against the task', r4.ob, { code: 'GROW_SCI_A2_W04_P2', task: 1, taskCode: 'G-SCI-A2-W4P2-T1', how: 'indep', saw: 'Divided by the before value first time', iso: '2026-12-07', path: 'GROW' });
  const r5 = await p.evaluate(() => { const n = __mbmObs.read().items.length; document.getElementById('tcUndoBtn').click(); return [n, __mbmObs.read().items.length]; });
  check('Undo removes it', r5[1], r5[0] - 1);
  const r6 = await p.evaluate(async () => { document.getElementById('tcCodeInput').value = 'Z-ZZZ-T1'; document.getElementById('tcCodeGo').click(); return document.getElementById('tcCodeNote').textContent; });
  check('unknown code says so plainly', /No lesson task matches/.test(r6), true);
  // Cards and kit labels: code, typed address, step, kit address, QR; no pupil names
  const r7 = await p.evaluate(() => {
    localStorage.setItem('mbm_task_codes_v1', JSON.stringify({ version: 1, lessons: { GROW_SCI_A2_W04_P2: { tasks: [{ t: 1, label: 'Independent task', help: 'answer', step: 3, kits: [] }, { t: 2, label: 'Bench test', help: 'record', step: 0, kits: ['scales'] }] } } }));
    const h = __mbmTask.cardsHtml('GROW_SCI_A2_W04_P2'); const k = __mbmTask.kitLabelsHtml();
    return { codes: (h.match(/class="code">[^<]+/g) || []).map(x => x.slice(13)), step: /go to step 3/.test(h), kit: /Kit help: <b>madebymatt.uk\/Lessons\/help\/scales/.test(h), qr: (h.match(/<svg/g) || []).length, names: /Pupil \d/.test(h), kitQr: (k.match(/<svg/g) || []).length, kitAddr: /madebymatt.uk\/Lessons\/help\/measure/.test(k) };
  });
  check('cards: one per task, typed address, step, kit address, QR, no names', r7, { codes: ['G-SCI-A2-W4P2-T1', 'G-SCI-A2-W4P2-T2'], step: true, kit: true, qr: 2, names: false, kitQr: 3, kitAddr: true });
  // Editor saves; #task= opens straight to it
  const r8 = await p.evaluate(async () => {
    document.getElementById('tcCodesEdit').open = true; await new Promise(r=>setTimeout(r,20));
    const has = !!document.getElementById('tcEditBody').textContent;
    return has;
  });
  check('task code editor renders', r8, true);
  await p.goto('file://' + path.resolve(TARGET) + '#task=G-SCI-A2-W4P2-T2'); await p.waitForTimeout(800);
  const r9 = await p.evaluate(() => ({ open: document.getElementById('obsDetails').open, head: document.querySelector('[data-tc-open]')?.textContent || '' }));
  check('#task= opens the record screen on that task', [r9.open, /G-SCI-A2-W4P2-T2 · .*Bench test/.test(r9.head)], [true, true]);
  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
