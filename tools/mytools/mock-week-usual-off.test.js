// Mock week, owner's correction of 8 Dec: P3 to P6 follow the usual timetable (only P1 mock and P2 debrief changed),
// P1 and P2 show as "Off timetable", and while a mock week row owns a slot the usual Open lesson button is tucked away so
// the mock week page is the one to open. Also: Wed 9 P4 Sleigh Rescue first, Wed 9 P6 Computing check (finish from Tue),
// three new spare topic checks and the Brain Blizzard class quiz. Display only. No pupil data.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(g).slice(0, 400) + (ok ? '' : ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const at = async (when, width = 1366) => {
    const ctx = await b.newContext({ viewport: { width, height: 800 }, timezoneId: 'Europe/London' }); const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(when + ' ' + e.message));
    await p.clock.install({ time: new Date(when) });
    await p.goto('file://' + TARGET); await p.waitForTimeout(1200); await p.clock.runFor(61000); await p.waitForTimeout(200);
    const r = await p.evaluate(() => {
      const t = i => document.getElementById(i).textContent.trim(); const o = document.getElementById('mbmMockTTOpen'), u = document.getElementById('aaaNextUpOpenBtn');
      const chips = [...document.querySelectorAll('#periodTimeline [data-period-chip]')];
      const ur = u.getBoundingClientRect();
      return { title: t('aaaNextUpTitle'), lesson: t('nowLesson'), code: t('nowCode'), line: t('mbmMockWeekLine'),
        open: o && !o.hidden ? [o.textContent, o.getAttribute('href').split('/').pop()] : '',
        openFirst: !!(o && !o.hidden && o.nextElementSibling === u),
        usual: getComputedStyle(u).visibility === 'visible' && u.getAttribute('aria-hidden') !== 'true', usualTop: ur.top > 0,
        chips: chips.map(c => c.textContent).join(' '), chip1: chips[0] ? chips[0].getAttribute('aria-label') : '',
        panel: [...document.querySelectorAll('#mbmMockWeekNow .mw-what')].map(e => e.textContent),
        panelLinks: [...document.querySelectorAll('#mbmMockWeekNow li')].map(li => [...li.querySelectorAll('a')].map(a => a.textContent)),
        data: JSON.parse(document.getElementById('mbmMockWeekData').textContent), sw: document.documentElement.scrollWidth };
    });
    await ctx.close(); return r;
  };
  const p1 = await at('2026-12-09T09:10:00Z');
  check('Wed 9 P1: box, card and chip say off timetable (English mock)', [p1.title, p1.lesson, p1.code, p1.chips.split(' ').slice(0, 2), p1.chip1],
    ['Wednesday P1 · Off timetable · English mock', 'Off timetable · mock week', 'English mock, usual lesson not running', ['P1OFF', 'P2OFF'], 'Period 1 · Off timetable · English mock (mock week)']);
  check('Wed 9 P1: line says pupils are off timetable; usual Open lesson tucked away, no mock page button', [/^Pupils are off timetable for this session\. Room brief, register and tallies still list the usual class \(/.test(p1.line), p1.usual, p1.open], [true, false, '']);
  check('Wed 9: panel marks the mock and the debrief off timetable', [p1.panel.includes('P1 · All groups English · mock · off timetable'), p1.data.days['2026-12-09'].filter(r => r.p === 2).map(r => r.kind + '|' + r.who)], [true, ['debrief|All groups English']]);
  const p3 = await at('2026-12-09T11:10:00Z');
  check('Wed 9 P3 is the usual GROW PSHE, as a topic check', [p3.title, p3.open, p3.openFirst, p3.usual, p3.usualTop], ['Wednesday P3 · ▲ GROW PSHE', ['Open mock week page', 'GROW_PSHE_Topic_Check.html'], true, false, true]);
  check('Wed 9: strip follows the usual afternoon', p3.chips, 'P1OFF P2OFF P3PSHE P4SCI P5ART P6ICT');
  const p4 = await at('2026-12-09T11:50:00Z');
  check('Wed 9 P4 opens Sleigh Rescue', [p4.title, p4.open], ['Wednesday P4 · ◆ BUILD Science', ['Open mock week page', 'BUILD_Sleigh_Rescue_Escape.html']]);
  const p5 = await at('2026-12-09T13:00:00Z');
  check('Wed 9 P5 has no page: Board Club takes the button', [p5.title, p5.open, p5.usual], ['Wednesday P5 · ▲ GROW Art', ['Open Board Club', 'Board_Club.html'], false]);
  check('Wed 9 P5 row: Brain Blizzard beside Board Club', p5.panelLinks.some(l => l.join('|') === 'Board Club (led from the board)|Class Showdown (whole class)|Brain Blizzard quiz (whole class)'), true);
  const p6 = await at('2026-12-09T13:50:00Z');
  check('Wed 9 P6 is the Computing check, finish from Tue', [p6.title, p6.code, p6.open], ['Wednesday P6 · ★ LAUNCH Computing', 'LAUNCH Computing - topic check', ['Open mock week page', 'P6_LAUNCH_Computing_Topic_Check.html']]);
  const W = p6.data.days['2026-12-09'];
  check('Wed 9 data: P4 order and notes, P6 rows', W.filter(r => r.p === 4 || r.p === 6).map(r => [r.p, r.st || r.who, r.n]), [
    [4, 'Sleigh Rescue', ''], [4, 'Science - Christmas Cracker quiz', 'Done already on Tue 8'], [4, 'Science - Rock Detective escape', 'For fast finishers'],
    [6, 'Computing - topic check', 'Not finished on Tue 8. Nothing is saved, so pupils start again.'], [6, '★ LAUNCH Vocational', 'If time is left: "Festive order for six" costing task with picture packs']]);
  const sp = p6.data.spare.map(r => r.who + ' · ' + r.kind + ' · ' + (r.l || '').split('/').pop());
  check('spare list: new checks, Brain Blizzard and Lab Reboot in; GROW PSHE out', [
    sp.includes('▲ GROW Humanities · topic check (spare) · GROW_Humanities_Topic_Check.html'), sp.includes('★ LAUNCH Careers · topic check (spare) · LAUNCH_Careers_Topic_Check.html'),
    sp.includes('◆ BUILD Vocational · topic check (spare) · BUILD_Vocational_Topic_Check.html'), sp.includes('All groups · class quiz · Brain_Blizzard_Class_Quiz.html'),
    sp.some(x => /^▲ GROW Science · fun \(escape\) · .*Lab_Reboot/.test(x)), sp.some(x => /GROW PSHE/.test(x))], [true, true, true, true, true, false]);
  const m3 = await at('2026-12-14T11:10:00Z');
  check('Mon 14 P3 is the usual BUILD Science: Rock Detective', [m3.title, m3.open], ['Monday P3 · ◆ BUILD Science', ['Open mock week page', 'BUILD_Rock_Detective_Escape.html']]);
  check('Mon 14: strip follows the usual afternoon', m3.chips, 'P1OFF P2OFF P3SCI P4SCI P5ART P6ART');
  check('Mon 14 P3 row also links Board Club, Class Showdown and Brain Blizzard', m3.panelLinks.some(l => l.join('|') === 'Open file|Pupil page (to share)|Board Club (led from the board)|Class Showdown (whole class)|Brain Blizzard quiz (whole class)'), true);
  const m5 = await at('2026-12-14T13:00:00Z');
  check('Mon 14 P5 is BUILD Art topic check, tallies for this group as usual', [m5.title, /Room brief and tallies are for this group as usual\./.test(m5.line)], ['Monday P5 · ◆ BUILD Art', true]);
  const m6 = await at('2026-12-14T13:50:00Z');
  check('Mon 14 P6 is GROW Art topic check', [m6.title, m6.open[1]], ['Monday P6 · ▲ GROW Art', 'P4_GROW_Art_Topic_Check.html']);
  const ph = await at('2026-12-09T11:10:00Z', 412);
  check('phone: same box, no sideways scroll', [ph.title, ph.sw <= 412], [p3.title, true]);
  const t15 = await at('2026-12-15T11:10:00Z');
  check('Tue 15: usual Open lesson back, no mock page button', [t15.usual, t15.open], [true, '']);
  check('no page errors', errs, []);
  await b.close(); console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
