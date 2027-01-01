// Keep, tweak or fix: one tap on how the lesson went, the fix list it makes, and the backup, undo and new term around it.
// One made up class, one isolated browser. No sync, downloads or network requests.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const TARGET = path.resolve(process.argv[2] || path.join(__dirname, '../../kits/class_tools/My_tools.html'));
const URL_ = 'https://tools.test/My_tools.html', KEY = 'mbm_lesson_verdicts_v1';

(async () => {
  const browser = await chromium.launch();
  const errors = [];
  async function device(iso, width = 1366) {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, timezoneId: 'Europe/London', serviceWorkers: 'block', permissions: ['clipboard-read', 'clipboard-write'] });
    ctx.setDefaultTimeout(8000);
    await ctx.route('**/*', r => r.request().url() === URL_ ? r.fulfill({ path: TARGET, contentType: 'text/html; charset=utf-8' }) : r.abort());
    const page = await ctx.newPage();
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (/Teaching day unavailable/.test(m.text())) errors.push(m.text()); });
    await page.clock.install({ time: new Date(iso) });
    await page.goto(URL_);
    await page.evaluate(() => {
      localStorage.clear();
      localStorage.setItem('mbm_page_tour_done_v1', '1');
      localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: { BUILD: ['Pupil 1', 'Pupil 4'], GROW: ['Pupil 3', 'Pupil 5'], LAUNCH: ['Pupil 2', 'Pupil 6'] }, marks: {}, links: {} }));
    });
    await page.reload();
    assert(await page.evaluate(() => mbmTerm.switchTo('S1').ok), 'Spring 1 opens');
    await page.reload();
    await page.waitForSelector('#teachingDay .td-nav');
    return page;
  }
  const store = p => p.evaluate(k => JSON.parse(localStorage.getItem(k) || 'null')?.lessons || {}, KEY);
  const finish = p => p.click('#teachingDay .td-nav button:has-text("Finish")');
  const row = (p, id) => p.locator('#tdVerdicts [data-verdict="' + id + '"]');
  const ids = p => p.locator('#tdVerdicts [data-verdict]').evaluateAll(a => a.map(x => x.dataset.verdict));

  // During the day only lessons that have ended are asked about.
  const desk = await device('2027-01-05T10:30:00Z');
  await finish(desk);
  assert.deepEqual((await ids(desk)).map(x => x.split('|')[1]), ['1'], 'only the ended lesson is listed at 10:30');
  await desk.clock.setFixedTime(new Date('2027-01-05T14:40:00Z'));
  await desk.reload();
  await finish(desk);
  const day = await ids(desk);
  assert.equal(day.length, 6, 'all six ended lessons are listed after school');
  assert.equal(await desk.locator('#tdFixList').count(), 0, 'no fix list before the first tap');

  // One tap saves the lesson, never a pupil. A second tap clears it.
  await row(desk, day[0]).locator('[data-v=keep]').click();
  let s = await store(desk);
  assert.equal(s[day[0]].verdict, 'keep');
  assert(s[day[0]].subj && s[day[0]].code && s[day[0]].title, 'the lesson is named in the record');
  assert.deepEqual(Object.keys(s[day[0]]).sort(), ['code', 'iso', 'note', 'p', 'path', 'sorted', 'subj', 'title', 'updatedAt', 'verdict', 'why'], 'no pupil field is stored');
  assert.equal(await row(desk, day[0]).locator('[data-v=keep]').getAttribute('aria-pressed'), 'true');
  await row(desk, day[0]).locator('[data-v=keep]').click();
  assert.equal((await store(desk))[day[0]].verdict, '', 'a second tap clears it');
  await desk.click('#teachingDay button:has-text("Undo last")');
  assert.equal((await store(desk))[day[0]].verdict, 'keep', 'undo brings it back');

  // Fix asks why. Typing is saved without losing the words when the page redraws.
  await row(desk, day[1]).locator('[data-v=fix]').click();
  await desk.click('#tdVerdicts button:has-text("Ran out of time")');
  await desk.click('#tdVerdicts button:has-text("Too much text")');
  const note = desk.locator('#tdVerdicts .td-verdict-note').first();
  await note.click();
  await desk.keyboard.type('Cut the second table');
  await desk.clock.runFor(1000);
  assert.equal((await store(desk))[day[1]].note, 'Cut the second table', 'saved while typing');
  await desk.evaluate(() => mbmTeaching.refresh());
  await desk.clock.runFor(300);
  assert.equal(await note.inputValue(), 'Cut the second table', 'the words survive a redraw');
  await desk.keyboard.type(' next time');
  await desk.keyboard.press('Enter');
  s = await store(desk);
  assert.deepEqual([s[day[1]].why, s[day[1]].note], [['Ran out of time', 'Too much text'], 'Cut the second table next time']);
  await row(desk, day[2]).locator('[data-v=tweak]').click();

  // The list: fixes first, copied as plain text, sorted ones drop off.
  const list = desk.locator('#tdFixList');
  assert.match(await list.locator('summary').innerText(), /2 to change/);
  await list.locator('summary').click();
  await desk.click('#tdFixList button:has-text("Copy fix list")');
  const copied = await desk.evaluate(() => navigator.clipboard.readText());
  assert.match(copied, /1\. Fix[^]*Ran out of time, Too much text, Cut the second table next time[^]*2\. Tweak/);
  await list.locator('button:has-text("Sorted")').first().click();
  assert.match(await list.locator('summary').innerText(), /1 to change/);
  assert.equal(await list.evaluate(d => d.open), true, 'the list stays open after a tap');
  await desk.click('#teachingDay .td-nav button:has-text("Evidence")');
  assert.equal(await list.count(), 1, 'the list is also on the Evidence tab');

  // The backup carries it, with known names out. Another device merges by lesson and the newer tap wins.
  const known = await desk.evaluate(([k, id]) => {
    const prof = JSON.parse(localStorage.getItem(KEYS.profile) || '{}');
    localStorage.setItem(KEYS.profile, JSON.stringify({ ...prof, pupils: { ...(prof.pupils || {}), 1: { initials: 'ZQ' } } }));
    const v = JSON.parse(localStorage.getItem(k)); v.lessons[id].note = 'ZQ finished early'; localStorage.setItem(k, JSON.stringify(v));
    return buildFullSafeBackup(buildRoster()).data.lessonVerdicts;
  }, [KEY, day[2]]);
  assert.equal(Object.keys(known.lessons).length, 3);
  assert(!/ZQ/.test(JSON.stringify(known)), 'known initials are taken out of the backup');
  const other = await device('2027-01-05T15:30:00Z');
  await finish(other);
  await row(other, day[0]).locator('[data-v=fix]').click();
  await row(other, day[3]).locator('[data-v=keep]').click();
  const merged = await other.evaluate(([k, inc]) => {
    aaaRestoreSafeBackupObject({ schema: 'mbm_my_tools_safe_backup_v1', data: { lessonVerdicts: inc } }, document.createElement('p'));
    return JSON.parse(localStorage.getItem(k)).lessons;
  }, [KEY, known]);
  assert.deepEqual([merged[day[0]].verdict, merged[day[1]].verdict, merged[day[3]].verdict], ['fix', 'fix', 'keep'], 'newer tap kept, missing lessons added, own lessons kept');
  const before = await other.evaluate(k => localStorage.getItem(k), KEY);
  await other.evaluate(() => {
    for (const bad of [[], 'x', { lessons: [] }, { lessons: { '__proto__|1|BUILD': { verdict: 'fix' }, '2027-01-05|9|BUILD': { verdict: 'fix' }, '2027-01-05|1|BUILD': { verdict: '<b>', updatedAt: '9999' } } }])
      aaaRestoreSafeBackupObject({ schema: 'mbm_my_tools_safe_backup_v1', data: { lessonVerdicts: bad } }, document.createElement('p'));
  });
  assert.equal(await other.evaluate(k => localStorage.getItem(k), KEY), before, 'an unreadable record changes nothing');

  // A new term keeps the list. The privacy shield hides it.
  await desk.evaluate(() => mbmTerm.switchTo('A2'));
  assert.equal(Object.keys(await store(desk)).length, 3, 'changing term keeps every tap');
  await other.locator('#tdVerdicts, #tdFixList').first().waitFor({ state: 'attached' });
  await other.evaluate(() => { document.documentElement.dataset.privacyShield = 'on'; });
  await other.locator('#tdVerdicts, #tdFixList').first().waitFor({ state: 'detached' });

  // The last minutes of a lesson ask about that lesson only. On a phone it all fits.
  const phone = await device('2027-01-05T10:07:00Z', 390);
  assert.equal(await phone.locator('#teachingDay [data-verdict]').count(), 1, 'asked once at the exit');
  await phone.locator('#teachingDay [data-verdict] [data-v=fix]').click();
  // Saving a verdict redraws the teaching day. A locator can collect the old
  // buttons just before they detach. Select and measure the live row in one
  // browser task, after the saved choice and its note field are visible.
  await phone.waitForSelector('#teachingDay [data-verdict] [data-v=fix][aria-pressed=true]');
  await phone.waitForSelector('#teachingDay .td-verdict-note');
  const layout = await phone.evaluate(() => {
    const buttons = [...document.querySelectorAll('#teachingDay [data-verdict] button')];
    return {
      overflow: document.documentElement.scrollWidth - innerWidth,
      selected: buttons.filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.dataset.v),
      sizes: buttons.map(b => [b.dataset.v, b.getBoundingClientRect().height])
    };
  });
  assert.equal(layout.overflow, 0, 'no sideways scroll on a phone');
  assert.deepEqual(layout.selected, ['fix'], 'the saved verdict is still selected');
  assert.deepEqual(layout.sizes.map(([choice]) => choice).sort(), ['fix', 'keep', 'tweak'], 'all three buttons are present');
  assert(layout.sizes.every(([, height]) => height >= 44), 'finger sized buttons: ' + JSON.stringify(layout.sizes));

  assert.deepEqual(errors, []);
  await browser.close();
  console.log('PASS keep, tweak or fix: taps, reasons, notes, list, copy, undo, backup, merge, term change, shield and phone');
})().catch(e => { console.error(e); process.exit(1); });
