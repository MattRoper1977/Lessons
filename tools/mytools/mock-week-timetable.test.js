// Mock week timetable on the Now screen (7 to 14 Dec 2026): the next lesson box, the Now card and the P1 to P6 strip
// show the mock timetable, with a button to the mock week page. Display only: outside those dates, and on Tue 15 Dec,
// the usual timetable shows untouched. Tue 15 carries biology practice paper 2 in the panel. No pupil data.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(g).slice(0, 300) + (ok ? '' : ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const at = async (when, width = 1366) => {
    const ctx = await b.newContext({ viewport: { width, height: 800 }, timezoneId: 'Europe/London' }); const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(when + ' ' + e.message));
    await p.clock.install({ time: new Date(when) });
    await p.goto('file://' + TARGET); await p.waitForTimeout(1200); await p.clock.runFor(61000); await p.waitForTimeout(200);
    const r = await p.evaluate(() => { const t = i => document.getElementById(i).textContent.trim(); const o = document.getElementById('mbmMockTTOpen');
      return { title: t('aaaNextUpTitle'), lesson: t('nowLesson'), code: t('nowCode'), open: o && !o.hidden ? o.getAttribute('href').split('/').pop() : '',
        chips: [...document.querySelectorAll('#periodTimeline [data-period-chip]')].map(c => c.textContent).join(' '), line: t('mbmMockWeekLine'), sw: document.documentElement.scrollWidth,
        panel: [...document.querySelectorAll('#mbmMockWeekNow .mw-what')].map(e => e.textContent) }; });
    await ctx.close(); return r;
  };
  const tue = await at('2026-12-08T11:10:00Z');
  check('Tue 8 P3: box, card and button show the Careers topic check', [tue.title, tue.lesson, tue.code, tue.open], ['Tuesday P3 · ◆ BUILD Careers', 'BUILD Careers · mock week', 'BUILD Careers - topic check', 'P3_BUILD_Careers_Topic_Check.html']);
  check('Tue 8: strip shows mock, debrief, then the four lessons', tue.chips, 'P1MOCK P2DEBRIEF P3CAREERS P4SCI P5RE P6ICT');
  const wed = await at('2026-12-09T11:10:00Z');
  check('Wed 9 P3 is GROW Science (escape), not the usual PSHE', [wed.title, wed.open], ['Wednesday P3 · ▲ GROW Science', 'GROW_Lab_Reboot_Escape.html']);
  const fri = await at('2026-12-11T11:50:00Z');
  check('Fri 11 P4 is the bridges test-off', fri.title, 'Friday P4 · ★ LAUNCH Design and technology');
  const mon = await at('2026-12-14T13:00:00Z');
  check('Mon 14 P5 is LAUNCH RE, and the line says tallies keep the usual group', [mon.title, /usual timetable for this period \(BUILD Creative Arts\)/.test(mon.line)], ['Monday P5 · ★ LAUNCH RE', true]);
  check('Mon 14: strip follows the mock timetable', mon.chips, 'P1MOCK P2DEBRIEF P3VOC P4ART P5RE P6ART');
  const phone = await at('2026-12-08T11:10:00Z', 412);
  check('phone: same box, no sideways scroll', [phone.title, phone.sw <= 412], [tue.title, true]);
  const t15 = await at('2026-12-15T11:10:00Z');
  check('Tue 15: usual timetable untouched, biology practice paper 2 in the panel', [t15.title, t15.code, t15.open, t15.chips, t15.panel], ['Tuesday P3 · BUILD Careers', 'CAREERS_BUILD_A2_W03', '', 'P1ART P2HUM P3CAREERS P4SCI P5RE P6ICT', ['Today · ★ LAUNCH Science · practice paper']]);
  const before = await at('2026-12-02T11:10:00Z');
  check('before mock week: nothing re-labelled', [before.title, /mock week/.test(before.lesson), before.open], ['Wednesday P3 · GROW PSHE', false, '']);
  check('no page errors', errs, []);
  await b.close(); console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
