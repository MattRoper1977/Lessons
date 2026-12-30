// PC desk link: a save made while a push to the desk helper is still in flight is not in the text
// being sent, so it must be pushed afterwards. Runs against a slow fake desk helper; fictional data
// only, nothing leaves the machine.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got)); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await b.newPage({ viewport: { width: 1366, height: 768 } }); p.on('pageerror', e => errs.push(e.message));
  const seen = { pushes: [], polls: 0 };
  const cors = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-private-network': 'true' };
  await p.route(/127\.0\.0\.1:17840/, async route => {
    const u = route.request().url();
    let body = { ok: true };
    if (/\/sync\/cache/.test(u)) {
      if (route.request().method() === 'POST') {
        seen.pushes.push({ second: /SECOND_SAVE/.test(route.request().postData() || '') });
        await new Promise(r => setTimeout(r, 1500));      // a slow helper: the push stays in flight
      }
    }
    else if (/\/latest-register/.test(u)) { seen.polls++; body = { ok: true, app: 'mbm-register-watcher', hasSnapshot: false, remoteArmed: false, syncCacheArmed: true, hasOneDrive: false, pupilCount: 0, readyPupilCount: 0 }; }
    else if (/\/remote\/poll/.test(u)) body = { ok: true, commands: [] };
    return route.fulfill({ status: 200, contentType: 'application/json', headers: cors, body: JSON.stringify(body) });
  });
  await p.route(/googleapis\.com/, route => route.fulfill({ status: 200, contentType: 'application/json', body: '{"files":[]}' }));
  await p.goto('file://' + TARGET);
  await p.evaluate(() => localStorage.setItem('mbm_page_tour_done_v1', '1'));
  await p.reload(); await p.waitForTimeout(7000);
  check('the desk helper is linked and has the first copy', seen.polls > 0 && seen.pushes.length === 1, { polls: seen.polls, pushes: seen.pushes.length });
  const n0 = seen.pushes.length;
  await p.evaluate(() => localStorage.setItem('mbm_exit_tally_v1', JSON.stringify({ t1: { n: 1, w: 1, p: 1, code: 'FIRST_SAVE', ts: Date.now() } })));
  const t0 = Date.now(); while (seen.pushes.length === n0 && Date.now() - t0 < 45000) await p.waitForTimeout(100);
  check('the first save starts a push', seen.pushes.length === n0 + 1 && !seen.pushes[n0].second, seen.pushes.length - n0);
  // the push is now in flight (the helper answers after 1.5 s): save again
  await p.evaluate(() => localStorage.setItem('mbm_exit_tally_v1', JSON.stringify({ t1: { n: 1, w: 1, p: 1, code: 'SECOND_SAVE', ts: Date.now() } })));
  await p.waitForTimeout(45000);
  const later = seen.pushes.slice(n0 + 1);
  check('the save made during the push is sent afterwards', later.some(x => x.second), later);
  check('and it is sent once, not on every check', later.length === 1, later.length);
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
