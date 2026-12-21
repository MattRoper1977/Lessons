// Two isolated devices, fictional marks, no network, Drive credentials or real files.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');
const pagePath = path.resolve(process.argv[2] || 'kits/class_tools/My_tools.html');
const origin = 'https://tools.test/My_tools.html';
(async () => {
  const browser = await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH});
  try {
    for (const [width,height,code] of [[390,844,'A2'], [1366,768,'S1']]) {
      const p = await browser.newPage({viewport:{width,height}});
      const errors = [];
      p.on('pageerror', e => errors.push(e.message));
      await p.route('**/*', r => r.request().url() === origin ?
        r.fulfill({path:pagePath,contentType:'text/html'}) : r.abort());
      await p.goto(origin);
      await p.waitForFunction(() => window.aaaHooks && window.__mbmApkBridge);
      const checks = await p.evaluate(async code => {
        const results = {};
        if (code === 'S1' && !window.mbmTerm.switchTo(code).ok) throw Error('term setup');
        const api = window.aaaHooks;
        const termKey = 'mbm_term_config_v1', tally = 'mbm_exit_tally_v1', tracker = 'mbm_catchup_tracker_v1';
        const week = '1|Tuesday|2|1';
        const mark = {done:true,doneAt:'2026-12-01T10:05:00Z'};
        localStorage.setItem(tally,JSON.stringify({[week]:{state:'got',termCode:code}}));
        localStorage.setItem(tracker,JSON.stringify({marks:{[week]:mark},pupils:{}}));
        const mine = api.buildPhoneLiveSyncPayload();
        if (mine.termCode !== code) throw Error('wrong term');
        const other = structuredClone(mine);
        const foreign = code === 'A2' ? 'S1' : 'A2';
        other.termCode = foreign;
        const d = other.backup.data;
        d.term = {termCode:foreign,w1Monday:foreign==='S1'?'2027-01-04':'2026-11-02',weeksCount:foreign==='S1'?6:7};
        d.tally = {};
        d.tracker.marks = {};
        const state = () => [termKey,tally,tracker,'mbm_term_archive_v1','mbm_sync_receipt_v1','mbm_book_marking_v1']
          .map(k => localStorage.getItem(k)).join('|');
        const before = state(), msg = document.createElement('div');
        results.fresh = api.applyPhoneSyncPayload(structuredClone(other),msg) === false &&
          /Sync paused/.test(msg.textContent) && state() === before;
        if (!results.fresh) return results;
        results.base = await window.__mbmSync.baseSave();
        const base = JSON.stringify(await window.__mbmSync.baseLoad());
        let commits = 0;
        const encoded = JSON.stringify(other);
        results.bridge = !(await window.__mbmApkBridge.importLiveJson(encoded,null,()=>commits++)) && !commits && before===state();
        results.plain = !(await api.applyPhoneSyncRawText(JSON.stringify(other.backup),msg)) && before===state();
        const mixed = structuredClone(mine);
        mixed.termCode = foreign;
        results.conflicting = !api.applyPhoneSyncPayload(mixed,msg) && before===state();
        const wrongDate = structuredClone(mine);
        wrongDate.backup.data.term.w1Monday = '2025-12-01';
        results.dates = !api.applyPhoneSyncPayload(wrongDate,msg) && before===state();
        const encrypted = await api.wrapSecurePayloadText(structuredClone(other),'demo-passphrase-only');
        results.encrypted = encrypted.encrypted && !(await api.applyPhoneSyncRawText(encrypted.jsonText,msg,'demo-passphrase-only')) &&
          /Sync paused/.test(msg.textContent) && before===state();
        let writes = 0;
        const name = 'MY_TOOLS_LIVE_SYNC.json';
        await api.attachLiveSyncFileHandleForTest({name,isVirtualTestHandle:true,
          getFile:async()=>new File([encoded],name), createWritable:async()=>{writes++;throw Error('unexpected write');}});
        const pull = await api.pollLinkedSyncSources({manual:true});
        const push = await api.pushPhoneSyncSnapshot(false);
        results.linked = pull.reason === 'term_mismatch' && !push && writes===0 && before===state();
        results.unchanged = base === JSON.stringify(await window.__mbmSync.baseLoad());
        await api.attachLiveSyncFileHandleForTest(null);
        const same = structuredClone(mine);
        same.backup.data.tally = {'1|Tuesday|2|2':{state:'again',termCode:code}};
        same.backup.data.tracker.marks = {};
        const accepted = await api.applyPhoneSyncRawText(JSON.stringify(same),msg);
        const live = JSON.parse(localStorage.getItem(tally));
        results.same = accepted && live[week]?.state==='got' && live['1|Tuesday|2|2']?.state==='again' &&
          JSON.parse(localStorage.getItem(tracker)).marks[week]?.done === true;
        return results;
      },code);
      console.log(width,code,checks);
      assert.deepEqual(errors,[]);
      assert.equal(Object.keys(checks).length,10);
      assert.ok(Object.values(checks).every(v=>v===true));
      await p.close();
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
