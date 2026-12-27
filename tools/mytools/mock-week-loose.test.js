// The mock week panel's "Finished early?" line (7 to 14 Dec 2026): one tap from My tools to the loose-end challenges
// page on the site, and to the Drive copy with the print pack. Visible without opening anything on a laptop; on a phone
// it sits inside the panel's one bar until tapped, so Open lesson is not pushed down. No pupil data.
const { chromium } = require('playwright');
const path = require('path'); const fs = require('fs');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
const REPO = path.resolve(__dirname, '../..');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(g).slice(0, 300) + (ok ? '' : ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await b.newPage({ viewport: { width: 1366, height: 768 } }); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-08T11:45:00') });
  await p.goto('file://' + TARGET); await p.evaluate(() => localStorage.setItem('mbm_page_tour_done_v1', '1')); await p.reload(); await p.waitForTimeout(1000);
  const read = () => p.evaluate(() => { const box = document.getElementById('mbmMockWeek'), line = document.getElementById('mbmMockWeekLoose');
    const live = document.getElementById('mbmMockWeekLooseLive'), drive = document.getElementById('mbmMockWeekLooseDrive');
    return { inPanel: !!(line && box.contains(line)), shown: !!(line && line.getClientRects().length && live.getBoundingClientRect().height >= 44), live: live && live.getAttribute('href'), drive: drive && drive.getAttribute('href'),
      newTab: [live, drive].every(a => a && a.target === '_blank' && /noopener/.test(a.rel)), text: line && line.innerText.replace(/\s+/g, ' ').trim(), openTop: Math.round(document.getElementById('aaaNextUpOpenBtn').getBoundingClientRect().top) }; });
  const d = await read();
  check('laptop: the line sits in the mock week panel and shows without opening anything', [d.inPanel, d.shown, d.newTab], [true, true, true]);
  check('laptop: it opens the loose-end challenges page on the site and the Drive folder', [d.live, /^https:\/\/drive\.google\.com\/drive\/folders\/[\w-]+$/.test(d.drive)], ['https://madebymatt.uk/Lessons/Revision/Autumn_2_2026-27/Mock_week/Loose_End_Challenges.html', true]);
  check('the page it opens is in this repository, with the ten pages it links to', fs.existsSync(path.join(REPO, 'Revision/Autumn_2_2026-27/Mock_week/Loose_End_Challenges.html'))
    && ['Lantern_Grid', 'Snow_Path', 'Circuit_Fixer', 'Code_Breaker', 'Target_Number', 'Bridge_Budget', 'Pixel_Studio', 'Order_Up', 'Think_Deck', 'Match_Up'].every(n => fs.existsSync(path.join(REPO, 'Revision/Autumn_2_2026-27/Mock_week/' + n + '.html'))), true);
  check('plain words, no games wording', [/Finished early\?/.test(d.text), /\bgames?\b|\bplayers?\b/i.test(d.text)], [true, false]);
  await p.setViewportSize({ width: 412, height: 860 });
  const ph = await read();
  check('phone: hidden inside the closed bar, Open lesson still on the first screen', [ph.shown, ph.openTop < 860], [false, true]);
  await p.click('#mbmMockWeekToggle'); await p.waitForTimeout(100);
  const ph2 = await read();
  check('phone: shown once the bar is tapped', ph2.shown, true);
  await p.clock.setFixedTime(new Date('2026-12-15T09:00:00')); await p.reload(); await p.waitForTimeout(800);
  check('after 14 Dec the panel, and the line with it, is hidden', await p.evaluate(() => { const l = document.getElementById('mbmMockWeekLoose'); return !l || !l.getClientRects().length; }), true);
  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
