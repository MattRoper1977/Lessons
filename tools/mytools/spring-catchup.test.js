// Run against the local My Tools source. No account, Drive request or saved pupil data is used.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const target = process.argv[2] || resolve(__dirname, '../../kits/class_tools/My_tools.html');
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 }, timezoneId: 'Europe/London' });
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route(/^https?:/, r => r.abort());
    await page.goto(pathToFileURL(target).href);
    const checks = await page.evaluate(() => {
      const roster = buildRoster(), tracker = ensureTrackerState(roster), n = roster.groups.BUILD[0];
      const render = (term, code) => {
        termCfg.termCode = term;
        mbmApplyTermData();
        tracker.marks = { ['1|Tuesday|5|Pupil ' + n]: { path: 'BUILD', subj: 'RE', lesson: 1, state: 'missed', code } };
        write(KEYS.tracker, tracker);
        c2CatchupFilter = 'open';
        userToggledMorning = true;
        document.getElementById('morningCheckinDetails').open = true;
        renderMorningCheckin(new Date(), roster);
        return [...document.querySelectorAll('#morningReadyList [data-cu-row] a')].map(e =>
          [e.textContent, e.hostname, e.pathname.includes(code), e.pathname.endsWith('sheets.html')]);
      };
      const autumn = render('A2', 'BUILD_RE_A2_W01');
      const spring = render('S1', 'BUILD_RE_S1_W01');
      const carried = render('S1', 'BUILD_RE_A2_W05');
      // Deliberately reuse one calendar slot. Only the saved lesson code identifies the actual lesson.
      const read = (code, links = {}) => safeCatchupSheetUrl(1, 'BUILD', 'RE', 1, {links}, code);
      const mismatches = Object.keys(MBM_S1_BANK).filter(code => {
        if (code.includes('_S1_')) return read(code) !== 'https://madebymatt.uk/spring-1/' + code + '/sheets.html';
        const local = window.mbmLocalLessonPath(code);
        return !local || read(code) !== 'https://madebymatt.uk/Lessons/' + local.split('/').map(encodeURIComponent).join('/');
      });
      const key = '1|BUILD|RE|1', saved = 'https://example.org/saved.html';
      const override = read('BUILD_RE_S1_W01', { [key]: saved }) === saved;
      const invalid = read('BUILD_RE_S1_W01', { [key]: 'javascript:void(0)' }) === '';
      const unknown = read('MISSING_S1_W01') === '';
      return { autumn, spring, carried, count: Object.keys(MBM_S1_BANK).length, mismatches, override, invalid, unknown };
    });
    assert.deepEqual(checks.autumn, [['Open sheet','drive.google.com',false,false], ['Open lesson','madebymatt.uk',true,false]]);
    assert.deepEqual(checks.spring, [['Open sheet','madebymatt.uk',true,true]]);
    assert.deepEqual(checks.carried, [['Open lesson','madebymatt.uk',true,false]]);
    assert(checks.count >= 208);
    assert.deepEqual(checks.mismatches, []);
    assert(checks.override && checks.invalid && checks.unknown);
    assert.deepEqual(errors, []);
    console.log('Passed catch-up routing for ' + checks.count + ' lesson codes, original Drive links and saved overrides.');
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
