// Mock week panel, two tidy-ups (7 to 14 Dec 2026): a slot row never shows a builder's working note or a Drive id, and
// the "Share with pupils" box opens with its title and address in view, clear of the sticky top bar on a laptop.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(g).slice(0, 300) + (ok ? '' : ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  for (const [w, h] of [[1366, 768], [1280, 720], [412, 860]]) {
    const p = await b.newPage({ viewport: { width: w, height: h } }); p.on('pageerror', e => errs.push(e.message));
    await p.clock.install({ time: new Date('2026-12-07T09:35:00') });
    await p.goto('file://' + TARGET); await p.evaluate(() => localStorage.setItem('mbm_page_tour_done_v1', '1')); await p.reload(); await p.waitForTimeout(1000);
    if (w === 1366) {
      const notes = await p.evaluate(() => { const D = window.__mbmMockWeek.data; const all = []; Object.values(D.days).concat([D.spare]).forEach(rs => rs.forEach(r => all.push(r.n || ''))); return all; });
      check('no row shows a working note, a folder path or a Drive id', notes.filter(n => /lesson swap|web_pupil|frozen|[\w-]{25,}/i.test(n)), []);
    }
    if (w === 412 && !(await p.evaluate(() => document.getElementById('mbmMockWeek').classList.contains('mw-open')))) await p.click('#mbmMockWeekToggle');
    const see = async (label) => { await p.waitForTimeout(150); const r = await p.evaluate(() => {
        const top = el => Math.round(el.getBoundingClientRect().top), bot = el => Math.round(el.getBoundingClientRect().bottom);
        const title = document.getElementById('mbmMockWeekShareTitle'), addr = document.getElementById('mbmMockWeekShareAddr');
        const cover = (el) => { const r = el.getBoundingClientRect(); const hit = document.elementFromPoint(r.left + 12, r.top + r.height / 2); return !!hit && (hit === el || el.contains(hit) || hit.closest('#mbmMockWeekShare') !== null); };
        return { open: !document.getElementById('mbmMockWeekShare').hidden, titleSeen: cover(title), addrSeen: cover(addr), inView: top(title) >= 0 && bot(addr) <= window.innerHeight }; });
      check(w + ': ' + label + ': title and address are in view, not under the top bar', r, { open: true, titleSeen: true, addrSeen: true, inView: true }); };
    await p.click('#mbmMockWeekLooseShare'); await see('Finished early line');
    await p.evaluate(() => document.getElementById('mbmMockWeekShareClose').click());
    const rowBtn = await p.evaluateHandle(() => { const bs = document.querySelectorAll('#mbmMockWeekNow li button.mw-sharebtn'); return bs[bs.length - 1]; });
    await rowBtn.click(); await see('a slot row');
    await p.close();
  }
  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
