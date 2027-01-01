// Two tabs, one class. A Class names tab that was open first must never undo, drop or leave out what another tab saved.
// Fictional pupils only. The browser has no external network or file access.
// Usage: node tools/mytools/class-names-two-tabs.test.js [folder] [--baseline]
//   --baseline states the fault as it was: every case that lost something reads REPRODUCED on the page before the fix.
const assert = require('node:assert/strict');
const path = require('node:path');
const { isDeepStrictEqual } = require('node:util');
const { chromium } = require('playwright');
const base = path.resolve(process.argv.slice(2).find(a => !a.startsWith('--')) || 'kits/class_tools');
const before = process.argv.includes('--baseline');
const origin = 'https://tools.test', names = origin + '/Class_names.html', desk = origin + '/My_tools.html';
const label = n => 'Made Up ' + ['', 'Ash', 'Birch', 'Cedar', 'Daisy', 'Elder', 'Fern', 'Gorse', 'Heather', 'Iris', 'Juniper', 'Kale', 'Laurel'][n];
const groups = ['BUILD', 'GROW', 'LAUNCH'];
const row = n => ({ adapt: ['Line ' + n], tags: ['Word bank'], note: '', printNote: false, group: groups[n % 3], tier: 'Independent' });
const twelve = f => Object.fromEntries(Array.from({ length: 12 }, (_, i) => [i + 1, f(i + 1)]));

const read = page => page.evaluate(() => {
  const at = k => JSON.parse(localStorage.getItem(k) || 'null');
  return { key: at('mbm_pupil_key_v1') || {}, pupils: (at('mbm_pupil_profile_v1') || {}).pupils || {}, show: (at('mbm_pupil_profile_v1') || {}).show, copied: +at('mbm_names_copy_saved_v1') || 0 };
});
const status = page => page.locator('#profileStatus').textContent();
// Changes boxes the way typing does, then waits for the page to save by itself.
const change = (page, boxes) => page.evaluate(list => list.forEach(([id, value]) => {
  const box = document.getElementById(id);
  if (box.type === 'checkbox') { box.checked = value; box.dispatchEvent(new Event('change', { bubbles: true })); return; }
  box.value = value;
  box.dispatchEvent(new Event(box.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
}), boxes);
const savedItself = page => page.locator('#profileStatus').filter({ hasText: /Saved on this device/ }).waitFor();
const edit = async (page, boxes) => { await change(page, boxes); await savedItself(page); };
// The page refuses eval, so a wait has to ask it from here each time.
async function until(page, look, what) {
  for (const end = Date.now() + 8000; Date.now() < end; await page.waitForTimeout(25)) if (await page.evaluate(look)) return;
  assert.fail(what);
}
const press = (page, id) => page.evaluate(x => document.getElementById(x).click(), id);
async function copyFrom(page) {
  const [download] = await Promise.all([page.waitForEvent('download'), press(page, 'saveCopy')]);
  const parts = [];
  for await (const part of await download.createReadStream()) parts.push(part);
  return Buffer.concat(parts).toString('utf8');
}
const load = async (page, text) => {
  await page.locator('#loadCopy').setInputFiles({ name: 'profile.txt', mimeType: 'text/plain', buffer: Buffer.from(text) });
  await page.locator('#profileStatus').filter({ hasText: /Private copy loaded/ }).waitFor();
};

// "deaf" cuts the first tab off from every sign that another tab saved something. It is the worst case: a tab the
// phone had put to sleep, still showing the old class. Opening the second tab from the first keeps both in one
// browser process, so a save in one is on the device for the other at once and no test has to wait for it.
async function twoTabs(browser, { width = 1366, deaf = true, pupils = twelve(row), key = twelve(label), show = 'initials' } = {}) {
  const ctx = await browser.newContext({ viewport: { width, height: 840 }, acceptDownloads: true, serviceWorkers: 'block' });
  ctx.setDefaultTimeout(8000);
  const errors = [];
  ctx.on('page', p => { p.on('pageerror', e => errors.push(e.message)); p.on('dialog', d => d.accept()); });
  await ctx.route('**/*', r => {
    const url = new URL(r.request().url());
    return [desk, names].includes(url.href) ? r.fulfill({ path: path.join(base, path.basename(url.pathname)) }) : r.abort();
  });
  const first = await ctx.newPage();
  if (deaf) await first.addInitScript(() => ['storage', 'focus', 'pageshow', 'visibilitychange'].forEach(name =>
    window.addEventListener(name, e => e.stopImmediatePropagation(), true)));
  await first.goto(names);
  await first.evaluate(([key, pupils, show]) => {
    localStorage.clear();
    localStorage.setItem('mbm_page_tour_done_v1', '1');
    localStorage.setItem('mbm_pupil_key_v1', JSON.stringify(key));
    localStorage.setItem('mbm_pupil_profile_v1', JSON.stringify({ version: 1, ...(show ? { show } : {}), pupils }));
  }, [key, pupils, show]);
  await first.reload();
  // A new tab exists before its page is drawn. It is handed over only once it is, or a busy machine looks for a card too soon.
  const second = async (url = names) => {
    const [page] = await Promise.all([ctx.waitForEvent('page'), first.evaluate(u => { window.open(u); }, url)]);
    await page.waitForLoadState('load');
    if (url === names) await page.locator('#label-1').waitFor({ state: 'attached' });
    return page;
  };
  return { ctx, first, second, errors };
}
const addThirteenth = async page => {
  await press(page, 'addPupil');
  await edit(page, [['label-13', 'Made Up Maple'], ['group-13', 'GROW'], ['adapt-13-0', 'Line 13'], ['pick-13-1', true]]);
};
const unlike = (was, now, except) => Object.keys({ ...was, ...now }).filter(n => !except.includes(+n) && !isDeepStrictEqual(was[n], now[n]));
const plain = pupil => { const { initials, ...rest } = pupil || {}; return rest; };
const everyone = all => Object.fromEntries(Object.entries(all).map(([n, p]) => [n, plain(p)]));

const cases = {
  async 'add a pupil in the second tab, then edit in the first'(t) {
    const second = await t.second();
    await addThirteenth(second);
    const was = await read(second);
    if (t.deaf) assert.equal(await t.first.locator('#label-13').count(), 0, 'the first tab is still behind');
    await edit(t.first, [['adapt-2-1', 'New line for 2']]);
    const now = await read(t.first);
    assert.equal(now.key[13], 'Made Up Maple', 'the new name is kept');
    assert.deepEqual(plain(now.pupils[13]), plain(was.pupils[13]), 'with every detail');
    assert.deepEqual(now.pupils[2].adapt, ['Line 2', 'New line for 2']);
    assert.deepEqual([unlike(was.key, now.key, []), unlike(was.pupils, now.pupils, [2])], [[], []], 'nobody else changes');
    assert.equal(await t.first.locator('#label-13').inputValue(), 'Made Up Maple', 'and the first tab shows them');
  },
  async 'edit one pupil in the second tab, then another in the first'(t) {
    const second = await t.second();
    await edit(second, [['label-5', 'Made Up Elm'], ['group-5', 'BUILD'], ['adapt-5-0', 'Changed'], ['pick-5-0', true], ['note-5', 'Made up note']]);
    const was = await read(second);
    await edit(t.first, [['label-7', 'Made Up Grape'], ['pick-7-2', true]]);
    const now = await read(t.first);
    assert.deepEqual([now.key[5], now.key[7]], ['Made Up Elm', 'Made Up Grape']);
    assert.deepEqual(now.pupils[5], was.pupils[5], 'the second tab keeps every box it changed');
    assert.deepEqual(now.pupils[7].tags, ['Sentence starters', 'Word bank']);
    assert.deepEqual([unlike(was.key, now.key, [7]), unlike(was.pupils, now.pupils, [7])], [[], []], 'nobody else changes');
  },
  async 'edit the same pupil in both'(t) {
    const second = await t.second();
    await edit(second, [['group-4', 'LAUNCH'], ['adapt-4-1', 'From the second tab'], ['pick-4-0', true], ['label-6', 'Made Up Second']]);
    await edit(t.first, [['label-4', 'Made Up Dill'], ['adapt-4-2', 'From the first tab'], ['pick-4-3', false], ['pick-4-4', true], ['label-6', 'Made Up First']]);
    const now = await read(t.first);
    assert.equal(now.key[4], 'Made Up Dill');
    assert.deepEqual(plain(now.pupils[4]), { ...row(4), group: 'LAUNCH', adapt: ['Line 4', 'From the second tab', 'From the first tab'], tags: ['Large print', 'Fewer questions'] },
      'different boxes: both changes are kept');
    assert.equal(now.key[6], 'Made Up First', 'the same box: the last one typed is kept');
    assert.deepEqual(plain(now.pupils[6]), row(6));
  },
  async 'remove a pupil in the second tab, then edit in the first'(t) {
    const second = await t.second();
    await edit(second, [['label-9', ''], ['group-9', ''], ['adapt-9-0', ''], ['pick-9-3', false]]);
    await second.evaluate(() => { // and one taken off the device altogether, as another page of the kit might
      const key = JSON.parse(localStorage.getItem('mbm_pupil_key_v1')), profile = JSON.parse(localStorage.getItem('mbm_pupil_profile_v1'));
      delete key[10]; delete profile.pupils[10];
      localStorage.setItem('mbm_pupil_key_v1', JSON.stringify(key)); localStorage.setItem('mbm_pupil_profile_v1', JSON.stringify(profile));
    });
    await edit(t.first, [['adapt-2-1', 'New line for 2']]);
    const now = await read(t.first);
    assert.deepEqual([now.key[9], now.key[10]], [undefined, undefined], 'neither name comes back');
    assert.deepEqual([now.pupils[9].adapt, now.pupils[9].tags, now.pupils[9].group], [[], [], '']);
    assert.deepEqual([now.pupils[10].adapt, now.pupils[10].tags, now.pupils[10].group], [[], [], undefined]);
    assert.deepEqual([await t.first.locator('#label-9').inputValue(), await t.first.locator('#label-10').inputValue()], ['', '']);
    assert.equal(Object.keys(now.key).length, 10);
  },
  async 'a private copy from the first tab holds what the second tab saved'(t) {
    const second = await t.second();
    await addThirteenth(second);
    await edit(second, [['label-2', 'Made Up Beech'], ['adapt-2-0', 'Changed']]);
    const was = await read(second), copy = await copyFrom(t.first), said = await status(t.first);
    const file = JSON.parse(copy);
    assert.deepEqual(Object.fromEntries(Object.entries(file.pupils).map(([n, p]) => [n, p.label])), was.key, 'every name is in the file');
    assert.deepEqual(everyone(Object.fromEntries(Object.entries(file.pupils).map(([n, { label, ...p }]) => [n, p]))), everyone(was.pupils), 'with every detail');
    assert.match(said, /Private copy saved with 13 pupils/);
    assert.ok((await read(t.first)).copied > 0);
    // The button sits below every pupil, so the count is beside it too, until the class changes again.
    const beside = () => t.first.locator('section:has(#saveCopy) #copyStatus').textContent();
    assert.equal(await beside(), said);
    await edit(t.first, [['adapt-2-1', 'New line for 2']]);
    assert.equal(await beside(), '');
    // The file works: another device ends up with the same class.
    const other = await twoTabs(t.ctx.browser(), { key: {}, pupils: {} });
    await load(other.first, copy); await press(other.first, 'saveProfile'); await savedItself(other.first);
    const there = await read(other.first);
    assert.deepEqual([there.key, everyone(there.pupils)], [was.key, everyone(was.pupils)]);
    assert.deepEqual(other.errors, []); await other.ctx.close();
  }
};

// What the fix adds, checked on the fixed page only.
async function more(browser, width) {
  // Both tabs add a pupil with the next number. Neither is lost.
  let t = await twoTabs(browser, { width }), second = await t.second();
  await press(t.first, 'addPupil');
  await addThirteenth(second);
  await t.first.locator('#label-13').focus();
  await edit(t.first, [['label-13', 'Made Up Nettle'], ['group-13', 'LAUNCH']]);
  let now = await read(t.first);
  assert.deepEqual([now.key[13], now.key[14], now.pupils[13].group, now.pupils[14].group], ['Made Up Maple', 'Made Up Nettle', 'GROW', 'LAUNCH']);
  assert.match(await status(t.first), /now Pupil 14/);
  assert.equal(await t.first.evaluate(() => document.activeElement.id), 'label-14', 'typing goes on in the same card');
  // An older private copy does not take away a pupil who joined later, and does not count as the latest copy.
  const old = JSON.stringify({ version: 1, show: 'initials', pupils: twelve(n => ({ label: label(n), ...row(n) })) });
  await load(second, old);
  assert.match(await status(second), /Pupil 13, 14 are not in it and will stay/);
  const stamp = (await read(second)).copied;
  await press(second, 'saveProfile'); await savedItself(second);
  now = await read(second);
  assert.deepEqual([now.key[13], now.key[14], now.pupils[14].group, now.copied], ['Made Up Maple', 'Made Up Nettle', 'LAUNCH', stamp]);
  assert.deepEqual(t.errors, []); await t.ctx.close();

  // A pupil with no name on this device yet is still one pupil. Named in both tabs, they keep their number and the last name typed.
  const { 4: unnamed, ...others } = twelve(label);
  t = await twoTabs(browser, { width, key: others }); second = await t.second();
  await edit(second, [['label-4', 'Made Up Dock']]);
  await edit(t.first, [['label-4', unnamed]]);
  now = await read(t.first);
  assert.deepEqual([now.key, everyone(now.pupils)], [twelve(label), twelve(row)]);
  assert.deepEqual(t.errors, []); await t.ctx.close();

  // A tab that is awake shows the change by itself, and someone half way through typing is not disturbed.
  t = await twoTabs(browser, { width, deaf: false }); second = await t.second();
  await t.first.evaluate(() => { const box = document.getElementById('label-3'); box.focus(); box.value = 'Made Up Ced'; box.setSelectionRange(8, 8); });
  await addThirteenth(second); await edit(second, [['group-3', 'LAUNCH'], ['adapt-3-0', 'Changed']]);
  await until(t.first, () => document.getElementById('label-13') && document.getElementById('adapt-3-0').value === 'Changed', 'the other tab’s changes arrive');
  assert.deepEqual(await t.first.evaluate(() => [document.getElementById('label-3').value, document.activeElement.id, document.activeElement.selectionStart,
    document.getElementById('group-3').value, document.getElementById('adapt-3-0').value]), ['Made Up Ced', 'label-3', 8, 'LAUNCH', 'Changed']);
  assert.match(await status(t.first), /shows the changes saved in another tab/);
  // The names list follows too.
  await change(second, [['names', 'Made Up List']]); await press(second, 'remember');
  await t.first.locator('#count').filter({ hasText: /^1 name/ }).waitFor({ state: 'attached' });
  assert.equal(await t.first.locator('#names').inputValue(), 'Made Up List');
  assert.deepEqual(t.errors, []); await t.ctx.close();

  // A class that cannot be read: it is left alone, and a copy of this page alone does not claim to be the latest copy.
  t = await twoTabs(browser, { width }); second = await t.second();
  await second.evaluate(() => localStorage.setItem('mbm_pupil_profile_v1', '{"broken'));
  const part = JSON.parse(await copyFrom(t.first));
  assert.equal(part.pupils[12].label, label(12));
  assert.match(await status(t.first), /holds only what is on this page/);
  assert.equal((await t.first.evaluate(() => localStorage.getItem('mbm_names_copy_saved_v1'))), null);
  assert.equal(await t.first.evaluate(() => localStorage.getItem('mbm_pupil_profile_v1')), '{"broken');
  assert.deepEqual(t.errors, []); await t.ctx.close();

  // A class cleared from the device in another tab stays cleared, and no empty file is made in place of the last copy.
  t = await twoTabs(browser, { width }); second = await t.second();
  await second.evaluate(() => ['mbm_pupil_key_v1', 'mbm_pupil_profile_v1'].forEach(k => localStorage.removeItem(k)));
  let files = 0; t.first.on('download', () => files++);
  await press(t.first, 'saveCopy');
  await t.first.locator('#copyStatus').filter({ hasText: /nobody to copy/ }).waitFor();
  await edit(t.first, [['label-1', 'Made Up Ash']]);
  now = await read(t.first);
  assert.deepEqual([files, now.key, now.copied], [0, { 1: 'Made Up Ash' }, 0]);
  assert.deepEqual(t.errors, []); await t.ctx.close();

  // My tools can write the class on a browser where "Show as" was never chosen. It opens, saves and copies like any other.
  t = await twoTabs(browser, { width, show: '' });
  assert.equal(await t.first.locator('#storageWarning').isVisible(), false);
  await edit(t.first, [['adapt-1-1', 'New line for 1']]);
  now = await read(t.first);
  assert.deepEqual([now.show, now.pupils[1].adapt, unlike(twelve(row), everyone(now.pupils), [1])], ['initials', ['Line 1', 'New line for 1'], []]);
  assert.deepEqual(t.errors, []); await t.ctx.close();
}

// The class settings file, loaded at the print desk in My tools while an old Class names tab is still open.
async function settingsFile(browser) {
  const t = await twoTabs(browser), tools = await t.second(desk), form = tools.frameLocator('#mbmSpringPackDialog iframe');
  await tools.waitForLoadState('load');
  await tools.evaluate(() => mbmPupilPrint.browse());
  await form.locator('#file').setInputFiles({
    name: 'example.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify({
      schema: 'mbm_spring_settings_v1', rows: [3, 8].map(n => ({
        n, group: groups[n % 3], initials: n === 3 ? 'MUC' : 'MUH', r: 2, flags: ['large', 'short'], paper: 'Blue', focus: 0, subjects: {},
        fresh: false, guarded: false, questions: {}, ask: 'Example'
      }))
    }))
  });
  await form.locator('#changes input').first().waitFor({ state: 'attached' });
  await form.locator('#changes').evaluate(el => el.querySelectorAll('input:not(:disabled)').forEach(i => { if (!i.checked) i.click(); }));
  const was = await read(tools);
  await form.locator('#save').evaluate(el => el.click());
  await form.locator('#undo:not([hidden])').waitFor({ state: 'attached' });
  const set = await read(tools);
  assert.deepEqual(unlike(was.pupils, set.pupils, []), ['3', '8'], 'the file changed the two pupils in it');
  await edit(t.first, [['adapt-2-1', 'New line for 2']]);
  const now = await read(t.first);
  assert.deepEqual([now.pupils[3], now.pupils[8]], [set.pupils[3], set.pupils[8]], 'the older tab leaves both as the file set them');
  assert.deepEqual([now.key, unlike(everyone(set.pupils), everyone(now.pupils), [2])], [set.key, []]);
  assert.deepEqual(t.errors, []); await t.ctx.close();
}

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_PATH });
  let bad = 0;
  try {
    for (const [name, run] of Object.entries(cases)) {
      const results = await Promise.all([[1366, true], [390, true], [1366, false]].map(async ([width, deaf]) => {
        const t = { ...await twoTabs(browser, { width, deaf }), deaf };
        try { await run(t); assert.deepEqual(t.errors, []); return ''; } catch (e) { return width + (deaf ? ' asleep: ' : ' awake: ') + String(e.message).split('\n')[0]; } finally { await t.ctx.close(); }
      }));
      const failed = results.filter(Boolean);
      if (before) { console.log((failed.length ? 'REPRODUCED ' : 'NOT SEEN ') + name + (failed.length ? ' (' + failed[0] + ')' : '')); continue; }
      if (failed.length) { bad++; console.log('FAIL ' + name + ' -> ' + failed.join(' | ')); } else console.log('PASS ' + name + ', laptop and phone, tab asleep or awake');
    }
    if (!before) { await Promise.all([more(browser, 1366), more(browser, 390), settingsFile(browser)]); console.log('PASS two new pupils at once, older copies, half-typed boxes, an unreadable class, a cleared class, a class with no Show as, and a settings file loaded in My tools'); }
  } finally { await browser.close(); }
  if (bad) process.exit(1);
})().catch(e => { console.error(e); process.exit(1); });
