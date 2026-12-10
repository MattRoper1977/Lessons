// PC desk link: the saved-data copy is pushed to the desk helper once on linking and again only after
// something is saved, not on every Drive check. Runs against a fake desk helper and a fake Drive;
// fictional data only, nothing leaves the machine.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got)); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await b.newPage({ viewport: { width: 1366, height: 768 } }); p.on('pageerror', e => errs.push(e.message));
  const seen = { pushes: 0, polls: 0 };
  const cors = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-private-network': 'true' };
  await p.route(/127\.0\.0\.1:17840/, async route => {
    const u = route.request().url();
    let body = { ok: true };
    if (/\/sync\/cache/.test(u)) { if (route.request().method() === 'POST') seen.pushes++; }
    else if (/\/latest-register/.test(u)) { seen.polls++; body = { ok: true, app: 'mbm-register-watcher', hasSnapshot: false, remoteArmed: false, syncCacheArmed: true, hasOneDrive: false, pupilCount: 0, readyPupilCount: 0 }; }
    else if (/\/remote\/poll/.test(u)) body = { ok: true, commands: [] };
    return route.fulfill({ status: 200, contentType: 'application/json', headers: cors, body: JSON.stringify(body) });
  });
  await p.route(/googleapis\.com/, async route => {
    const u = route.request().url();
    if (/\/files\/F1\?/.test(u)) return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ id: 'F1', name: 'MY_TOOLS_LIVE_SYNC.json', version: '7', modifiedTime: '2026-12-07T08:07:00Z', md5Checksum: 'm7', trashed: false }) });
    if (/alt=media/.test(u)) return route.fulfill({ status: 200, contentType: 'text/plain', body: 'this is not a sync file' });
    return route.fulfill({ status: 200, contentType: 'application/json', body: '{"files":[]}' });
  });
  await p.goto('file://' + TARGET);
  await p.evaluate(() => {
    localStorage.setItem('mbm_page_tour_done_v1', '1');
    localStorage.setItem('mbm_gdrive_live_cfg_v1', JSON.stringify({ clientId: 'test-client', fileId: 'F1', folderId: 'FO1', scopeMode: 'drive_file' }));
    sessionStorage.setItem('mbm_gdrive_oauth_state_v1', 'st1');
    sessionStorage.setItem('mbm_gdrive_oauth_handoff_v1', JSON.stringify({ type: 'mbm_gdrive_oauth_token', state: 'st1', accessToken: 'fake-token', expiresIn: 3600, ts: Date.now() }));
  });
  await p.reload(); await p.waitForTimeout(6000);
  check('the desk helper is linked', seen.polls > 0, seen.polls);
  check('one push on linking', seen.pushes === 1, seen.pushes);
  await p.waitForTimeout(26000);
  check('no more pushes while nothing is saved', seen.pushes === 1, seen.pushes);
  await p.evaluate(() => localStorage.setItem('mbm_exit_tally_v1', JSON.stringify({ t1: { n: 1, w: 1, p: 1, code: 'x', ts: Date.now() } })));
  await p.waitForTimeout(24000);
  check('a save is pushed, once', seen.pushes === 2, seen.pushes);
  check('no page errors', errs.length === 0, errs);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
