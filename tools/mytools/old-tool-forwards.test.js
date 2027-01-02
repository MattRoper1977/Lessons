// The twelve old tool pages under kits/class_tools/next/ only send you on to the current page of the same name (the pocket
// page goes to My tools). This suite proves, on the real pages:
//   forward   each one lands on its current page with whatever followed ? or # kept, and also with scripts off
//   stop      a class saved in the old tools under a name no current page reads is mentioned first, in plain words, and a
//             copy of every such record can be saved; no class or pupil name is shown
//   go on     saved records for the class in use, a class list with nothing saved, or storage that cannot be read do not stop it
//   untouched nothing saved in the browser changes, whichever way it goes
// One fictional class, one isolated origin. No network, no real files.
// Usage: node old-tool-forwards.test.js [folder that holds next/ and the current pages]
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const DIR = path.resolve(process.argv[2] || path.join(__dirname, '../../kits/class_tools'));
const origin = 'https://tools.test';
const PAGES = ['Award_tracker', 'Catch_up_Tracker', 'Class_names', 'Coverage_map', 'Lesson_extras', 'Missed_last_week', 'My_tools', 'My_tools_pocket',
  'Practical_log', 'Quick_capture', 'Requests', 'Retrieval_builder'];
const target = name => '/' + (name === 'My_tools_pocket' ? 'My_tools' : name) + '.html';
const LIST = JSON.stringify([{ id: 'default', label: 'Main class' }, { id: 'c_zebra_x1', label: 'Zebra class' }]);
const SLOT = JSON.stringify({ mbm_class_names_v1: '{"7":"Zebedee"}' });
const LIVE = { mbm_class_names_v1: '{"3":"Zora"}', mbm_pupil_profile_v1: '{"version":1}' };
// What the old tools could leave behind. `held` lists the records a copy must hold; null means: go straight on.
const CASES = {
  'an empty browser': { store: {}, held: null },
  'the current class only': { store: LIVE, held: null },
  'a class list with nothing saved under it': { store: { ...LIVE, mbm_classes_v1: LIST, mbm_active_class_v1: 'default' }, held: null },
  'a saved record for the class in use': { store: { ...LIVE, mbm_classes_v1: LIST, mbm_active_class_v1: 'c_zebra_x1', mbm_class_slot_c_zebra_x1_v1: SLOT }, held: null },
  'the same, with the class in use saved by the first build': { store: { ...LIVE, mbm_classes_v1: LIST, mbm_active_class_v1: '"c_zebra_x1"', mbm_cohort_snap_c_zebra_x1_v1: SLOT }, held: null },
  'a saved main class and no note of which is in use': { store: { ...LIVE, mbm_class_slot_default_v1: SLOT }, held: null },
  'the main class left behind': { store: { ...LIVE, mbm_classes_v1: LIST, mbm_active_class_v1: 'c_zebra_x1', mbm_class_slot_default_v1: SLOT },
    held: ['mbm_active_class_v1', 'mbm_class_slot_default_v1', 'mbm_classes_v1'] },
  'a second class left behind': { store: { ...LIVE, mbm_classes_v1: LIST, mbm_active_class_v1: 'default', mbm_class_slot_default_v1: SLOT, mbm_class_slot_c_zebra_x1_v1: SLOT },
    held: ['mbm_active_class_v1', 'mbm_class_slot_c_zebra_x1_v1', 'mbm_class_slot_default_v1', 'mbm_classes_v1'] },
  'a class left behind by the first build': { store: { ...LIVE, mbm_classes_v1: LIST, mbm_active_class_v1: '"c_zebra_x1"', mbm_cohort_snap_default_v1: SLOT },
    held: ['mbm_active_class_v1', 'mbm_classes_v1', 'mbm_cohort_snap_default_v1'] },
};

let fails = 0, passes = 0;
const check = (name, ok, got) => { if (ok) passes++; else fails++; console.log((ok ? 'PASS ' : 'FAIL ') + name + (ok ? '' : ' -> ' + String(JSON.stringify(got)).slice(0, 700))); };
const flat = s => String(s || '').replace(/\s+/g, ' ').trim();
const sorted = o => JSON.stringify(Object.entries(o).sort());

// The current pages are stood in for by an empty page, so that nothing but the old page itself can touch what is saved.
async function device(b, options = {}) {
  const ctx = await b.newContext({ serviceWorkers: 'block', viewport: { width: 390, height: 844 }, acceptDownloads: true, ...options });
  ctx.setDefaultTimeout(15000);
  await ctx.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (/^\/next\/[A-Za-z_]+\.html$/.test(url.pathname) && fs.existsSync(path.join(DIR, url.pathname))) return route.fulfill({ path: path.join(DIR, url.pathname) });
    return route.fulfill({ contentType: 'text/html', body: '<!doctype html><title>Current page</title><p>' + url.pathname + '</p>' });
  });
  const p = await ctx.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message));
  return p;
}
const seed = async (p, store) => { await p.goto(origin + '/seed'); await p.evaluate(s => { localStorage.clear(); for (const k in s) localStorage.setItem(k, s[k]); }, store); };
const saved = p => p.evaluate(() => Object.fromEntries(Object.keys(localStorage).map(k => [k, localStorage.getItem(k)])));
const TAIL = '?from=phone&w=3#day-tue';
async function open(p, name) {
  await p.goto(origin + '/next/' + name + '.html' + TAIL, { waitUntil: 'load' }).catch(e => { if (!/interrupted|ERR_ABORTED/.test(e.message)) throw e; });
  // A page that sends you on does so at once. Give it until the current page is up, or until the notice is on screen.
  for (const end = Date.now() + 15000; Date.now() < end; await new Promise(r => setTimeout(r, 50))) {
    const at = await p.evaluate(() => ({ here: location.pathname + location.search + location.hash, held: !!document.querySelector('#held') && document.querySelector('#held').offsetHeight > 0, ready: document.readyState })).catch(() => null);
    if (at && at.ready === 'complete' && (at.held || !at.here.startsWith('/next/'))) return at;
  }
  return { here: await p.evaluate(() => location.href), held: false, stuck: true };
}

(async () => {
  const b = await chromium.launch();
  try {
    check('exactly these twelve pages are there', fs.readdirSync(path.join(DIR, 'next')).filter(f => f.endsWith('.html')).sort().join() === PAGES.map(n => n + '.html').sort().join(), fs.readdirSync(path.join(DIR, 'next')));
    for (const name of PAGES) check(name + ' has a current page to go to', fs.existsSync(path.join(DIR, target(name))), target(name));
    const same = new Set(PAGES.map(n => { const t = fs.readFileSync(path.join(DIR, 'next', n + '.html'), 'utf8'); const title = /<title>(.*?) has moved<\/title>/.exec(t); return t.split('..' + target(n)).join('@').split(title ? title[1] : '\0').join('#'); }));
    check('the twelve pages differ only in their name and where they go', same.size === 1, same.size);

    const p = await device(b);
    for (const name of PAGES) {
      await seed(p, LIVE); const at = await open(p, name);
      check(name + ' goes straight to its current page and keeps ? and #', at.here === target(name) + TAIL, at);
      check(name + ' changes nothing that is saved', sorted(await saved(p)) === sorted(LIVE), Object.keys(await saved(p)));
      await seed(p, CASES['the main class left behind'].store); const stop = await open(p, name);
      check(name + ' stops for a class left behind', stop.held && stop.here.startsWith('/next/'), stop);
    }
    for (const [what, c] of Object.entries(CASES)) {
      await seed(p, c.store); const at = await open(p, 'Class_names');
      if (!c.held) check('goes straight on with ' + what, at.here === target('Class_names') + TAIL, at);
      else {
        const text = flat(await p.evaluate(() => document.body.innerText));
        check('stops for ' + what, at.held, at);
        check('says it plainly for ' + what, /also holds another class/.test(text) && /Nothing has been deleted/.test(text) && !/has moved|Opening the current page/.test(text), text);
        check('shows no class or pupil name for ' + what, !/zebra|zebedee|zora|main class|default/i.test(text), text);
        const [file] = await Promise.all([p.waitForEvent('download'), p.click('#save')]);
        const copy = JSON.parse(fs.readFileSync(await file.path(), 'utf8'));
        check('the copy holds every record for ' + what, Object.keys(copy.records).sort().join() === c.held.join() && c.held.every(k => copy.records[k] === c.store[k]), copy);
        check('the file name carries no class name for ' + what, /^old_tools_classes_\d{4}-\d\d-\d\d\.json$/.test(file.suggestedFilename()), file.suggestedFilename());
        check('it says the copy was sent for ' + what, /sent to your downloads/.test(await p.textContent('#said')), await p.textContent('#said'));
        check('stopping and saving change nothing for ' + what, sorted(await saved(p)) === sorted(c.store), Object.keys(await saved(p)));
        await p.click('#go'); await p.waitForURL(u => !u.pathname.startsWith('/next/'));
        check('the button goes on, ? and # kept, for ' + what, new URL(p.url()).pathname + new URL(p.url()).search + new URL(p.url()).hash === target('Class_names') + TAIL, p.url());
      }
      check('nothing saved has changed after ' + what, sorted(await saved(p)) === sorted(c.store), Object.keys(await saved(p)));
    }
    await seed(p, CASES['the main class left behind'].store); await open(p, 'Class_names');
    const fit = await p.evaluate(() => ({ wide: document.documentElement.scrollWidth - innerWidth, small: [...document.querySelectorAll('#held a, #held button')].filter(x => x.getBoundingClientRect().height < 44).length, heads: [...document.querySelectorAll('h1')].filter(x => x.offsetHeight).length }));
    check('the notice fits a phone, with big buttons and one heading', fit.wide <= 0 && !fit.small && fit.heads === 1, fit);
    await p.keyboard.press('Tab'); const first = await p.evaluate(() => document.activeElement.id);
    await p.keyboard.press('Tab'); const second = await p.evaluate(() => document.activeElement.id);
    check('the keyboard reaches the copy first, then the way on', first === 'save' && second === 'go', [first, second]);
    check('no page errors', !p.errs.length, p.errs);

    const shut = await device(b);
    await shut.addInitScript(() => { if (location.pathname.startsWith('/next/')) Object.defineProperty(window, 'localStorage', { get() { throw new Error('blocked'); } }); });
    const at = await open(shut, 'My_tools');
    check('storage that cannot be read does not stop it', at.here === target('My_tools') + TAIL && !shut.errs.length, [at, shut.errs]);

    const plain = await device(b, { javaScriptEnabled: false });
    for (const name of PAGES) {
      await plain.goto(origin + '/next/' + name + '.html').catch(() => {});
      await plain.waitForURL(u => !u.pathname.startsWith('/next/')).catch(() => {});
      check(name + ' goes on with scripts off', new URL(plain.url()).pathname === target(name), plain.url());
    }
  } catch (e) { check('the suite ran to the end', false, e.message); }
  await b.close();
  console.log(passes + ' passed, ' + fails + ' failed');
  process.exit(fails ? 1 : 0);
})();
