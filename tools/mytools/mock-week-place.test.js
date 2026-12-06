// Where the mock week panel sits (7 to 14 Dec 2026): under the next-lesson strip at every width, so nothing it
// shows can push Open lesson down. On a laptop the radar strip sits between them and the panel still starts on the
// first screen; on a phone the panel is one bar straight under the strip until tapped. Read straight after a resize, with no
// wait, because that is how the mid-lesson suite reads the page. No pupil data.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(g).slice(0, 300) + (ok ? '' : ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await b.newPage({ viewport: { width: 1366, height: 768 } }); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:28:00') });
  await p.goto('file://' + TARGET); await p.evaluate(() => localStorage.setItem('mbm_page_tour_done_v1', '1')); await p.reload(); await p.waitForTimeout(1000);
  const read = () => p.evaluate(() => { const g = i => document.getElementById(i).getBoundingClientRect(); const box = g('mbmMockWeek'), strip = g('aaaNextUpStrip'), open = g('aaaNextUpOpenBtn');
    return { under: box.top >= strip.bottom, gap: Math.round(box.top - strip.bottom), boxH: Math.round(box.height), openAboveBox: open.bottom <= box.top, openTop: Math.round(open.top), openPageTop: Math.round(open.top + window.scrollY), boxTop: Math.round(box.top),
      title: document.getElementById('mbmMockWeekTitle').innerText, rows: [...document.querySelectorAll('#mbmMockWeekNow li')].filter(li => li.getClientRects().length).length, sw: document.documentElement.scrollWidth }; });
  const desk = await read();
  check('desk: panel under the next-lesson strip and starting on the first screen, rows showing', [desk.under, desk.boxTop < 768, desk.openAboveBox, desk.rows > 0, /Mock week · Monday 7 Dec/.test(desk.title)], [true, true, true, true, true]);
  check('desk: the panel starts on the first screen', desk.boxTop < 768, true);
  await p.setViewportSize({ width: 412, height: 860 });
  const phone = await read();
  check('phone, read at once after narrowing: one bar under the strip, Open lesson above it and on the first screen', [phone.under, phone.boxH > 0 && phone.boxH <= 120, phone.rows, phone.openAboveBox, phone.openTop < 860, phone.sw <= 412], [true, true, 0, true, true, true]);
  await p.click('#mbmMockWeekToggle');
  const opened = await read();
  check('phone: tapping the bar shows the files, still under the strip, Open lesson not moved', [opened.rows > 0, opened.under, opened.openPageTop === phone.openPageTop], [true, true, true]);
  check('no page errors', errs, []);
  await b.close(); console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
