// "Check pupil window" while the board countdown is running. The pupil window is synced once a second and the
// countdown ticks in between, so a single look could land in the gap and say "unconfirmed" when the two screens
// agree. The check now sends the board state again and looks once more. A closed pupil window still reads as
// unconfirmed. This suite opens the page as a file, where the pupil window used to receive no updates at all, so it
// also proves the pupil countdown moves. Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 200)); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto('file://' + TARGET);
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); });
  await p.reload(); await sleep(1500);
  await p.evaluate(() => openBoardDialog());
  const [pop] = await Promise.all([ctx.waitForEvent('page'), p.click('#boardPopoutBtn')]);
  await sleep(1200);
  const status = async () => { await p.evaluate(() => document.getElementById('mbmCheckPupilWindow').click()); await sleep(320); return p.evaluate(() => document.getElementById('mbmBoardWindowStatus').textContent); };
  check('timer stopped: the pupil window matches', /matches/.test(await status()), await status());
  const first = await pop.evaluate(() => document.getElementById('pbDigits').textContent);
  await p.evaluate(() => document.getElementById('boardStartPauseBtn').click());
  const seen = []; for (let i = 0; i < 20; i++) { seen.push(/matches/.test(await status())); await sleep(130); }
  check('timer running: 20 checks in a row all settle on "matches"', seen.every(Boolean), seen.filter(Boolean).length + '/20');
  const later = await pop.evaluate(() => document.getElementById('pbDigits').textContent);
  check('opened as a file: the pupil countdown moves with the board', first !== later, [first, later]);
  check('the staff receipt line carries the same result', /matches/.test(await p.evaluate(() => document.getElementById('mbmDeskReceiptStatus').textContent)), await p.evaluate(() => document.getElementById('mbmDeskReceiptStatus').textContent.replace(/^[\d:]+ · /, '')));
  await p.evaluate(() => document.getElementById('boardStartPauseBtn').click());
  await pop.close(); await sleep(300);
  check('pupil window closed: unconfirmed, and it stays unconfirmed', /unconfirmed/.test(await status()), await status());
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
