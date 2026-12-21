// Fictional numbered records only. The browser has no external network or file access.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');
const base = path.resolve(process.argv[2] || 'kits/class_tools');
const before = process.argv.includes('--baseline');
const origin = 'https://tools.test';
const desk = origin + '/My_tools.html';
const tracker = origin + '/Catch_up_Tracker.html';
const paths = ['BUILD', 'GROW', 'LAUNCH'];
const time = (ctx, date) => ctx.clock.setFixedTime(new Date(date + 'T08:00:00Z'));

async function loadSettings(page, rows, apply = false) {
  await page.evaluate(() => mbmPupilPrint.browse());
  const form = page.frameLocator('#mbmSpringPackDialog iframe');
  await form.locator('#file').setInputFiles({
    name: 'example.json', mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify({schema:'mbm_spring_settings_v1', rows}))
  });
  await form.locator('#changes input').first().waitFor({state:'attached'});
  const counts = await form.locator('#changes').evaluate(el => [
    el.querySelectorAll('input:checked:not(:disabled)').length,
    el.querySelectorAll('input:disabled').length,
    [...el.querySelectorAll('.flag')].filter(x => x.textContent.startsWith('Group differs')).length
  ]);
  if (apply) {
    await form.locator('#save').evaluate(el => el.click());
    await page.waitForFunction(() => !document.querySelector('#mbmSpringPackDialog iframe')
      .contentDocument.querySelector('#undo').hidden);
  } else await form.locator('#cancel').evaluate(el => el.click());
  await form.locator('#close').evaluate(el => el.click());
  await page.locator('#mbmSpringPackDialog').waitFor({state:'detached'});
  return counts;
}

async function save(page) {
  return page.evaluate(async () => {
    let file;
    window.downloadFile = f => { file = f; };
    await $('exportSafeBackupBtn').onclick();
    return JSON.parse(await file.text());
  });
}
async function run(browser, width) {
  const errors = [];
  const ctx = await browser.newContext({
    viewport: {width, height:840}, timezoneId:'Europe/London', offline:true,
    serviceWorkers:'block', acceptDownloads:false
  });
  ctx.setDefaultTimeout(8000);
  ctx.on('page', p => p.on('pageerror', e => errors.push(e.message)));
  await ctx.route('**/*', r => {
    const url = new URL(r.request().url());
    return [desk, tracker].includes(url.href) ?
      r.fulfill({path:path.join(base, path.basename(url.pathname))}) : r.abort();
  });
  await ctx.addInitScript(() => {
    if (self === top && location.protocol === 'https:') localStorage.setItem('mbm_page_tour_done_v1', '1');
  });
  await time(ctx, '2026-12-19');
  const p = await ctx.newPage();
  await p.goto(desk);
  async function reset() {
    await p.evaluate(() => {localStorage.clear(); sessionStorage.clear();});
    await p.reload();
  }
  const defaults = await p.evaluate(() => DEFAULT_GROUPS);
  // Make eight intentional conflicts with the 12-slot preview. The other three rows are new.
  const rows = Array.from({length:15}, (_, i) => {
    const n = i + 1, index = paths.findIndex(g => defaults[g].includes(n));
    const group = paths[index < 0 ? i % 3 : (index + Number(i < 8)) % 3];
    const code = 'SCI_' + group + '_S1_W01_' + (group === 'LAUNCH' ? 'L1' : 'P1');
    return {n, group, initials:'ZZ'+String.fromCharCode(65+i), r:0, flags:[], paper:'White',
      focus:0, subjects:{}, fresh:false, guarded:false, questions:{[code]:['Example','Follow up']}, ask:'Example'};
  });
  const all = [15,0,0], held = [7,8,8], after = before ? held : all;
  const ready = () => p.evaluate(() => mbmHasRoster(buildRoster()));
  assert.equal(await ready(), false);
  assert.deepEqual(await loadSettings(p, rows), all);
  const first = await save(p);
  assert.equal(Object.values(first.data.tracker.pupils).flat().length, before ? 12 : 0);
  assert.equal(Object.values(first.data.profilePublic.pupils).filter(x => x.group).length, before ? 12 : 0);
  assert.equal(await ready(), before);
  assert.deepEqual(await loadSettings(p, rows), after);
  await reset();
  assert.ok(await p.evaluate(b => aaaRestoreSafeBackupObject(b, null), first));
  await p.reload();
  assert.deepEqual(await loadSettings(p, rows), after);
  await reset();
  if (!before) {
    // An empty device's backup must not erase a real class held only by the tracker.
    await p.evaluate(() => write(KEYS.tracker, {
      pupils:{BUILD:['Pupil 15'], GROW:[], LAUNCH:[]}, marks:{}, links:{}
    }));
    await p.reload();
    assert.ok(await p.evaluate(b => aaaRestoreSafeBackupObject(b, null), first));
    await p.reload();
    assert.deepEqual(await p.evaluate(() => buildRoster().tracker.pupils), {
      BUILD:['Pupil 15'], GROW:[], LAUNCH:[]
    });
    await reset();
    // The end-of-day pack also records a last-backup date on this device.
    assert.ok(await p.evaluate(async () => {
      let bytes = 0;
      await prepareDayPack(async file => { bytes = file.size; });
      return bytes > 0 && buildRoster().tracker.lastBackup === '2026-12-19';
    }));
    assert.equal(await ready(), false);
    assert.deepEqual(await loadSettings(p, rows), all);
    await reset();
  }
  // An old saved class that exactly matches the defaults is still authoritative.
  await p.evaluate(() => write(KEYS.tracker, ensureTrackerState(buildRoster())));
  await p.reload();
  assert.equal(await ready(), true);
  const old = await save(p);
  assert.equal(Object.values(old.data.tracker.pupils).flat().length, 12);
  assert.deepEqual(await loadSettings(p, rows, true), held);
  assert.deepEqual(await p.evaluate(() => {
    const r = buildRoster(), saved = read('mbm_spring_pack_support_v1', {}).pupils;
    return [Object.keys(saved).length, Object.keys(r.trackerRefByNum).length,
      Object.entries(DEFAULT_GROUPS).every(([g, ns]) => ns.every(n => r.groupByNum[n] === g))];
  }), [7,12,true]);
  await reset();
  // An explicit profile is authoritative even if the tracker was never opened.
  await p.evaluate(() => write(KEYS.profile, {pupils:{1:{group:'BUILD'}}}));
  await save(p);
  assert.deepEqual(await loadSettings(p, rows), [14,1,1]);
  await reset();
  // Exercise the actual backup and switch flow, not just the lower-level term setter.
  await p.evaluate(() => {window.downloadFile=() => {}; mbmTerm.open('S1');});
  await Promise.all([p.waitForEvent('load'), p.locator('#mbmTermGo').click()]);
  assert.equal(await p.evaluate(() => termCfg.termCode), 'S1');
  assert.equal(await ready(), before);
  assert.deepEqual(await loadSettings(p, rows, true), after);
  assert.equal(await p.evaluate(async () => (await mbmPupilPrint.tuesdayCheck())[1][1]),
    'Class settings · '+after[0]+' of 15');
  const restored = await save(p);
  await reset();
  // A backup with explicit class groups must still replace a different tracker-only roster.
  if (!before) {
    await p.evaluate(() => write(KEYS.tracker, {
      pupils:{BUILD:[], GROW:[], LAUNCH:['Pupil 1']}, marks:{}, links:{}
    }));
    await p.reload();
  }
  assert.ok(await p.evaluate(b => aaaRestoreSafeBackupObject(b, null), restored));
  await time(ctx,'2027-01-04');
  await p.reload();
  assert.equal(await p.evaluate(() => termCfg.termCode), 'S1');
  if (!before) {
    assert.deepEqual(await p.evaluate(() => buildRoster().tracker.pupils), restored.data.tracker.pupils);
    assert.equal(await p.evaluate(() => Object.keys(buildRoster().trackerRefByNum).length), 15);
    assert.deepEqual(await loadSettings(p, rows), all);
  }
  const q = await ctx.newPage();
  await q.goto(tracker);
  const view = page => page.evaluate(() => [document.querySelector('#week').value, document.querySelector('#day').value]);
  const change = (week, day) => q.evaluate(([w,d]) => {
    document.querySelector('#week').value = w;
    document.querySelector('#day').value = d;
    document.querySelector('#day').dispatchEvent(new Event('change'));
  }, [week,day]);
  const refocus = () => q.evaluate(() => window.dispatchEvent(new Event('focus')));
  assert.deepEqual(await view(q), ['1','Tuesday']); // training Monday
  await time(ctx,'2027-01-05');
  await refocus();
  await change('3','Thursday');
  await refocus();
  await q.reload();
  assert.deepEqual(await view(q), ['3','Thursday']);
  await time(ctx,'2027-01-06');
  await q.reload();
  assert.deepEqual(await view(q), before ? ['3','Thursday'] : ['1','Wednesday']);
  await change('1','Tuesday');
  await time(ctx,'2027-01-11');
  await refocus();
  assert.deepEqual(await view(q), before ? ['1','Tuesday'] : ['2','Monday']);
  const cold = await ctx.newPage();
  await cold.goto(tracker);
  assert.deepEqual(await view(cold), ['2','Monday']);
  await cold.close();
  if (!before) {
    // Undated legacy session state must not override a fresh day.
    await q.evaluate(() => {
      const k = 'mbm_catchup_tracker_v1_view';
      sessionStorage.setItem(k,JSON.stringify({w:'4',d:'Friday',termStart:'2027-01-04'}));
    });
    await q.reload();
    assert.deepEqual(await view(q), ['2','Monday']);
    await time(ctx,'2027-01-12');
    await q.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    assert.deepEqual(await view(q), ['2','Tuesday']);
    await time(ctx,'2027-01-13');
    // A stale click must refresh the day without writing yesterday's mark.
    assert.equal(await q.evaluate(() => {
      const k='mbm_catchup_tracker_v1', prev=localStorage.getItem(k);
      document.querySelector('#lessons .chip').click();
      return localStorage.getItem(k) === prev;
    }), true);
    assert.deepEqual(await view(q), ['2','Wednesday']);
    await time(ctx,'2027-01-14');
    await q.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true})));
    assert.deepEqual(await view(q), ['2','Thursday']);
    await q.evaluate(() => {
      localStorage.setItem('mbm_term_config_v1', JSON.stringify({termCode:'A2',w1Monday:'2026-11-02',weeksCount:7}));
      window.dispatchEvent(new StorageEvent('storage', {key:'mbm_term_config_v1'}));
    });
    await time(ctx,'2027-01-15');
    await refocus();
    assert.match(await q.locator('#lessons').innerText(), /timetable changed/i);
    assert.equal(await q.locator('#lessons .chip').count(), 0);
  }
  assert.deepEqual(errors, []);
  await ctx.close();
  console.log((before ? 'REPRODUCED' : 'PASS')+' backup, existing groups, settings, term and day rollover at '+width);
}
// Leave the tab open and active across midnight. A timer must refresh it without any click.
async function midnight(browser, width) {
  const ctx = await browser.newContext({
    viewport:{width,height:810}, timezoneId:'Europe/London', offline:true, serviceWorkers:'block'
  });
  await ctx.route('**/*', r => r.request().url() === tracker ?
    r.fulfill({path:path.join(base, 'Catch_up_Tracker.html')}) : r.abort());
  await ctx.clock.install({time:new Date('2026-11-18T23:59:35Z')});
  const p = await ctx.newPage();
  await p.goto(tracker);
  assert.equal(await p.locator('#day').inputValue(), 'Wednesday');
  const stored = await p.evaluate(() => JSON.stringify(localStorage));
  await ctx.clock.fastForward(60500);
  assert.equal(await p.locator('#day').inputValue(), 'Thursday');
  assert.equal(await p.evaluate(() => JSON.stringify(localStorage)), stored);
  await ctx.close();
  console.log('PASS active midnight refresh, no local storage writes at '+width);
}
(async () => {
  const browser = await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH});
  try {
    for (const width of [1366,390]) {
      await run(browser,width);
      if (!before) await midnight(browser,width);
    }
  } finally { await browser.close(); }
})().catch(e => {console.error(e);process.exitCode=1;});
