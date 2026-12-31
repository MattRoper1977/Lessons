// In Spring 1 each lesson in My tools opens its live website page, and comes with its adapted work attached:
// the Drive folder holding the give-out cards for each level, the quick start card and the staff sheet.
// Weeks not on the website yet fall back to that Drive folder. A leftover autumn lesson taught in spring opens its
// rebuilt board and cards, which sit beside the old page. So do the three LAUNCH RSE lessons that the agreed order for that
// shared slot brings in from outside Spring 1. The opening screen links each period's lesson and cards as well. A lesson
// with a rebuilt board is taught from its rebuilt cards everywhere: the print desk prints no pack made from its old page,
// and staff copies leave out the steps stored for that old page. Autumn is unchanged. Fictional data only.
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
  const RSE_SKILL = { RSE_LAUNCH_A2_W06: 'Ask first, then propose and review a fair adjustment', RSE_LAUNCH_S2_W02: 'Explain how an edited image can affect self-esteem', RSE_LAUNCH_S2_W04: 'Spot signs of exploitation and choose a safe help route' };
  const RSE_CUE = { RSE_LAUNCH_A2_W06: 'What do you ask the citizen before you propose a fix?', RSE_LAUNCH_S2_W02: 'What does the edit history show was changed?', RSE_LAUNCH_S2_W04: 'Which sign can you point to in File K?' };
  check('exactly the 19 lessons from outside Spring 1 on the spring timetable open a board, each named for its code', boards.on.length === 19 && boards.odd.length === 0 && boards.on.slice().sort().join() === [...new Set(boards.queued)].sort().join() && RSE3.every(c => boards.on.includes(c)) && boards.on.filter(c => !RSE3.includes(c)).every(c => /_A2_/.test(c)), [boards.on.length, boards.odd, boards.queued.length]);
  const rse3 = !inRepo ? [] : RSE3.filter(c => { const f = path.join(root, boards.paths[c] || 'none'); if (!here.existsSync(f)) return true; const h = here.readFileSync(f, 'utf8'); return !h.slice(0, h.indexOf('</head>')).trimEnd().endsWith(HIDE) || here.existsSync(f.replace(/_Board\.html$/, '_staff_sheet.html')) || !here.existsSync(f.replace(/_Board\.html$/, '_give_out_cards.html')); });
  check('the three LAUNCH RSE boards hide their staff buttons, have their cards beside them and no staff sheet page', rse3.length === 0, rse3);
  const fn = await p.evaluate(() => { const codes = Object.keys(MBM_S1_BANK); return { none: codes.filter(c => !mbmSpringWorkHref(c)), live: codes.filter(c => mbmSpringHref(c)).length, later: mbmSpringHref('SCI_GROW_S1_W0' + (MBM_S1_SITE_WEEKS + 1) + '_P1'), other: mbmSpringHref('ART_BUILD_A2_W05_P1') + mbmSpringHref('NOT_A_CODE_S1_W01') + mbmSpringWorkHref('NOT_A_CODE_S1_W01'), wk2: mbmSpringWorkHref('SCI_GROW_S1_W02_P1'), wk1: mbmSpringWorkHref('SCI_GROW_S1_W01_P1'), now: (document.getElementById('nowPacks') || {}).textContent }; });
  check('every spring and carried lesson has a Drive folder for its adapted work', fn.none.length === 0, fn.none);
  const noFolder = await p.evaluate(() => [...new Set(Object.values(QQ).flat())].filter(c => !mbmSpringWorkHref(c)));
  check('and so does every lesson on the spring timetable', noFolder.length === 0, noFolder);
  check('only weeks that are live link to the website', fn.live > 0 && fn.later === '' && fn.other === '', [fn.live, fn.later, fn.other]);
  check('units filed in two places go to the right folder', DRIVE.test(fn.wk1) && DRIVE.test(fn.wk2) && fn.wk1 !== fn.wk2, [fn.wk1, fn.wk2]);
  // Four leftover autumn lessons are filed in Drive with the Spring 1 lessons, so the autumn folder for their subject does not
  // hold them. In Spring 1 each opens its own lesson folder. The other twelve leftover lessons keep their subject's folder and
  // the three LAUNCH RSE lessons keep their own.
  const FOLDER = 'https://drive.google.com/drive/folders/';
  const HELD = { ART_BUILD_A2_W06_P2: '1-XQkq1PBYGbeGyGRqEmmKX1KUWCnLxmg', ART_BUILD_A2_W07_P1: '1wGT4buEFGQBvNMvHr4vVHCwA0YXgY80c', GROW_SCI_A2_W07_P1: '1fA25XxhLQf7fNJc5lrb30S_Eoq0VY4gy', SCI_BUILD_A2_W07_L1: '1WgxNknnhUc9q-NBLqJdXq6rbZBbqe56t' };
  const SUBJECT = { ART_BUILD: '1R9uaFZdambi6hA3i3-Znv4TtPTPpYLid', ART_GROW: '1GCdpojIOoK3uVd5XRAKlb2mSCWDvrLyo', GROW_SCI: '1LUBQL9rIhjqyOhka6ZqN3bvJhHBHtfGA', SCI_BUILD: '1c2U5hUGY0OvByvIF5dj-5uKBhsofXe62', SCI_LAUNCH: '1BpSN26cn_ZlgceU5-9ddFXCmxQXOwd40' };
  const OWN3 = { RSE_LAUNCH_A2_W06: '1p3OFXXiAMCUp6Yuwt1yGvEVT3Gmu88Gd', RSE_LAUNCH_S2_W02: '1Vwm8jYWJwTq7LUZvAZifOLHVzumms-jt', RSE_LAUNCH_S2_W04: '1hTALFFCGi8toXNdWj5lstZEgJtAt-gJ9' };
  const subjectOf = c => c.replace(/_A2_W\d+_[LP]\d+$/, ''), four = Object.keys(HELD), twelve = boards.on.filter(c => !four.includes(c) && !RSE3.includes(c));
  const filed = await p.evaluate(codes => ({
    work: Object.fromEntries(codes.map(c => [c, mbmSpringWorkHref(c)])),
    card: Object.fromEntries(codes.map(c => [c, mbmLessonLinks(c).cards.filter(x => x[0] === 'Rebuilt cards and staff sheet (Drive)').map(x => x[1])])),
    table: typeof MBM_S1_HELD_DRIVE === 'undefined' ? [] : Object.entries(MBM_S1_HELD_DRIVE),
    others: [MBM_S1_DRIVE.f02, MBM_S1_DRIVE.f03].concat(Object.values(MBM_S1_DRIVE.s1), Object.values(MBM_S1_DRIVE.a2), Object.values(MBM_S1_AGREED_EXTRA).map(x => x.drive), Object.values(MBM_S1_PACKS))
  }), boards.on);
  const oneLink = (c, id) => filed.work[c] === FOLDER + id && filed.card[c].length === 1 && filed.card[c][0] === FOLDER + id;
  check('each of the four leftover lessons filed with the spring lessons opens its own Drive folder', four.every(c => boards.on.includes(c) && oneLink(c, HELD[c])), four.map(c => [c, filed.work[c]]));
  check('the page lists those four only, as folder ids', filed.table.length === 4 && filed.table.every(([c, id]) => HELD[c] === id && /^[\w-]{25,}$/.test(id)), filed.table.map(r => r[0]));
  check('the four folders are all different, and none is a folder the page uses for a subject, a unit or another lesson', new Set(Object.values(HELD)).size === 4 && Object.values(SUBJECT).concat(Object.values(OWN3)).every(id => filed.others.includes(id)) && Object.values(HELD).every(id => !filed.others.includes(id)), [new Set(Object.values(HELD)).size, filed.others.length]);
  check('the other twelve leftover lessons keep the folder for their subject', twelve.length === 12 && twelve.every(c => !!SUBJECT[subjectOf(c)] && oneLink(c, SUBJECT[subjectOf(c)])), twelve.filter(c => !oneLink(c, SUBJECT[subjectOf(c)])));
  check('and the three LAUNCH RSE lessons keep their own', RSE3.every(c => oneLink(c, OWN3[c])), RSE3.map(c => filed.work[c].slice(-8)));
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
    // The print desk prints no pupil pack for these three: their rebuilt cards carry the tasks. The staff sheet still has
    // a row for each pupil, with their level, the marker of the card to hand them, the skill and a question to ask.
    await p.evaluate(d => { window.print = () => {}; mbmPupilPrint.day(d); }, when.slice(0, 10));
    await p.clock.runFor(3000); await p.waitForFunction(() => { const d = document.querySelector('#mbmSpringPackDialog iframe'); return d && d.contentDocument && d.contentDocument.querySelector('#rows section.card'); }, null, { timeout: 15000 }).catch(() => {});
    const rseDesk = await p.evaluate(() => {
      const d = document.querySelector('#mbmSpringPackDialog iframe'), doc = d && d.contentDocument; if (!doc || !doc.querySelector('#summary')) return null;
      const q = s => doc.querySelector(s); doc.defaultView.print = () => {};
      const summary = (q('#summary').innerText || '').replace(/\s+/g, ' ');
      q('#preview').click();
      const packs = [...doc.querySelectorAll('#printArea article')].map(a => a.querySelector('header b').textContent);
      q('#back').click(); q('#staff').click();
      const sheet = [...doc.querySelectorAll('#printArea section.guide')].map(g => ({ text: g.innerText.replace(/\s+/g, ' '), pupils: g.querySelectorAll('.guideRow').length, marks: g.querySelectorAll('.gid svg').length }));
      return { summary, packs, sheet };
    });
    const g4 = rseDesk && rseDesk.sheet.find(g => g.text.includes(code));
    check('the print desk prints no pack for ' + code + ' and says its rebuilt cards are used', !!rseDesk && /Period 4 uses rebuilt cards, so no pupil packs print here for it\./.test(rseDesk.summary) && !/No pupil packs here for period 4/.test(rseDesk.summary) && !/original resources for period[^.]*\b4\b/.test(rseDesk.summary) && rseDesk.packs.length > 0 && rseDesk.packs.every(h => !h.includes(code)), rseDesk && [rseDesk.summary.slice(0, 300), rseDesk.packs.length]);
    check('and the staff sheet has a row for each pupil there, with their card marker, the skill and a question', !!g4 && g4.pupils > 0 && g4.marks === g4.pupils && g4.text.includes('Rebuilt lesson · ' + RSE_SKILL[code] + '. Print its cards with the Rebuilt cards link') && g4.text.includes(RSE_CUE[code]) && /Ask privately · /.test(g4.text) && !/undefined|your first step/.test(g4.text), g4 && [g4.pupils, g4.marks, g4.text.slice(0, 260)]);
    if (!taught) folders.push(sl.unit);
    check('no page errors on that Thursday', p.errs.length === 0, p.errs);
    await p.context().close();
  }
  check('each of the three has a Drive folder of its own, not the unit folder', folders.length === 4 && new Set(folders).size === 4, folders.map(f => f.slice(-8)));

  // On the morning each of those four leftover lessons is taught, with the earlier lessons in its list logged as taught, the
  // day card and the opening screen both open that lesson's own Drive folder.
  for (const [when, period, code, earlier] of [['2027-01-11T08:00:00', 5, 'ART_BUILD_A2_W06_P2', [[5, 1]]], ['2027-01-12T08:00:00', 1, 'ART_BUILD_A2_W07_P1', [[5, 1], [11, 5]]], ['2027-01-12T08:00:00', 4, 'GROW_SCI_A2_W07_P1', [[5, 4], [11, 2]]], ['2027-01-13T08:00:00', 4, 'SCI_BUILD_A2_W07_L1', [[6, 4], [11, 3]]]]) {
    p = await open(b, when, S1);
    await p.evaluate(list => { for (const [day, per] of list) { const s = schoolSlots(new Date(2027, 0, day, 11, 45), times).find(r => r.p === per); qqSetManual(s, s.path, 'moved'); } }, earlier);
    await p.reload(); await p.clock.runFor(3000);
    await p.evaluate(() => { document.getElementById('launchTomorrow').click(); document.getElementById('launchTomorrow').click(); }); await p.clock.runFor(800);
    const c = (await cards(p)).find(x => x.code === code);
    const line = await p.evaluate(per => [...document.querySelectorAll('#teachingDay [data-links="day"] .td-line')].filter(l => l.querySelector('strong').textContent.startsWith('P' + per + ' ')).map(l => [...l.querySelectorAll('a')].map(a => [a.textContent, a.href]))[0] || [], period);
    check(code + ' is the lesson in period ' + period + ' that day, and its day card opens its own Drive folder', !!c && c.slot.endsWith('|' + period) && c.links.length === 3 && c.links[2][0] === 'Rebuilt cards and staff sheet (Drive)' && c.links[2][1] === FOLDER + HELD[code], c && [c.slot, c.links[2]]);
    check('and so does the opening screen, beside its rebuilt board and cards', line.length === 3 && line[0][1].endsWith('/' + code + '_Board.html') && line[1][1].endsWith('/' + code + '_give_out_cards.html') && line[2][0] === 'Rebuilt cards and staff sheet (Drive)' && line[2][1] === FOLDER + HELD[code], line.map(a => a[0]));
    check('no page errors that morning', p.errs.length === 0, p.errs);
    await p.context().close();
  }

  // The opening screen lists every period of the day with its lesson and its cards, so they can be opened before school.
  p = await open(b, '2027-01-05T08:00:00', S1);
  const live1 = h => String(h || '').replace(/^file:.*\/(?=(Art|Science|RSE)\/)/, SITE);
  const day = await p.evaluate(() => [...document.querySelectorAll('#teachingDay [data-links="day"] .td-line')].map(l => ({ title: l.querySelector('strong').textContent, links: [...l.querySelectorAll('a')].map(a => [a.textContent, a.href, a.target + ' ' + a.rel]) })));
  check('before school the opening screen lists all six periods, each with a lesson link in a new tab', day.length === 6 && day.every(l => l.links[0][0] === 'Open lesson' && l.links.every(a => a[2] === '_blank noopener noreferrer')), day.map(l => l.title.slice(0, 24) + ' x' + l.links.length));
  const art = day[0] || { links: [] }, hum = day[1] || { links: [] };
  check('a lesson with a rebuilt board links that board, its rebuilt cards and its Drive folder', /^P1 · Creative Arts · BUILD · /.test(art.title) && art.links.map(a => a[0]).join('|') === 'Open lesson|Rebuilt cards|Rebuilt cards and staff sheet (Drive)' && live1(art.links[0][1]) === BOARD + 'Board.html' && live1(art.links[1][1]) === BOARD + 'give_out_cards.html' && DRIVE.test(art.links[2][1]), art);
  check('a Spring 1 lesson links its website page, its printable cards and its Drive folder', /^P2 · Humanities · LAUNCH · /.test(hum.title) && hum.links.map(a => a[0]).join('|') === 'Open lesson|Print cards|Cards and staff sheet (Drive)' && hum.links[0][1] === 'https://madebymatt.uk/spring-1/HUM_LAUNCH_S1_W01/' && hum.links[1][1] === 'https://madebymatt.uk/spring-1/HUM_LAUNCH_S1_W01/sheets.html' && DRIVE.test(hum.links[2][1]), hum);
  check('and no staff sheet page is linked there', day.length === 6 && day.every(l => l.links.every(a => !/staff[-_ ]sheet\.(html|pdf)/i.test(a[1]))), day.length);
  const sets = await p.evaluate(() => { const codes = Object.keys(MBM_S1_BANK).filter(c => /_S1_/.test(c)), all = codes.map(c => mbmLessonLinks(c)); return { n: codes.length, noPage: all.filter(x => !x.page).length, sheets: all.filter(x => x.cards.filter(c => /^https:\/\/madebymatt\.uk\/spring-1\/[A-Z0-9_]+\/sheets\.html$/.test(c[1])).length === 1).length, drive: all.filter(x => x.cards.some(c => /^https:\/\/drive\.google\.com\/drive\/folders\//.test(c[1]))).length, challenge: mbmLessonLinks('CHALLENGE_ALL_S1_W01').cards.map(c => c[0]), rse: mbmLessonLinks('RSE_LAUNCH_S2_W02'), none: mbmLessonLinks('NOT_A_LESSON') }; });
  check('every Spring 1 lesson has a page, one set of printable cards and a Drive folder to link', sets.n === 174 && sets.noPage === 0 && sets.sheets === 174 && sets.drive === 174, [sets.n, sets.noPage, sets.sheets, sets.drive]);
  check('the Challenge award lesson offers its updated cards once', sets.challenge.join('|') === 'Updated cards|Cards and staff sheet (Drive)', sets.challenge);
  check('an early LAUNCH RSE lesson offers its rebuilt cards, and an unknown code offers nothing', sets.rse.rebuilt === true && sets.rse.cards[0][0] === 'Rebuilt cards' && /RSE_LAUNCH_S2_W02_give_out_cards\.html$/.test(sets.rse.cards[0][1]) && sets.none.page === '' && sets.none.cards.length === 0, [sets.rse.cards.map(c => c[0]), sets.none]);
  // The older per-pupil pack links used to open the old page. For a rebuilt lesson they open its rebuilt cards.
  const packLinks = await p.evaluate(() => [...document.querySelectorAll('#teachingDay details')].filter(d => /^Adaptations and print changes/.test(d.querySelector('summary').textContent)).flatMap(d => [...d.querySelectorAll('a')].map(a => [a.textContent, a.getAttribute('href')])));
  check('pack links for a rebuilt lesson open its rebuilt cards, never the old page', packLinks.length > 0 && packLinks.every(a => a[0] === 'Rebuilt cards' && /_(P1)_give_out_cards\.html$/.test(a[1]) && !/#mbm-packs/.test(a[1])), packLinks.slice(0, 2));

  // The print desk holds packs made from a carried lesson's old page. Those no longer match its rebuilt board, so none print.
  // The desk says where the cards are, and the staff sheet keeps each pupil's level, support and question for that lesson.
  await p.evaluate(() => { window.print = () => {}; mbmPupilPrint.day('2027-01-05'); });
  await p.clock.runFor(3000); await p.waitForFunction(() => { const d = document.querySelector('#mbmSpringPackDialog iframe'); return d && d.contentDocument && d.contentDocument.querySelector('#rows section.card'); }, null, { timeout: 15000 }).catch(() => {});
  const desk = await p.evaluate(() => {
    const doc = document.querySelector('#mbmSpringPackDialog iframe').contentDocument, q = s => doc.querySelector(s);
    doc.defaultView.print = () => {};
    const rows = [...doc.querySelectorAll('#rows section.card')].map(c => ({ see: !c.querySelector('button').hidden, note: (c.querySelector('.cardsNote') || {}).textContent || '' }));
    q('#preview').click();
    const packs = [...doc.querySelectorAll('#printArea article')].map(a => a.querySelector('header b').textContent);
    q('#back').click(); q('#staff').click();
    const sheet = [...doc.querySelectorAll('#printArea section.guide')].map(g => ({ text: g.innerText.replace(/\s+/g, ' '), pupils: g.querySelectorAll('.guideRow').length, marks: g.querySelectorAll('.gid svg').length }));
    return { count: q('#count').textContent, summary: q('#summary').textContent, rows, packs, sheet };
  });
  const onCards = desk.rows.filter(r => r.note), rebuiltSheets = desk.sheet.filter(g => /ART_BUILD_A2_W05_P1|GROW_SCI_A2_W05_P1/.test(g.text)), otherSheets = desk.sheet.filter(g => !rebuiltSheets.includes(g));
  check('the print desk counts pupils on rebuilt cards apart from the packs it prints', onCards.length > 0 && desk.count === (desk.rows.length - onCards.length) + ' of ' + (desk.rows.length - onCards.length) + ' packs · ' + onCards.length + ' on rebuilt cards', desk.count);
  check('and says so, with where to print the cards', /Periods 1, 4 use rebuilt cards, so no pupil packs print here for them\. Print the cards with the Rebuilt cards link for each lesson\. The staff sheet shows which card each pupil gets\./.test(desk.summary), desk.summary.slice(0, 400));
  check('a pupil in a rebuilt lesson has no old pack to open, and is told which card to give', onCards.every(r => !r.see && /^Rebuilt lesson · give this pupil the (Supported|Guided|Independent) rebuilt card\. No pack prints here\.$/.test(r.note)) && desk.rows.filter(r => !r.note).every(r => r.see), onCards.slice(0, 1));
  check('no pack from the old page prints for a rebuilt lesson; the other periods still print', desk.packs.length === desk.rows.length - onCards.length && desk.packs.length > 0 && desk.packs.every(t => / · Spring 1 · Week 1 · /.test(t) && !/_A2_/.test(t)), desk.packs.slice(0, 2));
  check('the staff sheet still covers every period, with one row for each pupil', desk.sheet.length === 6 && rebuiltSheets.length === 2 && desk.sheet.reduce((n, g) => n + g.pupils, 0) === desk.rows.length, desk.sheet.map(g => g.pupils));
  check('for a rebuilt lesson it names the rebuilt cards and marks each pupil’s card', rebuiltSheets.every(g => /Rebuilt lesson · [^.]+\. Print its cards with the Rebuilt cards link and give each pupil the card with their marker\./.test(g.text) && g.marks === g.pupils && g.pupils > 0 && /Ask privately · /.test(g.text)), rebuiltSheets.map(g => [g.pupils, g.marks]));
  check('and leaves out the old page’s shared task', rebuiltSheets.every(g => !/four-group matches|Match Steps 1, 2, 3, and 4/.test(g.text)) && otherSheets.every(g => g.marks === 0 && !/Rebuilt lesson/.test(g.text)), rebuiltSheets.map(g => g.text.slice(0, 120)));
  await p.evaluate(() => document.querySelector('#mbmSpringPackDialog').close());

  // Staff copies made from the steps stored in this page leave those steps out for a rebuilt lesson, as the board does.
  const cover = await p.evaluate(async () => {
    let file = null; window.downloadFile = f => { file = f; };
    document.getElementById('aaaCoverSheetBtn').click();
    const html = file ? await file.text() : '', old = (readBoardPresets().ART_BUILD_A2_W05_P1 || {}).chunks || [];
    return { made: /ART_BUILD_A2_W05_P1/.test(html), stored: old.length, shown: old.filter(c => html.includes(escapeHTML(mbmCardStep(c)))).length, kept: mbmOwnBoardSteps('ART_BUILD_A2_W05_P1', readBoardPresets()) === null, heading: /Chunked Lesson Steps \(Supported · Guided · Independent\)<\/h3>/.test(document.documentElement.innerHTML) && !/★ Aspire\)<\/h3>/.test(document.documentElement.innerHTML) };
  });
  check('the cover sheet lists a rebuilt lesson without the steps stored for its old page', cover.made && cover.stored === 4 && cover.shown === 0 && cover.kept, cover);
  check('and the observer snapshot names the three levels as Supported, Guided, Independent', cover.heading, cover.heading);
  check('no page errors before school', p.errs.length === 0, p.errs);
  await p.context().close();

  // During a lesson the main button still opens the built-in board. The lesson's own page and cards sit on the row below it.
  p = await open(b, '2027-01-05T11:45:00', S1);
  await p.evaluate(() => { const t = [...document.querySelectorAll('#teachingDay .td-nav button')].find(x => x.textContent.trim() === 'Lesson'); if (t) t.click(); }); await p.clock.runFor(800);
  const live = await p.evaluate(() => { const d = document.getElementById('teachingDay'), r = d.querySelector('[data-links="lesson"]'); return { hot: [...d.querySelectorAll('.td-body .hot')].map(x => x.tagName + ' ' + x.textContent), links: r ? [...r.querySelectorAll('a')].map(a => [a.textContent, a.getAttribute('href')]) : [] }; });
  check('during a lesson the Lesson tab keeps Open lesson and adds the lesson page and its cards', live.hot[0] === 'BUTTON Open lesson' && live.links.map(a => a[0]).join('|') === 'Lesson page|Rebuilt cards|Rebuilt cards and staff sheet (Drive)' && /\/GROW_SCI_A2_W05_P1_Board\.html$/.test(live.links[0][1]) && /\/GROW_SCI_A2_W05_P1_give_out_cards\.html$/.test(live.links[1][1]) && DRIVE.test(live.links[2][1]), live);
  check('no page errors during the lesson', p.errs.length === 0, p.errs);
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
  const autumnRse = await p.evaluate(() => [mbmLocalLessonPath('RSE_LAUNCH_A2_W06'), mbmLocalLessonPath('RSE_LAUNCH_S2_W02'), mbmLocalLessonPath('RSE_LAUNCH_S2_W04')]);
  check('and so does LAUNCH RSE, with no Spring 2 lesson open early', /\/RSE_LAUNCH_A2_W06\.html$/.test(autumnRse[0]) && autumnRse[1] === '' && autumnRse[2] === '', autumnRse);
  const autumnDesk = await p.evaluate(() => ({ own: mbmLessonLinks('ART_BUILD_A2_W05_P1'), rows: document.querySelectorAll('#teachingDay [data-links]').length, steps: (mbmOwnBoardSteps('ART_BUILD_A2_W05_P1', readBoardPresets()) || {}).chunks || [] }));
  check('in autumn the opening screen has no card links, and a lesson keeps the steps stored for its page', /\/ART_BUILD_A2_W05_P1\.html$/.test(autumnDesk.own.page) && autumnDesk.own.rebuilt === false && autumnDesk.own.cards.length === 0 && autumnDesk.rows === 0 && autumnDesk.steps.length === 4, [autumnDesk.own, autumnDesk.rows, autumnDesk.steps.length]);
  // The four lessons filed with the spring lessons open their own Drive folder in Spring 1 only. In autumn, and in Spring 2,
  // the page gives each the folder it gave before.
  const heldElsewhere = await p.evaluate(codes => { const was = termCfg.termCode, out = { term: was, autumn: codes.map(c => mbmSpringWorkHref(c)) }; termCfg.termCode = 'S2'; out.spring2 = codes.map(c => mbmSpringWorkHref(c)); termCfg.termCode = was; out.back = termCfg.termCode; return out; }, four);
  check('outside Spring 1 those four keep the folder for their subject', heldElsewhere.term === 'A2' && heldElsewhere.back === 'A2' && four.every((c, i) => heldElsewhere.autumn[i] === FOLDER + SUBJECT[subjectOf(c)] && heldElsewhere.spring2[i] === FOLDER + SUBJECT[subjectOf(c)]), [heldElsewhere.term, heldElsewhere.autumn.map(f => f.slice(-8)), heldElsewhere.spring2.map(f => f.slice(-8))]);
  check('no page errors in autumn', p.errs.length === 0, p.errs);
  await p.context().close();
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
