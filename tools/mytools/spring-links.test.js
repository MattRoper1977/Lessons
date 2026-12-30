// In Spring 1 each lesson in My tools opens its live website page, and comes with its adapted work attached:
// the Drive folder holding the give-out cards for each level, the quick start card and the staff sheet.
// Weeks not on the website yet fall back to that Drive folder. A leftover autumn lesson taught in spring opens its
// rebuilt board and cards, which sit beside the old page. So do the three LAUNCH RSE lessons that the agreed order for that
// shared slot brings in from outside Spring 1. Autumn is unchanged. Fictional data only.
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
  // A leftover autumn lesson still taught in spring opens its rebuilt board, which sits beside the old page with its cards. Its staff sheet is in Drive only.
  const BOARD = 'https://madebymatt.uk/Lessons/Art/Build/ART_BUILD_A2_W05_P1/Public/ART_BUILD_A2_W05_P1_';
  const at = l => l && l[1].replace(/^file:.*\/(?=Art\/)/, 'https://madebymatt.uk/Lessons/');
  const boards = await p.evaluate(() => { const all = Object.keys(MBM_S1_BANK).concat(tcLauncherCodes, Object.values(QQ).flat()), on = [...new Set(all)].filter(c => /_Board\.html$/.test(mbmLocalLessonPath(c))); return { on, paths: Object.fromEntries(on.map(c => [c, mbmLocalLessonPath(c)])), queued: Object.values(QQ).flat().filter(c => /_(A2|S2)_/.test(c)), odd: on.filter(c => !mbmLocalLessonPath(c).endsWith('/' + c + '_Board.html')) }; });
  check('a leftover autumn lesson opens its rebuilt board', !!carried && carried.links.length === 3 && carried.links[0][0] === 'Open lesson' && at(carried.links[0]) === BOARD + 'Board.html', carried && carried.links[0]);
  check('with its rebuilt cards beside it, and the Drive folder for the staff sheet', !!carried && carried.links[1][0] === 'Rebuilt cards' && at(carried.links[1]) === BOARD + 'give_out_cards.html' && carried.links[2][0] === 'Rebuilt cards and staff sheet (Drive)' && DRIVE.test(carried.links[2][1]), carried && carried.links.map(l => l[0]));
  // Staff sheets stay off the public website: no link on the card or anywhere in the page, and no staff sheet page beside a board.
  const staffLinks = await p.evaluate(() => ({ card: [...document.querySelectorAll('.launch-card a')].filter(a => /^Staff sheet$/.test(a.textContent.trim()) || /_staff_sheet\.html/.test(a.getAttribute('href') || '')).length, page: /_staff_sheet\.html/.test(document.documentElement.outerHTML) }));
  check('and no public staff sheet link', staffLinks.card === 0 && staffLinks.page === false, staffLinks);
  const here = require('fs'), root = path.resolve(path.dirname(TARGET), '../..');
  // Only when this run is on the repository's own page: a copy elsewhere has no lesson folders beside it.
  const inRepo = here.existsSync(path.join(root, 'Art'));
  const pages = boards.on.flatMap(c => ['_Board.html', '_give_out_cards.html'].map(x => boards.paths[c].replace(/_Board\.html$/, x)));
  const missing = pages.filter(f => !here.existsSync(path.join(root, f)));
  check('and every one of those 38 pages is in the repository', boards.on.length === 19 && pages.length === 38 && (missing.length === 0 || !inRepo), missing);
  const staffPages = boards.on.map(c => boards.paths[c].replace(/_Board\.html$/, '_staff_sheet.html')).filter(f => here.existsSync(path.join(root, f)));
  check('with no staff sheet page beside any board', staffPages.length === 0, staffPages);
  // Each board hides its staff-only buttons with this one line, the last thing in its head.
  const HIDE = '<style>#nsTopBtn,#packsTopBtn,#playbookBtn,#teachBtn,#gdBtn,#tkaPackBtn{display:none!important}</style>';
  const unhidden = !inRepo ? [] : boards.on.filter(c => { const f = path.join(root, boards.paths[c]); if (!here.existsSync(f)) return true; const h = here.readFileSync(f, 'utf8'), head = h.slice(0, h.indexOf('</head>')); return h.indexOf('</head>') < 0 || h.split(HIDE).length !== 2 || !head.trimEnd().endsWith(HIDE); });
  check('and every board hides its staff buttons', boards.on.length === 19 && unhidden.length === 0, unhidden);
  // 16 leftover autumn lessons, and the three LAUNCH RSE lessons the agreed order brings in: one from autumn, two from Spring 2.
  const RSE3 = ['RSE_LAUNCH_A2_W06', 'RSE_LAUNCH_S2_W02', 'RSE_LAUNCH_S2_W04'];
  check('exactly the 19 lessons from outside Spring 1 on the spring timetable open a board, each named for its code', boards.on.length === 19 && boards.odd.length === 0 && boards.on.slice().sort().join() === [...new Set(boards.queued)].sort().join() && RSE3.every(c => boards.on.includes(c)) && boards.on.filter(c => !RSE3.includes(c)).every(c => /_A2_/.test(c)), [boards.on.length, boards.odd, boards.queued.length]);
  const rse3 = !inRepo ? [] : RSE3.filter(c => { const f = path.join(root, boards.paths[c] || 'none'); if (!here.existsSync(f)) return true; const h = here.readFileSync(f, 'utf8'); return !h.slice(0, h.indexOf('</head>')).trimEnd().endsWith(HIDE) || here.existsSync(f.replace(/_Board\.html$/, '_staff_sheet.html')) || !here.existsSync(f.replace(/_Board\.html$/, '_give_out_cards.html')); });
  check('the three LAUNCH RSE boards hide their staff buttons, have their cards beside them and no staff sheet page', rse3.length === 0, rse3);
  const fn = await p.evaluate(() => { const codes = Object.keys(MBM_S1_BANK); return { none: codes.filter(c => !mbmSpringWorkHref(c)), live: codes.filter(c => mbmSpringHref(c)).length, later: mbmSpringHref('SCI_GROW_S1_W0' + (MBM_S1_SITE_WEEKS + 1) + '_P1'), other: mbmSpringHref('ART_BUILD_A2_W05_P1') + mbmSpringHref('NOT_A_CODE_S1_W01') + mbmSpringWorkHref('NOT_A_CODE_S1_W01'), wk2: mbmSpringWorkHref('SCI_GROW_S1_W02_P1'), wk1: mbmSpringWorkHref('SCI_GROW_S1_W01_P1'), now: (document.getElementById('nowPacks') || {}).textContent }; });
  check('every spring and carried lesson has a Drive folder for its adapted work', fn.none.length === 0, fn.none);
  const noFolder = await p.evaluate(() => [...new Set(Object.values(QQ).flat())].filter(c => !mbmSpringWorkHref(c)));
  check('and so does every lesson on the spring timetable', noFolder.length === 0, noFolder);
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

  // LAUNCH RSE on Thursday Period 4 follows the order agreed for its shared slot. Three of its six lessons come from outside
  // Spring 1. Each opens its rebuilt board, with its rebuilt cards and its own Drive folder. Earlier Thursdays are logged as taught.
  const SITE = 'https://madebymatt.uk/Lessons/', rseAt = l => l && l[1].replace(/^file:.*\/(?=RSE\/)/, SITE), folders = [];
  for (const [when, taught, code, term] of [['2027-01-07T11:45:00', 0, 'RSE_LAUNCH_A2_W06', 'Autumn_2_2026-27'], ['2027-01-28T11:45:00', 3, 'RSE_LAUNCH_S2_W02', 'Spring_2_2026-27'], ['2027-02-04T11:45:00', 4, 'RSE_LAUNCH_S2_W04', 'Spring_2_2026-27']]) {
    p = await open(b, when, S1);
    if (taught) {
      await p.evaluate(n => { for (let i = 0; i < n; i++) { const s = schoolSlots(new Date(2027, 0, 7 + 7 * i, 11, 45), times).find(r => r.p === 4); qqSetManual(s, s.path, 'moved'); } }, taught);
      await p.reload(); await p.clock.runFor(3000);
      await p.evaluate(() => { document.getElementById('launchTomorrow').click(); document.getElementById('launchTomorrow').click(); }); await p.clock.runFor(800);
    }
    const c = (await cards(p)).find(x => /^RSE_LAUNCH_/.test(x.code || '')), base = SITE + 'RSE/Launch/' + term + '/' + code + '/' + code + '_';
    check(code + ' is the LAUNCH RSE lesson on its Thursday and opens its rebuilt board', !!c && c.code === code && c.links.length === 3 && c.links[0][0] === 'Open lesson' && rseAt(c.links[0]) === base + 'Board.html', c && [c.code, c.links[0]]);
    check('with its rebuilt cards beside it, and a Drive folder for the staff sheet', !!c && c.links[1][0] === 'Rebuilt cards' && rseAt(c.links[1]) === base + 'give_out_cards.html' && c.links[2][0] === 'Rebuilt cards and staff sheet (Drive)' && DRIVE.test(c.links[2][1]), c && c.links.map(l => l[0]));
    const sl = await p.evaluate(() => ({ card: [...document.querySelectorAll('.launch-card a')].filter(a => /^Staff sheet$/.test(a.textContent.trim()) || /_staff_sheet\.html/.test(a.getAttribute('href') || '')).length, page: /_staff_sheet\.html/.test(document.documentElement.outerHTML), unit: mbmSpringWorkHref('RSE_LAUNCH_S1_W06') }));
    check('and no public staff sheet link', sl.card === 0 && sl.page === false, sl);
    if (c && c.links[2]) folders.push(c.links[2][1]);
    if (!taught) {
      // The print desk has no pupil pack for a lesson like this. It says where the cards are, not "use the original resources".
      await p.evaluate(() => { window.print = () => {}; mbmPupilPrint.day('2027-01-07'); });
      await p.clock.runFor(3000); await p.waitForFunction(() => { const d = document.querySelector('#mbmSpringPackDialog iframe'); return d && d.contentDocument && d.contentDocument.querySelector('#summary'); }, null, { timeout: 15000 }).catch(() => {});
      const note = await p.evaluate(() => { const d = document.querySelector('#mbmSpringPackDialog iframe'), doc = d && d.contentDocument; return doc ? ((doc.querySelector('#summary') || {}).innerText || '').replace(/\s+/g, ' ') : ''; });
      check('the print desk says where the cards are for a lesson with a rebuilt board and no pupil pack', /No pupil packs here for period 4\. Print its rebuilt cards with the Rebuilt cards link for that lesson\./.test(note) && !/original resources for period[^.]*\b4\b/.test(note), note.slice(-300));
      folders.push(sl.unit);
    }
    check('no page errors on that Thursday', p.errs.length === 0, p.errs);
    await p.context().close();
  }
  check('each of the three has a Drive folder of its own, not the unit folder', folders.length === 4 && new Set(folders).size === 4, folders.map(f => f.slice(-8)));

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
  const autumnRse = await p.evaluate(() => [mbmLocalLessonPath('RSE_LAUNCH_A2_W06'), mbmLocalLessonPath('RSE_LAUNCH_S2_W02'), mbmLocalLessonPath('RSE_LAUNCH_S2_W04')]);
  check('and so does LAUNCH RSE, with no Spring 2 lesson open early', /\/RSE_LAUNCH_A2_W06\.html$/.test(autumnRse[0]) && autumnRse[1] === '' && autumnRse[2] === '', autumnRse);
  check('no page errors in autumn', p.errs.length === 0, p.errs);
  await p.context().close();
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
