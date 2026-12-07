// Slim top bar: one row on a laptop (title, four tabs, Sync, Shield, Jump, Board, More); the rest lives in the
// More menu. Every control that was in the old bar is still there and still works. Pupil aids and All tools
// start with their own content, not with Start my day. Fictional data only (an empty device).
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 220)); };
const BAR = ['headerLiveSyncBtn', 'headerLockShieldBtn', 'openCmdPaletteBtn', 'openBoardBtn', 'mbmMoreBtn'];
const MENU = ['jumpPaperworkBtn', 'jumpSchoolCloudBtn', 'mbmDriveLiveChip', 'mbmOpenGuideBtn', 'mbmMoreHelpBtn', 'mbmToggleTipsBtn', 'mbmQuickThemeBtn', 'showTags'];
(async () => {
  const b = await chromium.launch(); const errs = [];
  for (const [w, h, maxHead] of [[1366, 768, 70], [1024, 768, 70], [768, 1024, 120], [412, 880, 160]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h } });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
    await p.clock.install({ time: new Date('2026-12-08T09:35:00') });
    await p.goto('file://' + TARGET);
    await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); });
    await p.reload(); await p.clock.runFor(3000);
    const vis = id => p.evaluate(id => { const e = document.getElementById(id); if (!e) return 'missing'; const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.left >= 0 && r.right <= innerWidth + 1; }, id);
    const m = await p.evaluate(() => ({ head: Math.round(document.querySelector('header.app-header').getBoundingClientRect().height), sw: document.documentElement.scrollWidth, iw: innerWidth }));
    check(w + ': top bar is at most ' + maxHead + ' px tall', m.head <= maxHead, m.head);
    check(w + ': no sideways scrolling', m.sw <= m.iw, [m.sw, m.iw]);
    const tabs = []; for (const id of ['tabBtnNow', 'tabBtnDay', 'tabBtnAid', 'tabBtnTools']) tabs.push(await vis(id));
    check(w + ': the four tabs are on screen', tabs.every(x => x === true), tabs);
    const bar = []; for (const id of BAR) bar.push(await vis(id));
    const wantBar = BAR.map(id => !(w <= 480 && id === 'openBoardBtn'));
    check(w + ': Sync, Shield, Jump' + (w > 480 ? ', Board' : '') + ' and More are on the bar', JSON.stringify(bar) === JSON.stringify(wantBar), bar);
    const before = []; for (const id of MENU) before.push(await vis(id));
    check(w + ': the other controls are tucked away until More is pressed', before.every(x => x === false), before);
    await p.click('#mbmMoreBtn');
    const after = []; for (const id of MENU) after.push(await vis(id));
    check(w + ': More shows them all, inside the screen', after.every(x => x === true), after);
    check(w + ': More says it is open', await p.getAttribute('#mbmMoreBtn', 'aria-expanded') === 'true', null);
    await p.keyboard.press('Escape');
    check(w + ': Escape closes More and returns focus to it', await p.evaluate(() => document.getElementById('mbmMoreMenu').hidden && document.activeElement.id === 'mbmMoreBtn'), null);
    await p.click('#mbmMoreBtn'); await p.mouse.click(5, h - 5);
    check(w + ': a tap elsewhere closes More', await p.evaluate(() => document.getElementById('mbmMoreMenu').hidden), null);

    if (w === 1366) {
      // The moved controls still do their jobs.
      await p.click('#mbmMoreBtn'); const t0 = await p.textContent('#mbmToggleTipsBtn'); await p.click('#mbmToggleTipsBtn');
      const t1 = await p.textContent('#mbmToggleTipsBtn');
      check('Tips still toggles, and the menu stays open for it', t0 !== t1 && !(await p.evaluate(() => document.getElementById('mbmMoreMenu').hidden)), [t0, t1]);
      await p.click('#mbmToggleTipsBtn');
      await p.selectOption('#showTags', 'number');
      const shownAs = await p.evaluate(() => [document.getElementById('showTags').value, (JSON.parse(localStorage.getItem('mbm_profile_public_v1') || localStorage.getItem('mbm_show_tags_v1') || 'null') || {}).show || null]);
      check('Show names still changes', shownAs[0] === 'number', shownAs);
      await p.click('#mbmOpenGuideBtn'); await p.clock.runFor(500);
      check('Guide opens and the menu closes', await p.evaluate(() => { const g = document.getElementById('mbmGuideBackdrop'); return !!g && getComputedStyle(g).display !== 'none' && document.getElementById('mbmMoreMenu').hidden; }), null);
      await p.keyboard.press('Escape'); await p.clock.runFor(300);
      await p.evaluate(() => { const g = document.getElementById('mbmGuideBackdrop'); if (g && getComputedStyle(g).display !== 'none') { const c = g.querySelector('button'); if (c) c.click(); } });
      await p.click('#mbmMoreBtn'); await p.click('#mbmMoreHelpBtn'); await p.clock.runFor(500);
      check('Help starts Show me round', await p.evaluate(() => { const t = document.querySelector('.tour-tip'); return !!t && !t.hidden; }), null);
      await p.keyboard.press('Escape'); await p.clock.runFor(300);
      await p.evaluate(() => { const t = document.querySelector('.tour-tip'); if (t && !t.hidden) { const x = [...t.querySelectorAll('button')].pop(); if (x) x.click(); } });

      // Tabs show only their own things.
      const shown = async () => p.evaluate(() => ['dayLauncher', 'wsSectionDay', 'wsSectionAid', 'wsSectionTools', 'nowCard'].map(id => { const e = document.getElementById(id); return !!e && e.getBoundingClientRect().height > 0; }));
      const got = {};
      for (const t of ['now', 'day', 'aid', 'tools']) { await p.evaluate(t => document.querySelector('[data-ws-tab="' + t + '"]').click(), t); await p.clock.runFor(600); got[t] = await shown(); }
      check('Pupil aids starts with its own content (no Start my day)', JSON.stringify(got.aid) === JSON.stringify([false, false, true, false, false]), got.aid);
      check('All tools starts with its own content (no Start my day)', JSON.stringify(got.tools) === JSON.stringify([false, false, false, true, false]), got.tools);
      check('Day still has Start my day and the Day sections', got.day[0] === true && got.day[1] === true, got.day);
      check('Now still has the Now card', got.now[4] === true, got.now);
      const top = await p.evaluate(() => { document.querySelector('[data-ws-tab="tools"]').click(); const s = document.getElementById('wsSectionTools'); return Math.round(s.getBoundingClientRect().top + scrollY); });
      check('All tools content starts within 200 px of the top', top <= 200, top);
      await p.evaluate(() => document.getElementById('toggleAllInOneLayoutBtn').click()); await p.clock.runFor(400);
      check('"Show all sections on one page" still shows everything', (await shown()).every(Boolean), await shown());
    }
    await ctx.close();
  }
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
