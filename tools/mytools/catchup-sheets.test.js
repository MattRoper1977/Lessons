// Run with node tools/mytools/catchup-sheets.test.js. All records are fictional.
// Both tools work as single offline files. Exercise the embedded code with no network or storage.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

for (const name of ['Quick_capture', 'My_tools']) {
  const html = fs.readFileSync(path.join(__dirname, '../../kits/class_tools', name + '.html'), 'utf8');
  for (const [, attrs, script] of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
    if (!attrs.includes('application/json')) new vm.Script(script, {filename: name + '.html'});
  }
  const quick = name === 'Quick_capture';
  function block(start, end) {
    const i = html.indexOf(start), j = html.indexOf(end, i + start.length);
    assert.ok(i >= 0 && j > i, name + ' missing ' + start);
    return html.slice(i, j);
  }
  const tracker = { marks: {}, links: {} }, tallies = {}, anchors = [];
  let pack = null, queued = '';
  const el = (tag, attrs = {}, label) => {
    if (tag === 'a' && label === 'Open sheet') anchors.push(attrs.href);
    return { children: [], append(...xs) { this.children.push(...xs); }, replaceChildren() {}, dataset: {}, open: true, value: 1 };
  };
  const ctx = vm.createContext({
    URL, location: {href: 'file:///school/' + name + '.html'}, tracker, tallies, el, $: () => el('div'),
    DAYS: ['Monday','Tuesday','Wednesday','Thursday','Friday'], pad: n => String(n).padStart(2,'0'),
    trackerData: () => tracker, pupilKey: {}, pupilMatchNumber: () => 1, adaptations: () => [], pupilInitials: () => 'P1',
    readTermPackOverride: () => pack, qqQueueCode: () => queued, termCfg: {termCode: 'A2'}, VALID_TERM_CODES: new Set(['A2']),
    KEYS: {tally: 'test'}, mbmReadCached: () => tallies, c1PlainTitle: code => code, c1CardFlags: () => ({}),
    matchTrackerPupilNumber: () => 1, pupilTag: () => 'P1', nextSlotTextFor: () => '', c2CatchupFilter: 'open',
    window: {}, document: { querySelectorAll: () => [], createTextNode: s => s }, PATHWAYS: [], times: {}, userToggledMorning: true,
    schoolSlots: () => [], currentActiveSlot: () => ({}), ensureTrackerStateReadOnly: () => tracker
  });
  const run = script => vm.runInContext(script, ctx, { filename: name + '.html' });
  run(quick ? [
    block('var TT=', 'const KEYS='), block('const SLOT_CODES=', 'function fileCode('),
    block('var PRELOAD=', 'let slipContext=')
  ].join('\n') : [
    block('var TT =', 'const SAFE_WORDS'), block('const ONE_BEHIND =', 'function fileCode('),
    block('function buildLauncherLessonFiles()', 'function initDayLauncher()'),
    block('const launcherLessonFiles =', 'function markCatchupDoneFromMorning('),
    block('function c2CollectAllTrackerRows(', '// --- Feature C: End-of-Day Pack')
  ].join('\n'));

  // Includes Friday classes running one lesson behind, special slot codes and opaque Drive URLs.
  let site = 0, drive = 0;
  for (const [key, original] of Object.entries(ctx.PRELOAD)) {
    const [w, group, subject, n] = key.split('|');
    const code = ctx.lessonCode(+w, group, subject, +n, +n);
    const link = ctx.catchupSheetLink(key, code, {});
    if (original.startsWith('https://drive.google.com/')) {
      assert.equal(link, original, key);
      drive++;
    } else {
      assert.equal(new URL(link).origin, 'https://madebymatt.uk');
      assert.equal(link.split('/').pop(), code.replace(/ /g, '_') + '.html', key);
      site++;
    }
  }
  assert.equal(site, 156);
  assert.equal(drive, 44);
  assert.equal(ctx.lessonCode(3, 'LAUNCH', 'Careers', 1), 'CAREERS_LAUNCH_A2_W02');
  assert.equal(ctx.lessonCode(3, 'GROW', 'Humanities', 1), 'HUM_GROW_A2_W02');
  assert.equal(ctx.lessonCode(3, 'BUILD', 'Vocational', 1), 'VOC_BUILD_A2_W02');
  const key = '4|BUILD|Science|1', mark = {path:'BUILD', subj:'Science', lesson:1, state:'missed'};
  tracker.marks['4|Monday|3|Pupil 1'] = mark;
  function check(expected) {
    anchors.length = 0;
    const before = JSON.stringify([tracker, tallies]);
    if (quick) ctx.renderAbsence();
    else ctx.renderMorningCheckin(new Date(), {});
    assert.equal(JSON.stringify([tracker, tallies]), before, 'reading a sheet changed a record');
    assert.deepEqual(anchors.map(url => url.split('/').pop()), expected, name);
  }
  check(['SCI_BUILD_A2_W03_L2.html']);
  mark.code = 'SCI_BUILD_A2_W05_L2';
  check(['SCI_BUILD_A2_W05_L2.html']);
  tracker.links[key] = 'https://example.org/staff';
  check(['staff']);
  tracker.links[key] = 'file:///local/sheet.html';
  check(['sheet.html']);
  tracker.links[key] = 'javascript:alert(1)';
  check([]);
  delete tracker.links[key];
  delete mark.code;
  tallies['4|Monday|3|1'] = {...mark, state:'absent', code:'SCI_BUILD_A2_W02_L1'};
  check(['SCI_BUILD_A2_W02_L1.html']);
  delete tallies['4|Monday|3|1'];
  if (quick) {
    // Historical tallies must not suppress a newer planned catch-up at the same calendar slot.
    tallies['4|Monday|3|1|2026-01-05'] = {...mark, state:'absent', code:'SCI_BUILD_A2_W02_L2'};
    check(['SCI_BUILD_A2_W02_L2.html','SCI_BUILD_A2_W03_L2.html']);
  } else {
    tallies['4|Monday|3|1'] = {...mark, state:'absent', code:'SCI_BUILD_A2_W02_L1', mockWeekNoCatchup:true};
    check(['SCI_BUILD_A2_W03_L2.html']);
    delete tallies['4|Monday|3|1'];
    queued = 'SCI_BUILD_A2_W05_L1';
    check(['SCI_BUILD_A2_W05_L1.html']);
    pack = {preload: {[key]: 'https://example.org/imported'}};
    check(['imported']);
    pack = {preload: {}};
    check([]);
  }
  assert.equal(ctx.catchupSheetLink(key, 'UNKNOWN_A2_W99', {}), ctx.PRELOAD[key]);
  console.log(name, site, 'public and', drive, 'Drive slots passed, including saved lessons and staff choices');
}
