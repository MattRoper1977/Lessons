// In Spring 1 each lesson in My tools opens its live website page, and comes with its adapted work attached:
// the Drive folder holding the give-out cards for each level, the quick start card and the staff sheet.
// Weeks not on the website yet fall back to that Drive folder. A leftover autumn lesson taught in spring opens its
// rebuilt board and cards, which sit beside the old page. Autumn is unchanged. Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + String(JSON.stringify(got)).slice(0, 300)); };
async function open(b, when, term){
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const p = await ctx.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message));
  await p.clock.install({ time: new Date(when) });
  await p.goto('file://' + TARGET);
  await p.evaluate(term => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); if (term) localStorage.setItem('mbm_term_config_v1', JSON.stringify(term)); }, term || null);
  await p.reload(); await p.clock.runFor(3000);
  await p.evaluate(() => { document.getElementById('launchTomorrow').click(); document.getElementById('launchTomorrow').click(); }); await p.clock.runFor(800);
  return p;
}
const cards = p => p.evaluate(() => [...document.querySelectorAll('.launch-card[data-slot]')].map(c => ({ slot: c.dataset.slot, code: (c.querySelector('.launch-code') || {}).textContent, links: [...c.querySelectorAll('a.launch-link')].map(a => [a.textContent, a.href]) })));
const S1 = { w1Monday: '2027-01-04', skipW1Mon: false, termCode: 'S1', weeksCount: 6 };
const DRIVE = /^https:\/\/drive\.google\.com\/drive\/folders\/[\w-]{20,}$/;
(async () => {
  const b = await chromium.launch();
  let p = await open(b, '2027-01-11T09:35:00', S1);
  let cs = await cards(p);
  const hosp = cs.find(c => c.code === 'HOSP_LAUNCH_S1_W01_L1'), carried = cs.find(c => c.code === 'ART_BUILD_A2_W05_P1');
  check('a live spring lesson opens its page on the website', !!hosp && hosp.links[0][0] === 'Open lesson' && hosp.links[0][1] === 'https://madebymatt.uk/spring-1/HOSP_LAUNCH_S1_W01_L1/', hosp && hosp.links[0]);
  check('and has its cards and staff sheet attached', !!hosp && hosp.links.length === 3 && hosp.links[1][0] === 'Cards and staff sheet (Drive)' && DRIVE.test(hosp.links[1][1]), hosp && hosp.links[1]);
  // A leftover autumn lesson still taught in spring opens its rebuilt board, which sits beside the old page with its cards.
  const BOARD = 'https://madebymatt.uk/Lessons/Art/Build/ART_BUILD_A2_W05_P1/Public/ART_BUILD_A2_W05_P1_';
  const at = l => l && l[1].replace(/^file:.*\/(?=Art\/)/, 'https://madebymatt.uk/Lessons/');
  const boards = await p.evaluate(() => { const all = Object.keys(MBM_S1_BANK).concat(tcLauncherCodes), on = [...new Set(all)].filter(c => /_Board\.html$/.test(mbmLocalLessonPath(c))); return { on, paths: Object.fromEntries(on.map(c => [c, mbmLocalLessonPath(c)])), queued: Object.values(QQ).flat().filter(c => /_A2_/.test(c)), odd: on.filter(c => !mbmLocalLessonPath(c).endsWith('/' + c + '_Board.html')) }; });
  check('a leftover autumn lesson opens its rebuilt board', !!carried && carried.links.length === 4 && carried.links[0][0] === 'Open lesson' && at(carried.links[0]) === BOARD + 'Board.html', carried && carried.links[0]);
  check('with its rebuilt cards and staff sheet beside it, and the Drive folder', !!carried && carried.links[1][0] === 'Rebuilt cards' && at(carried.links[1]) === BOARD + 'give_out_cards.html' && carried.links[2][0] === 'Staff sheet' && at(carried.links[2]) === BOARD + 'staff_sheet.html' && carried.links[3][0] === 'Rebuilt cards and staff sheet (Drive)' && DRIVE.test(carried.links[3][1]), carried && carried.links.map(l => l[0]));
  const here = require('fs'), root = path.resolve(path.dirname(TARGET), '../..');
  const missing = boards.on.flatMap(c => ['_Board.html', '_give_out_cards.html', '_staff_sheet.html'].map(x => boards.paths[c].replace(/_Board\.html$/, x))).filter(f => !here.existsSync(path.join(root, f)));
  // Only when this run is on the repository's own page: a copy elsewhere has no lesson folders beside it.
  check('and every one of those pages is in the repository', boards.on.length === 16 && (missing.length === 0 || !here.existsSync(path.join(root, 'Art'))), missing);
  check('exactly the 16 leftover lessons on the spring timetable open a board, each named for its code', boards.on.length === 16 && boards.odd.length === 0 && boards.on.slice().sort().join() === [...new Set(boards.queued)].sort().join(), [boards.on.length, boards.odd, boards.queued.length]);
  const fn = await p.evaluate(() => { const codes = Object.keys(MBM_S1_BANK); return { none: codes.filter(c => !mbmSpringWorkHref(c)), live: codes.filter(c => mbmSpringHref(c)).length, later: mbmSpringHref('SCI_GROW_S1_W0' + (MBM_S1_SITE_WEEKS + 1) + '_P1'), other: mbmSpringHref('ART_BUILD_A2_W05_P1') + mbmSpringHref('NOT_A_CODE_S1_W01') + mbmSpringWorkHref('NOT_A_CODE_S1_W01'), wk2: mbmSpringWorkHref('SCI_GROW_S1_W02_P1'), wk1: mbmSpringWorkHref('SCI_GROW_S1_W01_P1'), now: (document.getElementById('nowPacks') || {}).textContent }; });
  check('every spring and carried lesson has a Drive folder for its adapted work', fn.none.length === 0, fn.none);
  check('only weeks that are live link to the website', fn.live > 0 && fn.later === '' && fn.other === '', [fn.live, fn.later, fn.other]);
  check('units filed in two places go to the right folder', DRIVE.test(fn.wk1) && DRIVE.test(fn.wk2) && fn.wk1 !== fn.wk2, [fn.wk1, fn.wk2]);
  check('the Now screen button is named for what it opens', fn.now === 'Print pupil packs', fn.now);
  // Week 1 per-pupil packs (private Drive PDF, pupil numbers only): one link per lesson, adult view only.
  const FILE = /^https:\/\/drive\.google\.com\/file\/d\/[\w-]{20,}\/view$/;
  check('a week 1 lesson links straight to its pupil pack', !!hosp && hosp.links[2][0] === 'Original packs (private)' && FILE.test(hosp.links[2][1]), hosp && hosp.links[2]);
  const pk = await p.evaluate(() => {
    const codes = Object.keys(MBM_S1_PACKS), a = document.querySelector('.launch-card a[data-pupil-pack]'), now = document.getElementById('nowPupilPacks');
    const shown = getComputedStyle(a).display; document.documentElement.dataset.privacyShield = 'on';
    const r = { n: codes.length, notBank: codes.filter(c => !Object.hasOwn(MBM_S1_BANK, c)), notW1: codes.filter(c => !/_S1_W01(_|$)/.test(c)), shown, shielded: getComputedStyle(a).display, now: now ? [now.textContent, now.getAttribute('href'), now.hidden, getComputedStyle(now).display] : null, w2: mbmSpringPackHref('SCI_GROW_S1_W02_P1'), a2: mbmSpringPackHref('ART_BUILD_A2_W05_P1') };
    delete document.documentElement.dataset.privacyShield; return r;
  });
  check('every pack belongs to a week 1 lesson My tools knows', pk.n === 29 && pk.notBank.length === 0 && pk.notW1.length === 0, [pk.n, pk.notBank, pk.notW1]);
  check('the pupil pack link is hidden under the privacy shield', pk.shown !== 'none' && pk.shielded === 'none', [pk.shown, pk.shielded]);
  check('the Now screen has the pupil pack too, also hidden under the shield', !!pk.now && pk.now[0] === 'Original packs (private)' && FILE.test(pk.now[1]) && pk.now[2] === false && pk.now[3] === 'none', pk.now);
  check('weeks not built yet and carried autumn lessons have no pupil pack link', pk.w2 === '' && pk.a2 === '', [pk.w2, pk.a2]);
  check('no page errors in spring', p.errs.length === 0, p.errs);
  await p.context().close();

  // A week whose pages are not on the website yet: Open lesson goes to the Drive folder.
  p = await open(b, '2027-01-11T09:35:00', S1);
  const late = await p.evaluate(() => { const live = MBM_S1_SITE_WEEKS; MBM_S1_SITE_WEEKS = 0; const a = mbmSpringHref('HOSP_LAUNCH_S1_W01_L1'); MBM_S1_SITE_WEEKS = live; return a; });
  check('with no weeks live a spring lesson has no website link', late === '', late);
  await p.context().close();

  // Autumn: nothing changes.
  p = await open(b, '2026-11-30T09:35:00');
  cs = await cards(p);
  check('in autumn every card has Open lesson and Print pupil packs only', cs.length === 6 && cs.every(c => c.links.length === 2 && c.links[1][0] === 'Print pupil packs'), cs.map(c => c.links.map(l => l[0]).join('+')));
  const autumn = await p.evaluate(() => [mbmLocalLessonPath('ART_BUILD_A2_W05_P1'), tcLauncherCodes.filter(c => /_Board\.html$/.test(mbmLocalLessonPath(c))).length]);
  check('in autumn a lesson opens its own autumn page', autumn[0] === 'Art/Build/ART_BUILD_A2_W05_P1/Public/ART_BUILD_A2_W05_P1.html' && autumn[1] === 0, autumn);
  check('no page errors in autumn', p.errs.length === 0, p.errs);
  await p.context().close();
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
