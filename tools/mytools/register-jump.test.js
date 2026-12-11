// Register button in the Quick jump row (and the row stays on one line on a laptop): on every tab (Now, Day, Pupil aids, All tools), on a laptop and a
// phone, one tap opens the Now tab, opens Room brief on Teach & tally and brings the first Out today /
// Back in now button into view with focus. Tapping it changes no saved data. Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 220)); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  for (const [w, h] of [[1366, 768], [1024, 768], [412, 880]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h } });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
    // A school day mid-morning (the usual timetable, after mock week).
    await p.clock.install({ time: new Date('2026-12-15T10:10:00') });
    await p.goto('file://' + TARGET);
    await p.evaluate(() => {
      localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1');
      localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: { BUILD: ['Pupil 1', 'Pupil 2', 'Pupil 3'], GROW: ['Pupil 4', 'Pupil 5', 'Pupil 6'], LAUNCH: ['Pupil 7', 'Pupil 8'] } }));
    });
    await p.reload(); await p.clock.runFor(3000);
    for (const tab of ['now', 'day', 'aid', 'tools']) {
      await p.evaluate(t => { document.querySelector('[data-ws-tab="' + t + '"]').click(); const d = document.getElementById('roomBriefDetails'); if (d) d.open = false; window.scrollTo(0, 0); }, tab);
      await p.clock.runFor(300);
      const chip = await p.evaluate(() => {
        const c = [...document.querySelectorAll('#mbmContextBar .mbm-ctx-chip')].find(x => /Register$/.test(x.textContent.trim()));
        if (!c) return null; const r = c.getBoundingClientRect(); const bar = document.getElementById('mbmContextBar').getBoundingClientRect();
        return { label: c.textContent.trim(), visible: r.width > 0 && r.height > 0 && r.left >= bar.left - 1 && r.right <= Math.min(bar.right, innerWidth) + 1 };
      });
      check(w + ' ' + tab + ': Quick jump has a Register button on screen', !!chip && chip.visible, chip);
      if (w >= 1024) {
        const row = await p.evaluate(() => { const bar = document.getElementById('mbmContextBar'); const chips = [...bar.querySelectorAll('.mbm-ctx-chip')];
          const tops = new Set(chips.map(c => Math.round(c.getBoundingClientRect().top))); return { rows: tops.size, sw: bar.scrollWidth, cw: bar.clientWidth }; });
        check(w + ' ' + tab + ': Quick jump fits on one line with nothing hidden', row.rows === 1 && row.sw <= row.cw + 1, row);
      }
      if (!chip) continue;
      const before = await p.evaluate(() => JSON.stringify(Object.keys(localStorage).sort().map(k => { let v = localStorage.getItem(k); if (k === 'mbm_owl_aids_v1') { try { const o = JSON.parse(v); delete o.tab; v = JSON.stringify(o); } catch (e) {} } return [k, v]; })));
      await p.evaluate(() => [...document.querySelectorAll('#mbmContextBar .mbm-ctx-chip')].find(x => /Register$/.test(x.textContent.trim())).click());
      await p.clock.runFor(1500); await p.waitForTimeout(1500); // smooth scrolling runs on real time
      const got = await p.evaluate(() => {
        const btn = document.querySelector('#briefPupils [data-brief-out]');
        const r = btn ? btn.getBoundingClientRect() : null;
        return {
          nowTab: document.getElementById('tabBtnNow').getAttribute('aria-selected'),
          briefOpen: document.getElementById('roomBriefDetails').open,
          teachPane: !document.getElementById('briefPaneTeach').hidden,
          outBtn: btn ? btn.textContent.trim() : null,
          inView: !!r && r.top >= 0 && r.bottom <= innerHeight,
          focused: !!btn && document.activeElement === btn
        };
      });
      check(w + ' ' + tab + ': Register opens Now with Room brief on Teach & tally', got.nowTab === 'true' && got.briefOpen && got.teachPane, got);
      check(w + ' ' + tab + ': the first Out today / Back in now button is in view and focused', /^(Out today|Back in now)$/.test(got.outBtn || '') && got.inView && got.focused, got);
      const after = await p.evaluate(() => JSON.stringify(Object.keys(localStorage).sort().map(k => { let v = localStorage.getItem(k); if (k === 'mbm_owl_aids_v1') { try { const o = JSON.parse(v); delete o.tab; v = JSON.stringify(o); } catch (e) {} } return [k, v]; })));
      check(w + ' ' + tab + ': no attendance or other saved data changed (only the open tab is remembered)', before === after, null);
    }
    await ctx.close();
  }
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
