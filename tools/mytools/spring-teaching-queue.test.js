// One synthetic class, one isolated browser origin. No sync, downloads or network requests.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const DIR = path.resolve(process.argv[2] || path.join(__dirname, '../../kits/class_tools'));
const origin = 'https://tools.test';
const groups = ['BUILD', 'GROW', 'LAUNCH'];

// These pages refuse eval, and Playwright's own waitForFunction needs it for every look after the first. Ask afresh each time.
async function until(page, what, look, arg) {
  for (const end = Date.now() + 30000; Date.now() < end; await new Promise(r => setTimeout(r, 50))) if (await page.evaluate(look, arg)) return;
  throw new Error('Waited 30 seconds for ' + what);
}

async function run(browser) {
  const ctx = await browser.newContext({
    viewport: { width: 1366, height: 768 }, timezoneId: 'Europe/London', serviceWorkers: 'block'
  });
  ctx.setDefaultTimeout(7000);
  const errors = [];
  ctx.on('page', page => page.on('pageerror', e => errors.push(path.basename(page.url()) + ' ' + e.message)));
  await ctx.clock.setFixedTime(new Date('2027-01-05T09:45:00Z'));
  await ctx.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin || !/^\/(?:My_tools|Requests|Coverage_map|Quick_capture|Catch_up_Tracker)\.html$/.test(url.pathname)) return route.abort();
    return route.fulfill({ path: path.join(DIR, url.pathname) });
  });
  async function open(file) {
    const page = await ctx.newPage();
    await page.goto(origin + '/' + file + '.html');
    return page;
  }
  const desk = await open('My_tools');
  await desk.evaluate(() => {
    localStorage.clear();
    localStorage.setItem('mbm_page_tour_done_v1', '1');
    localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({
      pupils: { BUILD: ['Pupil 1', 'Pupil 4'], GROW: ['Pupil 3', 'Pupil 5'], LAUNCH: ['Pupil 2', 'Pupil 6'] },
      marks: {}, links: {}
    }));
  });
  await desk.reload();
  assert(await desk.evaluate(() => mbmTerm.switchTo('S1').ok));
  const getMap = () => desk.evaluate(() => JSON.parse(localStorage.getItem('mbm_active_term_map_v1')));
  const map = await getMap();
  assert.equal(map.rosterReady, true);
  const first = '1|BUILD|Creative Arts|2', next = '2|BUILD|Creative Arts|1';
  const art = map.teachingCodes[first], planned = map.slotCodes[first];
  assert.equal(art, 'ART_BUILD_A2_W05_P1');
  assert.equal(planned, 'ART_BUILD_S1_W01_P2');
  assert.equal(map.teachingCodes[next], 'ART_BUILD_A2_W06_P2');
  assert.equal(map.teachingCodes['1|LAUNCH|Science|1'], '');
  assert(!map.links[art + '#sheet']);
  assert(map.links[art]);

  // Compare each lesson with the desk's own date-based lookup, including all shared groups.
  const days = await desk.evaluate(() => {
    const result = [];
    for (let w = 1; w <= 6; w++) for (const day of DAYS) {
      const slots = schoolSlots(lessonDate(w, day), times).map(s => {
        const group = s.path === 'ALL' ? 'GROW' : s.path;
        return { p: s.p, path: s.path, subject: s.subject, n: s.lesson,
          code: lessonCode(w, group, s.subject, s.lesson) };
      });
      result.push({ w, day, slots });
    }
    return result;
  });
  assert.deepEqual(days[0].slots, [], 'No lessons on the training Monday');
  assert.equal(days.flatMap(d => d.slots).length, 162);
  for (const { w, day, slots } of days) for (const s of slots) {
    for (const group of s.path === 'ALL' ? ['ALL', ...groups] : [s.path]) {
      assert.equal(map.teachingCodes[[w, group, s.subject, s.n].join('|')], s.code, 'Desk W' + w + ' ' + day + ' P' + s.p);
    }
  }

  // The order agreed for LAUNCH RSE brings two Spring 2 lessons into Spring 1. My tools teaches them and publishes their
  // codes, checked above with every other slot. The other class tools read the same codes: every slot below, these two
  // included, must match the desk.
  assert.deepEqual(days.flatMap(d => d.slots.filter(s => /_S2_W\d{2}/.test(s.code)).map(s => 'W' + d.w + ' ' + d.day + ' P' + s.p + ' ' + s.code)),
    ['W4 Thursday P4 RSE_LAUNCH_S2_W02', 'W5 Thursday P4 RSE_LAUNCH_S2_W04']);
  // The two entry level science papers are set by date (february-set-periods.test.js). They are the only periods with no lesson.
  assert.deepEqual(days.flatMap(d => d.slots.filter(s => !s.code).map(s => 'W' + d.w + ' ' + d.day + ' P' + s.p + ' ' + s.path)),
    ['W5 Tuesday P4 GROW', 'W5 Wednesday P4 BUILD']);

  const studio = await open('Requests');
  const coverage = await open('Coverage_map');
  const tracker = await open('Catch_up_Tracker');
  const quick = await open('Quick_capture');
  const tools = [studio, coverage, tracker, quick];
  const choose = (page, id, value) => page.locator('#' + id).selectOption(String(value), { force: true });
  const displayed = (page, id) => page.locator('#' + id).innerText();
  const checkQuick = async code => {
    assert.equal(await quick.evaluate(() => PhoneTools.context().code), code);
    if (code) assert.equal(await displayed(quick, 'lessonCode'), code);
  };
  const checkPrompt = async (curriculum, taught) => {
    assert((await displayed(studio, 'slotPrimaryText')).includes('Curriculum slot · ' + curriculum));
    assert((await displayed(studio, 'slotSecondaryText')).includes('Teaching · ' + taught));
    const text = await studio.locator('#promptInput').inputValue();
    assert(text.includes(taught));
    if (curriculum !== taught) assert(!text.includes(curriculum));
  };
  const science = coverage.locator('#spring1CoverageSection tbody tr');
  const lessons = tracker.locator('#lessons article.lesson');
  const artCard = tracker.locator('#h5 [data-lesson-code]');
  await checkQuick(art);
  await checkPrompt(planned, art);
  assert.equal(await science.count(), 18);
  assert.match(await science.first().locator('td').last().innerText(), /Staff training/);
  for (const [i, row] of (await science.all()).entries()) {
    const key = [1 + Math.floor(i / 3), 'LAUNCH', 'Science', i % 3 + 1].join('|');
    const [plan, teaching] = await row.locator('td').allTextContents();
    assert(plan.includes(map.slotCodes[key]), 'Science curriculum ' + key);
    const code = map.teachingCodes[key];
    if (code) assert(teaching.includes(code === map.slotCodes[key] ? 'As planned' : code), 'Science queue ' + key);
  }
  const options = await studio.locator('#slotSelect option').allTextContents();
  assert.equal(options.length, 162);
  const phoneCodes = await quick.evaluate(days => days.flatMap(({w, slots}) =>
    slots.map(s => PhoneTools.lessonCode(w, s.path === 'ALL' ? 'BUILD' : s.path, s.subject, s.n))), days);
  assert.deepEqual(phoneCodes, days.flatMap(d => d.slots.map(s => s.code)));
  let index = 0;
  for (const { w, day, slots } of days) {
    if (day === 'Monday') await choose(tracker, 'week', w);
    await choose(tracker, 'day', day);
    const cards = await lessons.evaluateAll(nodes => nodes.map(node => ({
      code: node.querySelector('[data-lesson-code]')?.textContent,
      link: [...node.querySelectorAll('a')].find(a => a.textContent.includes('Open catch-up'))?.href
    })));
    assert.equal(cards.length, slots.length, 'Tracker W' + w + ' ' + day);
    for (const slot of slots) {
      const { code, p, subject, n } = slot;
      const plan = map.slotCodes[[w, slot.path, subject, n].join('|')];
      const label = options[index++];
      if (!code) {
        const words = map.notes[[w, slot.path, subject, n].join('|')], card = cards[slots.indexOf(slot)];
        assert(words && label.startsWith('W' + w + ' ' + day.slice(0,3) + ' P' + p + ' · ' + words), 'Words for a paper, not a code');
        assert(!card.code && !card.link, 'Nobody to mark and nothing to catch up for a paper');
        continue;
      }
      assert(label.startsWith('W' + w + ' ' + day.slice(0,3) + ' P' + p + ' · ' + plan));
      const card = cards[slots.indexOf(slot)];
      assert.equal(card.code, code);
      assert.equal(card.link, map.links[code + '#sheet'] || map.links[code], 'Catch-up link for ' + code);
      if (code !== plan) assert(label.includes('Teaching ' + code));
    }
  }
  for (const page of tools) {
    await page.setViewportSize({ width: 390, height: 844 });
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), page.url() + ' phone overflow');
  }

  // Select the two shared lessons through the real controls. Week 4 has no second Community part.
  await quick.locator('#changeLesson').click();
  await choose(quick, 'week', 4);
  await choose(quick, 'day', 'Thursday');
  for (const [period, code] of [[5, 'COMMUNITY_GROW_S1_W04_L1'], [6, 'CHALLENGE_ALL_S1_W04']]) {
    await choose(quick, 'period', period);
    for (const group of groups) {
      await choose(quick, 'pathway', group);
      await checkQuick(code);
      assert(await quick.locator('#communityPartField').isHidden());
    }
    await choose(studio, 'slotSelect', options.findIndex(x => x.startsWith('W4 Thu P' + period + ' ')));
    await checkPrompt(code, code);
  }
  await quick.locator('#closeLesson').click();

  // Republish through an ordinary manual verdict. Keep open tabs so storage events are exercised.
  await choose(studio, 'slotSelect', options.findIndex(x => x.startsWith('W2 Mon P5 ')));
  await choose(tracker, 'week', 2);
  await choose(tracker, 'day', 'Monday');
  await checkPrompt(map.slotCodes[next], map.teachingCodes[next]);
  assert.equal(await artCard.textContent(), map.teachingCodes[next]);
  const verdict = value => desk.evaluate(v => qqSetManual(schoolSlots(new Date(), times)[0], 'BUILD', v), value);
  await verdict('stay');
  assert.equal((await getMap()).teachingCodes[next], art);
  await until(studio, 'the lesson prompt to name ' + art, code => document.querySelector('#promptInput').value.includes(code), art);
  await checkPrompt(map.slotCodes[next], art);
  await artCard.filter({ hasText: art }).waitFor({ state: 'attached' });
  assert.equal(await artCard.textContent(), art);
  await quick.locator('#termNotice').waitFor({ state: 'visible' });
  assert.match(await displayed(quick, 'termNotice'), /refresh/i);
  assert.equal(await quick.evaluate(() => PhoneTools.setTally(1, 'got')), false);
  await verdict('moved');
  assert.equal((await getMap()).teachingCodes[next], map.teachingCodes[next]);

  // Close Wednesday. Friday must still teach the lesson that Wednesday could not run.
  const wed = '1|LAUNCH|Science|2', fri = '1|LAUNCH|Science|3';
  await desk.evaluate(() => write('mbm_slot_overrides_v1', { 'S1|W1|Wednesday|*': { mode: 'off' } }));
  const closed = await getMap();
  assert.equal(closed.teachingCodes[wed], '');
  await until(studio, 'the lesson list to hold 156 lessons', () => document.querySelector('#slotSelect').options.length === 156);
  await science.nth(1).filter({ hasText: 'No lesson' }).waitFor({ state: 'attached' });
  assert.match(await science.nth(1).locator('td').last().innerText(), /No lesson/);
  await choose(tracker, 'week', 1);
  await choose(tracker, 'day', 'Wednesday');
  assert.equal(await lessons.count(), 0);
  assert.match(await displayed(tracker, 'lessons'), /No lessons scheduled/i);
  await quick.goto(origin + '/Quick_capture.html?week=1&day=Wednesday&period=2');
  await checkQuick('');
  assert.match(await displayed(quick, 'termNotice'), /No lesson scheduled/i);
  assert.equal(await quick.evaluate(() => PhoneTools.setTally(2, 'got')), false);
  assert.equal(closed.teachingCodes[fri], map.teachingCodes[wed], 'A closure must not consume a lesson');
  await choose(tracker, 'day', 'Friday');
  assert.equal(await tracker.locator('#h4 [data-lesson-code]').textContent(), map.teachingCodes[wed]);

  // Missing and stale publications are recoverable. A saved Spring config must never invent Autumn lessons.
  await desk.close();
  for (const badMap of [{ ...map, w1Monday: '2026-11-02' }, null]) {
    await studio.evaluate(value => {
      if (value) localStorage.setItem('mbm_active_term_map_v1', JSON.stringify(value));
      else localStorage.removeItem('mbm_active_term_map_v1');
    }, badMap);
    await Promise.all(tools.map(page => page.reload()));
    await checkQuick('');
    assert.equal(await lessons.count(), 0);
    assert.equal(await studio.locator('#promptInput').inputValue(), '');
    for (const [page, id] of [[quick, 'termNotice'], [tracker, 'lessons'], [studio, 'slotSecondaryText'], [coverage, 'spring1CoverageSection']]) {
      assert.match(await displayed(page, id), /Open My Tools/i);
    }
  }
  assert.deepEqual(errors, []);
  await ctx.close();
  console.log('PASS Spring teaching queue across 162 lessons, three groups, repeats, closures, shared periods and stale maps.');
}

(async () => {
  const browser = await chromium.launch();
  try { await run(browser); }
  finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
