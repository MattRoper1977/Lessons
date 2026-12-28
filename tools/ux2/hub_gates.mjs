#!/usr/bin/env node
/* UX2 A4 — the Lessons hub and subject-page gates, driven in Chromium.
 *
 * Serves this repository under /Lessons/ and a Site checkout at / on one
 * origin (the same mount the cross-estate job uses), then proves, in order:
 *
 *   reachability  record count == distinct record hrefs rendered across every
 *                 subject page at every pathway segment, with every "Show n
 *                 more" expanded (the hub itself only links subjects)
 *   targets       every visible interactive element is ≥44×44 at 390px, on the
 *                 hub (browse + results), on each subject page collapsed and
 *                 expanded, with the menu open and with the Pack sheet open
 *   focus         after load, after a pathway switch and after the sheet
 *                 opens/closes, document.activeElement is a named control;
 *                 nothing inside a hidden accordion panel is tabbable
 *   chips         every format chip's advertised set == the rendered rows after
 *                 the click, through the real filter chain over HTTP
 *   hrefs         every rendered href resolves on the mount (200); every href
 *                 of the pre-UX2 hub is still rendered somewhere, except the
 *                 ones listed as RETIRED with a reason in
 *                 tools/ux2/fixtures/retired-hrefs.json
 *   egress        0 requests to madebymatt-play.uk, 0 third-party, 0 ko-fi
 *   copy          every Appendix A string is on the page it belongs to; no
 *                 typed digit-string in the static HTML text outside Appendix A
 *   motion        under prefers-reduced-motion nothing is left invisible and no
 *                 element carries a running transition
 *   contrast      computed-style contrast ≥4.5:1 on text, cream and dark themes
 *   moved         a saved or recent lesson follows its page after a rename,
 *                 and the reader's stored lists are never dropped or rewritten
 *   print         the print medium shows every accordion panel and no controls
 *
 * Red proofs (--red-proof): (1) a family hidden by an injected style → the
 * reachability count drops → FAIL; (2) a format chip removed from the DOM →
 * the chip gate → FAIL. Both must go red or the run is MEASUREMENT INVALID.
 *
 *   node tools/ux2/hub_gates.mjs --site <site checkout> [--out <dir>] [--red-proof]
 */
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const require = createRequire(import.meta.url);
const pw = (() => { for (const p of ['playwright', '/opt/node22/lib/node_modules/playwright/index.js']) { try { return require(p); } catch (_) {} } console.error('[FAIL] playwright not found'); process.exit(2); })();
const { chromium } = pw;

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const argv = process.argv.slice(2);
const val = n => { const i = argv.indexOf(n); return i > -1 ? argv[i + 1] : null; };
const SITE = val('--site');
const OUT = val('--out') || path.join(ROOT, 'audit-output', 'ux2-hub');
const RED = argv.includes('--red-proof');
if (!SITE || !fs.existsSync(path.join(SITE, 'assets'))) { console.error('usage: --site <site checkout with assets/>'); process.exit(2); }
fs.mkdirSync(OUT, { recursive: true });

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.pdf': 'application/pdf', '.pptx': 'application/octet-stream', '.docx': 'application/octet-stream' };
const server = http.createServer((req, res) => {
  let u = decodeURIComponent(req.url.split('?')[0]);
  let f = u.startsWith('/Lessons/') ? path.join(ROOT, u.slice(9)) : path.join(SITE, u.replace(/^\//, ''));
  // K's stamped page loads these existing publication-owned root assets.
  const publicationAssets = new Set(['shared-navigation.css','shared-navigation.js','shared-footer.css','education-palette.css']);
  if (!fs.existsSync(f) && u.startsWith('/assets/') && publicationAssets.has(u.slice(8))) f=path.join(SITE,'domain-split',u.slice(8));
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); res.end('nf'); return; }
  if (req.method === 'HEAD') { res.writeHead(200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream' }); res.end(); return; }
  res.writeHead(200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream' }); res.end(fs.readFileSync(f));
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const origin = 'http://127.0.0.1:' + server.address().port;

const results = [];
const check = (limb, ok, detail) => { results.push({ limb, ok, detail }); console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${String(limb).padEnd(48)} ${detail}`); return ok; };
const catalogueRows = JSON.parse(fs.readFileSync(path.join(ROOT, 'resources.json'), 'utf8'));
const shelves = ['science-shelf.json','humanities-shelf.json'].flatMap(name => JSON.parse(fs.readFileSync(path.join(ROOT,'assets/catalogue',name),'utf8')).lessons);
const knownPaths = new Set(catalogueRows.map(r => r.file || r.url));
const rows = [...catalogueRows, ...shelves.filter(r=>!knownPaths.has(r.path)).map(r=>({file:r.path}))];
const appendix = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/ux2/fixtures/appendix-a-lessons.json'), 'utf8'));
const retired = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/ux2/fixtures/retired-hrefs.json'), 'utf8'));
// Ruling 21 Dec 2026 (d): the pre-UX2 hrefs are kept only as SHA-256 digests of their normalised form.
const before = fs.readFileSync(path.join(ROOT, 'tools/ux2/fixtures/hub-hrefs-before-ux2.sha256.txt'), 'utf8').split('\n').map(s => s.trim()).filter(s => s && !s.startsWith('#'));

const browser = await chromium.launch();
async function newPage(opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, ...opts });
  const page = await ctx.newPage();
  const log = { errors: [], requests: [], failed: [] };
  page.on('pageerror', e => log.errors.push(String(e)));
  page.on('console', m => { if (m.type() === 'error') log.errors.push('console: ' + m.text()); });
  page.on('request', r => log.requests.push(r.url()));
  page.on('response', r => { if (r.status() >= 400 && r.url().startsWith(origin)) log.failed.push(r.status() + ' ' + r.url()); });
  page._log = log; page._ctx = ctx;
  return page;
}
const smallTargets = () => [...document.querySelectorAll('a[href],button,input,select,[role=button],[role=tab],[tabindex]:not([tabindex="-1"])')].filter(e => { const b = e.getBoundingClientRect(); const cs = getComputedStyle(e); return b.width > 0 && b.height > 0 && cs.visibility !== 'hidden' && (b.width < 44 || b.height < 44); }).map(e => `${(e.id || e.className || e.tagName)}:${(e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 24)} ${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`);
const namedActive = () => { const a = document.activeElement; if (!a || a === document.body) return ''; const name = a.getAttribute('aria-label') || a.textContent.trim() || a.getAttribute('placeholder') || a.id; return name ? `${a.tagName.toLowerCase()}#${a.id || ''}:${name.slice(0, 30)}` : ''; };

/* ---------- 1. hub ---------- */
const hub = await newPage();
await hub.goto(`${origin}/Lessons/`, { waitUntil: 'load' });
await hub.waitForFunction(() => /resources/.test(document.querySelector('#count')?.textContent || ''), null, { timeout: 15000 });
const hubSubjects = await hub.$$eval('.scard .browse', as => as.map(a => a.getAttribute('href')));
check('hub renders subject cards', hubSubjects.length >= 4, `${hubSubjects.length} cards`);
check('hub focus after load is a named control', !!(await hub.evaluate(namedActive)), await hub.evaluate(namedActive));
check('hub targets ≥44px (browse)', (await hub.evaluate(smallTargets)).length === 0, JSON.stringify((await hub.evaluate(smallTargets)).slice(0, 5)));
await hub.locator('#menu').click();
check('hub targets ≥44px (menu open)', (await hub.evaluate(smallTargets)).length === 0, JSON.stringify((await hub.evaluate(smallTargets)).slice(0, 5)));
await hub.keyboard.press('Escape');
// Appendix A copy on the hub
const hubText = await hub.evaluate(() => document.body.textContent.replace(/\s+/g, ' '));
for (const s of appendix.hub) check(`hub copy: ${s.slice(0, 40)}`, hubText.includes(s), s.length > 40 ? s.slice(0, 40) + '…' : '');
// count line derived: it must equal the record count
check('hub count line derives from the record', (await hub.locator('#count').innerText()).startsWith(`${rows.length} resources`), await hub.locator('#count').innerText());
// flat results via search: the browser gate's contract
await hub.locator('#search').fill('rock'); await hub.waitForTimeout(200);
check('hub search announces results', /^Showing \d+ matching resources\./.test(await hub.locator('#status').innerText()), await hub.locator('#status').innerText());
check('hub targets ≥44px (results)', (await hub.evaluate(smallTargets)).length === 0, JSON.stringify((await hub.evaluate(smallTargets)).slice(0, 5)));
await hub.locator('[data-clear-filters]').click();
check('hub clear filters resets search', (await hub.locator('#search').inputValue()) === '', '');
const hubHrefs = await hub.$$eval('a[href]', as => as.map(a => a.getAttribute('href')));
await hub.screenshot({ path: path.join(OUT, 'hub-390.png'), fullPage: true });
const hubLog = hub._log;

/* ---------- 2. subject pages: reachability, targets, focus, chips, sheet ---------- */
const seen = new Set();
const allHrefs = new Set(hubHrefs);
let anyPackSheet = false;
let planningLinksSeen = 0, planningKeysSeen = 0;
const subjectSlugs = hubSubjects.map(h => new URL(h, `${origin}/Lessons/`).searchParams.get('subject'));
async function collectPage(page) {
  // expand every "Show n more" then read every record path in every open panel
  for (let i = 0; i < 50; i++) { const more = page.locator('button[data-more]').first(); if (!(await more.count())) break; await more.click(); }
  const paths = await page.$$eval('[data-resource-path]', els => els.map(e => e.getAttribute('data-resource-path')));
  paths.forEach(p => seen.add(p));
  (await page.$$eval('a[href]', as => as.map(a => a.getAttribute('href')))).forEach(h => allHrefs.add(h));
}
for (const slug of subjectSlugs) {
  const page = await newPage();
  await page.goto(`${origin}/Lessons/subject.html?subject=${encodeURIComponent(slug)}`, { waitUntil: 'load' });
  await page.waitForFunction(() => /lessons/.test(document.querySelector('#summary')?.textContent || ''), null, { timeout: 15000 });
  const tabs = await page.$$eval('#seg [role=tab]', ts => ts.map(t => t.dataset.pathway));
  check(`${slug}: focus after load`, !!(await page.evaluate(namedActive)), await page.evaluate(namedActive));
  check(`${slug}: targets ≥44px (collapsed)`, (await page.evaluate(smallTargets)).length === 0, JSON.stringify((await page.evaluate(smallTargets)).slice(0, 4)));
  // hidden panels are not tabbable
  const hiddenTabbable = await page.evaluate(() => [...document.querySelectorAll('.acc-body[hidden] a,.acc-body[hidden] button')].filter(e => e.tabIndex >= 0).length);
  check(`${slug}: hidden rows not tabbable`, hiddenTabbable === 0, `${hiddenTabbable}`);
  for (const t of (tabs.length ? tabs : [null])) {
    if (t) { await page.locator(`#seg [role=tab][data-pathway="${t}"]`).click(); await page.waitForTimeout(80); check(`${slug}/${t}: focus after pathway switch`, (await page.evaluate(namedActive)).startsWith('button#tab-'), await page.evaluate(namedActive)); }
    // open every accordion row so every lesson is rendered, then collect
    for (let i = 0; i < 200; i++) { const tg = page.locator('button[data-toggle][aria-expanded="false"]:visible').first(); if (!(await tg.count())) break; await tg.click(); }
    await collectPage(page);
    check(`${slug}/${t || 'all'}: targets ≥44px (expanded)`, (await page.evaluate(smallTargets)).length === 0, JSON.stringify((await page.evaluate(smallTargets)).slice(0, 4)));
    // B4 planning: a row offers "Planning and evidence" exactly when one of the
    // lessons it holds sits at a key in data/planning-keys.json for this subject
    // card and pathway. Both sides are read from the page - the rendered rows
    // mapped back through the record, and the file the page itself loaded - so a
    // link that claims evidence for a lesson the row does not hold is caught,
    // and so is a row that holds one and stays silent.
    const planning = await page.evaluate(() => {
      const H = window.MBM_HUB;
      const slug = H.slugForQuery(new URLSearchParams(location.search).get('subject'));
      const tab = document.querySelector('#seg [role=tab][aria-selected="true"]');
      const pw = tab ? tab.dataset.pathway : 'ALL';
      const keys = (H.state.planning && H.state.planning.keys) || [];
      const byPath = new Map(H.state.rows.map(r => [r._path, r]));
      const at = r => (r.halfTerm || '') + '\u0000' + (r.unit || '');
      const rendered = [], owed = [];
      for (const section of document.querySelectorAll('section.acc')) {
        const held = new Set([...section.querySelectorAll('[data-resource-path]')]
          .map(e => byPath.get(e.getAttribute('data-resource-path'))).filter(Boolean).map(at));
        const hit = keys.find(k => k.subject === slug && k.pathway === pw && held.has(at(k)));
        const link = section.querySelector('.planning a');
        const id = section.getAttribute('data-group');
        if (link) rendered.push({ id, href: link.getAttribute('href'), justified: !!hit, expected: hit ? hit.href : null });
        else if (hit) owed.push({ id, href: hit.href });
      }
      return { keys: keys.length, rendered, owed };
    });
    const wrong = planning.rendered.filter(r => !r.justified || r.href !== r.expected);
    check(`${slug}/${t || 'all'}: every planning link is one the record owes`, wrong.length === 0, JSON.stringify(wrong.slice(0, 3)));
    check(`${slug}/${t || 'all'}: no row owed a planning link is silent`, planning.owed.length === 0, JSON.stringify(planning.owed.slice(0, 3)));
    planningLinksSeen += planning.rendered.length;
    planningKeysSeen = planning.keys;
    // chip gate: each format chip's rendered count equals the set the filter chain returns
    const chips = await page.$$eval('#fchips button', bs => bs.map(b => b.dataset.format));
    for (const f of chips) {
      await page.locator(`#fchips button[data-format="${f}"]`).click(); await page.waitForTimeout(60);
      for (let i = 0; i < 200; i++) { const tg = page.locator('button[data-toggle][aria-expanded="false"]:visible').first(); if (!(await tg.count())) break; await tg.click(); }
      for (let i = 0; i < 50; i++) { const more = page.locator('button[data-more]').first(); if (!(await more.count())) break; await more.click(); }
      const rendered = await page.$$eval('.lrow', els => els.map(e => e.dataset.resourcePath));
      const expected = await page.evaluate(({ fmt, pathway }) => { const H = window.MBM_HUB; const pool = H.state.rows.filter(r => r._card === new URLSearchParams(location.search).get('subject') || H.slugForQuery(new URLSearchParams(location.search).get('subject')) === r._card); const pw = pathway; let rows = pw === 'ALL' ? pool.filter(r => !r._tier) : pool.filter(r => r._tier === pw); if (fmt) rows = rows.filter(r => r._fmt === fmt || (r.files || []).some(x => (x.type === 'pdf' ? 'pdf' : 'packs') === fmt)); return rows.map(r => r._path); }, { fmt: f, pathway: t || 'ALL' });
      check(`${slug}/${t || 'all'}: chip "${f || 'all'}" rendered == filter chain`, rendered.length === expected.length && rendered.every(p => expected.includes(p)), `${rendered.length}/${expected.length}`);
      rendered.forEach(p => seen.add(p));
    }
    await page.locator('#fchips button[data-format=""]').click().catch(() => {});
  }
  // the pack sheet, when a Pack chip exists on this page: the first view shows
  // one pathway with today's half-term open, so look through every pathway with
  // every accordion row and "Show n more" expanded before concluding there is none
  // (UX2 D3: pack entries can sit in any half-term of any pathway).
  // uh add.1: the first VISIBLE Pack chip; a chip inside a collapsed section counts as none, so the sections get expanded.
  let packChip = page.locator('button[data-pack]:visible').first();
  if (!(await packChip.count())) {
    const tabs = await page.$$eval('#seg [role="tab"]', ts => ts.map(t => t.dataset.pathway));
    for (const pathway of tabs) {
      await page.locator(`#seg [role="tab"][data-pathway="${pathway}"]`).click(); await page.waitForTimeout(80);
      for (let i = 0; i < 300; i++) { const t = page.locator('button[data-toggle][aria-expanded="false"]:visible').first(); if (!(await t.count())) break; await t.click(); }
      for (let i = 0; i < 300; i++) { const m = page.locator('button[data-more]').first(); if (!(await m.count())) break; await m.click(); }
      packChip = page.locator('button[data-pack]:visible').first();
      if (await packChip.count()) break;
    }
  }
  if (await packChip.count()) {
    anyPackSheet = true;
    await packChip.scrollIntoViewIfNeeded(); await packChip.click(); await page.waitForTimeout(100);
    check(`${slug}: sheet open → focus on close control`, (await page.evaluate(namedActive)).includes('Close'), await page.evaluate(namedActive));
    check(`${slug}: targets ≥44px (sheet open)`, (await page.evaluate(() => [...document.querySelectorAll('#pack-sheet a[href],#pack-sheet button')].filter(e => { const b = e.getBoundingClientRect(); return b.width < 44 || b.height < 44; }).length)) === 0, '');
    const packLinks = await page.$$eval('#pack-sheet a[href]', as => as.length);
    check(`${slug}: sheet lists ≥1 file`, packLinks >= 1, `${packLinks}`);
    await page.keyboard.press('Escape'); await page.waitForTimeout(100);
    check(`${slug}: sheet close → focus returns to opener`, (await page.evaluate(namedActive)).startsWith('button#:Pack') || (await page.evaluate(() => document.activeElement?.dataset?.pack != null)), await page.evaluate(namedActive));
  }
  await page.screenshot({ path: path.join(OUT, `subject-${slug}-390.png`), fullPage: true });
  hubLog.requests.push(...page._log.requests); hubLog.errors.push(...page._log.errors); hubLog.failed.push(...page._log.failed);
  await page._ctx.close();
}
// reachability: every record path rendered at least once across subject pages
const recordPaths = rows.map(r => r.file || r.url || '');
const missing = recordPaths.filter(p => !seen.has(p));
check('reachability: record count == distinct rendered entries', missing.length === 0 && seen.size >= recordPaths.length, `${seen.size} rendered / ${recordPaths.length} records${missing.length ? '; missing ' + JSON.stringify(missing.slice(0, 5)) : ''}`);
check('reachability: subject map covers every entry exactly once', await hub.evaluate(() => { const H = window.MBM_HUB; const cards = H.cardsFromRows(H.state.rows); return cards.reduce((n, c) => n + c.rows.length, 0) === H.state.rows.length && new Set(H.state.rows.map(r => r._card)).size === cards.length; }), '');
check('a pack sheet was exercised (non-vacuous)', anyPackSheet || !rows.some(r => r.kind === 'pack'), anyPackSheet ? 'sheet opened' : 'no pack entries in the record yet');

/* ---------- 3. hrefs: resolve + census ---------- */
const skip = h => /^(#|mailto:|https?:\/\/)/.test(h) || h.startsWith('/');
const toCheck = [...allHrefs].filter(h => !skip(h));
let unresolved = [];
for (const h of toCheck) {
  const u = new URL(h, `${origin}/Lessons/`);
  const ok = await fetch(u.href, { method: 'HEAD' }).then(r => r.ok).catch(() => false);
  if (!ok) unresolved.push(h);
}
check('every rendered href resolves on the mount', unresolved.length === 0, `${toCheck.length} checked${unresolved.length ? '; unresolved ' + JSON.stringify(unresolved.slice(0, 5)) : ''}`);
const norm = h => { try { const u = new URL(h, 'http://x/Lessons/'); return u.pathname + u.search + u.hash; } catch (_) { return h; } };
const after = new Set([...allHrefs].map(norm));
// Ruling 21 Dec 2026 (d): hrefs are compared as SHA-256 digests of their normalised form; a retired href whose
// path held a listed name is itself listed only as that digest.
const shaOf = s => 'sha256:' + createHash('sha256').update(s, 'utf8').digest('hex');
const afterDigests = new Set([...after].map(shaOf));
const retiredSet = new Set(retired.retired.map(r => r.href.startsWith('sha256:') ? r.href : shaOf(norm(r.href))));
const lost = before.filter(d => !afterDigests.has(d) && !retiredSet.has(d));
check('old-href census: 0 lost (retired ones listed with reasons)', lost.length === 0, `${before.length} before, ${after.size} after, ${retired.retired.length} retired${lost.length ? '; lost ' + JSON.stringify(lost.slice(0, 6)) : ''}`);
const retiredStillPresent = retired.retired.filter(r => afterDigests.has(r.href.startsWith('sha256:') ? r.href : shaOf(norm(r.href))));
check('retired list is not stale', retiredStillPresent.length === 0, retiredStillPresent.map(r => r.href).join(', '));

/* ---------- 4. egress ---------- */
const play = hubLog.requests.filter(u => /madebymatt-play\.uk/.test(u));
const third = hubLog.requests.filter(u => !u.startsWith(origin));
const kofi = [...allHrefs].filter(h => /ko-?fi/i.test(h));
check('0 requests to Play', play.length === 0, play.slice(0, 3).join(' '));
check('0 third-party requests', third.length === 0, third.slice(0, 3).join(' '));
check('0 Ko-fi hrefs', kofi.length === 0, kofi.join(' '));
check('0 page/console errors', hubLog.errors.length === 0, hubLog.errors.slice(0, 3).join(' | '));
check('0 failed first-party requests', hubLog.failed.length === 0, hubLog.failed.slice(0, 3).join(' | '));

/* ---------- 5. typed digit-strings in static text ---------- */
for (const file of ['index.html', 'subject.html']) {
  const html = fs.readFileSync(path.join(ROOT, file), 'utf8').replace(/<script\b[\s\S]*?<\/script>/g, '').replace(/<style\b[\s\S]*?<\/style>/g, '').replace(/<[^>]+>/g, ' ');
  const allowed = new Set([...appendix.hub, ...appendix.subject]);
  const digits = html.split(/\n+/).map(s => s.trim()).filter(s => /\d/.test(s) && ![...allowed].some(a => s.includes(a)));
  check(`${file}: no typed digit-strings outside Appendix A`, digits.length === 0, JSON.stringify(digits.slice(0, 3)));
}

/* ---------- 6. reduced motion + contrast + print ---------- */
{
  const block = f => (fs.readFileSync(path.join(ROOT, f), 'utf8').match(/<style id="mbmTheme">([\s\S]*?)<\/style>/) || [])[1] || null;
  const a = block('index.html'), b = block('subject.html');
  check('the named theme block is identical on the hub and the subject page', a !== null && a === b, a === null ? 'missing' : (a === b ? 'identical' : 'differs'));
  check('the named theme block styles every engine theme except the default', ['pink', 'blue', 'light', 'dark', 'highlumen'].every(t => (a || '').includes(`[data-theme="${t}"]`)) && !(a || '').includes('[data-theme="cream"]'), '');
}

for (const theme of ['cream', 'pink', 'blue', 'light', 'dark', 'highlumen']) {
  const page = await newPage({ reducedMotion: 'reduce' });
  await page.addInitScript(t => { try { localStorage.setItem('mbm_reading_theme', t); } catch (_) {} }, theme);
  await page.goto(`${origin}/Lessons/subject.html?subject=${encodeURIComponent(subjectSlugs[0])}`, { waitUntil: 'load' });
  await page.waitForFunction(() => /lessons/.test(document.querySelector('#summary')?.textContent || ''), null, { timeout: 15000 });
  const motion = await page.evaluate(() => [...document.querySelectorAll('main *')].filter(e => { const cs = getComputedStyle(e); return parseFloat(cs.transitionDuration) > 0 || (cs.animationName && cs.animationName !== 'none'); }).length);
  check(`reduced motion (${theme}): no running transitions`, motion === 0, `${motion}`);
  const low = await page.evaluate(() => {
    const lum = ([r, g, b]) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
    const rgb = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(',').map(x => parseFloat(x)); return p[3] === 0 ? null : p.slice(0, 3); };
    const bgOf = el => { let e = el; while (e) { const c = rgb(getComputedStyle(e).backgroundColor); if (c) return c; e = e.parentElement; } return [255, 255, 255]; };
    const out = [];
    for (const el of document.querySelectorAll('main h1,main h2,main h3,main p,main a,main button,main span.chip,main .badge,main .lrow-meta,footer p,footer small')) {
      const b = el.getBoundingClientRect(); if (!b.width || !b.height) continue;
      const fg = rgb(getComputedStyle(el).color); if (!fg) continue;
      const bg = bgOf(el); const L1 = lum(fg), L2 = lum(bg); const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
      if (ratio < 4.5) out.push(`${el.tagName}.${el.className} ${ratio.toFixed(2)}`);
    }
    return out;
  });
  check(`contrast ≥4.5:1 (${theme})`, low.length === 0, JSON.stringify(low.slice(0, 5)));
  await page.emulateMedia({ media: 'print' });
  const print = await page.evaluate(() => ({ hiddenPanels: [...document.querySelectorAll('.acc-body')].filter(e => getComputedStyle(e).display === 'none').length, controls: [...document.querySelectorAll('#seg,#fchips,.go,.lesson-save,#to-top')].filter(e => getComputedStyle(e).display !== 'none').length }));
  check(`print (${theme}): every panel visible, controls hidden`, print.hiddenPanels === 0 && print.controls === 0, JSON.stringify(print));
  await page._ctx.close();
}
await hub._ctx.close();

/* ---------- 6b. B4 planning links are non-vacuous ---------- */
// A planning gate that never saw a key or never saw a link would pass on an
// empty record and on a page that renders nothing. Both sides must be present.
check('planning: the record supplies at least one key', planningKeysSeen > 0, `${planningKeysSeen} keys`);
check('planning: at least one row renders the link', planningLinksSeen > 0, `${planningLinksSeen} links`);

/* ---------- Part L: independently audited version/week relationships ---------- */
const launchAudit = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/catalogue/SCIENCE_WEEK_BINDINGS.json'), 'utf8'));
const versionPairs = launchAudit.launchVersionPairs;
async function measurePairs(page) {
  return page.evaluate(pairs => pairs.map(pair => {
    const groups = [...document.querySelectorAll('[data-lesson-identity]')];
    const group = groups.find(e => e.dataset.lessonIdentity === pair.canonicalSlotPath);
    const paths = group ? [...group.querySelectorAll('[data-resource-path]')].map(e => e.dataset.resourcePath) : [];
    return !!group && paths.includes(pair.canonicalSlotPath) && paths.includes(pair.versionPath) &&
      groups.filter(e => [...e.querySelectorAll('[data-resource-path]')].some(r => r.dataset.resourcePath === pair.versionPath)).length === 1 &&
      !!group.querySelector('.lesson-downloads') && !group.querySelector('.lesson-position')?.textContent.includes('Week not specified');
  }), versionPairs);
}
async function loadSequence(page) {
  await page.goto(`${origin}/Lessons/subject.html?subject=science&pathway=LAUNCH`);
  await page.waitForFunction(() => /lessons/.test(document.querySelector('#summary')?.textContent || ''));
}
const sequencePage = await newPage();
await loadSequence(sequencePage);
const sequence = await measurePairs(sequencePage);
check('Part L: every audited LAUNCH pair shares one lesson, a week and downloads', sequence.length > 0 && sequence.every(Boolean), `${sequence.filter(Boolean).length}/${versionPairs.length}`);
await sequencePage._ctx.close();
if (RED) {
  for (const defect of ['version', 'week']) {
    const badPage = await newPage();
    await badPage.route('**/assets/catalogue/lesson-order.json', route => {
      const data = JSON.parse(fs.readFileSync(path.join(ROOT, 'assets/catalogue/lesson-order.json'), 'utf8'));
      const pair = versionPairs[0];
      if (defect === 'version') data.entries[pair.versionPath].canonical = pair.versionPath;
      else data.entries[pair.canonicalSlotPath].weeks = [];
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(data) });
    });
    await loadSequence(badPage);
    const measured = await measurePairs(badPage);
    check(`RED PROOF: a removed ${defect} relationship is detected`, measured.some(v => !v), JSON.stringify(measured));
    await badPage._ctx.close();
  }
}

/* ---------- Part K: every real companion page and native print ---------- */
if (fs.existsSync(path.join(ROOT, 'pack.html'))) {
  const { spawn } = await import('node:child_process');
  const code = await new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [path.join(ROOT, 'tools/sw2/check_pack_page.cjs'), '--base', origin, '--output', path.join(OUT, 'pack-page')], {stdio:'inherit'});
    child.on('error', reject); child.on('exit', resolve);
  });
  check('Part K: every companion page, file, theme and print', code === 0, 'independent record-driven browser contract');
}

/* ---------- EDU-D2: mapped titles, references and discovery ---------- */
{
  const titlesPage = await newPage();
  const detail = await require('../catalogue/check_display_titles_browser.cjs').verify({page:titlesPage,origin,root:ROOT,out:path.join(OUT,'display-titles')});
  check('EDU-D2: readable titles retain references, routes and filters',true,JSON.stringify(detail));
  await titlesPage._ctx.close();
}

/* ---------- 6c. saved and recent lessons follow a page that moved ---------- */
{
  // The old addresses are read from the rename map at run time and never written here.
  const pairs = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/catalogue/M1_RENAME_MAP.json'), 'utf8')).pairs;
  const listed = Object.entries(pairs).filter(([was, now]) => knownPaths.has(now) && !knownPaths.has(was));
  const [first, last] = [listed[0], listed[listed.length - 1]];
  const still = catalogueRows.find(r => r.file && ![first[1], last[1]].includes(r.file)).file;
  const unknown = 'Not_A_Lesson/Never_Listed.html';
  const stored = { saved: [first[0], unknown, last[0], last[1], still], recent: [last[0], last[1], first[0]] };
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const open = async (seed, before) => {
    const page = await newPage();
    await page.addInitScript(lists => { for (const k of ['saved', 'recent']) if (!sessionStorage.getItem('seeded.' + k)) { localStorage.setItem(`mbm.lesson.${k}.v1`, JSON.stringify(lists[k])); sessionStorage.setItem('seeded.' + k, '1'); } }, seed);
    if (before) await before(page);
    await page.goto(`${origin}/Lessons/`, { waitUntil: 'load' });
    await page.waitForFunction(() => /resources/.test(document.querySelector('#count')?.textContent || ''), null, { timeout: 15000 });
    page.lists = () => page.evaluate(() => ({ saved: window.MBM_HUB.state.saved, recent: window.MBM_HUB.state.recent, count: window.MBM_HUB.savedCount(), stored: ['saved', 'recent'].map(k => JSON.parse(localStorage.getItem(`mbm.lesson.${k}.v1`))) }));
    page.asked = () => page._log.requests.some(u => u.includes('/moved-lessons.json'));
    return page;
  };
  let derived = ''; try { derived = require('node:child_process').execFileSync('python3', ['-B', path.join(ROOT, 'tools/catalogue/build_moved_lessons.py'), '--check'], { encoding: 'utf8' }).trim(); } catch (e) { derived = String(e.stderr || e).trim().slice(-160); }
  check('moved lessons: the list equals the rename map', derived.startsWith('[PASS]'), derived);
  let page = await open(stored), got = await page.lists();
  check('moved lessons: a saved lesson follows its page', same(got.saved, [first[1], unknown, last[1], still]), `${got.saved.length} kept of ${stored.saved.length}, in order, one copy each, unknown address kept`);
  check('moved lessons: a recent lesson follows its page', same(got.recent, [last[1], first[1]]), `${got.recent.length} of ${stored.recent.length}`);
  check('moved lessons: the stored lists are not rewritten on load', same(got.stored, [stored.saved, stored.recent]), '');
  check('moved lessons: the Saved count is right', got.count === 3, `${got.count}`);
  await page.locator('#view-saved').click(); await page.waitForTimeout(300);
  const shown = await page.$$eval('button[data-save][aria-pressed="true"]', bs => [...new Set(bs.map(b => b.dataset.save))]);
  check('moved lessons: the Saved view shows them', [first[1], last[1], still].every(f => shown.includes(f)), `${shown.length} shown`);
  await page.locator(`button[data-save=${JSON.stringify(still)}]`).first().click();
  got = await page.lists();
  check('moved lessons: the next choice keeps the rest', same(got.stored[0], [first[1], unknown, last[1]]), `${got.stored[0].length} stored`);
  check('moved lessons: 0 page errors', page._log.errors.length === 0, page._log.errors.slice(0, 2).join(' | '));
  await page._ctx.close();
  page = await open(stored, p => p.route('**/moved-lessons.json', r => r.abort())); got = await page.lists();
  check('moved lessons: no list, nothing changes', page.asked() && same([got.saved, got.recent], [stored.saved, stored.recent]) && same(got.stored, [stored.saved, stored.recent]), '');
  await page._ctx.close();
  // Leave the lookup unanswered. The hub must become usable with the original lists.
  page = await open(stored, p => p.route('**/moved-lessons.json', () => {})); got = await page.lists();
  check('moved lessons: a stalled list does not block the hub', page.asked() && got.count === 2 && same([got.saved, got.recent], [stored.saved, stored.recent]) && same(got.stored, [stored.saved, stored.recent]), '');
  await page._ctx.close();
  page = await open(stored, p => p.addInitScript(() => Object.defineProperty(window.crypto, 'subtle', { value: undefined }))); got = await page.lists();
  check('moved lessons: no digest service, nothing changes', same([got.saved, got.recent], [stored.saved, stored.recent]) && same(got.stored, [stored.saved, stored.recent]), '');
  await page._ctx.close();
  const other = [...knownPaths].filter(f => f && f !== still && f !== first[1]).slice(0, 499);
  const many = [still, ...other, first[0], unknown];
  page = await open({ saved: many, recent: [] }); got = await page.lists();
  check('moved lessons: stars past 500 are read without writing', got.count === 501 && same(got.saved, [still, ...other, first[1], unknown]) && same(got.stored, [many, []]), `${got.saved.length} kept`);
  await page.locator('#view-saved').click();
  await page.locator(`button[data-save=${JSON.stringify(still)}]`).first().click();
  got = await page.lists();
  check('moved lessons: removing a star keeps every other path', same(got.stored, [[...other, first[1], unknown], []]), `${got.stored[0].length} stored`);
  await page._ctx.close();
  page = await open({ saved: [still], recent: [still] });
  check('moved lessons: the list is not fetched when it is not needed', !page.asked(), '');
  await page._ctx.close();
}

/* ---------- 7. red proofs ---------- */
if (RED) {
  const page = await newPage();
  await page.addInitScript(() => { document.addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = '.acc:first-of-type{display:none!important}'; document.head.appendChild(s); }); });
  await page.goto(`${origin}/Lessons/subject.html?subject=${encodeURIComponent(subjectSlugs[0])}`, { waitUntil: 'load' });
  await page.waitForFunction(() => /lessons/.test(document.querySelector('#summary')?.textContent || ''), null, { timeout: 15000 });
  for (let i = 0; i < 200; i++) { const tg = page.locator('button[data-toggle][aria-expanded="false"]:visible').first(); if (!(await tg.count())) break; await tg.click(); }
  const visiblePaths = await page.$$eval('[data-resource-path]', els => els.filter(e => e.getBoundingClientRect().height > 0).map(e => e.dataset.resourcePath));
  const expectedPaths = await page.evaluate(() => { const H = window.MBM_HUB; const slug = H.slugForQuery(new URLSearchParams(location.search).get('subject')); return H.state.rows.filter(r => r._card === slug && (r._tier === H.pathwaysPresent(H.state.rows.filter(x => x._card === slug))[0])).length; });
  check('RED PROOF: a hidden family drops the reachability count', visiblePaths.length < expectedPaths, `${visiblePaths.length} < ${expectedPaths}`);
  await page.evaluate(() => { const b = document.querySelector('#fchips button[data-format]:not([data-format=""])'); if (b) b.remove(); });
  const chipsNow = await page.$$eval('#fchips button', bs => bs.length);
  const chipsExpected = await page.evaluate(() => 1 + window.MBM_HUB.formatsPresent(window.MBM_HUB.state.rows.filter(r => r._card === window.MBM_HUB.slugForQuery(new URLSearchParams(location.search).get('subject')) && r._tier === 'BUILD')).length);
  check('RED PROOF: a removed chip is caught by the chip census', chipsNow < chipsExpected, `${chipsNow} < ${chipsExpected}`);
  await page._ctx.close();
  // The planning links must follow the file, not the page. Serve one key whose
  // half-term no lesson carries: every link must vanish. A page that still
  // shows one is deciding for itself, which is the failure this proves.
  const planted = await newPage();
  await planted.route('**/data/planning-keys.json', route => route.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({ schema: 'mbm-planning-keys-v1', keys: [{ subject: 'science', pathway: 'BUILD', halfTerm: 'Autumn 9', unit: null, href: '/resources/?subject=science&pathway=BUILD', count: 1 }] }) }));
  await planted.goto(`${origin}/Lessons/subject.html?subject=${encodeURIComponent(subjectSlugs[0])}`, { waitUntil: 'load' });
  await planted.waitForFunction(() => /lessons/.test(document.querySelector('#summary')?.textContent || ''), null, { timeout: 15000 });
  for (let i = 0; i < 200; i++) { const tg = planted.locator('button[data-toggle][aria-expanded="false"]').first(); if (!(await tg.count())) break; await tg.click(); }
  const plantedLinks = await planted.$$eval('.planning a', as => as.length);
  check('RED PROOF: a key at a half-term no lesson holds renders no planning link', plantedLinks === 0, `${plantedLinks} links`);
  await planted._ctx.close();
}

await browser.close(); server.close();
const failed = results.filter(r => !r.ok);
fs.writeFileSync(path.join(OUT, 'hub-gates.json'), JSON.stringify({ origin, results, seen: seen.size, records: recordPaths.length }, null, 1));
console.log(`\n${failed.length ? '[FAIL]' : '[PASS]'} UX2 hub gates: ${results.length - failed.length}/${results.length} limbs`);
process.exit(failed.length ? 1 : 0);
