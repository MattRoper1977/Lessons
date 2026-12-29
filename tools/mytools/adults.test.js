// Shared lesson (all three groups): each group gets its own row, a TA clash is named,
// "Just me" gives a workable order, and the cover sheet carries every group. Fictional pupils.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' -> got ' + JSON.stringify(g) + ' want ' + JSON.stringify(w))); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const p = await b.newPage({ viewport: { width: 412, height: 915 } }); p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-10T13:00:00') });
  await p.goto('file://' + path.resolve(TARGET));
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: { BUILD: ['Pupil 1', 'Pupil 2', 'Pupil 3'], GROW: ['Pupil 4', 'Pupil 5', 'Pupil 6'], LAUNCH: ['Pupil 7', 'Pupil 8'] } })); });
  await p.reload(); await p.waitForTimeout(800);
  const r = await p.evaluate(async () => {
    // Last week's shared lesson: Pupil 1 not yet, Pupil 4 partly. Everyone else got it.
    const last = schoolSlots(new Date(2026, 11, 3, 12), times).find(s => s.path === 'ALL');
    const t = {};
    [1, 2, 3, 4, 5, 6, 7, 8].forEach(n => { const path = n <= 3 ? 'BUILD' : (n <= 6 ? 'GROW' : 'LAUNCH'); t[[last.w, last.day, last.p, n].join('|')] = { state: n === 1 ? 'again' : (n === 4 ? 'nearly' : 'got'), support: 'I', path, subj: last.subject, ts: new Date(2026, 11, 3, 14).toISOString() }; });
    localStorage.setItem(KEYS.tally, JSON.stringify(t));
    renderAll();
    const slot = currentActiveSlot(new Date()).slot;
    const btn = document.getElementById('midAdultsBtn');
    const shown = !btn.hidden;
    btn.click();
    const rows = [...document.querySelectorAll('[data-adults-path]')].map(li => li.dataset.adultsPath);
    const clash = document.querySelector('[data-adults-clash]')?.textContent || '';
    document.querySelector('[data-adults-mode="solo"]').click();
    const solo = [...document.querySelectorAll('[data-adults-plan] li')].map(x => x.textContent);
    const cover = __mbmObs.cover();
    const shared = cover.lessons.find(l => l.groups);
    return { path: slot.path, shown, rows, clash, solo, coverGroups: shared ? shared.groups.map(g => g.path) : [], sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth };
  });
  console.log('   ' + r.clash + ' | ' + r.solo.join(' / '));
  check('button only for the shared lesson', [r.path, r.shown], ['ALL', true]);
  check('a row for every group', r.rows, ['BUILD', 'GROW', 'LAUNCH']);
  check('TA clash named', /^Clash: GROW and BUILD both need an adult for their first step\.$|^Clash: BUILD and GROW both need an adult for their first step\.$/.test(r.clash), true);
  check('Just me: LAUNCH starts a familiar paired task while you model a first step', [/^LAUNCH starts a familiar paired task/.test(r.solo[0]), r.solo.some(x => /^You model the first (BUILD|GROW) step/.test(x))], [true, true]);
  check('cover sheet gives every group, not just the last one picked', r.coverGroups, ['BUILD', 'GROW', 'LAUNCH']);
  check('412 wide: no side scroll', r.sw <= r.cw, true);
  check('no page errors', errs, []);
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); await b.close(); process.exit(fails ? 1 : 0);
})();
