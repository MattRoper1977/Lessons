// "Resume live sync" banner: when a remembered folder needs one click to unlock, the banner must
// actually appear (a missing helper used to throw inside a silent catch, so it never showed),
// name the folder safely, and "Later" hides it. No real pupil data; an empty private folder stands in.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails=0; const check=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(!ok)fails++; console.log((ok?'PASS ':'FAIL ')+n+' -> '+JSON.stringify(g).slice(0,400)+(ok?'':' want '+JSON.stringify(w)));};
(async () => {
  const b = await chromium.launch({ args: ['--allow-file-access-from-files'] }); const errs=[];
  const ctx = await b.newContext({ viewport:{width:1366,height:768} });
  // The remembered folder asks for permission again, as it does after a browser restart.
  await ctx.addInitScript(() => { if (window.FileSystemDirectoryHandle) { FileSystemDirectoryHandle.prototype.queryPermission = async () => 'prompt'; FileSystemDirectoryHandle.prototype.requestPermission = async () => 'denied'; } });
  const p = await ctx.newPage(); p.on('pageerror', e=>errs.push(e.message));
  const srv = require('http').createServer((q, s) => { s.setHeader('content-type','text/html; charset=utf-8'); s.end(require('fs').readFileSync(TARGET)); }).listen(0);
  const url = 'http://localhost:' + srv.address().port + '/My_tools.html';
  await p.goto(url);
  const seeded = await p.evaluate(async (dbName) => {
    localStorage.setItem('mbm_page_tour_done_v1','1');
    const root = await navigator.storage.getDirectory();
    const dir = await root.getDirectoryHandle('Sync & folder', { create: true });
    const db = await new Promise((res, rej) => { const r = indexedDB.open(dbName, 1); r.onupgradeneeded = () => { ['handles','vault'].forEach(s => { if (!r.result.objectStoreNames.contains(s)) r.result.createObjectStore(s); }); }; r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
    await new Promise((res, rej) => { const tx = db.transaction('handles', 'readwrite'); tx.objectStore('handles').put(dir, 'driveRoot'); tx.oncomplete = res; tx.onerror = () => rej(tx.error); });
    db.close(); return true;
  }, 'mbm_aaa_store_v1');
  check('seeded a remembered folder', seeded, true);
  await p.reload(); await p.waitForTimeout(1800);
  const r1 = await p.evaluate(() => { const bar = document.getElementById('mbmAutoResumeSyncBar'); return { shown: !bar.hidden && getComputedStyle(bar).display !== 'none' && bar.getBoundingClientRect().height > 0, text: document.getElementById('mbmAutoResumeSyncText').innerText, tags: document.getElementById('mbmAutoResumeSyncText').querySelectorAll('b').length }; });
  check('banner appears when one click is needed', r1.shown, true);
  check('banner names the folder as plain text', [/Sync & folder/.test(r1.text), r1.tags], [true, 1]);
  await p.click('#mbmAutoResumeDismissBtn');
  check('Later hides it', await p.evaluate(() => document.getElementById('mbmAutoResumeSyncBar').hidden), true);
  check('no page errors', errs, []);
  await b.close(); srv.close();
  console.log(fails ? ('FAILED ' + fails) : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
