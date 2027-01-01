// A pupil who has left: Class names takes them off every class list, and keeps their number, marks and notes.
// What has to hold, on the real pages:
//   off        "Not set" asks first. Cancel changes nothing, saved data included. Yes clears the group and the tracker line in one save
//   lists      no class tool offers, prints or chases the pupil, and their past record can still be opened. Every screen of My tools
//              that lists pupils leaves them out: postcards, weekly reports, half-term review, Friday digest, markbook and the rest
//   notes      a note saved while they were here (a step still owed, a red, a trial, a late mark) no longer comes up by itself
//   kept       their own page opens with their marks; school files stay in step with their row in; copies still carry their marks
//   copies     an older private copy leaves them off and says so; a newer one asks on the next device
//   settings   an older class settings file in My tools leaves them off and says so
//   sync       an older sync file or backup from another device does not bring them back
//   tabs       two tabs: the pupil stays off and half-typed boxes for somebody else are kept, either way round
//   back       picking a group brings them back with the same number and marks, and clears the day
//   quiet      the day stays on the device and in the private copy: not in a sync file, a backup, a print or a staff sheet
//   numbers    "Use this list", "Copy names from the tracker", "Add pupil" and the tracker's set-up box never hand their number on
//   place      a tracker that numbers pupils by place in its list: refused, with nothing changed
// Made-up classes only. No network, no real files.
// Usage: node tools/mytools/class-names-pupil-left.test.js [folder] [--only=part,part]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const DIR = path.resolve(process.argv.slice(2).find(a => !a.startsWith('--')) || path.join(__dirname, '../../kits/class_tools'));
const only = (process.argv.find(a => a.startsWith('--only=')) || '').slice(7).split(',').filter(Boolean);
const origin = 'https://tools.test', page = name => origin + '/' + name + '.html';
const LEFT = '2027-01-20', LATER = '2027-01-27', SAID = '20 January 2027';
const G = { BUILD: [1, 3, 4], GROW: [5, 6], LAUNCH: [10, 11] };
// The same class with no gaps in its numbers, for a list that gives numbers by line.
const ROW = { BUILD: [1, 2, 3], GROW: [4, 5], LAUNCH: [6, 7] };
const label = n => 'Made' + 'abcdefghijklmnopqrst'[n - 1] + ' Up' + 'abcdefghijklmnopqrst'[n - 1];
const initials = n => 'Z' + 'ABCDEFGHIJKLMNOPQRST'[n - 1];
const TAKE = 'Take Pupil 3 off the class lists?', BACK = 'Put Pupil 3 back on the class lists in ';

// These pages refuse eval, so ask the page afresh each time instead of waiting inside it.
async function until(p, what, look, arg) {
  for (const end = Date.now() + 60000; Date.now() < end; await new Promise(r => setTimeout(r, 40))) if (await p.evaluate(look, arg)) return;
  throw new Error('Waited a minute for ' + what);
}
const settle = ms => new Promise(r => setTimeout(r, ms));

// A device with a class on it. shape 'numbers': tracker lines say "Pupil 3" and nobody has a label. 'names': every pupil has a
// label and the tracker lines are those labels. 'place': the tracker lines are names and there is no label to tie them to a pupil.
async function device(browser, { shape = 'numbers', on = LEFT, width = 1366, empty = false, groups = G } = {}) {
  const everyone = Object.entries(groups).flatMap(([g, list]) => list.map(n => [n, g]));
  const ctx = await browser.newContext({ timezoneId: 'Europe/London', serviceWorkers: 'block', acceptDownloads: true, reducedMotion: 'reduce', viewport: { width, height: 900 } });
  ctx.setDefaultTimeout(60000);
  const d = { ctx, errors: [], asked: [], answer: true };
  ctx.on('page', p => {
    p.on('pageerror', e => d.errors.push(e.message));
    p.on('dialog', x => { if (x.type() !== 'beforeunload') d.asked.push(x.message()); return d.answer || x.type() === 'beforeunload' ? x.accept() : x.dismiss(); });
  });
  await ctx.route('**/*', r => {
    const url = new URL(r.request().url()), file = path.join(DIR, url.pathname);
    return url.origin === origin && /^\/[A-Za-z_]+\.(?:html|js)$/.test(url.pathname) && fs.existsSync(file) ? r.fulfill({ path: file }) : r.abort();
  });
  await ctx.clock.setFixedTime(new Date(on + 'T12:00:00Z'));
  d.open = async (name, hash = '') => { await d.all(); const p = await ctx.newPage(); await p.goto(page(name) + hash); return p; };
  // One page is kept open so that saved data can be read and written without disturbing the pages under test.
  d.store = await ctx.newPage(); await d.store.goto(page('How_to_use'));
  await d.store.evaluate(([shape, people, names, tags, empty]) => {
    const put = (k, v) => localStorage.setItem(k, JSON.stringify(v)), line = n => shape === 'numbers' ? 'Pupil ' + n : names[n], pupils = {}, lists = { BUILD: [], GROW: [], LAUNCH: [] };
    localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1');
    put('mbm_term_config_v1', { termCode: 'S1', w1Monday: '2027-01-04', weeksCount: 6 });
    if (empty) return;
    people.forEach(([n, g]) => { pupils[n] = { adapt: n === 3 ? ['Word bank'] : [], tags: [], note: n === 3 ? 'Made up note' : '', initials: tags[n], group: g, tier: 'Independent' }; lists[g].push(line(n)); });
    put('mbm_pupil_profile_v1', { version: 1, show: 'initials', pupils });
    if (shape === 'names') put('mbm_pupil_key_v1', names);
    const mark = (state, done) => ({ path: 'BUILD', subj: 'Creative Arts', lesson: 1, state, done, note: '', termCode: 'S1' });
    put('mbm_catchup_tracker_v1', { pupils: lists, marks: { ['3|Tuesday|1|' + line(3)]: mark('missed', false), ['3|Tuesday|2|' + line(3)]: mark('partial', false), ['3|Tuesday|1|' + line(1)]: mark('partial', false) },
      assessMarks: { ['BUILD|Science|' + line(3)]: { passed: true } } });
    const tally = (n, state) => ({ code: 'ART_BUILD_A2_W05_P1', path: 'BUILD', subj: 'Creative Arts', state, ts: '2027-01-19T10:05:00.000Z', note: '', termCode: 'S1' });
    put('mbm_exit_tally_v1', { '3|Tuesday|1|1': tally(1, 'got'), '3|Tuesday|1|3': tally(3, 'absent'), '3|Tuesday|1|4': tally(4, 'got') });
    put('mbm_iedp_targets_v1', { 3: 'Made up target line' });
  }, [shape, everyone, Object.fromEntries(everyone.map(([n]) => [n, label(n)])), Object.fromEntries(everyone.map(([n]) => [n, initials(n)])), empty]);
  // A save reaches the other tabs a moment after the tab that made it, and later on a busy machine. So saved data is read, and
  // a page is opened, only once every open tab holds the same.
  const held = p => p.evaluate(() => JSON.stringify(Object.keys(localStorage).sort().map(k => [k, localStorage.getItem(k)]))).catch(() => '');
  d.all = async () => {
    for (const end = Date.now() + 60000; Date.now() < end; await settle(40)) {
      const [first, ...rest] = await Promise.all(ctx.pages().map(held));
      if (first && rest.every(x => x === first)) return Object.fromEntries(JSON.parse(first));
    }
    throw new Error('Waited a minute for every open tab to hold the same saved records');
  };
  d.read = async () => {
    const all = await d.all(), get = k => JSON.parse(all[k] || '{}');
    return { key: get('mbm_pupil_key_v1'), pupils: get('mbm_pupil_profile_v1').pupils || {}, tracker: get('mbm_catchup_tracker_v1'), all };
  };
  d.names = async () => { const p = await d.open('Class_names'); await p.locator('#group-1').waitFor({ state: 'attached' }); return p; };
  d.close = async () => { assert.deepEqual(d.errors, [], 'no page errors'); await ctx.close(); };
  return d;
}
const status = p => p.locator('#profileStatus').textContent();
const savedNow = (p, words = /Saved on this device/) => p.locator('#profileStatus').filter({ hasText: words }).waitFor();
const pick = (p, n, group) => p.locator('#group-' + n).selectOption(group);
const takeOff = async (d, p) => { d.answer = true; await pick(p, 3, ''); await savedNow(p, /Pupil 3 is off the class lists/); await d.all(); };
const lines = s => Object.fromEntries(Object.entries(s.tracker.pupils).map(([g, list]) => [g, [...list]]));
const without = (all, ...keys) => Object.fromEntries(Object.entries(all).filter(([k]) => !keys.includes(k)));
const offOn = (s, day = LEFT, group = 'BUILD') => assert.deepEqual([s.pupils[3].group || '', s.pupils[3].left, s.pupils[3].leftGroup], ['', day, group]);
const load = async (p, text) => { await p.locator('#loadCopy').setInputFiles({ name: 'profile.txt', mimeType: 'text/plain', buffer: Buffer.from(text) }); await savedNow(p, /Private copy loaded/); };
const save = async p => { await p.locator('#saveProfile').click(); await savedNow(p); };
// What the tracker's full history shows for one pupil, through its own filter.
const history = (p, n) => p.evaluate(n => {
  const set = (id, v) => { const el = document.getElementById(id); el.value = v; el.dispatchEvent(new Event('change')); };
  set('filter', 'all'); set('pfilter', 'Pupil ' + n);
  return [...document.querySelectorAll('#table tbody tr')].map(tr => tr.children[1].firstChild.textContent + ' · ' + tr.querySelector('.statebtn').textContent);
}, n);
async function copyFrom(p) {
  const [file] = await Promise.all([p.waitForEvent('download'), p.locator('#saveCopy').click()]), parts = [];
  for await (const part of await file.createReadStream()) parts.push(part);
  return Buffer.concat(parts).toString('utf8');
}

// Is this pupil named in any of these places, in the words on the screen or in a box? My tools writes a label as its tag.
const shows = (p, sel, n, shape) => p.evaluate(([sel, words]) => {
  const named = new RegExp(words);
  return [...document.querySelectorAll(sel)].some(el => {
    for (const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); walk.nextNode();) if (named.test(walk.currentNode.data)) return true;
    return [el, ...el.querySelectorAll('input, textarea')].some(box => typeof box.value === 'string' && named.test(box.value));
  });
}, [sel, '\\b(?:Pupil ' + n + '|' + (shape === 'names' ? 'MUP' + 'ABCDEFGHIJKLMNOPQRST'[n - 1] + '|' + label(n) : initials(n)) + ')\\b']);
// The screens of My tools that list pupils: where to look, somebody who stays on it, and how it opens.
const SCREENS = {
  postcards: ['#aaaPostcardsMount, #aaaCommsPupilSel', 1, () => aaaHooks.openPostcardsModal(0)],
  'weekly reports': ['#aaaWkReportMount, #aaaWkReportPupilSel', 1, () => aaaHooks.openWeeklyReportsModal()],
  'weekly reports, GROW': ['#aaaWkReportMount, #aaaWkReportPupilSel', 5, () => { aaaHooks.openWeeklyReportsModal(); document.querySelector('[data-wk-path="GROW"]').click(); }],
  'half-term review': ['#aaaTermReviewMount, #aaaTermPupilSel', 1, () => aaaHooks.openTermReviewModal(0)],
  'Friday digest': ['#aaaDigestOutput, #aaaFridayChecklist', 1, () => document.getElementById('aaaBuildFridayDigestBtn').click()],
  markbook: ['#aaaMatrixRagMount', 1, () => aaaHooks.openMatrixModal()],
  checkpoints: ['#aaaCpListMount', 1, () => aaaHooks.openMatrixModal('checkpoints')],
  mocks: ['#aaaMockListMount', 1, () => aaaHooks.openMatrixModal('mocks')],
  effort: ['#aaaEffortMount', 1, () => aaaHooks.openMatrixModal('effort')],
  graphs: ['#aaaGraphsPupilSel', 1, () => aaaHooks.openGraphsModal({ scope: 'pupil' })],
  seating: ['#aaaSeatingBenchMount', 1, () => aaaHooks.openSeatingModal()],
  'leadership pack': ['#aaaQaSubgroupGrid', 1, () => aaaHooks.openQaPackModal()],
  'story sheet': ['#aaaStoryPupilSel', 1, () => aaaHooks.openStorySheetModal()],
  'report words': ['#aaaRepPupilSel', 1, () => aaaHooks.openReportPromptModal()],
  'quick search': ['#aaaCmdResultsList', 1, () => aaaHooks.openCommandPalette()],
  'missed-work table': ['#aaaTriTableMount, #aaaTriPupilFilter', 1, () => aaaHooks.openTriangulationModal()],
  'day register': ['#aaaTriRollGridMount', 1, () => aaaHooks.openTriangulationModal('roll940')],
  'quick register': ['#mbmQrList', 1, () => document.getElementById('openQuickRegBtn').click()],
  'who needs a word': ['#aaaCohortDashMount', 1, () => document.getElementById('aaaOpenCohortDashBtn').click()]
};
const screens = async (d, shape) => {
  const p = await d.open('My_tools'), out = {}; await until(p, 'the tools', () => !!window.aaaHooks);
  for (const [name, [sel, other, open]] of Object.entries(SCREENS)) {
    await p.evaluate(open); await settle(60); out[name] = [await shows(p, sel, 3, shape), await shows(p, sel, other, shape)];
    await p.evaluate(() => document.querySelectorAll('dialog[open]').forEach(x => x.close()));
  }
  await p.close(); return out;
};
const everywhere = (value, except = {}) => ({ ...Object.fromEntries(Object.keys(SCREENS).map(k => [k, value])), ...except });

// Runs inside a page: notes on Pupil 3 and Pupil 4 from this week and last. Wednesday's period 4 is BUILD science, and so was Monday's period 3.
const saveNotes = () => {
  const put = (k, v) => localStorage.setItem(k, JSON.stringify(v)), add = (k, more) => put(k, { ...JSON.parse(localStorage.getItem(k) || '{}'), ...more });
  const each = f => [3, 4].map(f), by = f => Object.fromEntries(each(n => [n, f(n)])), at = '2027-01-18T11:30:00.000Z', id = '2027-01-18|3|BUILD', where = { w: 3, day: 'Monday', p: 3, path: 'BUILD', subj: 'Science' };
  const late = { am: 'L', pm: '\\', cat: 'LATE', minsLate: 12, whereTag: '', periodsOut: [], source: 'manual', updatedAt: at };
  add('mbm_exit_tally_v1', Object.fromEntries([[2, 'Monday', 3, '2027-01-11'], [2, 'Wednesday', 4, '2027-01-13'], [3, 'Monday', 3, '2027-01-18']].flatMap(([w, day, p, iso]) => [1, 3, 4].map(n => [[w, day, p, n].join('|'),
    { code: '', path: 'BUILD', subj: 'Science', state: n === 1 ? 'got' : 'again', support: 'I', barrier: n === 1 ? '' : 'concept', ts: iso + 'T12:00:00.000Z', lessonDate: iso, date: iso, note: '', termCode: 'S1' }]))));
  put('mbm_next_actions_v1', { v: 1, lessons: { [id]: { ...where, id, iso: '2027-01-18', code: 'SCI_BUILD_S1_W02_P1', skill: 'Made up skill', size: 3, present: 3, absent: 0, classAction: '', adjust: 'Made up adjustment', finishedAt: at,
    pupils: by(n => ({ state: 'again', action: 'Made up next step ' + n, reason: 'Made up reason', moment: '' })), watch: each(n => ({ n, skill: 'Made up skill', moment: 'in the first independent step', reason: 'Made up reason' })) } }, recheck: each(n => ({ n, subj: 'Science', skill: 'Made up check', addedISO: '2027-01-18' })) });
  put('mbm_confidence_v1', { version: 1, lessons: { [id]: { path: 'BUILD', subj: 'Science', iso: '2027-01-18', p: 3, code: 'OLD_CODE', rag: { 1: 'A', 3: 'R', 4: 'R' }, action: 'Made up action' } } });
  put('mbm_observations_v1', { v: 1, items: each(n => ({ ...where, id: 'ob' + n, n, iso: '2027-01-18', ts: at, source: 'TA', how: 'prompt', saw: 'Made up sight of ' + n, check: 'Made up check', skill: 'Made up skill', did: 'Made up deed', helped: [], sitting: id })) });
  put('mbm_deferred_steps_v1', { version: 1, items: [{ ...where, id: 'df1', step: 'test', everyone: 'the design', present: 3, done: [1], waiting: [3, 4], made: at }] });
  put('mbm_trials_v1', { version: 1, items: each(n => ({ id: 'tr' + n, n, subj: 'Science', what: 'Made up trial', status: 'trial', started: '2027-01-04' })) });
  put('mbm_reg_attendance_v1', { version: 1, cfg: {}, days: Object.fromEntries(['2027-01-11', '2027-01-12', '2027-01-13'].map(iso => [iso, by(() => late)])) });
  put('mbm_followups_v1', { v: 1, items: each(n => ({ id: 'fu_' + n, kind: 'followup', n, text: 'Made up follow-up', due: '2027-01-21', createdAt: '2027-01-18', doneAt: '' })) });
  put('mbm_practical_log_v1', each(n => ({ pupil: 'Pupil ' + n, practical: 'Made up practical', date: '2027-01-13', code: 'SCI_BUILD_S1_W01_P2', status: 'Did it', path: 'BUILD' })));
  const marks = JSON.parse(localStorage.getItem('mbm_catchup_tracker_v1')), line = marks.pupils.BUILD[2]; marks.marks['3|Tuesday|1|' + line] = { ...marks.marks['3|Tuesday|1|' + marks.pupils.BUILD[1]] }; put('mbm_catchup_tracker_v1', marks);
};

const parts = {
  async off(browser) {
    for (const [shape, width] of [['numbers', 1366], ['names', 390]]) {
      const d = await device(browser, { shape, width }), p = await d.names(), before = await d.read();
      assert.equal(await p.locator('#left-3').isVisible(), false);
      // Cancel: the old group is back in the box and nothing at all is written, then or a moment later.
      d.answer = false; await pick(p, 3, '');
      assert.deepEqual(d.asked, [TAKE + '\n\nTheir marks and notes stay saved. Do not give this number to anyone else.']);
      assert.equal(await p.locator('#group-3').inputValue(), 'BUILD');
      await settle(700); assert.deepEqual(await d.all(), before.all, 'Cancel writes nothing');
      // Yes: one save clears the group, keeps the day and the old group with the pupil, and takes out that one tracker line.
      await takeOff(d, p);
      const now = await d.read(), { group, left, leftGroup, ...kept } = now.pupils[3], { group: was, ...rest } = before.pupils[3];
      assert.deepEqual([group, left, leftGroup, was], ['', LEFT, 'BUILD', 'BUILD']);
      assert.deepEqual({ ...rest, ...(shape === 'names' ? { initials: 'MUPC' } : {}), printNote: false }, kept, 'every other detail of the pupil is kept');
      const gone = lines(before); gone.BUILD.splice(1, 1); assert.deepEqual(lines(now), gone, 'only their line is taken out');
      assert.deepEqual({ ...now.tracker, pupils: 0 }, { ...before.tracker, pupils: 0 }, 'every mark and tick is as it was');
      assert.deepEqual(now.key, before.key, 'labels are kept, so a name is still swapped for its number in exports');
      const stamps = ['mbm_pupil_profile_v1', 'mbm_pupil_key_v1', 'mbm_catchup_tracker_v1', 'mbm_names_changed_v1'];
      assert.deepEqual(without(now.all, ...stamps), without(before.all, ...stamps), 'no other saved record is touched');
      for (const n of [1, 4, 5, 6, 10, 11]) assert.deepEqual([now.pupils[n].group, now.pupils[n].left], [before.pupils[n].group, undefined]);
      // The card says so in words, now and after the page is opened again.
      for (const again of [false, true]) {
        if (again) await p.reload();
        assert.equal(await p.locator('#left-3').textContent(), 'Off the class lists since ' + SAID + '. Marks, notes and past records are kept. Pick a group to bring them back.');
        assert.deepEqual([await p.locator('#left-3').isVisible(), await p.locator('#takeoff-3').isVisible(), await p.locator('#group-3').inputValue(), await p.locator('#left-4').isVisible()], [true, false, '', false]);
      }
      // A later save of somebody else leaves the pupil off, and the day as it was.
      d.asked.length = 0; await p.locator('#adapt-5-0').evaluate(el => { el.closest('details').open = true; }); await p.locator('#adapt-5-0').fill('Reader'); await savedNow(p);
      const later = await d.read(); offOn(later); assert.deepEqual([lines(later), later.pupils[5].adapt, d.asked], [gone, ['Reader'], []]);
      await d.close();
    }
    // A group cleared before this switch existed: the tracker still lists the pupil. The card says so and offers the switch.
    const d = await device(browser);
    await d.store.evaluate(() => { const k = 'mbm_pupil_profile_v1', s = JSON.parse(localStorage.getItem(k)); s.pupils[3].group = ''; localStorage.setItem(k, JSON.stringify(s)); });
    const p = await d.names();
    assert.equal(await p.locator('#left-3').textContent(), 'The tracker still lists this pupil in BUILD.');
    d.answer = false; await p.locator('#takeoff-3').click(); assert.ok(d.asked[0].startsWith(TAKE)); assert.deepEqual(lines(await d.read()), lines({ tracker: { pupils: { BUILD: ['Pupil 1', 'Pupil 3', 'Pupil 4'], GROW: ['Pupil 5', 'Pupil 6'], LAUNCH: ['Pupil 10', 'Pupil 11'] } } }));
    d.answer = true; await p.locator('#takeoff-3').click(); await savedNow(p, /Pupil 3 is off/);
    offOn(await d.read()); assert.deepEqual(lines(await d.read()).BUILD, ['Pupil 1', 'Pupil 4']); assert.equal(await p.locator('#takeoff-3').isVisible(), false);
    await d.close();
  },

  // The question is for a pupil a class list holds. A card added by mistake was never a pupil.
  async asks(browser) {
    const d = await device(browser), p = await d.names();
    await p.locator('#addPupil').click(); assert.equal(await p.locator('#label-13').count(), 1);
    await pick(p, 13, 'GROW'); await savedNow(p); await pick(p, 13, ''); await p.locator('#profileStatus').filter({ hasText: /^✓ Saved on this device\.$/ }).waitFor(); await settle(600);
    let s = await d.read(); assert.deepEqual([d.asked, s.pupils[13].group, s.pupils[13].left], [[], '', undefined], 'an empty new card asks nothing');
    // With a label in it, the same card is a pupil.
    await p.locator('#label-13').fill('Made Up Maple'); await pick(p, 13, 'GROW'); await savedNow(p);
    await until(p, 'the new pupil', () => JSON.parse(localStorage.getItem('mbm_pupil_profile_v1')).pupils[13].group === 'GROW');
    await pick(p, 13, ''); await savedNow(p, /Pupil 13 is off/); assert.equal(d.asked.length, 1);
    s = await d.read(); assert.deepEqual([s.pupils[13].left, s.pupils[13].leftGroup, s.key[13]], [LEFT, 'GROW', 'Made Up Maple']);
    // A pupil moves between groups with no question, as before.
    await pick(p, 4, 'GROW'); await savedNow(p); await settle(500); s = await d.read();
    assert.deepEqual([d.asked.length, s.pupils[4].group, lines(s).GROW], [1, 'GROW', ['Pupil 4', 'Pupil 5', 'Pupil 6']]);
    await d.close();
  },

  async lists(browser) {
    for (const shape of ['numbers', 'names']) {
      const d = await device(browser, { shape });
      const desk = async () => {
        const p = await d.open('My_tools'); await p.evaluate(iso => mbmPupilPrint.day(iso), LEFT);
        const form = p.frameLocator('#mbmSpringPackDialog iframe'); await form.locator('#rows section.card').first().waitFor({ state: 'attached' });
        const cards = await form.locator('#rows').evaluate(el => [...el.querySelectorAll('section.card')].map(c => c.textContent.replace(/\s+/g, ' ')));
        await form.locator('#close').evaluate(el => el.click()); await p.locator('#mbmSpringPackDialog').waitFor({ state: 'detached' });
        const roster = await p.evaluate(() => { const r = buildRoster(); return { groups: r.groups, quick: [...document.querySelectorAll('#mbmQuickRegPupilSel option')].map(o => +o.value), pages: [...document.querySelectorAll('#pupilPagesList a')].map(a => a.getAttribute('href') + a.textContent.replace(/^.*·/, '')) }; });
        await p.close(); return { cards, ...roster };
      };
      const look = async () => {
        const out = { desk: await desk() }, hits = (p, sel) => shows(p, sel, 3, shape);
        await Promise.all([
          (async () => { out.screens = await screens(d, shape); })(),
          (async () => { const p = await d.open('Catch_up_Tracker'); for (const view of ['list', 'assess', 'setup', 'today']) await p.locator('button[data-view="' + view + '"]').click();
            out.tracker = { chase: +(await p.locator('#openCountBadge').textContent()), day: await hits(p, '#lessons, #dayAbsentChips, #todayStrip'), ticks: await hits(p, '#atable'), setup: await hits(p, '#numbersBUILD'),
              record: await p.evaluate(() => [...document.querySelector('#pfilter').options].some(o => o.value === 'Pupil 3')) }; await p.close(); })(),
          (async () => { const p = await d.open('Quick_capture'); await until(p, 'Quick capture', () => document.querySelector('#absence-pupil').options.length === 20);
            out.capture = { tally: await hits(p, '#tallyRows, #evidencePupils, #booksList'), chase: await p.locator('#absenceCards [data-pupil="3"]').count() };
            await p.evaluate(() => { const set = (id, v) => { const el = document.getElementById(id); el.value = v; el.dispatchEvent(new Event('change')); }; set('absence-week', '3'); set('absence-pupil', '3'); });
            out.capture.record = await p.locator('#absence-count').textContent(); await p.close(); })(),
          (async () => { const p = await d.open('Practical_log'); await p.locator('#path').selectOption('BUILD'); out.practicals = await p.locator('#pupilRows select[data-p]').evaluateAll(a => a.map(x => x.dataset.p)); await p.close(); })(),
          (async () => { const p = await d.open('Award_tracker'); const people = {};
            for (const g of ['BUILD', 'GROW']) { await p.evaluate(g => { const el = document.getElementById('unitPathFilter'); el.value = g; el.dispatchEvent(new Event('change')); }, g); people[g] = await p.locator('#saPupil option').evaluateAll(a => a.map(o => +o.value)); }
            out.awards = [people.BUILD.includes(3), people.GROW.includes(3)]; await p.close(); })(),
          (async () => { const p = await d.open('Missed_last_week'); await p.locator('#todayStrip h2').waitFor({ state: 'attached' }); out.lastWeek = await hits(p, '#todayStrip'); await p.close(); })(),
          (async () => { const p = await d.open('Pupil_overview'); await p.locator('#timelinePupil option').nth(2).waitFor({ state: 'attached' }); out.overview = await p.locator('#timelinePupil option').evaluateAll(a => a.some(o => /Pupil 3\b/.test(o.textContent))); await p.close(); })()
        ]);
        return out;
      };
      // One quiz and one mock with marks, so that the screens for marks have something to list.
      await d.store.evaluate(() => localStorage.setItem('mbm_assessments_v1', JSON.stringify([['quiz', 'Made up quiz'], ['mock', 'Science mock']].map(([kind, title]) => ({ id: kind + '_1', kind, title, subject: 'Science', paper: '', skill: 'Made up skill', maxScore: 20, date: '2027-01-13', scores: { 1: { raw: 11, pct: 55 }, 3: { raw: 13, pct: 65 } } })))));
      const before = await look();
      assert.deepEqual(before.desk.groups.BUILD, [1, 3, 4]); assert.ok(before.desk.quick.includes(3));
      assert.deepEqual([before.tracker, before.capture, before.lastWeek, before.awards], [{ chase: 2, day: true, ticks: true, setup: true, record: true }, { tally: true, chase: 1, record: before.capture.record }, true, [true, false]]);
      assert.ok(before.practicals.includes('Pupil 3'));
      assert.deepEqual(before.screens, everywhere([true, true], { 'weekly reports, GROW': [false, true] }));
      const p = await d.names(); await takeOff(d, p); await p.close();
      const after = await look();
      assert.deepEqual(after.desk.groups, { BUILD: [1, 4], GROW: [5, 6], LAUNCH: [10, 11] });
      assert.deepEqual(after.screens, everywhere([false, true]), 'no screen of My tools lists them, and everybody else is still there');
      assert.ok(after.desk.cards.length && after.desk.cards.length < before.desk.cards.length, 'nothing prints for them'); assert.equal(after.desk.quick.includes(3), false);
      assert.deepEqual([after.tracker, after.capture, after.lastWeek], [{ chase: 1, day: false, ticks: false, setup: false, record: true }, { tally: false, chase: 0, record: before.capture.record }, false], 'nobody chases them; the full history still has them');
      assert.match(after.capture.record, /^1 missed lessons? for /); assert.deepEqual(after.practicals, ['Pupil 1', 'Pupil 4']);
      assert.deepEqual(after.awards, [true, false], 'awards stay under the group they left'); assert.equal(after.overview, true);
      assert.ok(after.desk.pages.includes('#pupil=3 Off the class lists'), JSON.stringify(after.desk.pages));
      // Their own page in My tools still opens, with what was saved for them.
      const own = await d.open('My_tools', '#pupil=3'); await until(own, 'their page', () => /Word bank/.test(document.querySelector('#pupilPage').textContent)); await own.close();
      await d.close();
    }
  },

  // What was saved in lessons while they were here, and comes up by itself later. Pupil 4 has every one of these notes too, and stays.
  async notes(browser) {
    for (const shape of ['numbers', 'names']) {
      const d = await device(browser, { shape }); await d.store.evaluate(saveNotes);
      const look = async () => {
        const p = await d.open('My_tools'), out = {}; await until(p, 'the tools', () => !!window.aaaHooks);
        await p.evaluate(() => { document.querySelectorAll('details').forEach(x => { x.open = true; }); renderAll(); });
        await until(p, 'the next lesson', () => document.querySelectorAll('#aaaSinceLastList > *').length === 3 && /Made up/.test(document.querySelector('#briefNextBox').textContent));
        for (const [name, sel, open] of [
          ['since last lesson', '#aaaSinceLastList'], ['next step', '#briefNextBox'], ['day card', '#teachingDay'], ['trials', '#trList'],
          ['Friday follow-up', '#obsOutText', () => document.getElementById('obsFridayBtn').click()], ['what to do Monday', '#wsWeek', () => document.getElementById('obsMondayBtn').click()],
          ['missed-work table', '#aaaTriTableMount', () => aaaHooks.openTriangulationModal()], ['late arrivals', '#aaaTriPatternsMount', () => aaaHooks.openTriangulationModal('patterns')]
        ]) {
          if (open) { await p.evaluate(open); await settle(60); } out[name] = [await shows(p, sel, 3, shape), await shows(p, sel, 4, shape)];
          await p.evaluate(() => document.querySelectorAll('dialog[open]').forEach(x => x.close()));
        }
        const counted = await p.evaluate(() => { const m = aaaHooks.compileLeadershipQaModel(); return [m.pupilCount, m.cuOpen]; });
        await p.close(); return [Object.fromEntries(Object.entries(out).map(([k, v]) => [k, v.join()])), counted];
      };
      const all = value => Object.fromEntries(['since last lesson', 'next step', 'day card', 'trials', 'Friday follow-up', 'what to do Monday', 'missed-work table', 'late arrivals'].map(k => [k, value]));
      assert.deepEqual(await look(), [all('true,true'), [7, 4]]); const kept = await d.all();
      const c = await d.names(); await takeOff(d, c); await c.close();
      assert.deepEqual(await look(), [all('false,true'), [6, 2]], 'their notes wait; the same notes on somebody else still come up');
      // Nothing was thrown away to get there.
      const now = await d.all(); for (const k of ['mbm_next_actions_v1', 'mbm_confidence_v1', 'mbm_observations_v1', 'mbm_deferred_steps_v1', 'mbm_trials_v1', 'mbm_reg_attendance_v1']) assert.equal(now[k], kept[k], k);
      await d.close();
    }
  },

  // Their record stays whole: in every copy, in saved register days, in a school file that still has their row, and on their own page.
  async kept(browser) {
    for (const shape of ['numbers', 'names']) {
      const d = await device(browser, { shape }); await d.store.evaluate(saveNotes);
      await d.store.evaluate(() => {
        localStorage.setItem('mbm_assessments_v1', JSON.stringify([{ id: 'mock_1', kind: 'mock', title: 'Science mock', subject: 'Science', paper: '', maxScore: 20, date: '2027-01-13', scores: { 1: { raw: 11, pct: 55 }, 3: { raw: 13, pct: 65 }, 4: { raw: 17, pct: 85 } } }]));
        localStorage.setItem('mbm_register_map_v1', JSON.stringify({ v: 1, headers: ['Name', 'Ref', 'Mark', 'Grade'], idCol: 0, markCol: 2, gradeCol: 3 }));
      });
      const p = await d.open('My_tools'); await until(p, 'the tools', () => !!window.aaaHooks);
      // Every copy made here, boiled down to what it holds for them.
      const copies = () => p.evaluate(() => {
        const sync = aaaHooks.buildPhoneLiveSyncPayload(), safe = buildFullSafeBackup(), theirs = x => Object.entries(x).filter(([k]) => /(?:^|\|)(?:Pupil )?3$/.test(k)).map(([k, v]) => k + ' ' + v.state);
        return { text: JSON.stringify([sync, safe]), held: [sync.backup, safe].map(f => ({ marks: theirs(f.data.tally), tracker: theirs(f.data.tracker.marks), practical: f.data.practical.map(x => x.pupil), adapt: f.data.profilePublic.pupils[3].adapt })) };
      });
      const own = () => p.evaluate(() => { aaaHooks.openPupil360Modal(3); const $ = id => document.getElementById(id);
        return { who: $('aaa360PupilSel').value, figures: [...document.querySelectorAll('#aaa360KpisMount b')].map(b => b.textContent), charts: $('aaa360ChartsMount').textContent, off: $('aaa360Left')?.hidden === false ? $('aaa360Left').textContent : '', group: $('aaa360PathwaySel').value,
          waits: [...new Set(['Graphs', 'Weekly', 'Apdr', 'Postcard'].map(x => $('aaa360Jump' + x + 'Btn').disabled).concat($('aaa360StorySheetBtn').disabled, $('aaa360ReportPromptBtn').disabled))] }; });
      const before = { copies: await copies(), own: await own() };
      assert.deepEqual([before.own.who, before.own.off, before.own.group, before.own.waits, before.own.figures.length], ['3', '', 'BUILD', [false], 6]);
      assert.deepEqual(before.copies.held[1].practical, ['Pupil 3', 'Pupil 4']); assert.equal(before.copies.held[1].marks.length, 4);

      const c = await d.names(); await takeOff(d, c); await c.close();
      await until(p, 'the save to reach My tools', () => JSON.parse(localStorage.getItem('mbm_pupil_profile_v1')).pupils[3].left && !buildRoster().groups.BUILD.includes(3));
      const after = await copies(); assert.deepEqual(after.held, before.copies.held, 'the sync file and the backup still carry their marks under the same number');
      if (shape === 'names') assert.equal(/Made[a-t] Up[a-t]/.test(after.text), false, 'their name is still swapped for the number in every copy');
      assert.deepEqual(await p.evaluate(() => { aaaHooks.partSix.renderSoon(); return aaaHooks.partSix.followUps().map(x => x.n); }), [3, 4]);
      assert.equal(await shows(p, '#aaaSoonBox', 3, shape), true, 'a reminder you typed yourself keeps its pupil, and stays until you press Done');

      // A school file that still has their row: every line stays with its own pupil, and nothing is marked for them.
      const names = [1, 3, 4].map(n => shape === 'names' ? label(n) : 'Pupil ' + n);
      const read = await p.evaluate(([a, b, c]) => ['Name\t18/01/2027 AM\t18/01/2027 PM\n' + a + '\t/\t\\\n' + b + '\tN\tN\n' + c + '\tL\t\\', [a, b, c, 'Mon 18 Jan', '/ \\', 'N N', 'L \\'].join('\n'), a + '  /\n' + b + '  N\n' + c + '  L']
        .map(text => Object.entries(aaaHooks.parseSchoolRegisterInput(text, { defaultDateIso: '2027-01-18' }).byDate['2027-01-18']).map(([n, r]) => n + ' ' + r.cat).join(', ')), names);
      assert.deepEqual(read, ['1 IN, 4 LATE', '1 IN, 4 LATE', '1 IN, 4 LATE'], 'a table, a page copied as names then marks, and plain lines');
      if (shape === 'names') {
        const sheet = await p.evaluate(rows => { const m = aaaHooks.mocks; m.loadSheetText(['Name,Ref,Mark,Grade'].concat(rows.map((n, i) => n + ',R' + i + ',,')).join('\n')); return m.buildRegisterCsv('mock_1'); }, names);
        // Two pupils with one first name, and one of them left: a line with that name alone is nobody's, as it was before.
        assert.equal(await p.evaluate(() => { const r = buildRoster(); return aaaHooks.matchRegisterPupilText('Sam', { ...r, keyByNum: { ...r.keyByNum, 1: 'Sam Upa', 3: 'Sam Upc' } }, { pathwayHint: 'BUILD' }); }), 0);
        assert.equal(sheet.csv, 'Name,Ref,Mark,Grade\r\nMadea Upa,R0,11,\r\nMadec Upc,R1,13,\r\nMaded Upd,R2,17,\r\n', 'the marksheet goes back with every row filled');
      }

      // A linked school spreadsheet: their row is left exactly as the school wrote it, and nothing is read from it.
      const linked = await p.evaluate(async rows => {
        await aaaHooks.loadFileIntoSheetLinker(new File(['Name,Current score\n' + rows.map((n, i) => n + ',' + (41 + i)).join('\n')], 'made up.csv'));
        const paste = aaaHooks.buildLinkedSheetCopyBlock('current').split('\n'); aaaHooks.pullFromLinkedSheet();
        return [paste, Object.keys(JSON.parse(localStorage.getItem('mbm_assessments_v1')).find(x => x.id.startsWith('lnk_')).scores)];
      }, names);
      assert.deepEqual(linked, [['55', '42', '85'], ['1', '4']]);

      // Filling a saved register day in again keeps their row, and never makes them a new one.
      const days = () => p.evaluate(() => Object.fromEntries(Object.entries(JSON.parse(localStorage.getItem('mbm_reg_attendance_v1')).days).map(([iso, day]) => [iso, [3, 4].map(n => day[n] ? day[n].cat + ' ' + day[n].updatedAt.slice(0, 10) : '')])));
      const press = (iso, id) => p.evaluate(([iso, id]) => { aaaHooks.openTriangulationModal('roll940'); const box = document.getElementById('aaaTriRollDateInp'); box.value = iso; box.dispatchEvent(new Event('change')); document.getElementById(id).click(); document.querySelectorAll('dialog[open]').forEach(x => x.close()); }, [iso, id]);
      await press('2027-01-13', 'aaaTriRollFromTalliesBtn'); await press('2027-01-12', 'aaaTriRollCopyPrevBtn'); await press('2027-01-14', 'aaaTriRollCopyPrevBtn');
      assert.deepEqual(await days(), { '2027-01-11': ['LATE 2027-01-18', 'LATE 2027-01-18'], '2027-01-12': ['LATE 2027-01-18', 'LATE ' + LEFT], '2027-01-13': ['LATE 2027-01-18', 'IN ' + LEFT], '2027-01-14': ['', 'IN ' + LEFT] });

      // Their own page opens with the same figures and says they are off. What is made for pupils on the lists waits.
      const page360 = await own();
      assert.deepEqual([page360.who, page360.figures, page360.charts, page360.group, page360.waits], ['3', before.own.figures, before.own.charts, '', [true]]);
      assert.equal(page360.off, 'Off the class lists since ' + SAID + '. This page still shows what was saved. For graphs, reports and cards, pick their class above first: that puts them back on the lists.');
      const step = id => p.evaluate(id => { document.getElementById(id).click(); return [document.getElementById('aaa360PupilSel').value, document.getElementById('aaa360Left').hidden, document.getElementById('aaa360JumpGraphsBtn').disabled]; }, id);
      assert.deepEqual([await step('aaa360PrevBtn'), await step('aaa360NextBtn'), await step('aaa360NextBtn'), await step('aaa360PrevBtn')], [['1', true, false], ['3', false, true], ['4', true, false], ['3', false, true]]);
      // A call home about them can still be written down there.
      await p.evaluate(() => { document.getElementById('aaa360CommsNoteInp').value = 'Made up call'; document.getElementById('aaa360CommsAddBtn').click(); });
      assert.deepEqual(await p.evaluate(() => aaaHooks.readCommsLog().map(x => [x.n, x.note])), [[3, 'Made up call']]);
      // Picking a class there asks first. Cancel writes nothing. OK puts them back with everything.
      // A little after it opens the page files its own safety copy and notes the time. On a slow machine that note can land late, so it comes first.
      await until(p, 'the page to file its own safety copy', () => localStorage.getItem('mbm_vault_last_ts_v1') !== null);
      const off = await d.all(); d.asked.length = 0; d.answer = false; await p.locator('#aaa360PathwaySel').selectOption('BUILD'); await settle(300);
      assert.deepEqual([d.asked, await p.locator('#aaa360PathwaySel').inputValue()], [['Put Pupil 3 back on the class lists in BUILD?\n\nTheir old marks and notes come back with them.'], '']); assert.deepEqual(await d.all(), off);
      d.answer = true; await p.locator('#aaa360PathwaySel').selectOption('BUILD'); await until(p, 'them to be back', () => buildRoster().groups.BUILD.includes(3));
      const s = await d.read(); assert.deepEqual([s.pupils[3].group, s.pupils[3].left, s.pupils[3].leftGroup], ['BUILD', undefined, undefined]);
      const back = await own(); assert.deepEqual([back.off, back.group, back.waits], ['', 'BUILD', [false]]);
      await d.close();
    }
  },

  async copies(browser) {
    for (const shape of ['numbers', 'names']) {
      // On the laptop: a copy from before, then the pupil comes off, then a copy from after.
      const d = await device(browser, { shape }), p = await d.names(), first = await d.read(), old = await copyFrom(p);
      await takeOff(d, p); const fresh = await copyFrom(p), row = JSON.parse(fresh).pupils[3];
      assert.deepEqual([row.left, row.leftGroup, 'group' in row, Object.keys(JSON.parse(fresh).pupils).length], [LEFT, 'BUILD', false, 7], 'the private copy carries the day and no group');
      // The old copy must not bring them back in silence, whatever else it puts back.
      await d.ctx.clock.setFixedTime(new Date(LATER + 'T12:00:00Z')); d.asked.length = 0;
      const was = JSON.parse(old); was.pupils[3].adapt = ['Reader']; was.pupils[5].adapt = ['Extra time'];
      await load(p, JSON.stringify(was));
      for (const where of ['#profileStatus', '#copyStatus']) assert.match(await p.locator(where).textContent(), new RegExp('Pupil 3 came off the class lists on ' + SAID + ' and will stay off\\. To bring them back, pick their group\\.'));
      assert.equal(await p.locator('#group-3').inputValue(), ''); await save(p);
      let s = await d.read(); offOn(s); assert.deepEqual([lines(s).BUILD.length, s.pupils[5].adapt, s.pupils[3].adapt, d.asked], [2, ['Extra time'], ['Reader'], []]);
      assert.equal(s.all.mbm_names_copy_saved_v1 < s.all.mbm_names_changed_v1, true, 'an old copy does not count as the latest one');
      await d.close();

      // On the phone, where the pupil is still listed: the newer copy asks. No keeps them on, with no day saved.
      const phone = await device(browser, { shape, on: LATER, width: 390 }), q = await phone.names();
      phone.answer = false; await load(q, fresh);
      assert.deepEqual(phone.asked, ['This copy says Pupil 3 came off the class lists on ' + SAID + '. Take them off the lists here too?\n\nTheir marks and notes stay saved.']);
      assert.match(await status(q), /Pupil 3 will stay on the class lists here\./); assert.equal(await q.locator('#group-3').inputValue(), 'BUILD');
      await save(q); s = await phone.read(); assert.deepEqual([s.pupils[3].group, s.pupils[3].left, s.pupils[3].leftGroup, lines(s)], ['BUILD', undefined, undefined, lines(first)]);
      // Yes takes them off on Save, with the day they really left. Nothing is taken off before Save is pressed.
      phone.answer = true; await load(q, fresh); await settle(600); assert.deepEqual(lines(await phone.read()), lines(first));
      await save(q); s = await phone.read(); offOn(s); assert.deepEqual(lines(s).BUILD.length, 2); assert.deepEqual(s.tracker.marks, first.tracker.marks);
      await phone.close();

      // A new device has nobody to take off, so nothing is asked and nobody lists them.
      const blank = await device(browser, { empty: true, on: LATER }), r = await blank.names(); await load(r, fresh); await save(r);
      s = await blank.read(); offOn(s); assert.deepEqual(blank.asked, []);
      const t = await blank.open('My_tools'); assert.deepEqual(await t.evaluate(() => buildRoster().groups), { BUILD: [1, 4], GROW: [5, 6], LAUNCH: [10, 11] });
      await blank.close();
    }
  },

  async settings(browser) {
    const d = await device(browser), c = await d.names(); await takeOff(d, c); await c.close();
    await d.ctx.clock.setFixedTime(new Date(LATER + 'T12:00:00Z'));
    const row = (n, group, extra = {}) => ({ n, group, initials: initials(n), r: 0, flags: [], paper: 'White', focus: 0, subjects: {}, fresh: false, guarded: false, questions: {}, ask: 'Example', ...extra });
    const p = await d.open('My_tools'); await p.evaluate(() => mbmPupilPrint.browse());
    const form = p.frameLocator('#mbmSpringPackDialog iframe');
    await form.locator('#file').setInputFiles({ name: 'example.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify({ schema: 'mbm_spring_settings_v1', rows: [row(1, 'BUILD'), row(3, 'BUILD'), row(4, 'BUILD')] })) });
    await form.locator('#changes input').nth(2).waitFor({ state: 'attached' });
    const rows = await form.locator('#changes').evaluate(el => [...el.querySelectorAll('input')].map(i => [i.disabled, i.checked, (i.closest('label') || i.parentElement).parentElement.textContent.replace(/\s+/g, ' ')]));
    assert.deepEqual(rows.map(r => r[0]), [false, true, false], JSON.stringify(rows));
    assert.ok(rows[1][2].includes('Came off the class lists on ' + SAID + ', so this row is left out. To bring them back, pick their group in Class names, then reopen this file.'), rows[1][2]);
    await form.locator('#changes').evaluate(el => el.querySelectorAll('input:not(:disabled)').forEach(i => { if (!i.checked) i.click(); }));
    await form.locator('#save').evaluate(el => el.click()); await form.locator('#undo:not([hidden])').waitFor({ state: 'attached' });
    const s = await d.read(); offOn(s); assert.deepEqual([s.pupils[3].tier, s.pupils[1].tier, lines(s).BUILD], ['Independent', 'Supported', ['Pupil 1', 'Pupil 4']]);
    await d.close();
  },

  async sync(browser) {
    for (const shape of ['numbers', 'names']) for (const way of ['first sync', 'later sync', 'older backup']) {
      const d = await device(browser, { shape }), t = await d.open('My_tools');
      await until(t, 'the sync tools', () => !!(window.aaaHooks && window.__mbmSync));
      // What another device saved while the pupil was still listed, with one mark made there since.
      const file = await t.evaluate(() => { const f = aaaHooks.buildPhoneLiveSyncPayload(); f.backup.data.tally['3|Tuesday|1|4'].state = 'nearly'; f.backup.data.tally['3|Tuesday|1|4'].ts = '2027-01-20T11:00:00.000Z'; return f; });
      assert.ok(JSON.stringify(file.backup.data.tracker.pupils).includes('Pupil 3') && file.backup.data.profilePublic.pupils[3].group === 'BUILD');
      if (way === 'later sync') await t.evaluate(() => __mbmSync.baseSave());
      const look = await d.open('Catch_up_Tracker'), asBefore = await history(look, 3); await look.close(); assert.equal(asBefore.length, 2);
      const c = await d.names(); await takeOff(d, c); await c.close();
      await until(t, 'the save to reach My tools', () => JSON.parse(localStorage.getItem('mbm_pupil_profile_v1')).pupils[3].left);
      assert.equal(await t.evaluate(async ([file, way]) => way === 'older backup' ? aaaRestoreSafeBackupObject(file.backup, null) : aaaHooks.applyPhoneSyncRawText(JSON.stringify(file), document.createElement('div')), [file, way]), true);
      const s = await d.read(), r = await t.evaluate(() => buildRoster().groups);
      offOn(s); assert.deepEqual(r, { BUILD: [1, 4], GROW: [5, 6], LAUNCH: [10, 11] }, way + ', ' + shape);
      assert.deepEqual(JSON.parse(s.all.mbm_exit_tally_v1)['3|Tuesday|1|4'].state, 'nearly', 'the rest of the file is taken in');
      const tr = await d.open('Catch_up_Tracker'); assert.deepEqual([await history(tr, 3), (await history(tr, 1)).length], [asBefore, 1], 'every mark is there once, under the same number');
      await d.close();
    }
  },

  async tabs(browser) {
    for (const shape of ['numbers', 'names']) {
      const d = await device(browser, { shape }), ctx = d.ctx;
      // The first tab hears nothing from the other one, like a tab the phone had put to sleep.
      const asleep = await ctx.newPage(); await asleep.addInitScript(() => ['storage', 'focus', 'pageshow', 'visibilitychange'].forEach(name => window.addEventListener(name, e => e.stopImmediatePropagation(), true)));
      await asleep.goto(page('Class_names')); const other = await d.names(), tracker = await d.open('Catch_up_Tracker');
      const reach = (p, what, look) => until(p, what, look);
      const typed = (p, id, text) => p.evaluate(([id, text]) => { const el = document.getElementById(id); el.closest('details') && (el.closest('details').open = true); el.value = text; el.dispatchEvent(new Event('input', { bubbles: true })); }, [id, text]);
      // Half-typed in the first tab, and not savable yet: two new cards have one label. Then the second tab takes Pupil 3 off.
      await typed(asleep, 'label-7', 'Made Up Same'); await typed(asleep, 'label-8', 'Made Up Same'); await typed(asleep, 'adapt-5-1', 'Half ty'); await typed(asleep, 'adapt-3-1', 'Half for three');
      await asleep.locator('#profileStatus').filter({ hasText: /Use a different label/ }).waitFor();
      await takeOff(d, other); await reach(asleep, 'the other tab', () => JSON.parse(localStorage.getItem('mbm_pupil_profile_v1')).pupils[3].left);
      assert.equal(await asleep.locator('#group-3').inputValue(), 'BUILD', 'the sleeping tab still shows the old class');
      await typed(asleep, 'label-8', 'Made Up Eight'); await savedNow(asleep);
      let s = await d.read(); offOn(s);
      assert.deepEqual([lines(s).BUILD.length, s.key[7], s.key[8], s.pupils[5].adapt, s.pupils[3].adapt], [2, 'Made Up Same', 'Made Up Eight', ['Half ty'], ['Word bank', 'Half for three']]);
      assert.deepEqual([await asleep.locator('#group-3').inputValue(), await asleep.locator('#left-3').isVisible()], ['', true]);
      // An open tracker tab takes the change in, and its own next save does not put the line back.
      await reach(tracker, 'the tracker', () => JSON.parse(localStorage.getItem('mbm_catchup_tracker_v1')).pupils.BUILD.length === 2); await settle(200);
      await tracker.evaluate(() => { document.getElementById('driveEmail').value = 'made-up'; document.getElementById('saveDrive').click(); });
      s = await d.read(); assert.deepEqual([s.tracker.driveEmail, lines(s).BUILD.length], ['made-up', 2]);

      // The other way round: the second tab holds the half-typed boxes, hears the change at once, and keeps them.
      await pick(other, 3, 'BUILD'); await savedNow(other, /Pupil 3 is back in BUILD/); await d.all(); await asleep.reload(); assert.equal(await asleep.locator('#group-3').inputValue(), 'BUILD');
      await typed(other, 'label-9', 'Made Up Same'); await typed(other, 'adapt-10-0', 'Half again'); await other.locator('#profileStatus').filter({ hasText: /Use a different label/ }).waitFor();
      await takeOff(d, asleep); await until(other, 'the second tab to show it', () => document.getElementById('group-3').value === '' && !document.getElementById('left-3').hidden);
      assert.deepEqual([await other.locator('#label-9').inputValue(), await other.locator('#adapt-10-0').inputValue()], ['Made Up Same', 'Half again']);
      await typed(other, 'label-9', 'Made Up Nine'); await savedNow(other); s = await d.read(); offOn(s); assert.deepEqual([s.key[9], s.pupils[10].adapt, lines(s).BUILD.length], ['Made Up Nine', ['Half again'], 2]);

      // A sleeping tab that still shows the old group cannot move the pupil to another one, and "Not set" there asks nothing twice.
      await pick(other, 3, 'BUILD'); await savedNow(other, /Pupil 3 is back/); await d.all(); await asleep.reload(); assert.equal(await asleep.locator('#group-3').inputValue(), 'BUILD'); await takeOff(d, other);
      await reach(asleep, 'the other tab', () => JSON.parse(localStorage.getItem('mbm_pupil_profile_v1')).pupils[3].left); d.asked.length = 0;
      await pick(asleep, 3, 'GROW'); await savedNow(asleep); assert.equal(await status(asleep), '✓ Saved on this device. Pupil 3 came off the class lists on ' + SAID + ' in another tab, so the group picked here was left out.');
      offOn(await d.read()); assert.deepEqual([d.asked, await asleep.locator('#group-3').inputValue()], [[], '']);
      await d.close();
    }
  },

  async back(browser) {
    for (const shape of ['numbers', 'names']) {
      const d = await device(browser, { shape }), p = await d.names(), before = await d.read(), look = await d.open('Catch_up_Tracker'), asBefore = await history(look, 3);
      assert.equal(asBefore.length, 2); await look.close(); await takeOff(d, p); const off = await d.all();
      d.asked.length = 0; d.answer = false; await pick(p, 3, 'BUILD'); await settle(600);
      assert.deepEqual(d.asked, [BACK + 'BUILD?\n\nTheir old marks and notes come back with them. For a new pupil, press Cancel, then Add pupil.']);
      assert.deepEqual([await p.locator('#group-3').inputValue(), await d.all()], ['', off], 'Cancel writes nothing');
      d.answer = true; await pick(p, 3, 'BUILD'); await savedNow(p, /Pupil 3 is back in BUILD with their marks and notes/);
      const now = await d.read(), { printNote, ...pupil } = now.pupils[3];
      assert.deepEqual(pupil, { ...before.pupils[3], ...(shape === 'names' ? { initials: 'MUPC' } : {}) }, 'the day is cleared in the same save and every detail is back');
      assert.deepEqual([now.tracker.marks, now.tracker.assessMarks, lines(now).BUILD], [before.tracker.marks, before.tracker.assessMarks, [lines(before).BUILD[0], 'Pupil 3', lines(before).BUILD[2]]]);
      assert.equal(await p.locator('#left-3').isVisible(), false);
      const t = await d.open('My_tools'); assert.deepEqual(await t.evaluate(() => buildRoster().groups), G);
      const tr = await d.open('Catch_up_Tracker'); assert.deepEqual([await history(tr, 3), (await history(tr, 1)).length], [asBefore, 1], 'every mark still belongs to the same number');
      // They can come back into another group, and the pathway picker in My tools clears the day as well.
      await takeOff(d, p); await pick(p, 3, 'GROW'); await savedNow(p, /Pupil 3 is back in GROW/); assert.deepEqual(lines(await d.read()).GROW[0], 'Pupil 3');
      await takeOff(d, p); await until(t, 'the save to reach My tools', () => JSON.parse(localStorage.getItem('mbm_pupil_profile_v1')).pupils[3].left);
      assert.equal(await t.evaluate(() => mbmSetPupilPathwayGroup(3, 'BUILD').ok), true);
      const s = await d.read(); assert.deepEqual([s.pupils[3].group, s.pupils[3].left, s.pupils[3].leftGroup, s.pupils[3].note], ['BUILD', undefined, undefined, 'Made up note']);
      await d.close();
    }
  },

  // The day is for this device and the private copy. Nothing that is sent, saved for others or printed may hold it.
  async quiet(browser) {
    // They leave on a Saturday, a date that no lesson has, so that finding it anywhere can only mean this.
    const day = '2027-01-23', d = await device(browser, { shape: 'names', on: day }), p = await d.names(); await takeOff(d, p); assert.equal((await d.read()).pupils[3].left, day);
    await d.ctx.clock.setFixedTime(new Date(LATER + 'T12:00:00Z'));
    const t = await d.open('My_tools'); await until(t, 'the sync tools', () => !!window.aaaHooks);
    await t.evaluate(iso => mbmPupilPrint.day(iso), LATER); const form = t.frameLocator('#mbmSpringPackDialog iframe'); await form.locator('#staff:not([disabled])').waitFor({ state: 'attached' });
    const printed = {};
    for (const id of ['staff', 'print']) if (await form.locator('#' + id).count()) { await form.locator('#' + id).evaluate(el => el.click()); printed[id] = await form.locator('#printArea').evaluate(el => el.innerHTML); if (await form.locator('#back:not([hidden])').count()) await form.locator('#back').evaluate(el => el.click()); }
    const made = { sync: await t.evaluate(() => JSON.stringify(aaaHooks.buildPhoneLiveSyncPayload())), ...printed };
    assert.ok(made.sync.includes('"initials":"MUPC"') && made.staff.length > 2000, 'the sync file and the staff sheet were really made');
    for (const [name, text] of Object.entries(made)) for (const words of [day, '23 January 2027', 'leftGroup', '"left"', 'came off the class lists']) assert.equal(text.includes(words), false, name + ' holds ' + words);
    assert.equal(/Pupil 3\b|MUPC/.test(made.staff), false, 'the staff sheet leaves them out');
    const kept = (await d.all()); assert.deepEqual(Object.keys(kept).filter(k => kept[k].includes('leftGroup')), ['mbm_pupil_profile_v1']);
    await d.close();
  },

  async numbers(browser) {
    const list = (p, names) => p.evaluate(names => { document.getElementById('namesPanel').open = true; const el = document.getElementById('names'); el.value = names.join('\n'); el.dispatchEvent(new Event('input')); document.getElementById('useList').click(); }, names);
    const named = nums => Object.fromEntries(nums.map(n => [n, label(n)]));
    const d = await device(browser, { shape: 'names', groups: ROW }), p = await d.names(); await takeOff(d, p); d.asked.length = 0;
    // Their name is out of the list: everybody else keeps their number, and a starter at the end gets a new one.
    await list(p, [1, 2, 4, 5, 6, 7, 8].map(label)); await p.locator('#msg').filter({ hasText: /^Saved\. 7 labels are now used by the tracker and Quick capture\. Skipped the number of a pupil who has left: 3\.$/ }).waitFor();
    let s = await d.read(); assert.deepEqual([s.key, d.asked], [named([1, 2, 3, 4, 5, 6, 7, 8]), []]); offOn(s);
    // Their name is still in the list: it stays with their own number, and they stay off.
    await list(p, [1, 2, 3, 4, 5, 6, 7, 8].map(label)); await p.locator('#msg').filter({ hasText: /^Saved\. 8 labels are now used by the tracker and Quick capture\.$/ }).waitFor();
    s = await d.read(); assert.deepEqual(s.key, named([1, 2, 3, 4, 5, 6, 7, 8])); offOn(s); assert.equal(lines(s).BUILD.length, 2);
    // Twenty lines have no room beside a number that is not used again.
    const full = await d.all(); await list(p, Array.from({ length: 20 }, (_, i) => 'Made Up Row ' + 'abcdefghijklmnopqrst'[i])); assert.match(await p.locator('#msg').textContent(), /^There is no room for this list, .* Keep 19 lines or fewer\.$/); assert.deepEqual(await d.all(), full);
    // "Add pupil" goes on from the highest number.
    await p.locator('#addPupil').click(); assert.equal(await p.locator('#label-13').inputValue(), ''); await d.close();

    // No label was ever saved for them, so the page cannot tell whether their name is in the list. It asks.
    const e = await device(browser, { groups: ROW }), q = await e.names(); await takeOff(e, q); e.asked.length = 0; e.answer = false; const before = await e.all();
    await list(q, [1, 2, 4, 5, 6, 7].map(label)); assert.equal(await q.locator('#msg').textContent(), 'Nothing was changed.'); await settle(600); assert.deepEqual(await e.all(), before);
    assert.deepEqual(e.asked, ['Pupil 3 came off the class lists on ' + SAID + '.\n\nNobody else is given that number, so your list skips it. If their name is still in your list, press Cancel and take it out first.']);
    e.answer = true; await list(q, [1, 2, 4, 5, 6, 7].map(label)); await q.locator('#msg').filter({ hasText: /Skipped the number/ }).waitFor(); s = await e.read(); assert.deepEqual(s.key, named([1, 2, 4, 5, 6, 7])); offOn(s); await e.close();

    // "Copy names from the tracker": a name typed into the tracker since then sits in the free place. It is refused, with a way on.
    const f = await device(browser, { groups: ROW }), r = await f.names(); await takeOff(f, r);
    await f.store.evaluate(() => { const k = 'mbm_catchup_tracker_v1', t = JSON.parse(localStorage.getItem(k)); t.pupils.BUILD.push('Made Up New'); localStorage.setItem(k, JSON.stringify(t)); }); await f.all(); await r.reload();
    const held = await f.all(); assert.equal(await r.locator('#copyTracker').isVisible(), true); await r.locator('#copyTracker').click();
    assert.equal(await status(r), 'Pupil 3 came off the class lists on ' + SAID + ', so that number is not free and nothing was copied. For a new pupil, press Add pupil and type their label there.');
    await settle(600); assert.deepEqual(await f.all(), held); await f.close();

    // The tracker's own set-up box gives a typed name the number of its line, so it can land on the free one. It says so while you type.
    const WARN = 'Number 3 belonged to a pupil who has left. Use Class names to add someone new.';
    const g = await device(browser, { groups: ROW }), h = await g.names(); await takeOff(g, h);
    const t = await g.open('Catch_up_Tracker'), said = () => t.locator('#numberWarning').textContent(); await t.locator('button[data-view="setup"]').click();
    assert.equal(await said(), ''); await t.locator('#pBUILD').fill('Pupil 1\nPupil 2\nMade Up New'); assert.equal(await said(), WARN);
    // The button that gives names to every tool refuses, so their own label and everything else stays as it was.
    const was = await g.all(); await t.locator('#linkNames').click(); assert.equal(await t.locator('#toastMsg').textContent(), WARN); await settle(600); assert.deepEqual(await g.all(), was);
    // An older tracker copy can bring their own line back. That is pointed out too, and the list can still be saved. They stay off.
    await t.locator('#pBUILD').fill('Pupil 1\nPupil 2\nPupil 3'); assert.equal(await said(), WARN); await t.locator('#savep').click(); await t.locator('#saved').filter({ hasText: /^Saved/ }).waitFor(); assert.equal(await said(), WARN);
    s = await g.read(); offOn(s); assert.deepEqual([lines(s).BUILD, s.key], [['Pupil 1', 'Pupil 2', 'Pupil 3'], {}]);
    // Nobody on that number: nothing to say, and the names go to every tool as before.
    await t.locator('#pBUILD').fill('Pupil 1\nPupil 2'); assert.equal(await said(), ''); await t.locator('#linkNames').click(); await t.locator('#saved').filter({ hasText: /^Saved\. 0 labels are now used by all your tools\.$/ }).waitFor(); offOn(await g.read()); await g.close();
  },

  async place(browser) {
    const d = await device(browser, { shape: 'place', groups: ROW }), p = await d.names(), before = await d.all(), who = () => p.evaluate(() => trackerClass().map(r => [r.n, r.label]));
    const numbers = await who(); assert.deepEqual(numbers.map(r => r[0]), [1, 2, 3, 4, 5, 6, 7]);
    await pick(p, 3, ''); assert.match(await status(p), /^Pupil 3 was not taken off\. The tracker numbers some pupils by their place in its list, so other numbers would change\. Give each pupil a label here that matches the tracker, then try again\.$/);
    await settle(600); assert.deepEqual([d.asked, await p.locator('#group-3').inputValue(), await d.all()], [[], 'BUILD', before]);
    // Once the labels tie every line to its pupil, it works, and nobody else's number moves.
    await p.locator('#copyTracker').click(); await savedNow(p, /labels copied from the tracker/); await takeOff(d, p);
    assert.deepEqual(await who(), numbers.filter(r => r[0] !== 3)); offOn(await d.read()); await d.close();
  }
};

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_PATH });
  const names = Object.keys(parts).filter(n => !only.length || only.includes(n)); let failed = 0;
  const next = async () => { for (let name; (name = names.shift());) { const t = Date.now(); try { await parts[name](browser); console.log('PASS ' + name + ' (' + Math.round((Date.now() - t) / 100) / 10 + ' s)'); } catch (e) { failed++; console.log('FAIL ' + name + '\n' + String(e.stack || e).slice(0, 1600)); } } };
  try { await Promise.all([next(), next(), next(), next()]); } finally { await browser.close(); }
  if (failed) process.exitCode = 1;
})();
