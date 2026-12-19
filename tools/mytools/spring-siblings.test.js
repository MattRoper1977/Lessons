// Sibling class tools read the active term and lesson map saved by My tools, and show a term badge.
// Fictional data only. Runs against a local HTTP server so all tools share one origin and localStorage.
// Existing My tools suites and run.sh are untouched.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const DIR = path.resolve(process.argv[2] || path.join(__dirname, '../../kits/class_tools'));
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.webmanifest': 'application/manifest+json'
};

function startServer() {
  return new Promise(resolve => {
    const server = http.createServer((req, res) => {
      const cleanPath = decodeURIComponent((req.url || '/').split('?')[0]);
      const target = path.join(DIR, cleanPath === '/' ? 'My_tools.html' : cleanPath.replace(/^\/+/, ''));
      if (!target.startsWith(DIR) || !fs.existsSync(target) || fs.statSync(target).isDirectory()) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(target).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      fs.createReadStream(target).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, baseUrl: `http://127.0.0.1:${addr.port}/` });
    });
  });
}

(async () => {
  const { server, baseUrl } = await startServer();
  const browser = await chromium.launch();
  try {
    // Scenario 1: Tuesday 5 January 2027, 09:45, Spring 1 started via My_tools.html
    const ctx = await browser.newContext({
      viewport: { width: 1280, height: 800 },
      timezoneId: 'Europe/London',
      serviceWorkers: 'block'
    });
    await ctx.route(/^https?:/, route => {
      if (route.request().url().startsWith(baseUrl)) return route.continue();
      return route.abort();
    });
    const page = await ctx.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(`${page.url()}: ${e.message}`));
    await page.clock.install({ time: new Date('2027-01-05T09:45:00Z') });

    await page.goto(baseUrl + 'My_tools.html');
    await page.evaluate(() => {
      localStorage.clear();
      localStorage.setItem('mbm_page_tour_done_v1', '1');
    });
    await page.reload();
    const switched = await page.evaluate(() => window.mbmTerm.switchTo('S1'));
    assert.equal(switched.ok, true, 'My_tools switchTo(S1) should succeed');
    const savedMap = await page.evaluate(() => JSON.parse(localStorage.getItem('mbm_active_term_map_v1') || 'null'));
    assert.equal(savedMap.termCode, 'S1');
    assert.equal(savedMap.weeksCount, 6);
    assert.match(savedMap.slotCodes['1|BUILD|Creative Arts|1'] || '', /_S1_W01/);
    assert.match(savedMap.slotCodes['1|LAUNCH|Science|1'] || '', /SCI_LAUNCH_S1_W01_L1/);
    assert.match(await page.locator('#mbmTermBadge').innerText(), /Spring 1 · Week 1/);

    // Priority 1: Requests.html (Prompt studio)
    await page.goto(baseUrl + 'Requests.html');
    assert.match(await page.locator('#mbmTermBadge').innerText(), /Spring 1 · Week 1/);
    const reqPrimary = await page.locator('#slotPrimaryText').innerText();
    assert.match(reqPrimary, /_S1_W01/, `Requests should show a Spring 1 Week 1 lesson, got: ${reqPrimary}`);
    assert.doesNotMatch(reqPrimary, /_A2_/, `Requests must not show Autumn 2 code, got: ${reqPrimary}`);

    // Priority 2: Coverage_map.html
    await page.goto(baseUrl + 'Coverage_map.html');
    assert.match(await page.locator('#mbmTermBadge').innerText(), /Spring 1 · Week 1/);
    const covBanner = await page.locator('#autoDateBanner').innerText();
    assert.match(covBanner, /Spring 1 · Week 1/, `Coverage banner should be Spring 1 · Week 1, got: ${covBanner}`);
    assert.doesNotMatch(covBanner, /After Autumn 2 Week 7/);
    const covS1 = await page.locator('#spring1CoverageSection').innerText();
    assert.match(covS1, /SCI_LAUNCH_S1_W01_L1/);

    // Priority 3: Catch_up_Tracker.html (seed fictional numeric roster so lesson cards render)
    await page.evaluate(() => {
      localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({
        pupils: { BUILD: ['Pupil 1', 'Pupil 4'], GROW: ['Pupil 3', 'Pupil 5'], LAUNCH: ['Pupil 2', 'Pupil 6'] },
        marks: {}, links: {}
      }));
    });
    await page.goto(baseUrl + 'Catch_up_Tracker.html');
    assert.match(await page.locator('#mbmTermBadge').innerText(), /Spring 1 · Week 1/);
    assert.equal(await page.locator('#week').inputValue(), '1');
    assert.equal(await page.locator('#week option').count(), 6);
    const cuLessons = await page.locator('#lessons').innerText();
    assert.match(cuLessons, /_S1_W01/, `Catch-up tracker should show Spring 1 Week 1 lesson codes, got: ${cuLessons.slice(0, 200)}`);

    // Priority 4: Quick_capture.html
    await page.goto(baseUrl + 'Quick_capture.html');
    assert.match(await page.locator('#mbmTermBadge').innerText(), /Spring 1 · Week 1/);
    assert.equal(await page.locator('#week').inputValue(), '1');
    assert.equal(await page.locator('#week option').count(), 6);
    const qcCode = await page.locator('#lessonCode').innerText();
    const qcCtx = await page.evaluate(() => window.PhoneTools.context().code);
    assert.match(qcCode, /_S1_W01/, `Quick capture #lessonCode should show a Spring 1 Week 1 code, got: ${qcCode}`);
    assert.match(qcCtx, /_S1_W01/, `Quick capture PhoneTools.context().code should show Spring 1 Week 1, got: ${qcCtx}`);

    // Remaining sibling tools: term badge present and correct
    for (const file of [
      'Missed_last_week.html',
      'Retrieval_builder.html',
      'Class_record.html',
      'Pupil_overview.html',
      'Award_tracker.html',
      'Practical_log.html',
      'Class_names.html'
    ]) {
      await page.goto(baseUrl + file);
      assert.match(await page.locator('#mbmTermBadge').innerText(), /Spring 1 · Week 1/, `${file} missing Spring 1 badge`);
    }
    assert.deepEqual(errors, [], `Unexpected page errors: ${errors.join('; ')}`);
    await ctx.close();

    // Scenario 2: Autumn 2 regression check (Thursday 17 December 2026, default Autumn 2)
    const ctx2 = await browser.newContext({
      viewport: { width: 1280, height: 800 },
      timezoneId: 'Europe/London',
      serviceWorkers: 'block'
    });
    await ctx2.route(/^https?:/, route => {
      if (route.request().url().startsWith(baseUrl)) return route.continue();
      return route.abort();
    });
    const p2 = await ctx2.newPage();
    const errs2 = [];
    p2.on('pageerror', e => errs2.push(`${p2.url()}: ${e.message}`));
    await p2.clock.install({ time: new Date('2026-12-17T09:45:00Z') });
    await p2.goto(baseUrl + 'My_tools.html');
    await p2.evaluate(() => {
      localStorage.clear();
      localStorage.setItem('mbm_page_tour_done_v1', '1');
    });
    await p2.reload();
    assert.match(await p2.locator('#mbmTermBadge').innerText(), /Autumn 2 · Week 7/);
    for (const file of ['Requests.html', 'Coverage_map.html', 'Catch_up_Tracker.html', 'Quick_capture.html']) {
      await p2.goto(baseUrl + file);
      assert.match(await p2.locator('#mbmTermBadge').innerText(), /Autumn 2 · Week 7/, `${file} Autumn 2 badge`);
    }
    assert.deepEqual(errs2, [], `Unexpected Autumn 2 page errors: ${errs2.join('; ')}`);
    await ctx2.close();

    console.log('PASS spring-siblings: Spring 1 (5 Jan 2027) and Autumn 2 (17 Dec 2026) verified across 12 tools.');
  } finally {
    await browser.close();
    server.close();
  }
})();
