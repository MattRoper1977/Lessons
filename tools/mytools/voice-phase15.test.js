// A pupil's ask comes back in the next lesson of that subject (private reminder, neutral board line),
// they say Helped / Try something else / Pass, and R in Quick Capture means the pupil responded,
// not that an adult typed a reply. Fictional pupils.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
const QC = path.resolve(path.dirname(TARGET), 'Quick_capture.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' -> got ' + JSON.stringify(g) + ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const q = await ctx.newPage(); q.on('pageerror', e => errs.push('qc ' + e.message));
  await q.clock.install({ time: new Date('2026-11-24T09:44:00') });
  await q.goto('file://' + QC+'?week=4&day=Tuesday&period=1&path=BUILD#books'); await q.waitForTimeout(500);
  const r1 = await q.evaluate(async () => {
    const w = ms => new Promise(r => setTimeout(r, ms));
    document.querySelectorAll('dialog[open]').forEach(d => d.close());
    document.getElementById('tab-books')?.click(); await w(50);
    const card = document.querySelector('[data-book-pupil]');
    const n = card.dataset.bookPupil;
    const reply = card.querySelector('input[aria-label^="Your voice reply"]');
    reply.value = 'Good idea, we will do that.'; reply.dispatchEvent(new Event('input')); await w(20);
    const tagsAfterReply = [...document.querySelectorAll('[data-book-pupil="' + n + '"] [data-book-loop]')].filter(x => x.getAttribute('aria-pressed') === 'true').map(x => x.textContent);
    const ask = document.querySelector('[data-book-ask="' + n + '"]'); ask.value = 'let me see a finished one first'; ask.dispatchEvent(new Event('input'));
    const step=card.querySelector('input[aria-label^="Margin edit"]');
    step.value='PRIVATE_NEXT_STEP';step.dispatchEvent(new Event('input'));
    const ref=card.querySelector('[data-book-ref]');
    ref.value='PAGE_PRIVATE_03';ref.dispatchEvent(new Event('input'));
    const carryBtn = document.querySelector('[data-book-carry="' + n + '"]');
    const carryLabel = carryBtn.textContent; carryBtn.click(); await w(20);
    const resp = document.querySelector('[data-book-response="' + n + '"]'); resp.value = 'Fixed the shading after looking'; resp.dispatchEvent(new Event('input')); await w(20);
    const beforeClear = JSON.parse(localStorage.getItem('mbm_book_marking_v1'));
    step.value='';step.dispatchEvent(new Event('input'));
    const missingStep = JSON.stringify(JSON.parse(localStorage.getItem('mbm_book_marking_v1'))).includes('"R"');
    step.value='PRIVATE_NEXT_STEP';step.dispatchEvent(new Event('input'));
    const store = JSON.parse(localStorage.getItem('mbm_book_marks_v1') || localStorage.getItem(Object.keys(localStorage).find(k => /book/.test(k) && k !== 'mbm_voice_carry_v1')) || '{}');
    const carry = JSON.parse(localStorage.getItem('mbm_voice_carry_v1')).items;
    return { n: +n, missingStep, beforeClear:JSON.stringify(beforeClear).includes('"R"'), tagsAfterReply, carryLabel, carry, storeHasR: JSON.stringify(store).includes('"R"') };
  });
  check('an adult reply alone does not add R', r1.tagsAfterReply.includes('R'), false);
  check('clearing the next step removes a new response mark', [r1.beforeClear,r1.missingStep], [true,false]);
  check('the pupil response adds R when the voice, adult reply and next step are present', r1.storeHasR, true);
  check('Use next lesson stores the ask for that subject', [/^Use next .+ lesson$/.test(r1.carryLabel), r1.carry.length, r1.carry[0].status], [true, 1, 'waiting']);
  const subj = r1.carry[0].subj, pth = r1.carry[0].path;
  // My tools on the next lesson of that subject for that group
  const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
  await p.goto('file://' + path.resolve(TARGET)); await p.waitForTimeout(600);
  const same = await p.evaluate(({path,subj,from})=>window.__mbmVoice.forLesson(path,subj,{w:from.w,day:from.d,p:from.p}).length, r1.carry[0]);
  check('a reminder is not repeated in its originating lesson',same,0);
  const when = await p.evaluate(({ subj, pth }) => {
    for (let off = 1; off < 15; off++) { const d = new Date(2026, 10, 24 + off, 12); const sl = schoolSlots(d, times).find(s => s.subject === subj && (s.path === pth || s.path === 'ALL')); if (sl) return { y: d.getFullYear(), m: d.getMonth(), d: d.getDate(), t: times.starts[sl.p - 1] }; }
    return null;
  }, { subj, pth });
  const [hh, mm] = when.t.split(':').map(Number);
  await p.clock.install({ time: new Date(when.y, when.m, when.d, hh, mm + 2) });
  await p.reload(); await p.waitForTimeout(700);
  const r2 = await p.evaluate(async () => {
    if (sharedPath !== undefined) {}
    aaaRenderNextUpStrip();
    const li = document.querySelector('#aaaSinceLastList [data-since-kind="voice"]');
    openBoardDialog();
    const box = document.getElementById('boardVoiceBox');
    const board = { hidden: box.hidden, text: box.textContent };
    closeBoardDialog();
    const t = li ? li.textContent : '';
    li.querySelector('[data-voice-outcome="helped"]').click();
    await new Promise(r => setTimeout(r, 30));
    const items = __mbmVoice.read().items;
    return { t, board, pupilIndependent:__mbmObs.read().items.some(x=>x.source==='pupil'&&x.how==='indep'), status: items[0].status, outcome: items[0].outcome, after: !!document.querySelector('#aaaSinceLastList [data-since-kind="voice"]') };
  });
  check('private reminder in the next lesson, with why', /First on the board: let me see a finished one first/.test(r2.t) && /asked for this/.test(r2.t), true);
  check('the next step appears only on the private reminder', [r2.t.includes('PRIVATE_NEXT_STEP'),r2.board.text.includes('PRIVATE_NEXT_STEP')], [true,false]);
  check('the page reference stays on the private reminder', [r2.t.includes('PAGE_PRIVATE_03'),r2.board.text.includes('PAGE_PRIVATE_03')], [true,false]);
  check('helped describes the support and is not graded as independence',r2.pupilIndependent,false);
  check('board shows the change without a name', [r2.board.hidden, /^First today: let me see a finished one first$/.test(r2.board.text)], [false, true]);
  check('the pupil says Helped, and it is closed', [r2.status, r2.outcome, r2.after], ['done', 'helped', false]);
  check('no page errors', errs, []);
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); await b.close(); process.exit(fails ? 1 : 0);
})();
