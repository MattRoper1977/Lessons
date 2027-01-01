// Two Spring 2 lessons are taught in Spring 1: the order agreed for LAUNCH RSE puts RSE_LAUNCH_S2_W02 in week 4 and
// RSE_LAUNCH_S2_W04 in week 5 (Thursday P4). My tools publishes those codes. This suite proves the phone page, the
// catch-up tracker and the request page record against them: a note, a photo receipt, a tracker entry, a request file
// and a saved slip each carry the Spring 2 code, My tools reads them, and they survive a reload and a sync file.
// One synthetic class, fictional marks, one isolated origin. No sync service, no network, no real files.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const DIR = path.resolve(process.argv[2] || path.join(__dirname, '../../kits/class_tools'));
const origin = 'https://tools.test';
const PAGES = /^\/(?:My_tools|Requests|Quick_capture|Catch_up_Tracker)\.html$/;
const ROSTER = { BUILD: ['Pupil 1', 'Pupil 4'], GROW: ['Pupil 3', 'Pupil 5'], LAUNCH: ['Pupil 2', 'Pupil 6'] };
const EARLIER = [['RSE_LAUNCH_A2_W06', 1, '2027-01-07'], ['RSE_LAUNCH_S1_W02', 2, '2027-01-14'], ['RSE_LAUNCH_S1_W04', 3, '2027-01-21']];
// The two slots: week, date, a time inside period 4, the lesson taught, the lesson the scheme plans there.
const SLOTS = [
  { w: 4, iso: '2027-01-28', code: 'RSE_LAUNCH_S2_W02', plan: 'RSE_LAUNCH_S1_W04' },
  { w: 5, iso: '2027-02-04', code: 'RSE_LAUNCH_S2_W04', plan: 'RSE_LAUNCH_S1_W05' }
];
// A 1x1 PNG. The phone page turns it into its own JPEG before it names the pair.
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
const tallyRow = (code, w, iso, n, extra = {}) => ({ code, path: 'LAUNCH', subj: 'RSE', date: iso, lessonDate: iso,
  sitting: [iso, w, 'Thursday', 4, 'LAUNCH'].join('|'), state: 'got', note: '', ts: iso + 'T13:30:00.000Z', editedAt: iso + 'T13:30:00.000Z', ...extra });

async function device(browser, { phone = false, at } = {}) {
  const ctx = await browser.newContext({ viewport: phone ? { width: 390, height: 844 } : { width: 1366, height: 768 },
    timezoneId: 'Europe/London', serviceWorkers: 'block', reducedMotion: 'reduce', acceptDownloads: true });
  ctx.setDefaultTimeout(7000);
  const errors = [];
  ctx.on('page', page => page.on('pageerror', e => errors.push(path.basename(page.url()) + ' ' + e.message)));
  await ctx.clock.setFixedTime(new Date(at));
  await ctx.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin || !PAGES.test(url.pathname)) return route.abort();
    return route.fulfill({ path: path.join(DIR, url.pathname) });
  });
  const open = async (file, query = '') => {
    const page = await ctx.newPage();
    await page.goto(origin + '/' + file + '.html' + query);
    return page;
  };
  return { ctx, errors, open };
}

// A desk in Spring 1 with the synthetic class. The three earlier lessons of the agreed order are recorded as taught,
// as they are in real use: the order only moves on when a lesson has a record.
async function startDesk(dev, extraTallies = {}) {
  const desk = await dev.open('My_tools');
  await desk.evaluate(roster => {
    localStorage.clear();
    localStorage.setItem('mbm_page_tour_done_v1', '1');
    localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: roster, marks: {}, links: {} }));
  }, ROSTER);
  await desk.reload();
  assert(await desk.evaluate(() => mbmTerm.switchTo('S1').ok));
  const tallies = { ...extraTallies };
  for (const [code, w, iso] of EARLIER) for (const n of [2, 6]) tallies[[w, 'Thursday', 4, n].join('|')] = tallyRow(code, w, iso, n);
  await desk.evaluate(t => localStorage.setItem('mbm_exit_tally_v1', JSON.stringify(t)), tallies);
  await desk.reload();
  return desk;
}
const readKey = (page, key) => page.evaluate(k => localStorage.getItem(k), key);
const readJSON = async (page, key) => JSON.parse(await readKey(page, key) || 'null');
// These pages refuse eval, and Playwright's own waitForFunction needs it for every look after the first, so it fails
// whenever the answer is late. This asks the page afresh each time instead.
async function until(page, what, look) {
  for (const end = Date.now() + 15000; Date.now() < end; await new Promise(r => setTimeout(r, 50))) if (await page.evaluate(look)) return;
  throw new Error('Waited 15 seconds for ' + what);
}
const choose = (page, id, value) => page.locator('#' + id).selectOption(String(value), { force: true });
const noOverflow = async (page, label) =>
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), label + ' fits a phone screen');

async function roundTrip(browser, slot, other) {
  const at = slot.iso + 'T13:05:00Z';
  const dev = await device(browser, { at });
  const desk = await startDesk(dev, slot.w === 5 ? Object.fromEntries([2, 6].map(n => [[4, 'Thursday', 4, n].join('|'), tallyRow(other.code, 4, other.iso, n)])) : {});
  const key = slot.w + '|LAUNCH|RSE|1';
  const map = await readJSON(desk, 'mbm_active_term_map_v1');
  assert.equal(map.teachingCodes[key], slot.code, 'the desk teaches ' + slot.code + ' on ' + slot.iso);
  assert.equal(map.slotCodes[key], slot.plan, 'the scheme still plans ' + slot.plan);
  assert(map.links[slot.code], 'the desk publishes a lesson link');
  assert(!map.links[slot.code + '#sheet'], 'and no separate catch-up sheet for this lesson');

  // Phone page, at phone width, with reduced motion: the slot shows the lesson being taught and takes a note.
  const quick = await dev.open('Quick_capture', '?week=' + slot.w + '&day=Thursday&period=4');
  await quick.setViewportSize({ width: 390, height: 844 });
  assert.equal(await quick.evaluate(() => PhoneTools.context().code), slot.code);
  assert.equal(await quick.locator('#lessonCode').innerText(), slot.code);
  assert(await quick.locator('#termNotice').isHidden(), 'no "no lesson" notice');
  await noOverflow(quick, 'Quick capture');
  assert.equal(await quick.evaluate(() => PhoneTools.setTally(2, 'got', 'fictional note for the early lesson')), true);
  const tallyKey = slot.w + '|Thursday|4|2';
  const saved = (await readJSON(quick, 'mbm_exit_tally_v1'))[tallyKey];
  assert.equal(saved.code, slot.code, 'the note is saved under the lesson taught');
  assert.equal(saved.note, 'fictional note for the early lesson');
  assert.equal(saved.lessonDate, slot.iso);
  const queue = await readJSON(quick, 'mbm_qc_queue_v1');
  const queued = Object.keys(queue).filter(k => k.startsWith(slot.w + '|Thursday|4|LAUNCH|'));
  assert.deepEqual(queued, [slot.w + '|Thursday|4|LAUNCH|' + slot.code], 'one send-queue entry, under the lesson taught');

  // A photo through the real controls. The pair is named for the lesson taught and a receipt is kept.
  await quick.locator('#tab-evidence').click();
  const downloads = [];
  quick.on('download', d => downloads.push(d));
  await quick.locator('#evidencePupils input[type=file]').first().setInputFiles({ name: 'fictional.png', mimeType: 'image/png', buffer: PNG });
  await quick.locator('#photoBusy').filter({ hasText: 'Photo ready' }).waitFor();
  await quick.locator('#donePhoto').click();
  await quick.locator('#sendEvidence').click();
  await until(quick, 'the photo receipt', () => JSON.parse(localStorage.getItem('mbm_evidence_receipts_v1') || '{"items":[]}').items.length === 1);
  const receipts = await readJSON(quick, 'mbm_evidence_receipts_v1');
  const receipt = receipts.items[0];
  assert.equal(receipt.code, slot.code, 'the receipt is kept under the lesson taught');
  assert.equal(receipt.sitting, [slot.iso, slot.w, 'Thursday', 4, 'LAUNCH'].join('|'));
  assert.equal(receipt.handoff, 'both');
  assert(receipt.jpg.startsWith('EV_' + slot.code + '_P' + receipt.n + '_'), 'the photo file is named for the lesson taught');
  assert.equal((await readJSON(quick, 'mbm_evidence_counts_v1'))[slot.code + '|' + receipt.n], 1, 'one photo counted for that lesson');
  // With no share sheet the pair is handed over as one zip. Its two entries are named for the lesson taught.
  assert.equal(downloads.length, 1);
  const zip = fs.readFileSync(await downloads[0].path()).toString('latin1');
  for (const name of [receipt.jpg, receipt.txt]) assert(zip.includes(name), 'the handed-over zip holds ' + name);

  // Tracker, at phone width: the day shows the lesson taught, and a missed mark opens its catch-up link.
  const tracker = await dev.open('Catch_up_Tracker');
  await tracker.setViewportSize({ width: 390, height: 844 });
  await choose(tracker, 'week', slot.w);
  await choose(tracker, 'day', 'Thursday');
  const card = tracker.locator('#lessons article.lesson').filter({ has: tracker.locator('[data-lesson-code]', { hasText: slot.code }) });
  assert.equal(await card.count(), 1, 'the tracker shows the lesson taught in period 4');
  assert.equal(await card.locator('a', { hasText: 'Open catch-up' }).getAttribute('href'), map.links[slot.code], 'its catch-up link is the lesson link the desk published');
  await noOverflow(tracker, 'Catch-up tracker');
  await card.locator('button.chip', { hasText: 'Pupil 6' }).click();
  const markKey = slot.w + '|Thursday|4|Pupil 6';
  const mark = (await readJSON(tracker, 'mbm_catchup_tracker_v1')).marks[markKey];
  assert.equal(mark && mark.state, 'missed', 'the tracker entry is saved for that slot');

  // Request page, at phone width: the slot names the plan and the lesson taught, and a request file and a slip carry the latter.
  const studio = await dev.open('Requests');
  await studio.setViewportSize({ width: 390, height: 844 });
  const options = await studio.locator('#slotSelect option').allTextContents();
  const label = options.find(x => x.startsWith('W' + slot.w + ' Thu P4 '));
  assert(label && label.includes(slot.plan) && label.includes('Teaching ' + slot.code), 'slot list: ' + label);
  await choose(studio, 'slotSelect', options.indexOf(label));
  assert((await studio.locator('#slotPrimaryText').innerText()).includes('Curriculum slot · ' + slot.plan));
  assert((await studio.locator('#slotSecondaryText').innerText()).includes('Teaching · ' + slot.code));
  const prompt = await studio.locator('#promptInput').inputValue();
  assert(prompt.includes(slot.code) && !prompt.includes(slot.plan), 'the prompt is for the lesson taught, not the plan');
  await noOverflow(studio, 'Requests');
  await studio.locator('#tabBtnRequest').click();
  await studio.locator('#fillReqFromPromptBtn').click();
  const [file] = await Promise.all([studio.waitForEvent('download'), studio.locator('#save').click()]);
  const requestText = fs.readFileSync(await file.path(), 'utf8');
  assert(requestText.includes('Lesson: ' + slot.code + '\r\n'), 'the request file is filed under the lesson taught');
  assert(!requestText.includes(slot.plan), 'and does not name the planned lesson');
  await studio.locator('#tabBtnSlip').click();
  await studio.locator('#replyInput').fill('TITLE: Fictional slip\n1. Read the case.\n2. Write one line.\nDONE WHEN: one line is written');
  await studio.locator('#makeSlipBtn').click();
  await studio.locator('#saveSlipBtn').click();
  const slips = await readJSON(studio, 'mbm_saved_slips_v1');
  assert.equal(slips.length, 1);
  assert.equal(slips[0].lesson, slot.code, 'the saved slip is filed under the lesson taught');

  // Everything survives a reload of each page.
  await Promise.all([quick, tracker, studio].map(page => page.reload()));
  assert.equal(await quick.evaluate(() => PhoneTools.context().code), slot.code);
  assert.equal((await readJSON(quick, 'mbm_exit_tally_v1'))[tallyKey].note, 'fictional note for the early lesson');
  await quick.locator('#tab-evidence').click();
  await quick.locator('#receiptRows').getByText(receipt.jpg.slice(0, -4)).first().waitFor({ state: 'attached' });
  assert(!/Check stored receipt|Unrecognised/i.test(await quick.locator('#receiptSummary').textContent()), 'the receipt list opens');
  assert.deepEqual(await readJSON(quick, 'mbm_evidence_receipts_v1'), receipts, 'the receipt list reads back unchanged');
  await choose(tracker, 'week', slot.w);
  await choose(tracker, 'day', 'Thursday');
  assert.equal(await card.locator('button.chip[aria-pressed=true]', { hasText: 'Pupil 6' }).count(), 1, 'the tracker entry is still shown');
  // The phone page's missed-work list names the lesson taught and opens the link the desk published for it, nothing invented.
  await quick.locator('#tab-absent').click();
  await choose(quick, 'absence-pupil', 6);
  await choose(quick, 'absence-week', slot.w);
  await quick.evaluate(() => document.getElementById('absence-refresh').click());
  const missed = await quick.locator('#absenceCards').evaluate(box => ({ text: box.textContent, urls: Array.from(box.querySelectorAll('a'), a => a.href) }));
  assert(missed.text.includes('Thursday P4 · RSE · ' + slot.code), 'missed-work list: ' + missed.text.slice(0, 160));
  assert.deepEqual(missed.urls, [map.links[slot.code]], 'one link, the one the desk published');
  assert((await studio.locator('#savedSlipsSelect option').allTextContents())[0].includes(slot.code), 'the saved slip is still listed by its lesson');

  // My tools reads the same records: the slot's record is for the lesson taught, and the tracker entry is in its catch-up list.
  await desk.reload();
  const seen = await desk.evaluate(({ w, tallyKey, markKey }) => {
    const info = c1SlotTaughtInfo(schoolSlots(lessonDate(w, 'Thursday'), times).find(s => +s.p === 4), 'LAUNCH');
    return { taught: info.taughtCode, planned: info.plannedCode, note: read(KEYS.tally, {})[tallyKey], mark: read('mbm_catchup_tracker_v1', {}).marks[markKey],
      count: read('mbm_evidence_counts_v1', {}) };
  }, { w: slot.w, tallyKey, markKey });
  assert.equal(seen.taught, slot.code, 'My tools reads the slot as ' + slot.code);
  assert.equal(seen.note.code, slot.code);
  assert.equal(seen.mark.state, 'missed');
  assert.equal(seen.count[slot.code + '|' + receipt.n], 1);

  // Sync file out of this device and into a fresh one: the records arrive under the same code.
  const payload = await desk.evaluate(() => aaaHooks.buildPhoneLiveSyncPayload());
  assert.equal(payload.termCode, 'S1');
  const text = JSON.stringify(payload);
  assert(text.includes(slot.code), 'the sync file carries the lesson code');
  const dev2 = await device(browser, { at });
  const desk2 = await startDesk(dev2);
  const applied = await desk2.evaluate(p => { const msg = document.createElement('div'); return { ok: aaaHooks.applyPhoneSyncPayload(p, msg), text: msg.textContent }; }, payload);
  assert.notEqual(applied.ok, false, 'the second device takes the sync file: ' + applied.text);
  const arrived = await desk2.evaluate(({ tallyKey, markKey }) => ({ note: read(KEYS.tally, {})[tallyKey], mark: read('mbm_catchup_tracker_v1', {}).marks[markKey] }), { tallyKey, markKey });
  assert.equal(arrived.note && arrived.note.code, slot.code, 'the note arrives under the lesson taught');
  assert.equal(arrived.note.note, 'fictional note for the early lesson');
  assert.equal(arrived.mark && arrived.mark.state, 'missed', 'the tracker entry arrives');
  const quick2 = await dev2.open('Quick_capture', '?week=' + slot.w + '&day=Thursday&period=4');
  assert.equal(await quick2.evaluate(() => PhoneTools.context().code), slot.code, 'and the second phone page shows the same lesson');
  assert.deepEqual(dev.errors.concat(dev2.errors), []);
  await dev.ctx.close();
  await dev2.ctx.close();
  return map;
}

// The three pages still refuse a code of the wrong shape, and photo receipts stay limited to the two agreed lessons.
async function refusals(browser, map) {
  const slot = SLOTS[0], key = slot.w + '|LAUNCH|RSE|1';
  const cases = [
    ['an unknown term code', 'RSE_LAUNCH_X2_W02'],
    ['a code with extra text', 'RSE_LAUNCH_S2_W02_EXTRA'],
    ['a code with markup', 'RSE_LAUNCH_S2_W02<b>'],
    ['a missing week number', 'RSE_LAUNCH_S2_W']
  ];
  for (const [what, bad] of cases) {
    const dev = await device(browser, { phone: true, at: slot.iso + 'T13:05:00Z' });
    const badMap = structuredClone(map);
    badMap.teachingCodes[key] = bad;
    badMap.links[bad] = map.links[slot.code];
    const seed = await dev.open('Requests');
    await seed.evaluate(({ badMap, roster }) => {
      localStorage.clear();
      localStorage.setItem('mbm_page_tour_done_v1', '1');
      localStorage.setItem('mbm_term_config_v1', JSON.stringify({ termCode: 'S1', w1Monday: '2027-01-04', weeksCount: 6 }));
      localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: roster, marks: {}, links: {} }));
      localStorage.setItem('mbm_active_term_map_v1', JSON.stringify(badMap));
    }, { badMap, roster: ROSTER });
    await seed.reload();
    const options = await seed.locator('#slotSelect option').allTextContents();
    const label = options.find(x => x.startsWith('W' + slot.w + ' Thu P4 ')) || '';
    assert(label && !label.includes('Teaching'), 'Requests refuses ' + what + ': ' + label);
    await choose(seed, 'slotSelect', options.indexOf(label));
    const shown = (await seed.locator('#slotLine').innerText()) + (await seed.locator('#promptInput').inputValue());
    assert(!shown.includes(bad) && !shown.includes('_S2_') && !shown.includes('_X2_'), 'Requests shows nothing of ' + what + ': ' + shown.slice(0, 200));
    assert.equal(await seed.locator('#slotLine b, #slotSelect b').count(), 0, 'and no markup from a code reaches the page');
    const quick = await dev.open('Quick_capture', '?week=' + slot.w + '&day=Thursday&period=4');
    assert.equal(await quick.evaluate(() => PhoneTools.context().code), '', 'Quick capture refuses ' + what);
    assert.equal(await quick.evaluate(() => PhoneTools.setTally(2, 'got', 'x')), false, 'and records nothing for ' + what);
    assert.equal(await readKey(quick, 'mbm_exit_tally_v1'), null);
    const tracker = await dev.open('Catch_up_Tracker');
    await choose(tracker, 'week', slot.w);
    await choose(tracker, 'day', 'Thursday');
    const codes = await tracker.locator('#lessons [data-lesson-code]').allTextContents();
    assert(codes.length > 0 && !codes.some(c => c.includes('RSE_LAUNCH')), 'the tracker refuses ' + what + ': ' + codes);
    assert.deepEqual(dev.errors, []);
    await dev.ctx.close();
  }
  // Right shape, but not one of the two agreed lessons: the slot shows, yet no photo receipt is made for it.
  const dev = await device(browser, { phone: true, at: slot.iso + 'T13:05:00Z' });
  const other = 'RSE_LAUNCH_S2_W06', otherMap = structuredClone(map);
  otherMap.teachingCodes[key] = other;
  const quick = await dev.open('Quick_capture');
  await quick.evaluate(({ otherMap, roster }) => {
    localStorage.clear();
    localStorage.setItem('mbm_page_tour_done_v1', '1');
    localStorage.setItem('mbm_term_config_v1', JSON.stringify({ termCode: 'S1', w1Monday: '2027-01-04', weeksCount: 6 }));
    localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: roster, marks: {}, links: {} }));
    localStorage.setItem('mbm_active_term_map_v1', JSON.stringify(otherMap));
  }, { otherMap, roster: ROSTER });
  await quick.goto(origin + '/Quick_capture.html?week=' + slot.w + '&day=Thursday&period=4');
  assert.equal(await quick.evaluate(() => PhoneTools.context().code), other);
  await quick.locator('#tab-evidence').click();
  await quick.locator('#evidencePupils input[type=file]').first().setInputFiles({ name: 'fictional.png', mimeType: 'image/png', buffer: PNG });
  await quick.locator('#photoBusy').filter({ hasText: /Check the lesson code/ }).waitFor();
  assert.equal(await readKey(quick, 'mbm_evidence_receipts_v1'), null, 'no receipt for a lesson outside the agreed two');
  assert.deepEqual(dev.errors, []);
  await dev.ctx.close();
}

// Records saved before this change, under no code or under the planned Spring 1 code, still open and are left as saved.
async function olderRecords(browser, map) {
  for (const slot of SLOTS) for (const oldCode of ['', slot.plan]) {
    const dev = await device(browser, { phone: true, at: slot.iso + 'T15:40:00Z' });
    const tally = { [slot.w + '|Thursday|4|2']: tallyRow(oldCode, slot.w, slot.iso, 2, { note: 'fictional older note' }) };
    if (!oldCode) delete tally[slot.w + '|Thursday|4|2'].code;
    const tracker0 = { pupils: ROSTER, links: {},
      marks: { [slot.w + '|Thursday|4|Pupil 6']: { path: 'LAUNCH', subj: 'RSE', lesson: 1, state: 'missed', done: false, note: 'fictional older mark', ...(oldCode ? { code: oldCode } : {}) } } };
    const stores = { mbm_exit_tally_v1: JSON.stringify(tally), mbm_catchup_tracker_v1: JSON.stringify(tracker0),
      mbm_active_term_map_v1: JSON.stringify(map), mbm_term_config_v1: JSON.stringify({ termCode: 'S1', w1Monday: '2027-01-04', weeksCount: 6 }) };
    const seed = await dev.open('Requests');
    await seed.evaluate(stores => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); for (const k in stores) localStorage.setItem(k, stores[k]); }, stores);
    const quick = await dev.open('Quick_capture', '?week=' + slot.w + '&day=Thursday&period=4');
    const tracker = await dev.open('Catch_up_Tracker');
    await seed.reload();
    await choose(tracker, 'week', slot.w);
    await choose(tracker, 'day', 'Thursday');
    const what = 'W' + slot.w + ' older record ' + (oldCode || 'with no code');
    assert.equal(await quick.evaluate(() => PhoneTools.context().code), slot.code, what + ': the phone page opens on the lesson taught');
    assert.equal(await tracker.locator('#lessons article.lesson button.chip[aria-pressed=true]', { hasText: 'Pupil 6' }).count(), 1, what + ': the tracker still shows the entry');
    for (const key of ['mbm_exit_tally_v1', 'mbm_catchup_tracker_v1'])
      assert.equal(await readKey(quick, key), stores[key], what + ': ' + key + ' is left exactly as saved');
    assert.deepEqual(dev.errors, []);
    await dev.ctx.close();
  }
}

(async () => {
  const browser = await chromium.launch();
  try {
    const map = await roundTrip(browser, SLOTS[0], SLOTS[1]);
    await roundTrip(browser, SLOTS[1], SLOTS[0]);
    await refusals(browser, map);
    await olderRecords(browser, map);
    console.log('PASS Spring 2 lessons taught in Spring 1: notes, photo receipts, tracker entries, request files and slips in both slots, reload, sync file, refusals and older records.');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
