// The next school day is still shown when it is off timetable by the built-in rule (14 to 18 Dec 2026),
// and the planning buttons on the Now card fold away so the lesson stays high on the screen.
// Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 200)); };
async function open(b, when, vp){
  const ctx = await b.newContext({ viewport: vp || { width: 1366, height: 768 } });
  const p = await ctx.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message));
  await p.clock.install({ time: new Date(when) });
  await p.goto('file://' + TARGET);
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); });
  await p.reload(); await p.clock.runFor(3000);
  return p;
}
(async () => {
  const b = await chromium.launch();
  for (const when of ['2026-12-12T10:00:00', '2026-12-14T15:30:00']) {
    const p = await open(b, when);
    await p.click('#nowNextDay'); await p.clock.runFor(1000);
    const r = await p.evaluate(() => ({ state: document.getElementById('nowState').innerText, when: document.getElementById('nowWhen').innerText, lesson: document.getElementById('nowLesson').innerText, btn: document.getElementById('nowNextDay').innerText }));
    check(when.slice(0, 10) + ': the next school day opens as a preview', /^Preview/.test(r.when) && r.btn === 'Back to today', r);
    check(when.slice(0, 10) + ': it says the day is off timetable', /Off timetable/.test(r.lesson), r.lesson);
    check(when.slice(0, 10) + ': no page errors', p.errs.length === 0, p.errs);
    await p.context().close();
  }
  const p = await open(b, '2026-11-30T09:35:00');
  const r = await p.evaluate(() => {
    const d = document.getElementById('nowPlanMore');
    const ids = ['nowAhead', 'nowMonday', 'nowDetective', 'nowAdaptive', 'nowMorningBrief', 'nowLessonTeam'];
    const closed = { open: d.open, shown: ids.filter(i => document.getElementById(i).checkVisibility()).length, inside: ids.every(i => d.contains(document.getElementById(i))) };
    d.open = true;
    const opened = ids.filter(i => document.getElementById(i).checkVisibility()).length;
    document.getElementById('nowMonday').click();
    return { closed, opened, dialog: !!document.querySelector('dialog[open]'), next: document.getElementById('nowNextDay').offsetHeight > 0 };
  });
  check('the six planning buttons sit inside one closed "Plan and review" fold', !r.closed.open && r.closed.shown === 0 && r.closed.inside, r.closed);
  check('opening the fold shows all six and they still work', r.opened === 6 && r.dialog, [r.opened, r.dialog]);
  check('"See next school day\'s lessons" stays outside the fold', r.next, r.next);
  check('no page errors', p.errs.length === 0, p.errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
