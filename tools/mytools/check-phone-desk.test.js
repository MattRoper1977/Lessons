// Phone observations wait for a check in the observation panel. Workload mode (the default view) hides that
// panel, so the teaching day desk shows "Check phone (N)" and takes you straight to the list. Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' -> got ' + JSON.stringify(g) + ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [], warns = [];
  const p = await b.newPage({ viewport: { width: 1366, height: 768 } }); p.on('pageerror', e => errs.push(e.message));
  p.on('console', m => { if (/Teaching day unavailable/.test(m.text())) warns.push(m.text()); });
  await p.clock.install({ time: new Date('2026-12-16T10:05:00') });
  await p.goto('file://' + TARGET); await p.evaluate(() => localStorage.setItem('mbm_page_tour_done_v1', '1'));
  await p.reload(); await p.waitForTimeout(800);
  const deskBtn = () => p.evaluate(() => [...document.querySelectorAll('#teachingDay button')].map(x => x.textContent).filter(t => /^Check phone/.test(t)));
  check('default view is Workload mode, with no phone button when nothing waits', [await p.evaluate(() => document.documentElement.classList.contains('td-simple')), await deskBtn()], [true, []]);
  await p.evaluate(() => localStorage.setItem('mbm_observations_v1', JSON.stringify({ v: 1, items: [
    { uid: 'ph1', sourceDevice: 'class_tools', pupilNumber: 1, date: '2026-12-16', period: 2, taskCode: '', whatTheyDid: 'phone note one', howItWent: 'with_prompt' },
    { uid: 'ph2', sourceDevice: 'class_tools', pupilNumber: 2, date: '2026-12-16', period: 2, taskCode: '', whatTheyDid: 'phone note two', howItWent: 'showed_independently' }] })));
  await p.reload(); await p.waitForTimeout(900);
  check('two phone observations waiting: the desk says so', await deskBtn(), ['Check phone (2)']);
  await p.evaluate(() => [...document.querySelectorAll('#teachingDay button')].find(x => /^Check phone/.test(x.textContent)).click());
  await p.waitForTimeout(400);
  const seen = await p.evaluate(() => { const i = document.getElementById('mbmPhoneInbox'), r = i.getBoundingClientRect();
    return [r.width > 0 && r.height > 0, r.top >= 0 && r.top < innerHeight, i.querySelectorAll('select').length, document.documentElement.classList.contains('td-simple')]; });
  check('one press shows the list on screen with both entries, in Full view', seen, [true, true, 2, false]);
  await p.evaluate(() => { const s = document.querySelector('#mbmPhoneInbox select'); s.value = '1'; s.dispatchEvent(new Event('change')); document.querySelector('#mbmPhoneInbox button:not([disabled])').click(); });
  await p.waitForTimeout(300);
  await p.reload(); await p.waitForTimeout(900);
  check('after confirming one, the desk is back in Workload mode and counts one', [await p.evaluate(() => document.documentElement.classList.contains('td-simple')), await deskBtn()], [true, ['Check phone (1)']]);
  await p.evaluate(() => document.documentElement.setAttribute('data-privacy-shield', 'on')); await p.waitForTimeout(300);
  check('under the privacy shield nothing about the phone shows', await deskBtn(), []);
  check('no page errors, desk never fell back', [errs, warns], [[], []]);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
