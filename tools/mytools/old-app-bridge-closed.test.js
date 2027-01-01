// Another website must not be able to read My tools' sync data or push records into it.
// The old companion app bridge answered any window whose origin was "null" (a boxed frame or a file
// page): it sent back the whole live sync file and merged whatever such a window sent in.
// My tools' own sync still goes through window.__mbmApkBridge in the page, so that must keep working.
// Fictional marks only. The browser has no external network or file access.
// Usage: node tools/mytools/old-app-bridge-closed.test.js [page] [--baseline]
//   --baseline states the fault as it was: both cases read REPRODUCED on the page before the fix.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');
const pagePath = path.resolve(process.argv.slice(2).find(a => !a.startsWith('--')) || 'kits/class_tools/My_tools.html');
const before = process.argv.includes('--baseline');
const desk = 'https://tools.test/My_tools.html';
const away = 'https://elsewhere.test/visit.html';
const TALLY = 'mbm_exit_tally_v1';
const MINE = '1|Tuesday|2|7', THEIRS = '2|Wednesday|3|9', LATER = '3|Thursday|4|11';
const wait = ms => new Promise(r => setTimeout(r, ms));

// These pages refuse eval, and Playwright's own waitForFunction needs it. Ask afresh each time.
// A new tab starts on about:blank and then navigates, so a look can land between the two: try again.
async function until(page, what, look, arg) {
  for (const end = Date.now() + 30000; Date.now() < end; await wait(50)) {
    try { if (await page.evaluate(look, arg)) return; } catch (e) { if (!/context was destroyed|navigat/i.test(String(e.message))) throw e; }
  }
  throw new Error('Waited 30 seconds for ' + what);
}
const ready = page => until(page, 'My tools', () => !!(window.aaaHooks && window.__mbmApkBridge));

// A page on another site. Its boxed frame has no origin of its own, so what it sends arrives as "null".
// The frame opens My tools in a new tab (as a link could), then talks to that tab.
const frameScript = `
let tab = null;
addEventListener('message', e => {
  const d = e.data || {};
  if (d.cmd === 'open') { tab = window.open(d.url, '_blank'); parent.postMessage({ fromFrame: true, kind: 'opened', ok: !!tab }, '*'); return; }
  if (d.cmd === 'send') { if (tab) tab.postMessage(d.msg, '*'); return; }
  if (d.type === 'mbm_apk_sync_out' || d.type === 'mbm_apk_sync_ack')
    parent.postMessage({ fromFrame: true, kind: d.type, text: String(d.rawJson || ''), ok: !!d.ok }, '*');
});`;
const attr = s => s.replace(/&/g, '&amp;').replace(/"/g, '&quot;');
const awayPage = '<!doctype html><meta charset="utf-8"><title>Another site</title>'
  + '<script>window.got = []; addEventListener("message", e => { if (e.data && e.data.fromFrame) window.got.push(e.data); });</script>'
  + '<iframe id="box" sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox" srcdoc="'
  + attr('<script>' + frameScript + '<\/script>') + '"></iframe>';
const toFrame = (visit, msg) => visit.evaluate(m => document.getElementById('box').contentWindow.postMessage(m, '*'), msg);

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_PATH });
  const results = {};
  try {
    // Device B makes a real sync file holding a mark that device A does not have.
    const other = await browser.newContext();
    await other.route('**/*', r => r.request().url() === desk ? r.fulfill({ path: pagePath, contentType: 'text/html' }) : r.abort());
    const b = await other.newPage();
    await b.goto(desk);
    await ready(b);
    const exportWith = key => b.evaluate(async ([k, key]) => {
      localStorage.setItem(k, JSON.stringify({ [key]: { state: 'got', support: 'WS', termCode: 'A2' } }));
      return window.__mbmApkBridge.exportLiveJson('');
    }, [TALLY, key]);
    // One file for the other site to push, and a later one for My tools' own sync route.
    const theirs = await exportWith(THEIRS);
    await wait(1100);
    const later = await exportWith(LATER);
    assert.ok(theirs.includes('mbm_live_phone_sync_v1') && theirs.includes(THEIRS), 'device B made a sync file with its mark');
    assert.ok(later.includes(LATER), 'device B made a later sync file');
    await other.close();

    // Device A: My tools holding one fictional mark, and a page on another site in the same browser.
    const ctx = await browser.newContext();
    await ctx.route('**/*', r => {
      const url = r.request().url();
      if (url === desk) return r.fulfill({ path: pagePath, contentType: 'text/html' });
      if (url === away) return r.fulfill({ body: awayPage, contentType: 'text/html' });
      return r.abort();
    });
    const errors = [];
    const a = await ctx.newPage();
    a.on('pageerror', e => errors.push('My tools: ' + e.message));
    await a.goto(desk);
    await ready(a);
    const onlyMine = () => a.evaluate(([k, key]) => localStorage.setItem(k, JSON.stringify({ [key]: { state: 'got', support: 'I', termCode: 'A2' } })), [TALLY, MINE]);
    await onlyMine();

    const visit = await ctx.newPage();
    await visit.goto(away);
    await until(visit, 'the boxed frame', () => !!document.getElementById('box')?.contentWindow);
    await wait(300);
    const opened = ctx.waitForEvent('page', { timeout: 20000 });
    await toFrame(visit, { cmd: 'open', url: desk });
    const tab = await opened;
    tab.on('pageerror', e => errors.push('My tools tab: ' + e.message));
    await tab.waitForURL(desk, { timeout: 20000 });
    await ready(tab);
    assert.equal(await tab.evaluate(() => location.href), desk, 'the other site opened the real My tools address');
    assert.ok((await visit.evaluate(() => window.got)).some(m => m.kind === 'opened' && m.ok), 'the boxed frame holds the new tab');

    // 1. The boxed frame asks for the sync file, three times.
    for (let i = 0; i < 3; i++) { await toFrame(visit, { cmd: 'send', msg: { type: 'mbm_apk_sync_request' } }); await wait(700); }
    await wait(2500);
    const answers = await visit.evaluate(() => window.got.filter(m => m.kind === 'mbm_apk_sync_out'));
    results.readOut = answers.some(m => m.text.includes(MINE)) ? 'REPRODUCED' : answers.length ? 'ANSWERED' : 'NO ANSWER';

    // 2. The boxed frame pushes device B's file in.
    await toFrame(visit, { cmd: 'send', msg: { type: 'mbm_apk_sync_in', rawJson: theirs } });
    await wait(3500);
    const afterPush = JSON.parse(await a.evaluate(k => localStorage.getItem(k) || '{}', TALLY));
    const acks = await visit.evaluate(() => window.got.filter(m => m.kind === 'mbm_apk_sync_ack'));
    results.pushIn = afterPush[THEIRS] ? 'REPRODUCED' : acks.length ? 'ANSWERED' : 'REFUSED';
    results.mineKept = !!afterPush[MINE];

    // 3. My tools' own sync route is unchanged: it exports this device and merges device B's file.
    await onlyMine();
    results.own = await a.evaluate(async ([k, mine, key, raw]) => {
      const out = await window.__mbmApkBridge.exportLiveJson('');
      const merged = await window.__mbmApkBridge.importLiveJson(raw);
      const tally = JSON.parse(localStorage.getItem(k) || '{}');
      return { exportsMine: out.includes(mine), merged: !!merged, hasTheirs: !!tally[key], keepsMine: !!tally[mine] };
    }, [TALLY, MINE, LATER, later]);
    results.errors = errors;
  } finally {
    await browser.close();
  }

  console.log(JSON.stringify(results, null, 1));
  assert.ok(results.own.exportsMine && results.own.merged && results.own.hasTheirs && results.own.keepsMine,
    'My tools still exports its own marks and merges a real sync file through window.__mbmApkBridge');
  assert.ok(results.mineKept, 'the mark already on the device is still there');
  assert.deepEqual(results.errors, [], 'no page errors');
  if (before) {
    assert.equal(results.readOut, 'REPRODUCED', 'baseline: the old page sends its sync file to a boxed frame on another site');
    assert.equal(results.pushIn, 'REPRODUCED', 'baseline: the old page merges a file pushed by a boxed frame on another site');
    console.log('BASELINE: both faults REPRODUCED on this page');
  } else {
    assert.equal(results.readOut, 'NO ANSWER', 'another site gets no sync data back');
    assert.equal(results.pushIn, 'REFUSED', 'another site cannot push records in');
    console.log('PASS: other sites get nothing back and cannot push records in; My tools\' own sync still works');
  }
})().catch(e => { console.error(e); process.exit(1); });
