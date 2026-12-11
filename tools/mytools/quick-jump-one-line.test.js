// Quick jump stays on one line: on a laptop (1024 px and wider) every tab's Quick jump row fits on one line
// with nothing hidden; on narrower screens it stays one line and scrolls sideways instead of wrapping.
// Fictional data only (an empty device).
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 220)); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  for (const [w, h] of [[1920, 1080], [1366, 768], [1024, 768], [768, 1024], [412, 880]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h } });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
    await p.clock.install({ time: new Date('2026-12-15T10:10:00') });
    await p.goto('file://' + TARGET);
    await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); });
    await p.reload(); await p.clock.runFor(2500);
    for (const tab of ['now', 'day', 'aid', 'tools']) {
      await p.evaluate(t => document.querySelector('[data-ws-tab="' + t + '"]').click(), tab); await p.clock.runFor(300);
      const row = await p.evaluate(() => {
        const bar = document.getElementById('mbmContextBar'); const chips = [...bar.querySelectorAll('.mbm-ctx-chip')];
        return { chips: chips.length, rows: new Set(chips.map(c => Math.round(c.getBoundingClientRect().top))).size, sw: bar.scrollWidth, cw: bar.clientWidth,
          minH: Math.min(...chips.map(c => Math.round(c.getBoundingClientRect().height))), register: chips.some(c => /Register$/.test(c.textContent.trim())) };
      });
      check(w + ' ' + tab + ': Quick jump is one line', row.chips > 0 && row.rows === 1, row);
      if (w >= 1024) check(w + ' ' + tab + ': nothing hidden off the end', row.sw <= row.cw + 1, row);
      check(w + ' ' + tab + ': Register chip still there, chips still at least 32 px tall', row.register && row.minH >= 32, row);
    }
    await ctx.close();
  }
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
