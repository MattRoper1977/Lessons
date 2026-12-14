// The AI Copilot writes its prompt from the lesson on screen: title, key words, the group as Pupil N, last lesson's
// results and the classroom rules. It picks the job that fits the time of day, and no name leaves the device.
// Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + String(JSON.stringify(got)).slice(0, 240)); };
const NAMES = { 1: 'Aria Fenwick', 2: 'Bodhi Castellan', 3: 'Cleo Marchetti', 4: 'Dara Oyelaran', 5: 'Ezra Lindqvist', 6: 'Freya Nakamura', 7: 'Gus Thornbury', 8: 'Hana Vasquez', 9: 'Idris Calloway', 10: 'Juno Pemberton', 11: 'Kit Abernathy', 12: 'Luca Montrose' };
async function open(b, when, seed){
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const p = await ctx.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message));
  await p.clock.install({ time: new Date(when) });
  await p.goto('file://' + TARGET);
  await p.evaluate(([names, seed]) => {
    localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1');
    localStorage.setItem('mbm_pupil_key_v1', JSON.stringify(names));
    if (seed) localStorage.setItem('mbm_exit_tally_v1', JSON.stringify(seed));
  }, [NAMES, seed || null]);
  await p.reload(); await p.clock.runFor(3000);
  return p;
}
const prompt = async (p, action) => { if (action) { await p.click('[data-ai-action="' + action + '"]'); await p.clock.runFor(400); } return p.inputValue('#mbmAiPromptBox'); };
const openAi = async p => { await p.evaluate(() => window.__mbmAiCopilot.open()); await p.clock.runFor(900); };
(async () => {
  const b = await chromium.launch();
  // Mon 30 Nov 09:35: P1 is on. LAUNCH group in the default class is pupils 2, 6, 10.
  let p = await open(b, '2026-11-30T09:35:00');
  const ctx = await p.evaluate(() => window.mbmAiLessonContext());
  check('the page can describe the lesson on screen', ctx.hasLesson && ctx.live && ctx.lessons.length === 1 && !!ctx.lessons[0].title && ctx.lessons[0].members.length >= 3, { title: ctx.lessons[0] && ctx.lessons[0].title, err: ctx.error });
  check('the description holds numbers, never names', !/Fenwick|Juno|Bodhi|Nakamura/.test(JSON.stringify(ctx)), 0);
  await openAi(p);
  const first = await p.evaluate(() => document.querySelector('[data-ai-action][aria-pressed="true"]')?.getAttribute('data-ai-action'));
  check('at the start of a lesson it opens on a start-of-lesson job', first === 'starter' || first === 'arrival', first);
  const starter = await prompt(p, 'starter');
  check('the starter prompt names the real lesson', starter.includes('Lesson title: ' + ctx.lessons[0].title) && /LESSON ON SCREEN: Monday P1/.test(starter), starter.slice(0, 120));
  check('it carries the classroom rules', /40-minute lessons/.test(starter) && /No cold-calling/.test(starter) && /Supported, Guided, Independent/.test(starter), 0);
  check('it lists the group as Pupil N', /\[Pupil 2\]/.test(starter) && /\[Pupil 10\]/.test(starter), 0);
  check('no name is in any prompt', !/Fenwick|Juno|Bodhi|Nakamura|Castellan/.test(starter), 0);
  const scaffold = await prompt(p, 'scaffold');
  check('the scaffold is three levels of one skill, labelled by shape', /Supported:/.test(scaffold) && /Guided:/.test(scaffold) && /Independent:/.test(scaffold) && /shape only/.test(scaffold) && !/- BUILD \(/.test(scaffold), 0);
  const arrival = await prompt(p, 'arrival');
  check('there is an arrival catch-up job', /START HERE card/.test(arrival) && /without being singled out/.test(arrival) && /Lesson title:/.test(arrival), arrival.slice(0, 90));
  check('prompts fit the pre-filled link', starter.length < 3200 && arrival.length < 3200 && scaffold.length < 3200, [starter.length, arrival.length, scaffold.length]);
  await prompt(p, 'chronology');
  const warn = await p.evaluate(() => document.getElementById('mbmAiStatus').textContent);
  check('a pupil-level prompt carries a plain caution', /real child/.test(warn), warn);
  check('no page errors', p.errs.length === 0, p.errs);
  await p.context().close();

  // After the last lesson, with marks saved for P1: it opens on the handover and lists the lesson by number.
  const seed = {};
  [[2, 'got', 'I'], [6, 'nearly', ''], [10, 'absent', '']].forEach(([n, state, support]) => { seed['5|Monday|1|' + n] = { state, support, path: 'LAUNCH', subj: 'Vocational', code: 'VOC_LAUNCH_A2_W05', lessonDate: '2026-11-30', termCode: 'A2', ts: '2026-11-30T10:05:00.000Z' }; });
  p = await open(b, '2026-11-30T14:20:00', seed);
  await openAi(p);
  const late = await p.evaluate(() => document.querySelector('[data-ai-action][aria-pressed="true"]')?.getAttribute('data-ai-action'));
  check('after the last lesson it opens on the handover', late === 'handover', late);
  const hand = await prompt(p);
  check('the handover lists the lesson with Pupil N results', /P1 LAUNCH Vocational: got it on their own: \[Pupil 2\]; partly: \[Pupil 6\]; out of the room: \[Pupil 10\]/.test(hand), hand.slice(hand.indexOf('Lesson by lesson'), hand.indexOf('Lesson by lesson') + 200));
  check('no page errors after school', p.errs.length === 0, p.errs);
  await p.context().close();

  // Friday after school the next lesson is in another week; the handover still reads today.
  const fseed = {}; fseed['5|Friday|1|2'] = { state: 'got', support: 'I', path: 'LAUNCH', subj: 'Careers', code: 'X', lessonDate: '2026-12-04', termCode: 'A2', ts: '2026-12-04T10:05:00.000Z' };
  p = await open(b, '2026-12-04T14:30:00', fseed);
  await openAi(p);
  const fri = await prompt(p);
  check('on Friday after school the handover still lists today', /Handover/.test(fri) && /P1 LAUNCH Careers: got it on their own: \[Pupil 2\]/.test(fri), fri.slice(fri.indexOf('Lesson by lesson'), fri.indexOf('Lesson by lesson') + 160));
  await p.context().close();

  // Before school it opens on the morning plan.
  p = await open(b, '2026-11-30T08:10:00');
  await openAi(p);
  const early = await p.evaluate(() => document.querySelector('[data-ai-action][aria-pressed="true"]')?.getAttribute('data-ai-action'));
  check('before school it opens on the morning plan', early === 'morning', early);
  await p.context().close();
  await b.close();
  console.log(fails ? fails + ' failed' : 'all passed');
  process.exit(fails ? 1 : 0);
})();
