// TA bookmark (#ta): one pinned check with a shared picture of success, Record what happened,
// Hand back, and the teacher's "still open" line until it is recorded. Fictional pupils.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails=0; const check=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(!ok)fails++; console.log((ok?'PASS ':'FAIL ')+n+' -> '+JSON.stringify(g).slice(0,400)+(ok?'':' want '+JSON.stringify(w)));};
(async () => {
  const b = await chromium.launch(); const errs=[];
  const p = await b.newPage({viewport:{width:1366,height:768}}); p.on('pageerror', e=>errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:10:00') });
  const url = 'file://' + path.resolve(TARGET);
  await p.goto(url);
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1','1'); localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({pupils:{BUILD:['Pupil 1','Pupil 2','Pupil 3'],GROW:['Pupil 4','Pupil 5','Pupil 6'],LAUNCH:['Pupil 7','Pupil 8']}})); });
  await p.reload(); await p.waitForTimeout(800);
  // Teacher pins a check from Room brief
  const r1 = await p.evaluate(async () => {
    document.getElementById('roomBriefDetails').open = true;
    document.querySelector('[data-brief-pane="handover"]').click();
    await new Promise(r=>setTimeout(r,50));
    __mbmTa.fill();
    const who = document.getElementById('taMomentWho'); who.value = who.options[1].value;
    document.getElementById('taMomentWho2').value = '';
    document.getElementById('taMomentLabel').value = 'Weighing check';
    document.getElementById('taMomentLook').value = 'At the weighing station, watch whether they put the bowl on before zeroing the scales.';
    document.getElementById('taMomentSuccess').value = 'Bowl on, then zero, before any food goes in';
    document.getElementById('taMomentShowBtn').click();
    await new Promise(r=>setTimeout(r,50));
    window.aaaRenderNextUpStrip();
    const box = document.getElementById('aaaOpenCheck');
    return { n: +who.value, success: document.getElementById('taCardSuccess').textContent, banner: box.hidden ? '' : box.textContent };
  });
  check('card shows the shared picture of success', r1.success, 'Bowl on, then zero, before any food goes in');
  check('your screen says the check is still open', /Weighing check still open/.test(r1.banner), true);
  // TA opens the bookmark
  await p.goto(url + '#ta'); await p.waitForTimeout(800);
  const r2 = await p.evaluate(() => {
    const v = document.getElementById('taView');
    const others = [...document.body.children].filter(e => e.id !== 'taView' && e.tagName !== 'SCRIPT' && e.tagName !== 'STYLE' && getComputedStyle(e).visibility !== 'hidden' && e.getBoundingClientRect().height > 0).length;
    return { shown: !v.hidden, title: document.getElementById('taViewTitle').innerText, text: v.innerText, seen: getComputedStyle(v).visibility, mainKids: [...v.parentElement.children].filter(e => e !== v && e.tagName !== 'SCRIPT' && getComputedStyle(e).visibility !== 'hidden' && e.getBoundingClientRect().height > 0).length, others, taps: v.querySelectorAll('[data-ta-view-tap]').length };
  });
  check('#ta opens the TA view on its own, and it is actually visible (innerText, not textContent)', [r2.shown, r2.seen, r2.title, r2.others, r2.mainKids], [true, 'visible', 'What does the teacher need me to see?', 0, 0]);
  check('TA sees the instruction, the success picture and three taps', [/watch whether they put the bowl on/.test(r2.text), /Bowl on, then zero/.test(r2.text), r2.taps], [true, true, 3]);
  // Called away: hand back without recording
  const r3 = await p.evaluate(async () => {
    document.getElementById('taViewHandBtn').click();
    await new Promise(r=>setTimeout(r,50));
    window.aaaRenderNextUpStrip();
    const box = document.getElementById('aaaOpenCheck');
    return { closed: document.getElementById('taView').hidden, hash: location.hash, banner: box.hidden ? '' : box.textContent };
  });
  check('Hand back closes the view and your screen still shows it open', [r3.closed, r3.hash, /Weighing check handed back, not recorded yet/.test(r3.banner)], [true, '', true]);
  // Back later: Record it from the banner, with what they saw
  const r4 = await p.evaluate(async (n) => {
    document.querySelector('[data-open-check-record]').click();
    await new Promise(r=>setTimeout(r,50));
    document.getElementById('taViewSaw' + n).value = 'Zeroed first, then added the bowl; fixed it after one prompt';
    document.querySelector('[data-ta-view-tap="prompt"][data-ta-view-n="' + n + '"]').click();
    await new Promise(r=>setTimeout(r,50));
    const ob = __mbmObs.read().items.slice(-1)[0];
    const btn = document.getElementById('taViewHandBtn').textContent;
    document.getElementById('taViewHandBtn').click();
    window.aaaRenderNextUpStrip();
    return { ob: { n: ob.n, how: ob.how, saw: ob.saw, source: ob.source, check: ob.check, success: ob.success, iso: ob.iso }, btn, banner: document.getElementById('aaaOpenCheck').hidden };
  }, r1.n);
  check('Record what happened saves a dated observation with what they saw', [r4.ob.n, r4.ob.how, r4.ob.saw, r4.ob.source, r4.ob.check, r4.ob.success, r4.ob.iso], [r1.n, 'prompt', 'Zeroed first, then added the bowl; fixed it after one prompt', 'TA', 'Weighing check', 'Bowl on, then zero, before any food goes in', '2026-12-07']);
  check('once recorded, the open line goes', [r4.btn, r4.banner], ['Done · back to the teacher', true]);
  // Undo in TA view brings the open line back
  const r5 = await p.evaluate(async () => {
    __mbmTaView.open('');
    await new Promise(r=>setTimeout(r,30));
    document.querySelector('[data-ta-view-undo]').click();
    __mbmTaView.close();
    window.aaaRenderNextUpStrip();
    const box = document.getElementById('aaaOpenCheck');
    return box.hidden ? '' : box.textContent;
  });
  check('Undo reopens it', /Weighing check (still open|handed back)/.test(r5), true);
  // Teacher: didn't get to see it -> recheck next lesson, line goes
  const r6 = await p.evaluate(async () => {
    document.querySelector('[data-open-check-later]').click();
    const ob = __mbmObs.read().items.slice(-1)[0];
    return { how: ob.how, source: ob.source, banner: document.getElementById('aaaOpenCheck').hidden };
  });
  check("Didn't get to see it closes the line and asks for a recheck", [r6.how, r6.source, r6.banner], ['notseen', 'Teacher', true]);
  // Next lesson with this group and subject: what the TA saw is the teaching point
  await p.evaluate(async (n) => {
    __mbmTaView.open(''); await new Promise(r=>setTimeout(r,30));
    document.getElementById('taViewSaw' + n).value = 'Stopped on cue; restarted during the gap';
    document.querySelector('[data-ta-view-tap="prompt"][data-ta-view-n="' + n + '"]').click();
    __mbmTaView.close();
  }, r1.n);
  await p.clock.setSystemTime(new Date('2026-12-08T09:10:00'));
  const r6b = await p.evaluate(() => {
    const ob = __mbmObs.read().items.filter(x => x.saw).slice(-1)[0];
    const m = window.__mbmSinceLast({ subject: ob.subj, w: 7, day: 'Tue', p: 1 }, ob.path);
    const it = (m && m.items || []).find(x => x.kind === 'saw');
    return it ? it.why : '';
  });
  check('next time, what the TA saw shows in Since you last taught', /The TA saw: "Stopped on cue; restarted during the gap" \(success looks like: Bowl on/.test(r6b), true);
  // phone width: TA view fits
  await p.setViewportSize({ width: 412, height: 915 });
  const r7 = await p.evaluate(async () => { __mbmTaView.open(''); await new Promise(r=>setTimeout(r,30)); const w = document.documentElement.scrollWidth; __mbmTaView.close(); return w; });
  check('TA view has no sideways scroll at 412', r7 <= 412, true);
  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
