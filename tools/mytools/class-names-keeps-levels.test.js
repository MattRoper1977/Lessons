// Class names must keep what My tools saved with each pupil, above all the card level from the class settings file.
// Fictional numbered records only. The browser has no external network or file access.
// Usage: node tools/mytools/class-names-keeps-levels.test.js [folder] [--baseline]
//   --baseline states the fault as it was, so the suite reads REPRODUCED on the page before the fix.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');
const base = path.resolve(process.argv.slice(2).find(a => !a.startsWith('--')) || 'kits/class_tools');
const before = process.argv.includes('--baseline');
const origin = 'https://tools.test';
const desk = origin + '/My_tools.html';
const names = origin + '/Class_names.html';
// My tools stores each level under its older word. The print desk shows them as Supported, Guided, Independent.
const levels = ['Supported', 'Independent', 'Aspire'];
const day = '2027-01-05';

// Six made-up pupils. Each level differs from what its class would get with no level saved.
const plan = [[1, 'BUILD', 1], [2, 'BUILD', 2], [3, 'GROW', 0], [4, 'GROW', 2], [5, 'LAUNCH', 0], [6, 'LAUNCH', 1]];
const label = n => 'Zed Zebra ' + ['', 'Able', 'Baker', 'Carter', 'Dale', 'Ember', 'Field', 'Gale'][n];
const tag = n => 'ZZ' + 'ABCDEFG'[n - 1];
const row = ([n, group, r], extra = {}) => ({
  n, group, initials: tag(n), r, flags: [], paper: 'White', focus: 0, subjects: {}, fresh: false, guarded: false,
  questions: {}, ask: 'Example', ...extra
});
const rows = plan.map(p => row(p));

// What one tab saves reaches the other tabs a moment later. Go on only when every open tab reads the same store.
async function settled(page) {
  const read = () => localStorage.getItem('mbm_pupil_profile_v1') + localStorage.getItem('mbm_pupil_key_v1');
  const now = await page.evaluate(read);
  for (const other of page.context().pages()) for (const end = Date.now() + 8000; await other.evaluate(read) !== now; await new Promise(r => setTimeout(r, 20))) {
    if (Date.now() > end) throw new Error('Waited 8 seconds for the other tab to read the save');
  }
}

async function loadSettings(page, list, tick = false) {
  await page.evaluate(() => mbmPupilPrint.browse());
  const form = page.frameLocator('#mbmSpringPackDialog iframe');
  await form.locator('#file').setInputFiles({
    name: 'example.json', mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify({ schema: 'mbm_spring_settings_v1', rows: list }))
  });
  await form.locator('#changes input').first().waitFor({ state: 'attached' });
  if (tick) await form.locator('#changes').evaluate(el => el.querySelectorAll('input:not(:disabled)').forEach(i => {
    if (!i.checked) i.click();
  }));
  const counts = await form.locator('#changes').evaluate(el => [
    el.querySelectorAll('input:checked:not(:disabled)').length, el.querySelectorAll('input:disabled').length
  ]);
  await form.locator('#save').evaluate(el => el.click());
  await form.locator('#undo:not([hidden])').waitFor({ state: 'attached' });
  await form.locator('#close').evaluate(el => el.click());
  await page.locator('#mbmSpringPackDialog').waitFor({ state: 'detached' });
  await settled(page);
  return counts;
}

// What the print desk would put in front of each class: the level chosen on every pupil row for one day.
async function deskLevels(page) {
  await page.reload();
  await page.evaluate(d => mbmPupilPrint.day(d), day);
  const form = page.frameLocator('#mbmSpringPackDialog iframe');
  await form.locator('#rows section.card').first().waitFor({ state: 'attached' });
  const found = await form.locator('#rows').evaluate(el => [...el.querySelectorAll('section.card')].map(card => {
    const pick = card.querySelector('.tier select');
    return pick.options[pick.selectedIndex].textContent.trim();
  }).sort().join(','));
  await form.locator('#close').evaluate(el => el.click());
  await page.locator('#mbmSpringPackDialog').waitFor({ state: 'detached' });
  return found;
}
const saved = page => page.evaluate(() => JSON.parse(localStorage.getItem('mbm_pupil_profile_v1') || '{}'));
const tiers = async page => {
  const pupils = (await saved(page)).pupils || {};
  return Object.fromEntries(Object.keys(pupils).filter(n => pupils[n].tier).map(n => [n, pupils[n].tier]));
};
const want = list => Object.fromEntries(list.map(x => [String(x.n), levels[x.r]]));
const press = async page => {
  await page.locator('#saveProfile').click();
  await page.locator('#profileStatus').filter({ hasText: /Saved on this device/ }).waitFor();
  await settled(page);
};
async function fileFrom(page, click) {
  const [download] = await Promise.all([page.waitForEvent('download'), click()]);
  const chunks = [];
  for await (const chunk of await download.createReadStream()) chunks.push(chunk);
  return Buffer.concat(chunks).toString('utf8');
}
const loadCopy = async (page, text) => {
  await page.locator('#loadCopy').setInputFiles({ name: 'profile.txt', mimeType: 'text/plain', buffer: Buffer.from(text) });
  await page.locator('#profileStatus').filter({ hasText: /Private copy loaded/ }).waitFor();
};

async function device(browser, width) {
  const errors = [];
  const ctx = await browser.newContext({
    viewport: { width, height: 840 }, timezoneId: 'Europe/London', offline: true, serviceWorkers: 'block',
    acceptDownloads: true
  });
  ctx.setDefaultTimeout(8000);
  ctx.on('page', p => {
    p.on('pageerror', e => errors.push(e.message));
    p.on('dialog', d => d.accept());
  });
  await ctx.route('**/*', r => {
    const url = new URL(r.request().url());
    return [desk, names].includes(url.href) ?
      r.fulfill({ path: path.join(base, path.basename(url.pathname)) }) : r.abort();
  });
  await ctx.addInitScript(() => {
    if (self === top && location.protocol === 'https:') {
      localStorage.setItem('mbm_page_tour_done_v1', '1');
      if (!localStorage.getItem('mbm_term_config_v1')) localStorage.setItem('mbm_term_config_v1',
        JSON.stringify({ termCode: 'S1', w1Monday: '2027-01-04', weeksCount: 6 }));
    }
  });
  await ctx.clock.setFixedTime(new Date(day + 'T08:00:00Z'));
  return { ctx, errors };
}

async function run(browser, width) {
  const { ctx, errors } = await device(browser, width);
  // The teacher types the labels in Class names first, as on a real device. Then My tools loads the settings.
  const c = await ctx.newPage();
  await c.goto(names);
  for (const [n] of plan) await c.locator('#label-' + n).fill(label(n));
  await press(c);
  const p = await ctx.newPage();
  await p.goto(desk);
  assert.deepEqual(await p.evaluate(() => [1, 2, 3, 4, 5, 6].map(n => buildRoster().initialsByNum[n])),
    plan.map(([n]) => tag(n)));
  assert.deepEqual(await loadSettings(p, rows), [6, 0]);
  assert.deepEqual(await tiers(p), want(rows));
  const set = await deskLevels(p);
  assert.ok(set.includes('Independent') && set.includes('Supported') && set.includes('Guided'), set);

  // 1. A help line typed in Class names saves on its own. Every pupil's level must still be there.
  await c.bringToFront();
  await c.reload();
  await c.locator('#adapt-1-0').evaluate(el => { el.closest('details').open = true; });
  await c.locator('#adapt-1-0').fill('Sit near front');
  await c.locator('#profileStatus').filter({ hasText: /Saved on this device/ }).waitFor();
  assert.deepEqual((await saved(p)).pupils[1].adapt, ['Sit near front']);
  if (before) {
    assert.deepEqual(await tiers(p), {});
    assert.notEqual(await deskLevels(p), set);
    console.log('REPRODUCED a Class names save drops every pupil\'s saved level at ' + width);
    await ctx.close();
    return;
  }
  assert.deepEqual(await tiers(p), want(rows));
  assert.equal(await deskLevels(p), set);

  // 2. "Show as" saves too, and so does the Save button.
  await c.locator('#show').selectOption('number');
  await c.locator('#profileStatus').filter({ hasText: /Saved on this device/ }).waitFor();
  await press(c);
  assert.equal((await saved(p)).show, 'number');
  assert.deepEqual(await tiers(p), want(rows));

  // 3. My tools changes things in its own tab while Class names stays open: a level moves, a starter joins as
  //    Pupil 13 (no box for them on the open page) and My tools adds a detail this page has never heard of.
  const later = [row([1, 'BUILD', 0]), row([13, 'GROW', 2], { fresh: true })];
  later[1].initials = 'ZZM';
  assert.deepEqual(await loadSettings(p, later, true), [2, 0]);
  await p.evaluate(() => {
    const v = JSON.parse(localStorage.getItem('mbm_pupil_profile_v1'));
    v.pupils[2].madeUpLater = { kept: true };
    v.madeUpTopLevel = 'kept';
    localStorage.setItem('mbm_pupil_profile_v1', JSON.stringify(v));
  });
  await c.locator('#adapt-2-0').evaluate(el => { el.closest('details').open = true; });
  await c.locator('#adapt-2-0').fill('Word bank');
  await c.locator('#profileStatus').filter({ hasText: /Saved on this device/ }).waitFor();
  await press(c);
  const mixed = await saved(p);
  assert.equal(mixed.pupils[1].tier, levels[0]);
  assert.deepEqual(mixed.pupils[2].madeUpLater, { kept: true });
  assert.equal(mixed.madeUpTopLevel, 'kept');
  assert.deepEqual([mixed.pupils[13].group, mixed.pupils[13].tier, mixed.pupils[13].initials], ['GROW', levels[2], 'ZZM']);
  await p.reload();
  assert.equal(await p.evaluate(() => buildRoster().groupByNum[13]), 'GROW');
  const now = { ...want(rows), 1: levels[0], 13: levels[2] };
  assert.deepEqual(await tiers(p), now);

  // 4. "Save my private copy" carries the level, and a second device that loads the copy gets it.
  await c.reload();
  const copy = await fileFrom(c, () => c.locator('#saveCopy').click());
  const held = JSON.parse(copy).pupils;
  assert.deepEqual(Object.fromEntries(Object.keys(held).filter(n => held[n].tier).map(n => [n, held[n].tier])), now);
  const second = await device(browser, width);
  const d = await second.ctx.newPage();
  await d.goto(names);
  await loadCopy(d, copy);
  await press(d);
  const moved = (await saved(d)).pupils;
  assert.deepEqual(await tiers(d), now);
  assert.equal(moved[2].madeUpLater, undefined);  // only short plain values are taken from a file
  assert.deepEqual([moved[13].group, moved[1].adapt], ['GROW', ['Sit near front']]);
  assert.deepEqual(second.errors, []);
  await second.ctx.close();

  // 5. An older private copy has no levels in it. Loading it must not wipe the ones on this device, and a file
  //    cannot push in a long, nested or oddly named value.
  const old = JSON.parse(copy);
  Object.values(old.pupils).forEach(x => { delete x.tier; delete x.madeUpLater; });
  old.pupils[3].nested = { tier: levels[2] };
  old.pupils[3]['Bad-Name'] = 'x';
  old.pupils[3].long = 'x'.repeat(121);
  old.pupils[3].short = 'ok';
  await loadCopy(c, JSON.stringify(old));
  await press(c);
  const kept = await saved(p);
  assert.deepEqual(await tiers(p), now);
  assert.deepEqual(kept.pupils[2].madeUpLater, { kept: true });
  assert.deepEqual([kept.pupils[3].nested, kept.pupils[3]['Bad-Name'], kept.pupils[3].long, kept.pupils[3].short],
    [undefined, undefined, undefined, 'ok']);
  // A copy that does carry a level is the teacher's choice for that pupil.
  old.pupils[4].tier = levels[0];
  await loadCopy(c, JSON.stringify(old));
  await press(c);
  assert.deepEqual(await tiers(p), { ...now, 4: levels[0] });
  // Once saved, the copy's extra details are spent: My tools can change the level again and it stays changed.
  assert.deepEqual(await loadSettings(p, [row([4, 'GROW', 2])], true), [1, 0]);
  await press(c);
  assert.deepEqual(await tiers(p), now);

  // 6. The print desk still shows the levels the settings gave, on every row.
  const end = await deskLevels(p);
  assert.ok(end.includes('Independent') && end.includes('Supported') && end.includes('Guided'), end);
  assert.deepEqual(errors, []);
  await ctx.close();
  console.log('PASS Class names keeps saved levels through typing, Show as, another tab and private copies at ' + width);
}

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_PATH });
  try {
    for (const width of [1366, 390]) await run(browser, width);
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
