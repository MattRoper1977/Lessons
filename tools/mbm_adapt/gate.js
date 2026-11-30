// Gate for mbm-adapt: run `node tools/mbm_adapt/gate.js [page.html]` (default: demo.html).
// Headless Chromium over file://. Non-zero exit on any failure.
const path = require('path');
const { chromium } = require('playwright');

const page_path = path.resolve(process.argv[2] || path.join(__dirname, 'demo.html'));
const url = 'file://' + page_path;
let fails = 0;
const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fails++; };

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1366, height: 768 } });
  const net = [];
  ctx.on('request', r => { if (!r.url().startsWith('file://')) net.push(r.url()); });
  // Count every storage touch before any page script runs.
  await ctx.addInitScript(() => {
    window.__touch = [];
    const t = n => window.__touch.push(n);
    for (const k of ['getItem', 'setItem', 'removeItem', 'clear', 'key']) {
      const o = Storage.prototype[k];
      Storage.prototype[k] = function () { t('storage.' + k); return o.apply(this, arguments); };
    }
    const d = Object.getOwnPropertyDescriptor(Document.prototype, 'cookie');
    Object.defineProperty(document, 'cookie', { get() { t('cookie.get'); return d.get.call(document); }, set(v) { t('cookie.set'); d.set.call(document, v); } });
    if (window.indexedDB) { const o = indexedDB.open.bind(indexedDB); indexedDB.open = function () { t('idb.open'); return o.apply(null, arguments); }; }
  });
  const errs = [];
  const p = await ctx.newPage();
  p.on('pageerror', e => errs.push(e.message));

  await p.goto(url);
  await p.waitForFunction(() => window.MBMAdapt);
  const targets = () => p.$$eval('[data-mbm-target]', els => els.map(e => e.outerHTML));
  const t0 = await targets();
  ok(t0.length >= 1, 'page has a target (' + t0.length + ')');
  const cur = () => p.$$eval('[data-mbm-step]', els => els.filter(e => e.getClientRects().length).map(e => e.id));
  const pill = () => p.$eval('#mbm-pill [data-mbm-ui=toggle]', b => b.textContent);
  const ui = async n => { if (await p.$eval('#mbm-panel', x => x.hidden)) await p.click('#mbm-pill [data-mbm-ui=toggle]'); await p.click(`#mbm-panel [data-mbm-ui="${n}"]`); };

  // --- Full: every step reachable in order
  const seen = [];
  for (let i = 0; i < 12; i++) { seen.push((await cur())[0]); await p.click('#next'); }
  const allIds = await p.$$eval('[data-mbm-step]', els => els.map(e => e.id));
  ok([...new Set(seen)].join() === allIds.join(), 'Full: walks every step');

  // --- Tight from the start, forward then back
  await p.goto(url); await p.waitForFunction(() => window.MBMAdapt);
  await ui('level-tight');
  const keepT = await p.$$eval('[data-mbm-step]', els => els.filter(e => e.hasAttribute('data-mbm-keep') || e.getAttribute('data-mbm-trim') !== 'tight').map(e => e.id));
  const fw = [];
  for (let i = 0; i < 10; i++) { const c = (await cur())[0]; if (fw[fw.length - 1] !== c) fw.push(c); await p.click('#next'); }
  ok(fw.join() === keepT.join(), 'Tight forward visits only kept steps: ' + fw.join(' > '));
  const bw = [];
  for (let i = 0; i < 10; i++) { const c = (await cur())[0]; if (bw[bw.length - 1] !== c) bw.push(c); await p.click('#prev'); }
  ok(bw.join() === keepT.slice().reverse().join(), 'Tight backward skips trimmed steps too');
  ok(/Step 1 of \d+/.test(await pill()), 'pill shows kept-step progress: ' + await pill());

  // --- Rescue keeps the spine
  await ui('level-rescue');
  const keepR = await p.$$eval('[data-mbm-step]', els => els.filter(e => e.hasAttribute('data-mbm-keep') || !e.getAttribute('data-mbm-trim')).map(e => e.id));
  const rw = [];
  for (let i = 0; i < 10; i++) { const c = (await cur())[0]; if (rw[rw.length - 1] !== c) rw.push(c); await p.click('#next'); }
  ok(rw.join() === keepR.join(), 'Rescue visits the spine only: ' + rw.join(' > '));
  const spine = await p.$$eval('[data-mbm-keep]', els => els.map(e => e.id));
  ok(spine.every(id => rw.includes(id)), 'no data-mbm-keep step is ever trimmed');
  // also via keyboard (page owns the keys)
  await p.goto(url); await p.waitForFunction(() => window.MBMAdapt);
  await ui('level-tight');
  await p.keyboard.press('ArrowRight');
  ok(!(await p.$$eval('[data-mbm-trimmed]', els => els.filter(e => e.getClientRects().length).length)), 'arrow key never lands on a trimmed step');

  // a direct jump (stage pill) to a trimmed step is honoured, not bounced
  await p.waitForTimeout(1600);
  await p.evaluate(() => { document.querySelectorAll('section.screen').forEach(s => s.classList.toggle('on', s.id === 's-bench')); });
  await p.waitForTimeout(100);
  ok((await cur())[0] === 's-bench', 'direct jump to a trimmed step is honoured');

  // --- help levels and fade toggles: scaffolding only
  await p.goto(url); await p.waitForFunction(() => window.MBMAdapt);
  for (let i = 0; i < 3; i++) await p.click('#next'); // Live Check
  const vis = sel => p.$$eval(sel, els => els.filter(e => e.getClientRects().length).length);
  ok(await vis('[data-mbm-scaffold="full"]') >= 1, 'Full help shows full scaffold');
  ok(await vis('[data-mbm-scaffold="stems"]') === 0 && await vis('[data-mbm-scaffold="worked"]') === 0, 'stems and worked row start closed');
  await ui('toggle-stems');
  ok(await vis('[data-mbm-scaffold="stems"]') >= 1, '+ Stems opens stems');
  await ui('toggle-stems');
  ok(await vis('[data-mbm-scaffold="stems"]') === 0, '+ Stems fades them out again');
  await ui('toggle-route'); ok(await vis('[data-mbm-scaffold="route"]') >= 1, '+ Oral / Diagram route opens');
  await ui('help-try');
  ok(await vis('[data-mbm-scaffold="full"]') === 0 && await vis('[data-mbm-scaffold="hint"]') === 0, 'Try first hides full and hint');
  ok(await p.$eval('#s-live details[data-mbm-spec]', d => !d.open), 'Try first closes the bench spec');

  // --- bench spec opens itself at Hint after its delay
  await p.$eval('#s-live details[data-mbm-spec]', d => d.setAttribute('data-mbm-spec-after', '0.3'));
  await ui('help-hint');
  ok(await p.$eval('#s-live details[data-mbm-spec]', d => !d.open), 'Hint: spec still closed at first');
  await p.waitForTimeout(600);
  ok(await p.$eval('#s-live details[data-mbm-spec]', d => d.open), 'Hint: spec opens on its own after the delay');
  ok(await p.$eval('#s-live [data-mbm-spec-row]', r => r.classList.contains('mbm-glow')), 'spec row glows when it opens');

  // --- tagged distractors
  const shownRep = () => p.$$eval('#s-live [data-mbm-repair]', els => els.filter(e => !e.hidden).map(e => e.getAttribute('data-mbm-repair')));
  ok((await shownRep()).length === 0, 'repairs hidden at start');
  await p.click('#s-live [data-trap="kept-anomaly"]');
  ok((await shownRep()).join() === 'kept-anomaly', 'trap pick opens only its own repair');
  const colours = await p.$$eval('#s-live [data-mbm-opt]', els => els.map(e => getComputedStyle(e).backgroundColor));
  ok(new Set(colours).size === 1, 'no option is coloured right or wrong');
  await p.click('#s-live [data-mbm-repair="kept-anomaly"] [data-mbm-again]');
  ok((await shownRep()).length === 0, 'Try again closes the repair, same question');
  await p.click('#s-live [data-trap="divide-wrong"]');
  ok((await shownRep()).join() === 'divide-wrong', 'second trap opens its own repair');
  await p.click('#s-live [data-correct]');
  ok((await shownRep()).length === 0 && await p.$eval('#s-live [data-mbm-clear]', e => !e.hidden), 'right pick shows Banked, no repair');
  ok(JSON.stringify(await p.evaluate(() => MBMAdapt.state().missed)) === '["mean-anomaly"]', 'memory holds the check tag only');

  // --- fade all, badges, re-model drawer
  await ui('toggle-worked'); await ui('toggle-stems');
  ok(/on: .*Worked.*Stems/.test(await pill()), 'collapsed pill names live toggles: ' + await pill());
  await ui('fade-all');
  ok(await vis('[data-mbm-scaffold="worked"],[data-mbm-scaffold="stems"],[data-mbm-scaffold="route"]') === 0 && !/on:/.test(await pill()), 'Fade all → I closes every toggle');
  ok(await p.$eval('#s-live [data-mbm-remodel]', e => e.hidden), 're-model drawer starts closed');
  await p.click('#s-live [data-trap="kept-anomaly"]');
  await p.keyboard.press('Alt+h');
  ok(await p.$eval('#s-live [data-mbm-remodel]', e => !e.hidden), 'Alt+H opens the 90s re-model drawer');
  await p.waitForTimeout(1300);
  const w = await p.$eval('#s-live .mbm-pace>i', e => parseFloat(e.style.width));
  ok(w > 0 && w < 5, 'silent pacing bar is moving (' + w + '%)');
  ok(!/\d/.test(await p.$eval('#s-live .mbm-pace', e => e.textContent)), 'pacing bar shows no numbers');
  await p.click('#s-live [data-mbm-repoll]');
  ok(await p.$eval('#s-live [data-mbm-remodel]', e => e.hidden) && (await shownRep()).length === 0, 'Close and re-poll shuts the drawer and resets the same question');
  await p.keyboard.press('Alt+t');
  ok(await p.$eval('#mbm-panel', e => !e.hidden), 'Alt+T opens the pill');
  await p.keyboard.press('Alt+t');
  ok(await p.$eval('#mbm-panel', e => e.hidden), 'Alt+T closes it again');

  // --- target never changed
  await ui('level-rescue'); await ui('level-full'); await ui('help-full'); await ui('sharp');
  ok(JSON.stringify(await targets()) === JSON.stringify(t0), 'every target is byte-identical after all modes and picks');

  // negative control: the comparison must be able to fail
  await p.$eval('[data-mbm-target]', e => e.setAttribute('data-x', '1'));
  ok(JSON.stringify(await targets()) !== JSON.stringify(t0), 'negative control: a changed target is caught');
  await p.$eval('[data-mbm-target]', e => e.removeAttribute('data-x'));

  // --- next-lesson link and recall
  await ui('copylink');
  const link = await p.$eval('#mbm-panel [data-mbm-ui=linkbox]', i => i.value);
  ok(/#recall=mean-anomaly$/.test(link), 'Arrival link carries the tripped tag: ' + link.split('/').pop());
  await p.goto('about:blank');
  await p.goto(url + '#recall=mean-anomaly,notatag,divide-wrong,%3Cb%3E');
  await p.waitForFunction(() => window.MBMAdapt);
  const items = await p.$$eval('[data-mbm-recall-slot] [data-recall-item]', els => els.map(e => e.getAttribute('data-recall-item')));
  ok(items.join() === 'mean-anomaly,divide-wrong,spaced', 'recall fills known tags + throwback, drops unknown words: ' + items.join());
  ok(await p.$eval('[data-mbm-recall-default]', e => !e.getClientRects().length), 'usual warm-up steps aside while recall runs');
  const slotText = await p.$eval('[data-mbm-recall-slot]', e => e.textContent);
  ok(!/notatag|<b>/.test(slotText), 'nothing from the address reaches the screen');

  // --- privacy and offline
  const touches = await p.evaluate(() => window.__touch);
  ok(touches.length === 0, 'no storage or cookie touched (' + touches.join(',') + ')');
  ok(net.length === 0, 'no network requests (' + net.join(',') + ')');
  ok(errs.length === 0, 'no page errors ' + errs.join(' | '));

  // --- opt-in: a page with no contract is untouched
  const bare = await ctx.newPage();
  await bare.setContent('<html><body><p>plain</p><script>' + require('fs').readFileSync(path.join(__dirname, 'mbm-adapt.js'), 'utf8') + '</script></body></html>');
  ok(!(await bare.$('#mbm-pill')) && !(await bare.$('#mbm-adapt-style')), 'page without data-mbm markup gets no pill and no styles');

  await browser.close();
  console.log(fails ? `\n${fails} FAILED` : '\nALL PASS');
  process.exit(fails ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
