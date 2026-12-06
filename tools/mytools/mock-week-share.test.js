// "Share with pupils" in the mock week panel (7 to 14 Dec 2026): every pupil page in the panel, and the loose-end
// challenges, can be shown as a large address (a short one for the loose-end page), copied, put in an email draft,
// shown full screen on the board, or scanned from an offline QR. Nothing is stored and nothing is sent by the page.
// Fun slots with nothing to open offer the loose-end challenges; Mon 14 P5 RE reuses the Mon 7 festive quiz.
const { chromium } = require('playwright');
const path = require('path'); const fs = require('fs');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
const REPO = path.resolve(__dirname, '../..');
const LOOSE = 'https://madebymatt.uk/Lessons/Revision/Autumn_2_2026-27/Mock_week/Loose_End_Challenges.html';
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(g).slice(0, 300) + (ok ? '' : ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await b.newPage({ viewport: { width: 1366, height: 768 } }); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T13:00:00') });
  await p.goto('file://' + TARGET); await p.evaluate(() => localStorage.setItem('mbm_page_tour_done_v1', '1')); await p.reload(); await p.waitForTimeout(1000);
  await p.evaluate(() => { window.__copied = null; Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: s => { window.__copied = s; return Promise.resolve(); } } }); });
  const keys0 = await p.evaluate(() => Object.keys(localStorage).sort());
  const box = () => p.evaluate(() => { const s = document.getElementById('mbmMockWeekShare'); const r = s.getBoundingClientRect();
    return { breaks: document.querySelectorAll('#mbmMockWeekShareAddr wbr').length, shown: !s.hidden && !!s.getClientRects().length, title: document.getElementById('mbmMockWeekShareTitle').innerText, addr: document.getElementById('mbmMockWeekShareAddr').innerText,
      long: document.getElementById('mbmMockWeekShareLong').innerText, qr: !!s.querySelector('#mbmMockWeekShareQr svg path[d^="M"]'), mail: document.getElementById('mbmMockWeekShareMail').getAttribute('href'),
      inLi: !!s.closest('li'), board: s.classList.contains('mw-board'), w: Math.round(r.width), h: Math.round(r.height), addrPx: parseFloat(getComputedStyle(document.getElementById('mbmMockWeekShareAddr')).fontSize),
      focus: document.activeElement && document.activeElement.id }; });

  // the loose-end line
  await p.click('#mbmMockWeekLooseShare'); await p.waitForTimeout(100);
  let s = await box();
  check('loose-end: share box opens under the line with the short address and a QR', [s.shown, s.inLi, s.addr, s.qr, s.focus], [true, false, 'madebymatt.uk/Lessons/extra', true, 'mbmMockWeekShareCopy']);
  check('loose-end: the full address is shown too', s.long, 'Opens ' + LOOSE.replace('https://', ''));
  check('the QR fits the short address (offline encoder, version 9 or below)', await p.evaluate(() => { const q = mbmQrMatrix('https://madebymatt.uk/Lessons/extra/'); return !!q && q.ver <= 9; }), true);
  await p.click('#mbmMockWeekShareCopy'); await p.waitForTimeout(100);
  check('Copy link copies the full page address and says so', [await p.evaluate(() => window.__copied), /copied/i.test(await p.innerText('#mbmMockWeekShareMsg'))], [LOOSE, true]);
  check('Email draft is a mailto with the address in the body and no recipient', [s.mail.startsWith('mailto:?subject='), decodeURIComponent(s.mail).includes(LOOSE)], [true, true]);
  await p.click('#mbmMockWeekShareBoard'); await p.waitForTimeout(100);
  s = await box();
  check('Show on the board: full screen, large address', [s.board, s.w, s.h, s.addrPx >= 32], [true, 1366, 768, true]);
  await p.keyboard.press('Escape'); await p.waitForTimeout(100);
  s = await box();
  check('Escape leaves board view and keeps the box open', [s.board, s.shown], [false, true]);
  await p.click('#mbmMockWeekShareClose'); await p.waitForTimeout(100);
  s = await box();
  check('Close hides it and gives focus back to the button', [s.shown, s.focus], [false, 'mbmMockWeekLooseShare']);

  // a slot's pupil page: Mon 7 P5 RE festive quiz is "now" at 13:00
  const rowBtn = await p.evaluateHandle(() => Array.from(document.querySelectorAll('#mbmMockWeekNow li')).find(li => /P5/.test(li.innerText) && /RE/.test(li.innerText)).querySelector('button.mw-sharebtn'));
  await rowBtn.click(); await p.waitForTimeout(100);
  s = await box();
  check('slot: the box opens inside that row with the page address', [s.shown, s.inLi, s.addr], [true, true, 'madebymatt.uk/Lessons/Revision/Autumn_2_2026-27/Mock_week/P5_LAUNCH_RE_Lights_in_the_Dark_Quiz.html']);
  check('slot: the long address breaks at its slashes, not mid-word', s.breaks, 5);
  check('slot: what pupils see has no period code or group word', [s.title, /\b(BUILD|GROW|LAUNCH)\b|[◆▲★]|\bP\d\b/.test(s.title + decodeURIComponent(s.mail.split('&body=')[0]))], ['Share with pupils: RE - Lights in the Dark festive quiz', false]);
  await p.clock.runFor(61000); await p.waitForTimeout(100);
  check('the minute refresh does not close an open share box', (await box()).shown, true);
  await p.click('#mbmMockWeekDays button[data-day="2026-12-09"]'); await p.waitForTimeout(100);
  check('picking another day closes the box and puts it back', [(await box()).shown, await p.evaluate(() => document.getElementById('mbmMockWeekShare').previousElementSibling.id)], [false, 'mbmMockWeekLoose']);

  // fun slots with nothing to open, and Mon 14 P5 RE
  const slot = (day, pl) => p.evaluate(([day, pl]) => { window.__mbmMockWeek.render(); const D = window.__mbmMockWeek.data; const r = D.days[day].find(x => x.pl === pl); return r && { x: r.x || 0, l: r.l, f: !!r.f }; }, [day, pl]);
  check('fun slots with nothing to open offer the loose-end challenges', [await slot('2026-12-09', 'P6'), await slot('2026-12-10', 'P5 and P6'), await slot('2026-12-11', 'P3'), await slot('2026-12-14', 'P3')].map(r => r && r.x), [1, 1, 1, 1]);
  check('Mon 14 P5 RE opens the Mon 7 festive quiz', await slot('2026-12-14', 'P5'), { x: 0, l: 'https://madebymatt.uk/Lessons/Revision/Autumn_2_2026-27/Mock_week/P5_LAUNCH_RE_Lights_in_the_Dark_Quiz.html', f: true });
  const wed = await p.evaluate(() => { const li = Array.from(document.querySelectorAll('#mbmMockWeek li')).find(li => /P6/.test(li.textContent) && /Vocational/.test(li.textContent));
    const a = li && Array.from(li.querySelectorAll('a')).find(a => /Loose-end/.test(a.textContent)); return [!!a && a.getAttribute('href'), !!(li && li.querySelector('button.mw-sharebtn'))]; });
  check('the five fun slots also link the "what to run" ideas Doc', await p.evaluate(() => { const D = window.__mbmMockWeek.data; return [['2026-12-09','P6'],['2026-12-10','P5 and P6'],['2026-12-11','P3'],['2026-12-14','P3'],['2026-12-14','P5']].map(([d, pl]) => /^https:\/\/docs\.google\.com\/document\/d\/[\w-]+\/edit$/.test((D.days[d].find(x => x.pl === pl) || {}).i || '')); }), [true, true, true, true, true]);
  check('Wed 9 P6 row shows the loose-end link and a share button (closed "Rest of the day" list, so textContent)', wed, [LOOSE, true]);

  // Board Club (teacher-led) on the twelve relaxed fun or quiz slots, never Thursday afternoon, and on the Finished early line
  const bc = await p.evaluate(() => { const D = window.__mbmMockWeek.data; const out = []; Object.keys(D.days).forEach(d => D.days[d].forEach(r => { if (r.b) out.push(d.slice(8) + ' ' + r.pl); })); return out; });
  check('Board Club sits on the twelve relaxed slots and not on Thu 10', bc, ['07 P4', '07 P5', '07 P6', '08 P4', '08 P5', '09 P3', '09 P4', '09 P5', '09 P6', '11 P3', '14 P3', '14 P5']);
  check('Board Club is one tap from the Finished early line, in this repository', [await p.evaluate(() => { const a = document.getElementById('mbmMockWeekBoardClub'); return a && a.closest('#mbmMockWeekLoose') && a.getAttribute('href'); }), fs.existsSync(path.join(REPO, 'Revision/Autumn_2_2026-27/Mock_week/Board_Club.html'))], ['https://madebymatt.uk/Lessons/Revision/Autumn_2_2026-27/Mock_week/Board_Club.html', true]);

  // topic checks and assessments: share at the start of the slot
  await p.click('#mbmMockWeekDays button[data-day="2026-12-07"]'); await p.waitForTimeout(100);
  const warn = await p.evaluate(() => { const D = window.__mbmMockWeek.data; const r = D.days['2026-12-07'].find(x => /assessment/.test(x.kind) && x.l);
    if (!r) return 'no live assessment row';
    const li = Array.from(document.querySelectorAll('#mbmMockWeek li')).find(li => Array.from(li.querySelectorAll('a')).some(a => a.getAttribute('href') === r.l));
    if (!li) return 'row not shown'; li.querySelector('button.mw-sharebtn').click(); return document.getElementById('mbmMockWeekShareMsg').textContent; });
  check('a check or assessment says to share it when the slot starts', warn, 'Share this when the slot starts: the answers show on its end screen.');
  await p.evaluate(() => document.getElementById('mbmMockWeekShareClose').click());

  // the short address
  const red = fs.readFileSync(path.join(REPO, 'extra/index.html'), 'utf8');
  check('the short address page sends pupils to the loose-end page, which is in this repository',
    [/location\.replace\('\.\.\/Revision\/Autumn_2_2026-27\/Mock_week\/Loose_End_Challenges\.html'/.test(red), /noindex/.test(red), fs.existsSync(path.join(REPO, 'Revision/Autumn_2_2026-27/Mock_week/Loose_End_Challenges.html'))], [true, true, true]);

  // phone
  await p.setViewportSize({ width: 412, height: 860 }); await p.click('#mbmMockWeekDays button[data-day="2026-12-07"]').catch(() => {});
  if (!(await p.evaluate(() => document.getElementById('mbmMockWeek').classList.contains('mw-open')))) await p.click('#mbmMockWeekToggle');
  await p.waitForTimeout(100); await p.click('#mbmMockWeekLooseShare'); await p.waitForTimeout(100);
  s = await box();
  check('phone: the box fits the screen with no sideways scroll', [s.shown, s.w <= 412, await p.evaluate(() => document.scrollingElement.scrollWidth <= 412)], [true, true, true]);
  await p.click('#mbmMockWeekShareBoard'); await p.waitForTimeout(100);
  s = await box();
  check('phone: board view covers the screen', [s.board, s.w, s.h], [true, 412, 860]);
  await p.click('#mbmMockWeekShareBoard'); await p.click('#mbmMockWeekShareClose');

  check('nothing new is stored', (await p.evaluate(() => Object.keys(localStorage).sort())).filter(k => !keys0.includes(k) && /share|mock/i.test(k)), []);
  check('plain words, no games wording', /\bgames?\b|\bplayers?\b/i.test(await p.evaluate(() => document.getElementById('mbmMockWeek').innerText)), false);
  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
