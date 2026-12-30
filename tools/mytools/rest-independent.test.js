// A plain Got it tap records no support level. "Mark the other N Independent" settles the rest in one save,
// leaving With support marks alone. Also: the phone top bar stays on one row. Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 220)); };
async function open(b, vp){
  const ctx = await b.newContext({ viewport: vp });
  const p = await ctx.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message));
  await p.clock.install({ time: new Date('2026-11-30T09:35:00') });
  await p.goto('file://' + TARGET);
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); });
  await p.reload(); await p.clock.runFor(3000);
  return p;
}
(async () => {
  const b = await chromium.launch();
  const p = await open(b, { width: 1366, height: 768 });
  await p.click('#aaaNextUpBriefBtn'); await p.clock.runFor(800);
  const ns = await p.evaluate(() => [...document.querySelectorAll('[data-brief-tally$=":got"]')].map(x => x.getAttribute('data-brief-tally').split(':')[0]));
  check('the class has at least three pupils to tally', ns.length >= 3, ns);
  for (const n of ns.slice(0, 3)) { await p.click('[data-brief-tally="' + n + ':got"]'); await p.clock.runFor(400); }
  await p.click('[data-brief-support="' + ns[0] + ':WS"]'); await p.clock.runFor(400);
  const tallies = () => p.evaluate(() => Object.entries(JSON.parse(localStorage.getItem('mbm_exit_tally_v1') || '{}')).filter(([, v]) => v && v.state === 'got').map(([k, v]) => [k.split('|')[3], v.support || '']).sort());
  const before = await tallies();
  check('a plain Got it tap saves no support level', before.filter(x => x[1] === '').length === 2 && before.filter(x => x[1] === 'WS').length === 1, before);
  const label = await p.evaluate(() => document.getElementById('briefRestIndependent')?.innerText || '');
  check('the button offers the two without a level', label === 'Mark the other 2 Independent', label);
  await p.click('#briefRestIndependent'); await p.clock.runFor(600);
  const after = await tallies();
  check('one tap marks both Independent and leaves With support alone', after.filter(x => x[1] === 'I').length === 2 && after.find(x => x[0] === ns[0])[1] === 'WS', after);
  const gone = await p.evaluate(() => ({ btn: !!document.getElementById('briefRestIndependent'), status: document.getElementById('briefStatus')?.innerText || '', pressed: document.querySelectorAll('[data-brief-support$=":I"][aria-pressed="true"]').length }));
  check('the button goes, the status says so, and the I buttons show pressed', !gone.btn && /2 marked Independent/.test(gone.status) && gone.pressed === 2, gone);
  check('no page errors', p.errs.length === 0, p.errs);
  await p.context().close();
  for (const w of [412, 360]) {
    const ph = await open(b, { width: w, height: 800 });
    const m = await ph.evaluate(() => ({ head: Math.round(document.querySelector('header.app-header').getBoundingClientRect().height), sw: document.documentElement.scrollWidth, iw: innerWidth }));
    check('phone ' + w + ': top bar at most 110 px and nothing scrolls sideways', m.head <= 110 && m.sw <= m.iw, m);
    await ph.context().close();
  }
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
