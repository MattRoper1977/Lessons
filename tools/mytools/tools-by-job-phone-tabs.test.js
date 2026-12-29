// All tools is grouped by job (Teach today, Catch-up and records, Reports and graphs, Private and set up): every
// tool tile is still there exactly once, the category chips filter to the right group, and search still finds
// tools. On a phone the four tabs sit along the bottom edge and Open lesson is on the first screen.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 260)); };
const WANT = {
  'Teach today': ['Quick capture', 'Lesson extras', 'Practical log', 'USB Visualiser & Doc Cam', 'Retrieval builder', 'Tomorrow pack', 'Request box'],
  'Catch-up and records': ['Catch-up tracker', 'Absent catch-up', 'Missed last week', 'Pupil overview', 'Coverage map', 'Awards tracker'],
  'Reports and graphs': ['Visual graphs & trends', 'Attainment & effort matrix', 'Pupil 360° IEDP console', 'Leadership & QA pack', 'Weekly pupil reports', 'Half-term APDR pack', 'Good news postcards', 'Report Prompt Studio', 'What Works Story Sheet'],
  'Private and set up': ['Class names', 'School Cloud folder', 'Private folder', 'Morning Desk Cockpit (.bat)', 'Class record']
};
(async () => {
  const b = await chromium.launch(); const errs = [];
  const open = async (w, h) => {
    const ctx = await b.newContext({ viewport: { width: w, height: h } });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
    await p.clock.install({ time: new Date('2026-11-24T09:35:00') });
    await p.goto('file://' + TARGET);
    await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); });
    await p.reload(); await p.clock.runFor(3000);
    return p;
  };
  const p = await open(1366, 768);
  await p.evaluate(() => document.querySelector('[data-ws-tab="tools"]').click()); await p.clock.runFor(600);
  const groups = await p.evaluate(() => { const o = {}; document.querySelectorAll('#wsSectionTools > section.tool-group').forEach(g => { const h = g.querySelector('h2').textContent.trim(); o[h] = [...g.querySelectorAll('a.tile > b')].map(x => x.textContent.trim()); }); return o; });
  for (const k of Object.keys(WANT)) check('group "' + k + '" holds its tools in order', JSON.stringify(groups[k]) === JSON.stringify(WANT[k]), groups[k]);
  check('there is no "New tools", "Today" or "This week" group left', !groups['New tools'] && !groups['Today'] && !groups['This week'], Object.keys(groups));
  const all = Object.values(WANT).flat();
  const count = await p.evaluate(() => [...document.querySelectorAll('#wsSectionTools > section.tool-group:not(#driveChecksSection) a.tile > b')].map(x => x.textContent.trim()));
  check('every tool is there exactly once (27)', count.length === 27 && new Set(count).size === 27 && all.every(t => count.includes(t)), count.length);
  const visibleGroups = () => p.evaluate(() => [...document.querySelectorAll('#wsSectionTools > section.tool-group')].filter(g => g.getBoundingClientRect().height > 0 && g.querySelector('h2') && !g.querySelector('h2').classList.contains('sr-only')).map(g => g.querySelector('h2').textContent.trim()));
  for (const [cat, want] of [['today', 'Teach today'], ['catchup', 'Catch-up and records'], ['week', 'Reports and graphs'], ['private', 'Private and set up']]) {
    await p.click('#mbmToolsCatBar button[data-tools-cat="' + cat + '"]'); await p.clock.runFor(300);
    const v = await visibleGroups();
    check('chip "' + cat + '" shows only ' + want, JSON.stringify(v) === JSON.stringify([want]), v);
  }
  await p.click('#mbmToolsCatBar button[data-tools-cat="all"]'); await p.clock.runFor(300);
  check('"All tools" shows the four groups again', JSON.stringify(await visibleGroups()) === JSON.stringify(Object.keys(WANT)), await visibleGroups());
  await p.fill('#toolSearch', 'coverage'); await p.clock.runFor(400);
  const found = await p.evaluate(() => [...document.querySelectorAll('#wsSectionTools .tool-group .tool')].filter(t => !t.hidden && t.getBoundingClientRect().height > 0).map(t => t.querySelector('b').textContent.trim()));
  check('search for "coverage" finds Coverage map', found.includes('Coverage map') && found.length <= 3, found);
  await p.fill('#toolSearch', 'catch-up and records'); await p.clock.runFor(400);
  const byGroup = await p.evaluate(() => [...document.querySelectorAll('#wsSectionTools .tool-group .tool')].filter(t => !t.hidden && t.getBoundingClientRect().height > 0).length);
  check('search by a group name finds that group\'s tools', byGroup >= 6, byGroup);
  await p.context().close();

  const ph = await open(412, 880);
  const m = await ph.evaluate(() => { const r = id => { const e = document.getElementById(id); const b = e.getBoundingClientRect(); return [Math.round(b.top), Math.round(b.bottom), Math.round(b.left), Math.round(b.right)]; };
    const open = [...document.querySelectorAll('#aaaNextUpStrip button, #aaaNextUpStrip a')].filter(e => /open lesson/i.test(e.textContent) && e.getBoundingClientRect().height > 0).map(e => Math.round(e.getBoundingClientRect().bottom));
    return { tabs: ['tabBtnNow', 'tabBtnDay', 'tabBtnAid', 'tabBtnTools'].map(r), ih: innerHeight, iw: innerWidth, sw: document.documentElement.scrollWidth, head: Math.round(document.querySelector('header.app-header').getBoundingClientRect().height), open, stripShown: !document.getElementById('aaaNextUpStrip').hidden }; });
  check('phone: the four tabs sit in one row along the bottom edge', m.tabs.every(t => t[0] > m.ih - 80 && t[1] <= m.ih && t[2] >= 0 && t[3] <= m.iw) && new Set(m.tabs.map(t => t[0])).size === 1, m.tabs);
  check('phone: the top bar is at most 110 px tall and nothing scrolls sideways', m.head <= 110 && m.sw <= m.iw, [m.head, m.sw]);
  check('phone: when the lesson box shows, Open lesson is on the first screen above the tabs', !m.stripShown || (m.open.length > 0 && Math.max(...m.open) < m.ih - 70), [m.stripShown, m.open]);
  await ph.evaluate(() => window.scrollTo(0, 2000)); await ph.clock.runFor(300);
  const still = await ph.evaluate(() => { const b = document.getElementById('tabBtnDay').getBoundingClientRect(); return [Math.round(b.top), innerHeight]; });
  check('phone: the tabs stay at the bottom while scrolling', still[0] > still[1] - 80 && still[0] < still[1], still);
  await ph.click('#tabBtnDay'); await ph.clock.runFor(600);
  check('phone: a bottom tab switches the view', await ph.evaluate(() => !document.getElementById('wsSectionDay').hidden && document.getElementById('tabBtnDay').getAttribute('aria-selected') === 'true'), null);
  const room = await ph.evaluate(() => [parseFloat(getComputedStyle(document.body).paddingBottom), Math.round(document.querySelector('.workspace-nav').getBoundingClientRect().height)]);
  check('phone: the page leaves room below its last item for the tabs', room[0] >= room[1], room);
  await ph.context().close();
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
