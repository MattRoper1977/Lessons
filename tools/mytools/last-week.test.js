// Last week of term, 14 to 18 Dec 2026 (owner, 11 Dec): every slot is off timetable (mocks, tests, short numbers of staff)
// and opens that slot's page from the usual timetable slot. The week panel on Now carries on as "Last week" with the run
// sheet, the print packs, the Finale folder and the Pupils Quiz Builder. The same off-timetable rule covers Tue 8 to
// Fri 11 Dec in the records: Slot status shows Off-Timetable, the subject lists keep the usual lesson next, absences add
// no catch-up, and day cards say so. A slot Matt sets back to normal wins over the rule. Fictional data only.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const REPO_PAGE = path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : REPO_PAGE;
const PAGES = path.resolve(__dirname, '../../Revision/Autumn_2_2026-27/Last_week');
const LIVE = 'https://madebymatt.uk/Lessons/Revision/Autumn_2_2026-27/Last_week/';
const REASON = 'Off timetable: mocks, tests, short numbers of staff';
// date | period -> [group shown, page file]
const SLOTS = {
  '2026-12-14|1': ['★ LAUNCH Vocational', 'Mon_P1_LAUNCH_Vocational_Fold_Off.html'], '2026-12-14|2': ['▲ GROW Science', 'Mon_P2_GROW_Science_Drop_Zone.html'],
  '2026-12-14|3': ['◆ BUILD Science', 'Mon_P3_BUILD_Science_Drop_Zone.html'], '2026-12-14|4': ['★ LAUNCH Science', 'Mon_P4_LAUNCH_Science_Reaction_Lab.html'],
  '2026-12-14|5': ['◆ BUILD Art', 'Mon_P5_BUILD_Art_Mystery_Mural_tiles_1_to_4.html'], '2026-12-14|6': ['▲ GROW Art', 'Mon_P6_GROW_Art_Mystery_Mural_tiles_5_to_8.html'],
  '2026-12-15|1': ['◆ BUILD Art', 'Tue_P1_BUILD_Art_No_Look_Studio.html'], '2026-12-15|2': ['★ LAUNCH Humanities', 'Tue_P2_LAUNCH_Humanities_Map_from_Memory.html'],
  '2026-12-15|3': ['◆ BUILD Careers', 'Tue_P3_BUILD_Careers_Whats_My_Job.html'], '2026-12-15|4': ['▲ GROW Science', 'Tue_P4_GROW_Science_Ten_Sheet_Tower.html'],
  '2026-12-15|5': ['◆ BUILD RE', 'Tue_P5_BUILD_RE_The_Giving_Table.html'], '2026-12-15|6': ['★ LAUNCH ICT', 'Tue_P6_LAUNCH_ICT_Build_the_Pupils_Quiz.html'],
  '2026-12-16|1': ['◆ BUILD RSHE', 'Wed_P1_BUILD_RSHE_Stranded_Station.html'], '2026-12-16|2': ['★ LAUNCH Science', 'Wed_P2_LAUNCH_Science_Trick_Your_Brain_Lab.html'],
  '2026-12-16|3': ['▲ GROW PSHE', 'Wed_P3_GROW_PSHE_Two_Truths_and_a_Fake.html'], '2026-12-16|4': ['◆ BUILD Science', 'Wed_P4_BUILD_Science_Counter_Bridge.html'],
  '2026-12-16|5': ['▲ GROW Art', 'Wed_P5_GROW_Art_No_Look_Studio.html'], '2026-12-16|6': ['★ LAUNCH Vocational', 'Wed_P6_LAUNCH_Vocational_Portfolio_then_Order_for_Six.html'],
  '2026-12-17|1': ['★ LAUNCH DT', 'Thu_P1_LAUNCH_DT_Paper_Table.html'], '2026-12-17|2': ['▲ GROW RE', 'Thu_P2_GROW_RE_Lights_in_the_Dark_pupil_hosts.html'],
  '2026-12-17|3': ['◆ BUILD Humanities', 'Thu_P3_BUILD_Humanities_Map_from_Memory.html'], '2026-12-17|4': ['★ LAUNCH RSE', 'Thu_P4_LAUNCH_RSE_Price_Check.html'],
  '2026-12-17|5': ['All groups Community', 'Thu_P5_6_Community_Countdown_Finale.html'], '2026-12-17|6': ['All groups Community', 'Thu_P5_6_Community_Countdown_Finale.html'],
  '2026-12-18|1': ['★ LAUNCH Careers', 'Fri_P1_LAUNCH_Careers_Invention_Desk.html'], '2026-12-18|2': ['▲ GROW Humanities', 'Fri_P2_GROW_Humanities_Before_or_After.html'],
  '2026-12-18|3': ['◆ BUILD Vocational', 'Fri_P3_BUILD_Vocational_Gift_Box_Line.html'], '2026-12-18|4': ['★ LAUNCH Science', 'Fri_P4_LAUNCH_Science_The_Reveal.html']
};
const TUTOR = { '2026-12-14': 'Mon_09_00_Tutor_The_Deal.html', '2026-12-16': 'Wed_09_00_Tutor_Real_or_Scam.html', '2026-12-17': 'Thu_09_00_Tutor_Wrap_Spec.html', '2026-12-18': 'Fri_09_00_Tutor_Count_the_Vote.html' };
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(g).slice(0, 420) + (ok ? '' : ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const open = async (when, width = 1366) => {
    const ctx = await b.newContext({ viewport: { width, height: 800 }, timezoneId: 'Europe/London' }); const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(when + ' ' + e.message));
    await p.clock.install({ time: new Date(when) });
    await p.goto('file://' + TARGET); await p.waitForTimeout(1200); await p.clock.runFor(61000); await p.waitForTimeout(200);
    return { ctx, p };
  };
  const snap = p => p.evaluate(() => {
    const t = i => { const e = document.getElementById(i); return e ? e.textContent.trim() : ''; }; const o = document.getElementById('mbmMockTTOpen'), u = document.getElementById('aaaNextUpOpenBtn');
    const chips = [...document.querySelectorAll('#periodTimeline [data-period-chip]')];
    const rows = sel => [...document.querySelectorAll(sel + ' li')].map(li => ({ what: li.querySelector('.mw-what').textContent, note: (li.querySelector('.mw-note') || {}).textContent || '', links: [...li.querySelectorAll('a')].map(a => [a.textContent, a.getAttribute('href')]) }));
    return { title: t('aaaNextUpTitle'), lesson: t('nowLesson'), code: t('nowCode'), line: t('mbmMockWeekLine'), ptitle: t('mbmMockWeekTitle'), hidden: document.getElementById('mbmMockWeek').hidden,
      open: o && !o.hidden ? [o.textContent, o.getAttribute('href')] : '',
      usual: !!u && getComputedStyle(u).visibility === 'visible' && u.getAttribute('aria-hidden') !== 'true',
      chips: chips.map(c => c.textContent), labels: chips.map(c => c.getAttribute('aria-label')),
      days: [...document.querySelectorAll('#mbmMockWeekDays button')].map(x => x.textContent),
      now: rows('#mbmMockWeekNow'), rest: rows('#mbmMockWeekRestList'),
      foot: [...document.querySelectorAll('#mbmMockWeekMore .mw-foot a')].filter(a => !a.hidden).map(a => [a.textContent, a.getAttribute('href')]),
      sum: t('mbmMockWeekMoreSum'), spare: getComputedStyle(document.getElementById('mbmMockWeekSpareList')).display,
      bar: (document.querySelector('#aaaSlotModeMount .aaa-slot-mode-bar') || {}).textContent || '',
      saved: Object.keys(localStorage).filter(k => /slot_overrides|tally/.test(k)), sw: document.documentElement.scrollWidth };
  });
  const at = async (when, width) => { const { ctx, p } = await open(when, width); const r = await snap(p); await ctx.close(); return r; };
  const file = u => String(u || '').split('/').pop();

  // --- the panel ---
  const sat = await at('2026-12-12T10:00:00Z');
  check('Sat 12: the panel is titled Last week and shows only 14 to 18 Dec', [sat.hidden, sat.ptitle, sat.days], [false, 'Last week · Monday 14 Dec', ['Mon 14', 'Tue 15', 'Wed 16', 'Thu 17', 'Fri 18']]);
  check('Sat 12: the next lesson box is Monday P1, off timetable, with the group and its page', [sat.title, sat.lesson, sat.code, sat.open, sat.usual],
    ['Monday P1 · Off timetable · ★ LAUNCH Vocational', 'Off timetable · LAUNCH Vocational', 'Fold-Off · ' + REASON, ['Open page', LIVE + 'Mon_P1_LAUNCH_Vocational_Fold_Off.html'], false]);
  check('Sat 12: the line gives the reason, the mock for pupils still sitting it, and the usual class', sat.line.replace(/\(.*\)\.$/, '(…).'),
    REASON + '. If the English mock runs, pupils sitting it go there first. Room brief, register and tallies still list the usual class (…).');
  check('Mon 14 P1 in the panel: the mock line first, marked if it runs, then the page', sat.now.filter(r => /^P1 /.test(r.what)).map(r => [r.what, /^If it runs: /.test(r.note) || r.note, r.links.map(l => l[0])]),
    [['P1 · All groups English · mock · off timetable', true, []], ['P1 · ★ LAUNCH Vocational · off timetable', 'Fold-Off', ['Open file', 'Pupil page (to share)']]]);
  check('Mon 14 P2 in the panel: debrief first, marked if it runs, then the page', sat.rest.filter(r => /^P2 /.test(r.what)).map(r => [r.what, /^If it runs: /.test(r.note) || r.note]),
    [['P2 · All groups English · debrief · off timetable', true], ['P2 · ▲ GROW Science · off timetable', 'Drop Zone']]);
  check('run sheet, three print packs, Finale folder and Quiz Builder are in the panel, all on Drive or the live site',
    [sat.sum, sat.foot.map(f => f[0]), sat.foot.every(f => /^https:\/\/drive\.google\.com\/(file\/d|drive\/folders)\/[\w-]{20,}/.test(f[1]) || f[1] === LIVE + 'Pupils_Quiz_Builder.html'), new Set(sat.foot.map(f => f[1])).size, sat.spare],
    ['Run sheet, print packs, Finale and folders', ['Run sheet', "This day's folder", 'All last week files', 'Print pack: main (31 pages)', 'Print pack: Mystery Mural', 'Print pack: Map from Memory', 'Finale folder', 'Pupils Quiz Builder'], true, 8, 'none']);
  check('Mon 14 strip: every period off timetable, labelled with its group and page', [sat.chips, sat.labels[0], sat.labels[5]],
    [[1, 2, 3, 4, 5, 6].map(n => 'P' + n + '🚫 Off-TT'), 'Period 1 · Off timetable · LAUNCH Vocational · Fold-Off (last week of term)', 'Period 6 · Off timetable · GROW Art · Mystery Mural (tiles 5 to 8) (last week of term)']);

  // --- every dated slot, from the data and the layer that reads it ---
  const { ctx: c1, p: p1 } = await open('2026-12-14T08:00:00Z');
  const data = await p1.evaluate(() => JSON.parse(document.getElementById('mbmMockWeekData').textContent));
  const got = await p1.evaluate(keys => keys.map(k => { const [d, n] = k.split('|'); const r = window.__mbmMockTT.mine(d, +n); return r ? [k, r.who, r.l, /^https:\/\/drive\.google\.com\/file\/d\/[\w-]{20,}\/view$/.test(r.f), r.kind] : [k, null]; }), Object.keys(SLOTS));
  check('all 28 timetable slots of 14 to 18 Dec open their own page (30 with Thu P5 and P6 sharing one)', got, Object.keys(SLOTS).map(k => [k, SLOTS[k][0], LIVE + SLOTS[k][1], true, 'off timetable']));
  check('tutor pages for Mon, Wed, Thu and Fri (none on Tue)', Object.keys(TUTOR).map(d => data.days[d].filter(r => r.p === 0).map(r => file(r.l)).join()).concat([data.days['2026-12-15'].filter(r => r.p === 0).length]), Object.values(TUTOR).concat([0]));
  const links = []; ['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18'].forEach(d => data.days[d].forEach(r => { if (r.l) links.push(r.l); (r.e || []).forEach(x => links.push(x.u)); }));
  const local = u => u.indexOf(LIVE) === 0 ? path.join(PAGES, u.slice(LIVE.length)) : u.indexOf('/Mock_week/') > 0 ? path.join(PAGES, '../Mock_week', file(u)) : '';
  if (TARGET === REPO_PAGE) check('every site link for 14 to 18 Dec is a page in this repo', links.filter(u => /madebymatt\.uk/.test(u)).filter(u => !local(u) || !fs.existsSync(local(u))), []);
  check('no link for 14 to 18 Dec goes anywhere but the site or Drive, and none is a site PDF', links.filter(u => !/^https:\/\/(madebymatt\.uk\/Lessons\/|drive\.google\.com\/)/.test(u) || /madebymatt\.uk.*\.pdf$/i.test(u)), []);
  check('Tue 15 keeps the biology paper as a spare, off the timetable slots', data.days['2026-12-15'].filter(r => r.kind === 'practice paper').map(r => [r.p, r.pl]), [[-1, 'Spare']]);
  check('Thu 17 extras: the festive quiz for P2, and the Quiz Builder, both finale pages and the Finale folder for P5 and P6',
    [data.days['2026-12-17'].filter(r => r.p === 2)[0].e.map(x => x.t), data.days['2026-12-17'].filter(r => r.p === 5)[0].e.map(x => x.t), data.days['2026-12-17'].filter(r => r.p === 5)[0].pl],
    [['Lights in the Dark quiz'], ['Pupils Quiz Builder', 'Class Showdown', 'Board Club', 'Finale folder'], 'P5 and P6']);
  await c1.close();

  // --- the box on real clock times ---
  const m3 = await at('2026-12-14T11:10:00Z');
  check('Mon 14 P3: box, Now card and button', [m3.title, m3.lesson, m3.code, m3.open, m3.ptitle], ['Monday P3 · Off timetable · ◆ BUILD Science', 'Off timetable · BUILD Science', 'Drop Zone · ' + REASON, ['Open page', LIVE + 'Mon_P3_BUILD_Science_Drop_Zone.html'], 'Last week · Monday 14 Dec (today)']);
  check('Mon 14 P3: no mock sentence when no mock shares the slot', [/ runs, pupils sitting it /.test(m3.line), m3.line.indexOf(REASON + '. Room brief, register and tallies still list the usual class (')], [false, 0]);
  const t6 = await at('2026-12-15T13:50:00Z');
  check('Tue 15 P6: Build the Pupils Quiz, with the Quiz Builder on its row', [t6.title, file(t6.open[1]), t6.now[0].links.map(l => l[0])], ['Tuesday P6 · Off timetable · ★ LAUNCH ICT', 'Tue_P6_LAUNCH_ICT_Build_the_Pupils_Quiz.html', ['Open file', 'Pupil page (to share)', 'Pupils Quiz Builder']]);
  const h5 = await at('2026-12-17T13:00:00Z'), h6 = await at('2026-12-17T13:50:00Z');
  check('Thu 17 P5 opens the Countdown Finale, and the panel keeps it as now through P6', [h5.title, file(h5.open[1]), h5.now[0].what, h6.now.map(r => r.what)],
    ['Thursday P5 · Off timetable · All groups Community', 'Thu_P5_6_Community_Countdown_Finale.html', 'P5 and P6 · All groups Community · off timetable', ['P5 and P6 · All groups Community · off timetable']]);
  const f4 = await at('2026-12-18T11:50:00Z');
  check('Fri 18 P4: The Reveal', [f4.title, file(f4.open[1]), f4.ptitle], ['Friday P4 · Off timetable · ★ LAUNCH Science', 'Fri_P4_LAUNCH_Science_The_Reveal.html', 'Last week · Friday 18 Dec (today)']);
  const ph = await at('2026-12-16T11:10:00Z', 412);
  check('phone, Wed 16 P3: same box, no sideways scroll', [ph.title, file(ph.open[1]), ph.sw <= 412], ['Wednesday P3 · Off timetable · ▲ GROW PSHE', 'Wed_P3_GROW_PSHE_Two_Truths_and_a_Fake.html', true]);
  const gone = await at('2026-12-19T10:00:00Z');
  check('Sat 19 Dec: panel hidden, nothing relabelled, usual Open lesson back', [gone.hidden, /Off timetable/.test(gone.title + gone.lesson + gone.code), gone.open, gone.usual], [true, false, '', true]);
  const fri = await at('2026-12-11T15:30:00Z');
  check('Fri 11 after school: today is still the mock week panel, the days run on to Fri 18, and the box is already Monday', [fri.ptitle, fri.days.slice(-5), fri.title],
    ['Mock week · Friday 11 Dec (today)', ['Mon 14', 'Tue 15', 'Wed 16', 'Thu 17', 'Fri 18'], 'Monday P1 · Off timetable · ★ LAUNCH Vocational']);

  // --- the records: one rule for Tue 8 to Fri 11 and Mon 14 to Fri 18 Dec ---
  const { ctx: c2, p: p2 } = await open('2026-12-14T11:10:00Z');
  const rec = await p2.evaluate(() => {
    const out = {};
    out.dates = ['2026-12-07', '2026-12-08', '2026-12-11', '2026-12-12', '2026-12-14', '2026-12-18', '2026-12-19', '2027-01-04'].map(d => +mbmOffTimetableDate(d)).join('');
    out.noCatchUp = ['2026-12-07', '2026-12-15', '2026-12-18', '2026-12-19'].map(d => +isMockWeekNoCatchupDate(d)).join('');
    out.savedBefore = Object.keys(localStorage).filter(k => /slot_overrides|tally/.test(k));
    const plan = qqBuildPlan('BUILD', 'Science');
    out.plan = Object.values(plan.byWN).filter(e => e.iso >= '2026-12-07').map(e => [e.iso, e.verdict, e.source].join(' '));
    // a full class of saved "got it" marks on an off-timetable slot must not tick the lesson off; on Mon 7 it does
    const pupils = buildRoster().groups.BUILD, tallies = {};
    Object.values(plan.byWN).filter(e => e.iso === '2026-12-07' || e.iso === '2026-12-09').forEach(e => pupils.forEach(n => { tallies[[e.w, e.day, e.p, n].join('|')] = { state: 'got', code: e.code, path: 'BUILD', subj: 'Science', ts: new Date().toISOString() }; }));
    write(KEYS.tally, tallies); qqCache = null;
    const plan2 = qqBuildPlan('BUILD', 'Science');
    out.plan2 = Object.values(plan2.byWN).filter(e => e.iso >= '2026-12-07' && e.iso <= '2026-12-09').map(e => [e.iso, e.verdict, e.source].join(' '));
    out.stored = Object.values(JSON.parse(localStorage.getItem('mbm_subject_queue_v1')).slots).filter(s => s.path === 'BUILD' && s.subj === 'Science' && s.iso >= '2026-12-07').map(s => [s.iso, s.verdict, s.src].join(' '));
    // Matt's own "Taught, move on" still wins
    const e9 = Object.values(plan2.byWN).find(e => e.iso === '2026-12-09');
    qqSetManual({ w: e9.w, day: e9.day, p: e9.p, subject: 'Science', lesson: e9.n }, 'BUILD', 'moved');
    out.manual = Object.values(qqBuildPlan('BUILD', 'Science').byWN).filter(e => e.iso === '2026-12-09').map(e => [e.verdict, e.source].join(' '));
    return out;
  });
  check('the rule covers Tue 8 to Fri 11 and Mon 14 to Fri 18 Dec only', rec.dates, '01101100');
  check('an absence adds no catch-up through to Fri 18 Dec', rec.noCatchUp, '1110');
  check('loading the page saves no slot setting and no tally', rec.savedBefore, []);
  check('subject list: the usual lesson stays next on every off-timetable slot', rec.plan, ['2026-12-07 stay none', '2026-12-09 stay off-timetable', '2026-12-14 stay off-timetable', '2026-12-16 stay off-timetable']);
  check('subject list: saved marks tick Mon 7 off, but not the off-timetable Wed 9', rec.plan2, ['2026-12-07 moved tally', '2026-12-09 stay off-timetable']);
  check('subject list: what is saved for next term says the same', rec.stored, ['2026-12-07 moved tally', '2026-12-09 stay off-timetable', '2026-12-14 stay off-timetable', '2026-12-16 stay off-timetable']);
  check('subject list: Taught, move on still wins', rec.manual, ['moved manual']);
  await c2.close();

  const cardsOn = async when => {
    const { ctx, p } = await open(when);
    const r = await p.evaluate(() => { document.getElementById('launchShow').click();
      return [...document.querySelectorAll('#launchList .launch-card[data-slot]')].map(c => { const o = c.querySelector('[data-off-timetable]'), q = c.querySelector('.launch-queue p'); return [c.getAttribute('data-slot'), o ? o.textContent : '', q ? / Off timetable: mocks, tests, short numbers of staff, so it stays next\.$/.test(q.textContent) : null]; }); });
    await ctx.close(); return r;
  };
  const mon14 = await cardsOn('2026-12-14T08:30:00Z'), tue8 = await cardsOn('2026-12-08T08:30:00Z'), mon7 = await cardsOn('2026-12-07T08:30:00Z');
  check('day cards, Mon 14: all six say off timetable with the reason', [mon14.length, mon14.every(c => c[1] === REASON), mon14.filter(c => c[2] === false).length], [6, true, 0]);
  check('day cards, Tue 8: the same wording, nothing extra', [tue8.length, tue8.every(c => c[1] === REASON)], [6, true]);
  check('day cards, Mon 7: no off-timetable line', [mon7.length, mon7.filter(c => c[1]).length], [6, 0]);

  // --- Slot status: the rule shows as Off-Timetable, and Reset to normal wins over it ---
  const { ctx: c3, p: p3 } = await open('2026-12-14T11:10:00Z');
  const before = await snap(p3);
  check('Slot status, Mon 14 P3: Off-Timetable for the whole day, with the reason', [/Active \(Whole Monday\): Off-Timetable \/ Trip — "mocks, tests, short numbers of staff"/.test(before.bar), before.saved], [true, []]);
  await p3.evaluate(() => { document.getElementById('roomBriefDetails').open = true; document.getElementById('aaaSlotModeResetBtn').click(); });
  await p3.clock.runFor(2000); await p3.waitForTimeout(300);
  const after = await snap(p3);
  const store = await p3.evaluate(() => JSON.parse(localStorage.getItem('mbm_slot_overrides_v1') || '{}'));
  check('Reset to normal on Mon 14: saved as a setting of its own', Object.keys(store).map(k => k + '=' + store[k].mode), ['A2|W7|Monday|*=normal']);
  check('after the reset the box, the card and the strip show the usual lesson again', [/Off timetable/.test(after.title + after.lesson + after.code), after.open, after.usual, after.chips.some(c => /Off-TT/.test(c)), /Active \(/.test(after.bar)], [false, '', true, false, false]);
  const others = await p3.evaluate(() => [mbmOffTimetableIso('2026-12-14', 3), mbmOffTimetableIso('2026-12-15', 3), mbmOffTimetableIso('2026-12-09', 4)]);
  check('the reset is for that day only', others, [false, true, true]);
  await c3.close();

  check('no page errors', errs, []);
  await b.close(); console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
