// Two checks on what the sync journal and the dark theme added.
// 1. The sync journal must not carry a typed pupil label off the device. The backup's own tally rows are redacted
//    on export; the journal's copy of the same row has to be redacted too. The device's own record keeps the note.
// 2. The next-lesson box must be readable in the dark theme (its background has to follow the theme).
// Fictional data only: the label used here is a made-up word.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(g).slice(0, 300) + (ok ? '' : ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await b.newPage({ viewport: { width: 1366, height: 768 } }); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:28:00') });
  await p.goto('file://' + TARGET);
  await p.evaluate(() => { localStorage.setItem('mbm_page_tour_done_v1', '1'); localStorage.setItem('mbm_pupil_key_v1', JSON.stringify({ 2: 'Zorblat' })); });
  await p.reload(); await p.waitForTimeout(800);
  const r = await p.evaluate(async () => {
    const LABEL = 'Zorblat', NOTE = LABEL + ' explained the method to a partner';
    const pre = !redactPublic(NOTE).includes(LABEL);                       // the page's own redaction knows the label
    const key = '6|Monday|1|2';
    const map = JSON.parse(localStorage.getItem('mbm_exit_tally_v1') || '{}');
    map[key] = { state: 'got', note: NOTE, ts: new Date().toISOString(), updatedAt: new Date().toISOString() };
    localStorage.setItem('mbm_exit_tally_v1', JSON.stringify(map));          // the journal records this change
    await new Promise(r => setTimeout(r, 60));                              // the journal waits for the save to settle
    const journal = JSON.parse(localStorage.getItem('mbm_sync_journal_v1') || '[]');
    const inJournal = journal.some(e => e && e.key === key && e.value && e.value.note === NOTE);
    const text = await window.__mbmApkBridge.exportLiveJson();
    const out = JSON.parse(text);
    const sent = (out.syncJournal || []).filter(e => e && e.key === key);
    const kept = (JSON.parse(localStorage.getItem('mbm_exit_tally_v1') || '{}')[key] || {}).note === NOTE;
    return { pre, inJournal, encrypted: out.schema === 'mbm_encrypted_envelope_v1', labelInExport: text.includes(LABEL), sentCount: sent.length > 0,
             sentNoteKept: sent.every(e => typeof e.value.note === 'string' && e.value.note.length > 0 && !e.value.note.includes(LABEL)), state: sent.every(e => e.value.state === 'got' && !!e.value.uid), kept };
  });
  check('the page redacts the made-up label, and the journal on the device holds the typed note', [r.pre, r.inJournal, r.encrypted], [true, true, false]);
  check('the exported file does not contain the label anywhere', r.labelInExport, false);
  check('the journal entry still travels, with its result, its id and a redacted note', [r.sentCount, r.state, r.sentNoteKept], [true, true, true]);
  check('the note on this device is unchanged', r.kept, true);
  // dark theme: contrast of the next-lesson title against its box
  const c = await p.evaluate(() => {
    document.documentElement.setAttribute('data-theme', 'dark');
    const lum = s => { const m = s.match(/[\d.]+/g).map(Number); const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(m[0]) + 0.7152 * f(m[1]) + 0.0722 * f(m[2]); };
    const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
    const strip = document.getElementById('aaaNextUpStrip'); const bg = getComputedStyle(strip).backgroundColor;
    const out = ['aaaNextUpTitle', 'aaaNextUpRegText'].map(id => { const el = document.getElementById(id); return el ? Math.round(ratio(getComputedStyle(el).color, bg) * 10) / 10 : null; });
    document.documentElement.removeAttribute('data-theme');
    const light = getComputedStyle(strip).backgroundColor;
    return { out, light };
  });
  console.log('   dark theme contrast (title, register line): ' + JSON.stringify(c.out));
  check('dark theme: next-lesson title and register line are at least 4.5:1 on their box', c.out.map(v => v === null || v >= 4.5), [true, true]);
  check('light theme: the box is still white', c.light, 'rgb(255, 255, 255)');
  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
