// Workload mode and the dated print dialog must never imply that an unopened term was taught.
// Fresh browser contexts only. No private files, actual printing, or network access.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const source = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
// Served at its real address, not file://: the test browser can drop localStorage saves across a
// reload on file:// pages (a blank page shows it too), which made the Spring 1 switch flaky here.
// Every other request is refused, so the run still has no network access.
const file = 'https://madebymatt.uk/Lessons/kits/class_tools/My_tools.html';

async function check(browser, width) {
  const context = await browser.newContext({ viewport: { width, height: width === 390 ? 844 : 768 },
    timezoneId: 'Europe/London', offline: true, serviceWorkers: 'block' });
  await context.route(/^https?:/, route => route.request().url().split('#')[0] === file
    ? route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: fs.readFileSync(source) })
    : route.abort());
  try {
    const p = await context.newPage(), errors = [];
    p.on('pageerror', e => errors.push(e.message));
    await p.addInitScript(() => {
      if (location.protocol === 'https:') localStorage.setItem('mbm_page_tour_done_v1', '1');
    });
    await p.clock.setFixedTime(new Date('2027-01-05T09:35:00Z'));
    await p.goto(file);
    const desk = p.locator('#teachingDay');
    const start = desk.getByRole('button', { name: 'Start Spring 1', exact: true });
    const panel = p.frameLocator('#mbmSpringPackDialog iframe');
    const openDay = () => p.evaluate(() => mbmPupilPrint.day('2027-01-05'));
    const closed = () => p.locator('#mbmSpringPackDialog').waitFor({state: 'detached'});
    assert.doesNotMatch(await desk.innerText(), /Finish the day|Attendance check/);
    await start.click();
    assert.match(await p.locator('#mbmTermGo').innerText(), /Save backup and start Spring 1/);
    await p.locator('#mbmTermNo').click();
    assert.equal(await p.evaluate(() => termCfg.termCode), 'A2');

    await openDay();
    await panel.locator('#summary button').first().waitFor();
    assert.match(await panel.locator('#summary').innerText(), /Start Spring 1 to print by date/);
    assert(await panel.locator('#pupils').isDisabled() && await panel.locator('#staff').isDisabled());
    await panel.getByRole('button', { name: 'Choose a lesson' }).click();
    await panel.locator('#preview:enabled').waitFor();
    assert.equal(await panel.locator('#lesson option').count(), 208);
    await panel.locator('#lesson').selectOption('SCI_BUILD_S1_W05_P1');
    await panel.locator('#preview:enabled').waitFor();
    assert.match(await panel.locator('#summary').innerText(), /Undated copy/);
    assert.equal(await p.evaluate(() => termCfg.termCode), 'A2');
    await panel.locator('#close').click();
    await closed();

    await openDay();
    await panel.getByRole('button', { name: 'Start Spring 1' }).click();
    await closed();
    await p.locator('#mbmTermNo').click();
    assert.equal(await p.evaluate(() => termCfg.termCode), 'A2');
    // The separate spring-term suite covers saving, filing and restoring the backup.
    assert(await p.evaluate(() => mbmTerm.switchTo('S1').ok));
    await p.reload();
    await openDay();
    await panel.locator('#preview:enabled').waitFor();
    assert.match(await panel.locator('#summary').innerText(), /next untaught lesson.*Spring 1 packs/);
    assert.equal(await panel.locator('#staffChoice').getAttribute('aria-pressed'), 'false');
    await panel.locator('#staffChoice').click();
    assert.equal(await panel.locator('#staffChoice').getAttribute('aria-pressed'), 'true');
    assert(await p.evaluate(() => c2IsNoSecondAdult('2027-01-06')));
    assert(await panel.locator('body').evaluate(el => el.ownerDocument.documentElement.scrollWidth <= el.clientWidth + 1));
    assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    assert.deepEqual(errors, []);
    console.log('PASS Spring readiness, cancel, print ahead, next untaught and daily staffing at ' + width);
  } finally { await context.close(); }
}

(async () => {
  const browser = await chromium.launch();
  try { for (const width of [1366, 390]) await check(browser, width); }
  finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
