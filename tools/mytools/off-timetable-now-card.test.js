// The Now card in an off-timetable slot (Countdown week, mock mornings). The usual lesson is not running there and
// no catch-up is owed, so the card must not say "Since you last taught this group ... Print bridge" or
// "Different start for N ... bridge first". A normal slot for the same group keeps both. Fictional data only:
// one pupil is marked out and one "Not yet" in a normal lesson on Mon 30 Nov, using the page's own buttons.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 220)); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const b = await chromium.launch();
  const p = await (await b.newContext({ viewport: { width: 1366, height: 768 } })).newPage();
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-11-30T09:40:00') });
  await p.goto('file://' + TARGET);
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); });
  await p.reload(); await sleep(800); await p.clock.runFor(3000);
  const seeded = await p.evaluate(() => {
    const s = currentActiveSlot(new Date()).slot;
    markPupilOutToday(2, s.w, s.day, 'brief');
    document.querySelector('[data-brief-tally="6:again"]').click();
    return { slot: [s.w, s.day, s.p, s.path, s.subject].join(' '), marks: Object.keys(JSON.parse(localStorage.getItem('mbm_catchup_tracker_v1') || '{}').marks || {}).length };
  });
  check('set-up: a normal Mon 30 Nov lesson holds one pupil out and one "Not yet"', seeded.marks >= 2, seeded);
  const look = async when => {
    await p.clock.setFixedTime(new Date(when)); await p.reload(); await sleep(800); await p.clock.runFor(61000); await sleep(300);
    return p.evaluate(() => {
      const s = currentActiveSlot(new Date()).slot, since = document.getElementById('aaaSinceLast'), starts = document.getElementById('aaaNextUpStarts');
      return { title: document.getElementById('aaaNextUpTitle').innerText, off: !!(s && mbmOffTimetableSlot(s.w, s.day, s.p)),
        since: since.hidden ? '' : since.innerText.replace(/\s+/g, ' '), sinceItems: document.getElementById('aaaSinceLastList').children.length,
        starts: starts.hidden ? '' : starts.innerText.replace(/\s+/g, ' ') };
    });
  };
  const usual = await look('2026-12-02T13:50:00');
  check('usual slot, same group and subject: not off timetable', usual.off === false && /Vocational/.test(usual.title), usual.title);
  check('usual slot keeps "Since you last taught this group"', /Since you last taught/.test(usual.since), usual.since.slice(0, 60));
  check('usual slot keeps "Different start ... bridge first"', /Different start for 2/.test(usual.starts) && /bridge first/.test(usual.starts), usual.starts);
  const cd = await look('2026-12-14T09:40:00');
  check('Countdown Mon 14 Dec P1: off timetable, same group and subject', cd.off === true && /Off timetable/.test(cd.title) && /Vocational/.test(cd.title), cd.title);
  check('Countdown slot: no "Since you last taught" box', cd.since === '' && cd.sinceItems === 0, [cd.since.slice(0, 60), cd.sinceItems]);
  check('Countdown slot: no "Different start ... bridge first"', cd.starts === '', cd.starts);
  const again = await look('2026-12-14T09:40:30');
  check('Countdown slot: still nothing after a reload', again.since === '' && again.starts === '', [again.since, again.starts]);
  const back = await look('2027-01-04T09:40:00');
  check('first day of the next half term: no page error and a title', !!back.title, back.title);
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
