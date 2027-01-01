// Four science periods in February 2027 are set by date, whatever the lesson order says: an entry level paper for GROW
// (Tue 2 Feb P4) and for BUILD (Wed 3 Feb P4), and two core practicals for LAUNCH (food tests, Fri 5 Feb P4; amylase and
// pH, Wed 10 Feb P2). This suite proves, on the real pages:
//   order      each group's lessons around those dates, however the records look; no saved record is changed
//   choice     the day card's own button takes one off and puts it back; a status the teacher set always wins
//   moved      a paper moved to another day, and a practical that cannot run: the held lesson is back in its place
//   codes      a practical's code opens on its own date only, and is in no lesson list
//   paper      every screen says "Entry level paper, no lesson cards", offers no code, and nobody is chased afterwards
//   practical  its board and cards are linked, exist, and a pupil who misses it is chased like for any lesson
//   waiting    the staff sheet names a pupil whose separate card has not been ticked yet
//   companions Quick capture, the catch-up tracker, Requests and the coverage page agree with My tools
// One fictional class, one isolated origin. No network, no sync service, no real files.
// Usage: node february-set-periods.test.js [folder that holds My_tools.html and the companion pages]
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const ROOT = path.resolve(__dirname, '../..');
const DIR = path.resolve(process.argv[2] || path.join(ROOT, 'kits/class_tools'));
const origin = 'https://tools.test';
const G = { GROW: [3, 5], BUILD: [1, 4], LAUNCH: [2, 6] };
const WORDS = 'Entry level paper, no lesson cards';
const FOOD = 'SCI_LAUNCH_S1_W05_L4', ENZYME = 'SCI_LAUNCH_S1_W06_L4';
const SET = {
  GROW: { iso: '2027-02-02', w: 5, day: 'Tuesday', p: 4, path: 'GROW', kind: 'paper', held: 'SCI_GROW_S1_W03_P2', now: '11:50' },
  BUILD: { iso: '2027-02-03', w: 5, day: 'Wednesday', p: 4, path: 'BUILD', kind: 'paper', held: 'SCI_BUILD_S1_W03_P2', now: '11:50' },
  FOOD: { iso: '2027-02-05', w: 5, day: 'Friday', p: 4, path: 'LAUNCH', kind: 'practical', code: FOOD, held: 'SCI_LAUNCH_S1_W04_L2', now: '11:50' },
  ENZYME: { iso: '2027-02-10', w: 6, day: 'Wednesday', p: 2, path: 'LAUNCH', kind: 'practical', code: ENZYME, held: 'SCI_LAUNCH_S1_W04_L3', now: '10:20' }
};
const keyOf = r => 'S1|W' + r.w + '|' + r.day + '|P' + r.p;
// Each group's science from Monday 1 to Friday 12 February: as planned, and with all four dates given back.
const PLANNED = { GROW: 'W03_P1 paper W04_P1 W04_P2', BUILD: 'W03_P1 paper W04_P1 W04_P2', LAUNCH: 'W03_L2 W03_L3 W05_L4 W04_L1 W06_L4 W05_L1' };
// Marks saved in a practical's period under the lesson it holds up (an old copy of the page could do that): that record keeps its code, and
// every other period stays as planned.
const KEPT = { ...PLANNED, LAUNCH: 'W03_L2 W03_L3 W04_L2 W04_L1 W06_L4 W05_L1' }, KEPT_BOTH = { ...PLANNED, LAUNCH: 'W03_L2 W03_L3 W04_L2 W04_L1 W04_L3 W05_L1' };
const GIVEN_BACK = { GROW: 'W03_P1 W03_P2 W04_P1 W04_P2', BUILD: 'W03_P1 W03_P2 W04_P1 W04_P2', LAUNCH: 'W03_L2 W03_L3 W04_L1 W04_L2 W04_L3 W05_L1' };

let fails = 0, passes = 0;
const check = (name, ok, got) => { if (ok) passes++; else fails++; console.log((ok ? 'PASS ' : 'FAIL ') + name + (ok ? '' : ' -> ' + String(JSON.stringify(got)).slice(0, 700))); };
const flat = s => String(s || '').replace(/\s+/g, ' ').trim();
// These pages refuse eval, so Playwright's own waitForFunction cannot ask twice. Ask the page afresh each time instead.
async function until(page, what, look, arg) {
  for (const end = Date.now() + 15000; Date.now() < end; await new Promise(r => setTimeout(r, 50))) if (await page.evaluate(look, arg)) return;
  throw new Error('Waited 15 seconds for ' + what);
}

// A device in Spring 1 with every lesson before `now` recorded as taught, except in the four set periods.
//   taps    the teacher tapped "Taught, move on" in those periods     marks  marks were saved there too: 'held' under the held
//           lesson's code, 'plain' with no code     slots  saved slot statuses     bare  no class on the device
async function device(b, { now, slots, taps, marks, bare }) {
  const ctx = await b.newContext({ timezoneId: 'Europe/London', serviceWorkers: 'block', viewport: { width: 1366, height: 900 }, reducedMotion: 'reduce' });
  ctx.setDefaultTimeout(15000);
  await ctx.route('**/*', route => {
    const url = new URL(route.request().url()), file = path.join(DIR, url.pathname);
    return url.origin === origin && /^\/[A-Za-z_]+\.(?:html|js)$/.test(url.pathname) && fs.existsSync(file) ? route.fulfill({ path: file }) : route.abort();
  });
  const p = await ctx.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message));
  await p.clock.install({ time: new Date(now) });
  await p.goto(origin + '/My_tools.html');
  await p.evaluate(G => {
    localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1');
    const pupils = {}; for (const g in G) G[g].forEach(n => { pupils[n] = { adapt: [], tags: [], note: '', initials: 'Z' + n, group: g }; });
    localStorage.setItem('mbm_pupil_profile_v1', JSON.stringify({ version: 1, show: 'number', pupils }));
    localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: Object.fromEntries(Object.entries(G).map(([g, a]) => [g, a.map(n => 'Pupil ' + n)])) }));
  }, G);
  await p.reload(); await p.evaluate(() => mbmTerm.switchTo('S1'));
  await p.evaluate(([now, G, SET, o]) => {
    const rows = Object.values(SET), passed = iso => new Date(iso + 'T16:00:00') <= new Date(now);
    const t = {};
    for (const g of Object.keys(G)) for (const key of Object.keys(QQ)) {
      const [pathway, subj] = key.split('|'); if (pathway !== g && pathway !== 'ALL') continue;
      for (let w = 1; w <= 6; w++) qqWeekSlots(pathway, subj).forEach(({ day, p }) => {
        const iso = dateISO(lessonDate(w, day)); if (iso === '2027-01-04' || new Date(iso + 'T' + times.ends[p - 1] + ':00') > new Date(now)) return;
        const set = subj === 'Science' && rows.find(r => r.iso === iso && r.p === +p); if (set && !o.marks) return;
        G[g].forEach(n => { t[[w, day, p, n].join('|')] = { code: set && o.marks === 'held' ? set.held : '', path: g, subj, date: iso, lessonDate: iso, sitting: [iso, w, day, p, g].join('|'),
          state: 'got', ts: iso + 'T15:30:00.000Z', editedAt: iso + 'T15:30:00.000Z', note: '' }; });
      });
    }
    localStorage.setItem('mbm_exit_tally_v1', JSON.stringify(t));
    if (o.taps) localStorage.setItem('mbm_subject_queue_v1', JSON.stringify({ v: 1, slots: Object.fromEntries(rows.filter(r => passed(r.iso)).map(r =>
      [[r.iso, r.p, r.path, 'Science'].join('|'), { iso: r.iso, p: r.p, path: r.path, subj: 'Science', code: r.held, verdict: 'moved', src: 'manual' }])) }));
    if (o.slots) localStorage.setItem('mbm_slot_overrides_v1', JSON.stringify(o.slots));
    if (o.bare) ['mbm_pupil_profile_v1', 'mbm_catchup_tracker_v1', 'mbm_exit_tally_v1'].forEach(k => localStorage.removeItem(k));
  }, [now, G, SET, { slots: slots || null, taps: !!taps, marks: marks || '', bare: !!bare }]);
  await p.reload(); await p.clock.runFor(3000);
  return p;
}
const close = async (p, name) => { check(name + ': no page errors', !p.errs.length, p.errs); await p.context().close(); };
const status = (rows, mode) => Object.fromEntries(rows.map(r => [keyOf(r), { mode, note: '', updatedAt: '2027-01-28T08:00:00.000Z' }]));
// What each group's science periods open in weeks 5 and 6: the codes My tools publishes for every page, or why there is none.
const science = p => p.evaluate(() => { mbmPublishSharedTermMap(); const m = JSON.parse(localStorage.getItem('mbm_active_term_map_v1'));
  return Object.fromEntries(['GROW', 'BUILD', 'LAUNCH'].map(g => [g, [5, 6].flatMap(w => qqWeekSlots(g, 'Science').map(({ n }) => { const at = [w, g, 'Science', n].join('|'), code = m.teachingCodes[at], words = (m.notes || {})[at] || '';
    return code ? code.replace(/^SCI_[A-Z]+_S1_/, '') : /^Entry level paper/.test(words) ? 'paper' : /^Formal exam/.test(words) ? 'exam' : 'none'; })).join(' ')])); });
const saved = p => p.evaluate(() => JSON.stringify([localStorage.getItem('mbm_exit_tally_v1'), localStorage.getItem('mbm_slot_overrides_v1'), localStorage.getItem('mbm_catchup_tracker_v1'),
  Object.entries(JSON.parse(localStorage.getItem('mbm_subject_queue_v1') || '{}').slots || {}).filter(([, v]) => v.src === 'manual')]));

// ---------- order ----------
const order = (name, now, o, want) => async b => {
  const p = await device(b, { now, ...o }), before = await saved(p), got = await science(p);
  await p.evaluate(() => renderAll()); await p.clock.runFor(2000); await p.reload(); await p.clock.runFor(2000);
  const label = 'order, ' + name + ', seen ' + now.slice(8, 10) + '/' + now.slice(5, 7);
  check(label, JSON.stringify(got) === JSON.stringify(want) && JSON.stringify(await science(p)) === JSON.stringify(want), got);
  check(label + ': no saved record is changed', await saved(p) === before, [before.length, (await saved(p)).length]);
  await close(p, label);
};
// ---------- codes: every mix of dates on and off ----------
async function mixes(b) {
  const p = await device(b, { now: '2027-01-29T16:00:00' });
  const r = await p.evaluate(SET => {
    const rows = Object.values(SET), bad = [], key = r => 'S1|W' + r.w + '|' + r.day + '|P' + r.p, L = 'SCI_LAUNCH_S1_';
    for (let mix = 0; mix < 16; mix++) {
      const off = rows.filter((_, i) => mix & (1 << i));
      localStorage.setItem('mbm_slot_overrides_v1', JSON.stringify(Object.fromEntries(off.map(x => [key(x), { mode: 'normal', note: '', updatedAt: '2027-01-28T08:00:00.000Z' }])))); qqCache = null;
      for (const g of ['GROW', 'BUILD', 'LAUNCH']) {
        const list = mbmOrderList(g, 'Science'), plain = QQ[g + '|Science'], at = c => list.indexOf(c);
        if (new Set(list).size !== list.length || [...list].sort().join() !== [...plain].sort().join()) bad.push([mix, g, 'a lesson is missing or twice']);
        if (list.some(c => /_L4$/.test(c))) bad.push([mix, g, 'a practical is in the list']);
        if (g === 'LAUNCH' && !(at(L + 'W05_L3') > at(L + 'W04_L2') && at(L + 'W05_L3') > at(L + 'W04_L3') && at(L + 'W04_L2') < at(L + 'W04_L3'))) bad.push([mix, 'W05_L3 comes before the lessons it builds on', list.slice(-12)]);
        const seen = {};
        for (let w = 1; w <= 6; w++) qqWeekSlots(g, 'Science').forEach(({ day, p, n }) => {
          const code = lessonCode(w, g, 'Science', n), row = rows.find(x => x.w === w && x.day === day && x.p === +p && x.path === g), stands = row && !off.includes(row);
          if (stands ? code !== (row.code || '') : /_L4$/.test(code)) bad.push([mix, g, w, day, code]);
          if (code && w >= 5) { if (seen[code]) bad.push([mix, g, 'twice', code]); seen[code] = 1; }
          if (stands && code === row.held) bad.push([mix, g, 'held lesson on its set date']);
        });
      }
    }
    return bad;
  }, SET);
  check('codes: in all 16 mixes of dates on and off each lesson is listed once, practicals open on their own date only and W05_L3 waits for W04_L2 and W04_L3', !r.length, r.slice(0, 6));
  // Start examples is a list of starter ideas to read, not a way into a lesson, so the practicals' own ideas may stand in it.
  const choosers = await p.evaluate(() => { localStorage.removeItem('mbm_slot_overrides_v1'); qqCache = null; renderAll(); return [...document.querySelectorAll('option')].filter(o => o.parentElement.id !== 'startExamplePick' && /_S1_W0[56]_L4/.test(o.value + o.textContent)).map(o => o.parentElement.id); });
  check('codes: no lesson chooser offers a practical', !choosers.length, choosers);
  await p.evaluate(() => { mbmPupilPrint.browse(); }); await until(p, 'the lesson chooser at the print desk', () => document.querySelector('#mbmSpringPackDialog iframe')?.contentDocument?.querySelectorAll('option').length > 50);
  const desk = await p.evaluate(() => { const o = [...document.querySelector('#mbmSpringPackDialog iframe').contentDocument.querySelectorAll('option')].map(x => x.value + ' ' + x.textContent); return [o.filter(x => /SCI_LAUNCH_S1_W05_L3/.test(x)).length, o.filter(x => /_S1_W0[56]_L4/.test(x)).length]; });
  check('codes: the print desk lists the curriculum lessons and no practical', desk[0] > 0 && desk[1] === 0, desk);
  await close(p, 'codes');
}
// ---------- moved ----------
const setStatus = (p, r, per, mode) => p.evaluate(([w, day, per, mode]) => window.aaaHooks.setSlotOverride(w, day, per, mode, ''), [r.w, r.day, per, mode]);
async function movedPaper(b) {
  const p = await device(b, { now: '2027-02-01T08:00:00' });
  await setStatus(p, SET.GROW, 4, 'normal'); await setStatus(p, { w: 6, day: 'Tuesday' }, 4, 'exam');
  const want = { ...PLANNED, GROW: 'W03_P1 W03_P2 W04_P1 exam' };
  check('moved paper: the held lesson is back on Tue 2 Feb and Tue 9 Feb shows no lesson', JSON.stringify(await science(p)) === JSON.stringify(want), await science(p));
  // A week later the lesson has been taught and the paper sat: still once each, and the exam day is not a lesson taught.
  await p.evaluate(() => { const t = JSON.parse(localStorage.getItem('mbm_exit_tally_v1'));
    [[5, 'Monday', 2, '2027-02-01'], [5, 'Tuesday', 4, '2027-02-02'], [6, 'Monday', 2, '2027-02-08']].forEach(([w, day, per, iso]) => [3, 5].forEach(n => { t[[w, day, per, n].join('|')] = { code: '', path: 'GROW', subj: 'Science',
      date: iso, lessonDate: iso, sitting: [iso, w, day, per, 'GROW'].join('|'), state: 'got', ts: iso + 'T15:30:00.000Z', editedAt: iso + 'T15:30:00.000Z', note: '' }; })); localStorage.setItem('mbm_exit_tally_v1', JSON.stringify(t)); });
  await p.clock.setFixedTime(new Date('2027-02-10T16:00:00')); await p.reload();
  const later = await science(p), left = await p.evaluate(() => mbmOrderList('GROW', 'Science').filter(c => /_W0[34]_/.test(c)).join(' '));
  check('moved paper: once taught and sat, the same again, nothing twice', later.GROW === want.GROW && left === 'SCI_GROW_S1_W03_P1 SCI_GROW_S1_W03_P2 SCI_GROW_S1_W04_P1 SCI_GROW_S1_W04_P2', [later, left]);
  await close(p, 'moved paper');
}
// One practical cannot run: the other stays on its date, the scored lesson stays on Fri 12 Feb, and W04_L2 still comes before W04_L3.
async function practicalOff(b) {
  const p = await device(b, { now: '2027-02-01T08:00:00' });
  await setStatus(p, SET.FOOD, 4, 'normal'); const food = (await science(p)).LAUNCH;
  check('no food tests: Fri 5 Feb opens the next lesson', food === 'W03_L2 W03_L3 W04_L1 W04_L2 W06_L4 W05_L1', food);
  await press(p, SET.FOOD, 'Put the practical back'); await setStatus(p, SET.ENZYME, 2, 'normal'); const enzyme = (await science(p)).LAUNCH;
  check('no enzyme practical: Wed 10 Feb opens the next lesson', enzyme === 'W03_L2 W03_L3 W05_L4 W04_L1 W04_L2 W05_L1', enzyme);
  await close(p, 'practical that cannot run');
}
// ---------- choice ----------
// What one period says: its lesson, and the day card's line with the buttons on it.
const look = (p, r) => p.evaluate(([w, day, per, group]) => {
  const s = slotsOnDay(w, day, times).find(x => +x.p === per && x.path === group), line = qqCardLine({ ...s, w }, group), box = line && (line.matches('[data-set-period]') ? line : line.querySelector('[data-set-period]'));
  return { code: lessonCode(w, group, s.subject, s.lesson), kind: box ? box.dataset.setPeriod : '', line: line ? line.textContent.replace(/\s+/g, ' ').trim() : '', buttons: line ? [...line.querySelectorAll('button')].map(x => x.textContent) : [],
    mode: (JSON.parse(localStorage.getItem('mbm_slot_overrides_v1') || '{}')['S1|W' + w + '|' + day + '|P' + per] || {}).mode || '' };
}, [r.w, r.day, r.p, r.path]);
const press = (p, r, label) => p.evaluate(([w, day, per, group, label]) => { const s = slotsOnDay(w, day, times).find(x => +x.p === per && x.path === group);
  [...qqCardLine({ ...s, w }, group).querySelectorAll('button')].find(x => x.textContent === label).click(); }, [r.w, r.day, r.p, r.path, label]);
const choice = name => async b => {
  const r = SET[name], off = 'No ' + r.kind + ' in this period', back = 'Put the ' + r.kind + ' back', p = await device(b, { now: r.iso + 'T08:40:00' }), say = (what, ok, got) => check('choice, ' + name + ': ' + what, ok, got);
  const plan = await look(p, r);
  say('planned, with one button and nothing saved by looking', plan.kind === r.kind && plan.code === (r.code || '') && plan.buttons.join() === off && !plan.mode, plan);
  await press(p, r, off); const gone = await look(p, r);
  say('taken off: a lesson from the order opens and the way back is offered', gone.mode === 'normal' && /^SCI_/.test(gone.code) && gone.code !== r.code && gone.buttons.includes(back), gone);
  await press(p, r, back); const again = await look(p, r);
  say('put back: as it was', again.mode === 'planned' && again.code === plan.code && again.line === plan.line, again);
  await setStatus(p, r, r.p, 'off'); const own = await look(p, r);
  say('a status set for the period wins and is named', own.kind === 'own-status' && /You gave this period another status: Off timetable\./.test(own.line) && own.buttons.join() === back, own);
  await setStatus(p, r, r.p, 'normal'); const cleared = await look(p, r);
  say('clearing that status leaves the period as planned', cleared.kind === r.kind && cleared.code === plan.code, cleared);
  await setStatus(p, r, '*', 'off'); const trip = await look(p, r);
  say('a whole-day status wins, is named, and has no button over it', trip.kind === 'own-status' && /You gave this day another status/.test(trip.line) && !trip.buttons.length, trip);
  await setStatus(p, r, '*', 'normal'); const home = await look(p, r);
  say('clearing the day leaves the period as planned', home.kind === r.kind && home.code === plan.code, home);
  await press(p, r, off); await setStatus(p, r, '*', 'off'); await setStatus(p, r, '*', 'normal'); const still = await look(p, r);
  say('taken off, then a trip set and cleared: still off', still.kind === 'off' && still.code === gone.code, still);
  await close(p, 'choice, ' + name);
};
// The same choice with real clicks on the day card, and what the opening screen then offers.
async function clicks(b) {
  const p = await device(b, { now: '2027-02-02T08:00:00' });
  await p.getByRole('button', { name: 'Full view', exact: true }).click(); await p.locator('#aaaTuckMorningBtn').click(); await p.locator('#launchStart').click(); await p.clock.runFor(1000);
  const box = p.locator('#launchList [data-set-period]'), code = (await p.locator('#launchList .launch-code').allInnerTexts()).map(flat);
  check('clicks: one day card names the paper and says the lesson list carries on next time', code.filter(x => x === WORDS).length === 1 && await box.count() === 1 && flat(await box.innerText()).startsWith('Set for this date. Nothing to mark here: the lesson list carries on next time.'), [code, await box.allInnerTexts()]);
  await p.getByRole('button', { name: 'No paper in this period', exact: true }).click(); await p.clock.runFor(1000);
  check('clicks: the button gives the period back to the lesson order', (await science(p)).GROW === GIVEN_BACK.GROW, await science(p));
  await p.reload(); await p.clock.runFor(2000); await p.getByRole('button', { name: 'Workload mode', exact: true }).click(); await p.clock.runFor(1000); const line = await openingLine(p, 4);
  check('clicks: after a reload the opening screen offers that lesson', line.links.some(a => /SCI_GROW_S1_W03_P2/.test(a[1])) && !/paper/i.test(line.text), line);
  await close(p, 'clicks');
}
// A status saved earlier must count in the very first look after opening, not a minute later.
async function firstLook(b) {
  const p = await device(b, { now: '2027-01-20T08:40:00', slots: { 'S1|W3|Wednesday|P4': { mode: 'off', note: '', updatedAt: '2027-01-19T10:00:00.000Z' } } });
  const next = () => p.evaluate(() => [1, 2].map(n => lessonCode(4, 'BUILD', 'Science', n)).join(' '));
  await p.reload(); const first = await next(); await p.clock.runFor(70000); await p.evaluate(() => { qqCache = null; renderAll(); }); const settled = await next();
  check('first look: a saved status counts at once after opening', first === settled, { first, settled }); await close(p, 'first look');
}
// ---------- paper: absence ----------
const WAYS = {
  'Out today': (p, r, n) => p.evaluate(([r, n]) => { markPupilOutToday(n, r.w, r.day); }, [r, n]),
  'the room brief': (p, r, n) => p.evaluate(([r, n]) => { const s = slotsOnDay(r.w, r.day, times).find(x => +x.p === r.p && x.path === r.path); setBriefPupilTally({ ...s, w: r.w }, r.path, n, 'absent', undefined); }, [r, n]),
  'the exit save': (p, r, n) => p.evaluate(([r, n]) => { const s = slotsOnDay(r.w, r.day, times).find(x => +x.p === r.p && x.path === r.path); c1OpenExitSavePanel(); c1ExitSaveState.slot = { ...s, w: r.w }; c1ExitSaveState.unmarkedChoices = { [n]: 'out' }; c1ConfirmExitSave(); }, [r, n]),
  'the register': (p, r, n) => p.evaluate(([r, n]) => { const a = window.__mbmRegApi, st = a.readStore(); st.days[r.iso] = { [n]: { cat: 'ABS_OUT', updatedAt: new Date().toISOString() } }; a.writeStore(st); a.applyDayToRoll(r.iso, { skipUndo: true }); }, [r, n]),
  'a phone': async (p, r, n, b) => { const q = await device(b, { now: r.iso + 'T' + r.now + ':00' }); await WAYS['Out today'](q, r, n); const code = await q.evaluate(() => { const c = buildTodaySyncCode(new Date()); return typeof c === 'string' ? c : c.code; }); await q.context().close();
    await p.evaluate(c => { applyTodaySyncCode(c); }, code); }
};
const absence = (way, name) => async b => {
  const r = SET[name], n = G[r.path][0], p = await device(b, { now: r.iso + 'T' + r.now + ':00' });
  await WAYS[way](p, r, n, b); await p.clock.runFor(1500);
  const s = await p.evaluate(([r, n]) => { const t = (JSON.parse(localStorage.getItem('mbm_exit_tally_v1') || '{}'))[[r.w, r.day, r.p, n].join('|')] || {}, marks = JSON.parse(localStorage.getItem('mbm_catchup_tracker_v1') || '{}').marks || {};
    return { state: t.state || '', mock: t.mockWeekNoCatchup, chased: !!t.tracker, marks: Object.entries(marks).filter(([k]) => k.includes([r.w, r.day, r.p].join('|') + '|')).map(([, v]) => v.state) }; }, [r, n]);
  if (r.kind === 'paper') check('absent from the paper, by ' + way + ': the absence is saved, no catch-up is made, and it is not called mock week', s.state === 'absent' && !s.marks.length && !s.chased && s.mock === undefined, s);
  else check('absent from the practical, by ' + way + ': the absence is saved and a catch-up is made', s.state === 'absent' && s.marks.join() === 'missed', s);
  await close(p, 'absent, ' + way);
};
// Everything the full page says, with and without one absence. After a paper no line chases it. After a practical some do.
const pageLines = async (b, now, r) => {
  const p = await device(b, { now });
  if (r) { await p.evaluate(([r, n]) => { const t = JSON.parse(localStorage.getItem('mbm_exit_tally_v1')); t[[r.w, r.day, r.p, n].join('|')] = { code: r.code || '', path: r.path, subj: 'Science', state: 'absent', note: '', ts: r.iso + 'T11:50:00.000Z', lessonDate: r.iso, termCode: 'S1' };
    localStorage.setItem('mbm_exit_tally_v1', JSON.stringify(t)); }, [r, G[r.path][0]]); await p.reload(); await p.clock.runFor(3000); }
  await p.getByRole('button', { name: 'Full view', exact: true }).click(); await p.evaluate(() => document.querySelectorAll('details').forEach(d => { d.open = true; })); await p.clock.runFor(4000);
  const lines = await p.evaluate(() => { const out = new Set(), walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
    while ((n = walk.nextNode())) if (n.data.trim() && !n.parentElement.closest('script,style,template')) out.add((n.parentElement.closest('tr,li,article,.row,p,label,button,div') || n.parentElement).textContent.replace(/\s+/g, ' ').trim().slice(0, 200)); return [...out]; });
  await close(p, 'chase, ' + now.slice(5, 10)); return lines;
};
const CHASE = /absent|last time|way back in|bridge|catch.?up|exit check|unknown yesterday|no result recorded|need a look|returning|different start/i;
const chase = (name, now, chased) => async b => {
  const [plain, missed] = await Promise.all([pageLines(b, now), pageLines(b, now, SET[name])]), had = new Set(plain), count = s => s.replace(/\d+/g, '#'), same = new Set(plain.map(count));
  const extra = missed.filter(x => !had.has(x) && CHASE.test(x) && !same.has(count(x)));
  check('chase, ' + name + ' seen ' + now.slice(5, 16) + ': ' + (chased ? 'the missed practical is followed up' : 'no line follows up a missed paper'), chased ? extra.some(x => /Last Science: Absent/.test(x)) && extra.some(x => /way back in/.test(x)) : !extra.length, extra.slice(0, 6));
};
// ---------- paper: the words on every screen ----------
const openingLine = (p, per) => p.evaluate(per => { const l = [...document.querySelectorAll('#teachingDay .td-line')].find(x => x.textContent.includes('P' + per + ' ·')); const list = l && l.closest('[data-links]') ? l : l;
  return { text: list ? list.innerText.replace(/\s+/g, ' ').trim() : '', links: list ? [...list.querySelectorAll('a')].map(a => [a.textContent.trim(), a.getAttribute('href')]) : [] }; }, per);
async function printDesk(p, iso) {
  await p.evaluate(iso => { window.print = () => {}; mbmPupilPrint.day(iso); }, iso); await p.clock.runFor(3000);
  await until(p, 'the print desk', () => { const d = document.querySelector('#mbmSpringPackDialog iframe')?.contentDocument; return !!d?.querySelector('#count') && / packs/.test(d.querySelector('#count').textContent) && !d.querySelector('#staff').disabled; });
  return p.evaluate(() => { const d = document.querySelector('#mbmSpringPackDialog iframe').contentDocument; d.defaultView.print = () => {}; const o = { count: d.querySelector('#count').textContent, summary: d.querySelector('#summary').innerText.replace(/\s+/g, ' ') };
    d.querySelector('#staff').click(); o.sheets = [...d.querySelectorAll('#printArea section.guide')].map(s => s.innerText.replace(/\s+/g, ' ')); return o; });
}
async function wordsMorning(b) {
  const p = await device(b, { now: '2027-02-02T08:00:00' }), line = await openingLine(p, 4);
  check('words: the opening screen names the paper and offers no link', line.text.includes(WORDS) && !line.links.length && !/SCI_/.test(line.text), line);
  const phone = await p.evaluate(() => { const d = new DOMParser().parseFromString(window.aaaHooks.buildPhoneLiveDashboardHtml(), 'text/html'); d.querySelectorAll('script,style').forEach(x => x.remove()); return d.body.textContent.replace(/\s+/g, ' '); });
  check('words: the phone page names the paper', new RegExp('11:40.12:20 · GROW Science ?' + WORDS).test(phone), phone.slice(Math.max(0, phone.indexOf('11:40') - 20), phone.indexOf('11:40') + 160));
  const desk = await printDesk(p, '2027-02-02');
  check('words: the print desk says why period 4 has no cards', desk.summary.includes('Period 4 · ' + WORDS + '.'), desk.summary);
  check('words: the staff sheet has the other five periods and no science section', desk.sheets.length === 5 && !desk.sheets.some(s => /· P4 ·|SCI_GROW/.test(s)), desk.sheets.map(s => s.slice(0, 70)));
  const map = await p.evaluate(() => { const m = JSON.parse(localStorage.getItem('mbm_active_term_map_v1')); return [m.teachingCodes['5|GROW|Science|2'], m.notes['5|GROW|Science|2'], m.teachingCodes['5|BUILD|Science|2'], m.notes['5|BUILD|Science|2'], m.teachingCodes['5|LAUNCH|Science|3'], m.teachingCodes['6|LAUNCH|Science|2'], Object.keys(m.notes).length, m.slotCodes['5|GROW|Science|2'], m.slotCodes['5|LAUNCH|Science|3']]; });
  check('words: the plan shared with the other pages carries the words, no code for a paper, and the whole curriculum', JSON.stringify(map) === JSON.stringify(['', WORDS, '', WORDS, FOOD, ENZYME, 2, 'SCI_GROW_S1_W05_P2', 'SCI_LAUNCH_S1_W05_L3']), map);
  await close(p, 'words, morning');
}
async function wordsLesson(b) {
  const p = await device(b, { now: '2027-02-02T11:50:00' });
  const s = await p.evaluate(() => { const t = id => (document.getElementById(id)?.textContent || '').replace(/\s+/g, ' ').trim(); return { code: t('nowCode'), hint: t('nowHint'), strip: t('aaaNextUpTitle'), open: document.getElementById('aaaNextUpOpenBtn').disabled, print: document.getElementById('aaaNextUpPrintBtn').disabled,
    opening: document.getElementById('teachingDay').innerText.replace(/\s+/g, ' '), eod: (renderAll(), t('eodPlainLine')) }; });
  check('words: the Now card and the next-lesson strip name the paper', s.code === WORDS && s.strip.includes(WORDS) && s.open && s.print, s);
  check('words: no class start, pack or catch-up is offered', /No class start, packs or catch-up for this period/.test(s.hint), s.hint);
  check('words: the opening screen names it during the period', s.opening.toLowerCase().includes(WORDS.toLowerCase()) && !/Print pupil packs|Quick tally/.test(s.opening), s.opening.slice(0, 400));
  await p.getByRole('button', { name: 'Full view', exact: true }).click(); await p.clock.runFor(800);
  const packs = await p.evaluate(() => { const x = document.getElementById('nowPacks'); return [...x.querySelectorAll('button'), x].filter(y => /Print pupil packs/.test(y.textContent) && y.getClientRects().length).length; });
  check('words: the Now card has no print button for the paper', packs === 0, packs); await close(p, 'words, lesson');
  const q = await device(b, { now: '2027-02-02T15:00:00' }), eod = await q.evaluate(() => { document.getElementById('endOfDayDetails').open = true; renderAll(); return [...document.querySelectorAll('#eodChecklist .stack-row')].map(r => r.innerText.replace(/\s+/g, ' ')).concat(document.getElementById('eodPlainLine').textContent); });
  check('words: the end of the day does not ask for exits from the paper', eod.join(' ').includes('Every pupil has an exit check') && !eod.some(x => /P4[^/]*needs? an exit/i.test(x)), eod); await close(q, 'words, end of day');
}
async function wordsAhead(b) {
  const p = await device(b, { now: '2027-02-01T15:30:00' });
  const s = await p.evaluate(() => { const d = document.getElementById('tomorrowDrawer'); d.open = true; renderTomorrowDrawer(new Date(), buildRoster()); const rows = []; (function walk(x) { if (Array.isArray(x)) x.forEach(walk); else if (x && typeof x === 'object') { if (x.w === 5 && x.subject === 'Science' && 'code' in x) rows.push([x.day, x.code, x.title, x.copies]); Object.values(x).forEach(walk); } })(aaaHooks.compileNextWeekPrepModel(5));
    return { tomorrow: d.innerText.replace(/\s+/g, ' '), rows }; });
  check('words: tomorrow\'s copier list names the paper and counts no copies for it', s.tomorrow.includes('GROW Science ' + WORDS) && /Tuesday \(5 lessons/.test(s.tomorrow), s.tomorrow.slice(0, 300));
  check('words: the week plan lists both papers with no code and no copies', s.rows.filter(r => r[1] === '' && r[2] === WORDS && r[3] === 0).map(r => r[0]).join() === 'Tuesday,Wednesday', s.rows);
  await p.evaluate(() => { location.hash = '#today-Tue-4'; }); await p.clock.runFor(1500); const view = flat(await p.locator('#mbmTodaySlot').innerText());
  check('words: the period preview names the paper and shows no code', view.includes(WORDS) && !/SCI_/.test(view), view); await close(p, 'words, ahead');
}
// ---------- practical ----------
const practical = (name, title, solo, kit) => async b => {
  const r = SET[name], p = await device(b, { now: r.iso + 'T08:00:00' }), line = await openingLine(p, r.p), at = text => (line.links.find(a => a[0] === text) || [])[1] || '', say = (what, ok, got) => check('practical, ' + name + ': ' + what, ok, got);
  say('the opening screen names it', line.text.includes(title), line.text);
  for (const [text, file] of [['Open lesson', '_Board.html'], ['Rebuilt cards', '_give_out_cards.html']]) {
    const want = 'Science/Launch/Spring_1_2026-27/' + r.code + '/' + r.code + file;
    say(text + ' opens a page that is in this repository', new URL(at(text), 'https://madebymatt.uk/Lessons/kits/class_tools/My_tools.html').href === 'https://madebymatt.uk/Lessons/' + want && fs.existsSync(path.join(ROOT, want)), [at(text), want]);
  }
  say('the Drive folder link is a folder of its own', /^https:\/\/drive\.google\.com\/drive\/folders\/[\w-]{20,}$/.test(line.links.map(a => a[1]).find(h => /drive/.test(h)) || ''), line.links);
  const desk = await printDesk(p, r.iso), sheet = desk.sheets.find(s => s.includes(r.code)) || '';
  say('its pupils are counted on rebuilt cards and the staff sheet has its section', /2 on rebuilt cards/.test(desk.count) && /· P\d · Science ·/.test(sheet), [desk.count, sheet.slice(0, 160)]);
  const brief = await p.evaluate(code => c2StaffPrompt(true, 'Science', code), r.code); say('the line for teaching it alone is about the kit', brief.includes(solo), brief);
  const prep = await p.evaluate(([w, code]) => aaaHooks.compileNextWeekPrepModel(w).rows.filter(x => x.code === code).map(x => [x.isPractical, x.kwHint]), [r.w, r.code]);
  say('the weekly prep sheet flags it and names its kit', prep.length === 1 && prep[0][0] && kit.every(x => prep[0][1].includes(x)), prep);
  await close(p, 'practical, ' + name);
};
// A pupil whose separate card waits for the teacher's own check opens unticked. On a practical day the staff sheet must not leave them out in silence.
async function waitingCard(b) {
  const p = await device(b, { now: SET.FOOD.iso + 'T08:00:00' });
  await p.evaluate(() => localStorage.setItem('mbm_spring_pack_support_v1', JSON.stringify({ pupils: { 6: { group: 'LAUNCH', initials: 'Z6', questions: {}, ask: '', guarded: true, flags: [], r: 1, focus: 0, paper: 'White', subjects: {} } } })));
  const desk = await printDesk(p, SET.FOOD.iso), own = list => list.filter(s => s.includes('LAUNCH')), named = s => s.includes('Not on this sheet · Pupil 6. Their card waits for your check.');
  check('waiting card: the desk names the pupil and says what happens if the card stays unticked', desk.summary.includes('Separate card · Pupil 6. It opens unticked') && desk.summary.includes('the staff sheet leaves them out'), desk.summary);
  check('waiting card: every LAUNCH section of the staff sheet names the pupil it leaves out, and no other section does', own(desk.sheets).length > 1 && own(desk.sheets).every(named) && desk.sheets.filter(s => /Not on this sheet/.test(s)).length === own(desk.sheets).length, desk.sheets.map(s => [s.slice(0, 60), named(s)]));
  const ticked = await p.evaluate(() => { const d = document.querySelector('#mbmSpringPackDialog iframe').contentDocument; d.querySelector('#back').click();
    for (const card of d.querySelectorAll('#rows section.card')) if (/^Pupil 6/.test(card.textContent.trim())) { const box = card.querySelector('.inc input'); if (!box.checked) box.click(); }
    d.querySelector('#staff').click(); return [...d.querySelectorAll('#printArea section.guide')].map(s => s.innerText.replace(/\s+/g, ' ')); });
  check('waiting card: once ticked the pupil has a row and the line is gone', own(ticked).length > 1 && own(ticked).every(s => /Pupil 6\b/.test(s)) && !ticked.some(s => /Not on this sheet/.test(s)), ticked.map(s => s.slice(0, 120)));
  await close(p, 'waiting card');
}
// ---------- companions ----------
const companion = (name, now, page, o, look, test) => async b => {
  const p = await device(b, { now, ...o }); await p.goto(origin + page); await p.clock.runFor(1500);
  const got = await p.evaluate(look); check('companions: ' + name, test(got) && !/undefined|\bnull\b|NaN|\[object/.test(JSON.stringify(got)), got); await close(p, 'companions, ' + name);
};
const quick = () => { const f = id => document.getElementById(id), t = x => x.innerText.replace(/\s+/g, ' ').trim(); return { notice: f('termNotice').hidden ? '' : t(f('termNotice')), code: t(f('lessonCode')), shut: !!f('tallyRows').inert, slot: t(f('lessonPanel')).includes('11:40') }; };
const tracker = () => [...document.querySelectorAll('#lessons article')].map(a => a.innerText.replace(/\s+/g, ' ').trim()).filter(t => /^(?:BUILD|GROW|LAUNCH) ?P4 · /.test(t))[0] || document.getElementById('lessons').innerText;
const requests = () => { const t = id => document.getElementById(id).textContent.replace(/\s+/g, ' ').trim(); return { live: t('slotPrimaryText'), second: t('slotSecondaryText'), prompt: document.getElementById('promptInput').value, slip: t('slipMetaText'),
  options: [...document.querySelectorAll('#slotSelect option')].map(o => o.textContent).filter(x => /W5 (Tue|Wed|Fri) P4|W6 Wed P2/.test(x)) }; };
const coverage = () => [...document.querySelectorAll('tr')].map(r => r.innerText.replace(/\s+/g, ' ')).filter(t => /^W5 · Fri|^W6 · Wed/.test(t));
const TUE = '2027-02-02T11:50:00', FRI = '2027-02-05T11:50:00', EXAM = { slots: { 'S1|W5|Tuesday|*': { mode: 'exam', note: '', updatedAt: '2027-02-01T08:00:00.000Z' } } };

(async () => {
  const b = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const jobs = [
    mixes, choice('GROW'), choice('BUILD'), choice('FOOD'), choice('ENZYME'), clicks, firstLook, movedPaper, practicalOff,
    order('lessons recorded', '2027-01-29T16:00:00', {}, PLANNED), order('lessons recorded', '2027-02-08T08:00:00', {}, PLANNED), order('lessons recorded', '2027-02-12T16:00:00', {}, PLANNED),
    order('taps saved in the set periods', '2027-02-05T16:00:00', { taps: 1 }, PLANNED), order('taps saved in the set periods', '2027-02-12T16:00:00', { taps: 1 }, PLANNED),
    order('marks saved there under the held lesson', '2027-02-08T08:00:00', { marks: 'held' }, KEPT), order('marks saved there under the held lesson', '2027-02-12T16:00:00', { marks: 'held' }, KEPT_BOTH),
    order('all four given back', '2027-01-29T16:00:00', { slots: status(Object.values(SET), 'normal') }, GIVEN_BACK), order('all four given back', '2027-02-12T16:00:00', { marks: 'plain', slots: status(Object.values(SET), 'normal') }, GIVEN_BACK),
    absence('Out today', 'GROW'), absence('the room brief', 'GROW'), absence('the exit save', 'BUILD'), absence('the register', 'GROW'), absence('a phone', 'BUILD'), absence('Out today', 'FOOD'), absence('the register', 'ENZYME'),
    chase('GROW', '2027-02-02T14:00:00', false), chase('GROW', '2027-02-08T10:15:00', false), chase('BUILD', '2027-02-04T08:40:00', false), chase('FOOD', '2027-02-08T11:45:00', true),
    wordsMorning, wordsLesson, wordsAhead, waitingCard,
    practical('FOOD', 'Food tests: what is in each sample?', 'Only you handle the hot water and the ethanol.', ['Eye protection', 'hot water bath', 'iodine', 'ethanol for you only']), practical('ENZYME', 'Amylase and pH: which is fastest?', 'You add every buffer.', ['Eye protection', 'amylase from the fridge', 'buffers pH 4, 7 and 10']),
    companion('Quick capture stays on the paper and records nothing', TUE, '/Quick_capture.html?now=1', {}, quick, g => g.code.startsWith(WORDS) && g.notice.startsWith(WORDS) && g.shut && g.slot),
    companion('Quick capture records the practical under its own code', FRI, '/Quick_capture.html?now=1', {}, quick, g => g.code === FOOD && !g.notice && !g.shut && g.slot),
    companion('the tracker shows the paper with nobody to mark', TUE, '/Catch_up_Tracker.html', {}, tracker, g => g.includes(WORDS + '. Nobody to mark or chase for this period.') && !/SCI_|Pupil/.test(g)),
    companion('the tracker lists the practical like any lesson', FRI, '/Catch_up_Tracker.html', {}, tracker, g => g.includes(FOOD) && /Pupil 2/.test(g)),
    companion('Requests names the paper and prepares nothing', TUE, '/Requests.html', {}, requests, g => g.live === 'Now · Tue P4 · ' + WORDS && /^Nothing to prepare for this period/.test(g.second) && !g.prompt && g.slip.startsWith(WORDS) && g.options.filter(x => x.includes(WORDS)).length === 2),
    companion('Requests prepares for the practical and keeps the curriculum lesson in view', FRI, '/Requests.html', {}, requests, g => g.prompt.includes('Lesson code: ' + FOOD) && g.options.some(x => x === 'W5 Fri P4 · SCI_LAUNCH_S1_W05_L3 · Teaching ' + FOOD + ' (Science)') && g.options.some(x => x.includes('W6 Wed P2 · SCI_LAUNCH_S1_W06_L2 · Teaching ' + ENZYME))),
    companion('Requests names the paper on a device with no class', TUE, '/Requests.html', { bare: 1 }, requests, g => g.live === 'Now · Tue P4 · ' + WORDS && g.options.filter(x => x.includes(WORDS)).length === 2),
    companion('Quick capture names the paper on a device with no class', TUE, '/Quick_capture.html?now=1', { bare: 1 }, quick, g => g.code.startsWith(WORDS) && g.shut),
    companion('a whole exam day is named and nobody is marked', TUE, '/Catch_up_Tracker.html', EXAM, () => [...document.querySelectorAll('#lessons article')].map(a => a.innerText.replace(/\s+/g, ' ')), g => g.length === 6 && g.every(t => t.includes('Formal exam, no lesson cards. Nobody to mark or chase for this period.'))),
    companion('the coverage page keeps the curriculum lesson and shows the practical as the teaching', '2027-02-04T12:00:00', '/Coverage_map.html', {}, coverage, g => g.length === 2 && g[0].includes('SCI_LAUNCH_S1_W05_L3') && g[0].includes(FOOD) && g[1].includes('SCI_LAUNCH_S1_W06_L2') && g[1].includes(ENZYME))
  ];
  await Promise.all([0, 1, 2, 3].map(async () => { while (jobs.length) { const job = jobs.shift(); await job(b).catch(e => check('a part of the suite stopped', false, String(e.stack || e).slice(0, 600))); } }));
  await b.close();
  console.log(passes + ' passed, ' + fails + ' failed');
  if (fails) process.exitCode = 1;
})().catch(e => { console.error(e); process.exitCode = 1; });
