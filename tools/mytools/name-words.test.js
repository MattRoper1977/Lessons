// Names that are also everyday words (Will, Mark, Rose, Brown) and initials that spell a word (DO, AN) must not
// wreck ordinary sentences in exports, backups or AI prompts, and real names must still come out. Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 260)); };
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-11-30T09:35:00') });
  await p.goto('file://' + TARGET);
  await p.evaluate(() => {
    localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1');
    localStorage.setItem('mbm_pupil_key_v1', JSON.stringify({ 1: 'Will Brown', 2: 'Mark Field', 3: 'Rose Okonjo', 4: 'Dara Oyelaran', 5: 'Juno Pemberton', 6: 'Anwen Nakamura' }));
    localStorage.setItem('mbm_pupil_profile_v1', JSON.stringify({ version: 1, show: 'initials', pupils: { 4: { label: 'DO', group: 'BUILD' }, 6: { label: 'An', group: 'GROW' } } }));
  });
  await p.reload(); await p.clock.runFor(3000);
  const run = t => p.evaluate(t => ({ pub: redactPublic(t), scrub: window.__mbmReportStudio.scrubAllLocalNames(t) }), t);

  let r = await run('I will write the word equation. We can mark the brown rock in the field. Do NOT invent. An adult checks. A rose is a flower.');
  check('everyday words are left alone in the export redactor', r.pub === 'I will write the word equation. We can mark the brown rock in the field. Do NOT invent. An adult checks. A rose is a flower.', r.pub);
  check('everyday words are left alone in the AI scrubber', r.scrub === r.pub, r.scrub);

  r = await run('Will helped Mark today. Rose and Juno read with Will Brown. juno was calm. Dara Oyelaran led.');
  check('names written as names are still taken out', !/Will|Mark|Rose|Juno|juno|Brown|Dara|Oyelaran/.test(r.pub), r.pub);
  check('the AI scrubber takes them out too', !/Will|Mark|Rose|Juno|juno|Brown|Dara|Oyelaran/.test(r.scrub), r.scrub);
  check('the right pupil number goes in', /Pupil 1\]? helped \[?Pupil 2/.test(r.scrub) && /Pupil 5/.test(r.scrub), r.scrub);

  r = await run("Will's book and Mark's plan.");
  check('possessives keep their ending', /Pupil 1\]?[’']s book/.test(r.scrub) && /Pupil 2\]?[’']s plan/.test(r.scrub), r.scrub);

  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' failed' : 'all passed');
  process.exit(fails ? 1 : 0);
})();
