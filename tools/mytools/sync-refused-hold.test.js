// Drive live sync: a shared sync file this device cannot apply is checked once per version, not re-downloaded
// every 5 s, and the page never pushes over it (that would overwrite another device's work). A new save of
// the file is checked again. Runs against a fake Drive; nothing leaves the machine.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(g).slice(0, 300) + (ok ? '' : ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await b.newPage({ viewport: { width: 1366, height: 768 } }); p.on('pageerror', e => errs.push(e.message));
  const drive = { version: '7', downloads: 0, uploads: 0 };
  await p.route(/googleapis\.com/, async route => {
    const req = route.request(), u = req.url();
    if (req.method() === 'PATCH') { drive.uploads++; return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ id: 'F1', version: '99', modifiedTime: '2026-12-07T09:00:00Z', md5Checksum: 'up' }) }); }
    if (/alt=media/.test(u)) { drive.downloads++; return route.fulfill({ status: 200, contentType: 'text/plain', body: 'this is not a sync file' }); }
    if (/\/files\/F1\?/.test(u)) return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ id: 'F1', name: 'MY_TOOLS_LIVE_SYNC.json', version: drive.version, modifiedTime: '2026-12-07T08:0' + drive.version.slice(-1) + ':00Z', md5Checksum: 'm' + drive.version, trashed: false }) });
    return route.fulfill({ status: 200, contentType: 'application/json', body: '{"files":[]}' });
  });
  await p.goto('file://' + TARGET);
  await p.evaluate(() => {
    localStorage.setItem('mbm_page_tour_done_v1', '1');
    localStorage.setItem('mbm_gdrive_live_cfg_v1', JSON.stringify({ clientId: 'test-client', fileId: 'F1', scopeMode: 'drive_file' }));
    sessionStorage.setItem('mbm_gdrive_oauth_state_v1', 'st1');
    sessionStorage.setItem('mbm_gdrive_oauth_handoff_v1', JSON.stringify({ type: 'mbm_gdrive_oauth_token', state: 'st1', accessToken: 'fake-token', expiresIn: 3600, ts: Date.now() }));
  });
  await p.reload(); await p.waitForTimeout(2500);
  const live = () => p.evaluate(() => window.__mbmDriveLive.getState());
  check('signed in to the fake Drive', (await live()).hasTokenInMemory, true);
  check('the unreadable file was downloaded once and nothing was pushed', [drive.downloads, drive.uploads], [1, 0]);
  await p.evaluate(() => window.__mbmDriveLive.triggerSyncNow(false)); await p.waitForTimeout(600);
  check('a second check of the same version does not download it again', [drive.downloads, drive.uploads], [1, 0]);
  await p.evaluate(() => document.getElementById('mbmBackupDrivePushBtn').click()); await p.waitForTimeout(1200);
  check('a push with local changes is still held over the refused file', drive.uploads, 0);
  check('the page says local data is kept safe', /local data kept safe/i.test((await live()).state + ' ' + (await p.evaluate(() => document.body.textContent))), true);
  drive.version = '8';
  await p.evaluate(() => window.__mbmDriveLive.triggerSyncNow(false)); await p.waitForTimeout(800);
  check('a new save of the file is checked again', drive.downloads, 2);
  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
