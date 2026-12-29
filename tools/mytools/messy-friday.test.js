// "Monday after a messy Friday": the morning print set must be chosen by the
// teaching date written inside it, not by file time. Fictional pupils only.
//
// Setup: two dated print sets. Friday's file is made to look newer and holds
// Pupil 5, who then came back on Friday. Monday P2's lesson changed after
// Monday's set was built. One expected PDF is missing. A passing run must
// choose Monday, release the old hold, name the changed lesson and name the
// missing pack. It also checks the copier list uses the checked set's packs,
// holds and sheets, and says "estimated" before a set exists.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0;
const check = (name, got, want) => {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (!ok) fails++;
  console.log((ok ? 'PASS ' : 'FAIL ') + name + (ok ? '' : ' -> got ' + JSON.stringify(got) + ' want ' + JSON.stringify(want)));
};

(async () => {
  const launch = process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {};
  const b = await chromium.launch(launch);
  const page = await b.newPage({ viewport: { width: 1366, height: 768 } });
  const errs = [];
  page.on('pageerror', e => errs.push(e.message));
  await page.clock.install({ time: new Date('2026-12-07T08:30:00') });
  await page.goto('file://' + path.resolve(TARGET));
  await page.evaluate(() => {
    localStorage.clear();
    localStorage.setItem('mbm_page_tour_done_v1', '1');
    localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: { BUILD: ['Pupil 1', 'Pupil 2', 'Pupil 3'], GROW: ['Pupil 4', 'Pupil 5', 'Pupil 6'], LAUNCH: ['Pupil 7', 'Pupil 8'] } }));
  });
  await page.reload();
  await page.waitForTimeout(600);

  const r = await page.evaluate(async () => {
    const roster = buildRoster();
    const day = (y, m, d) => new Date(y, m - 1, d, 12);
    // Pupil 5 out Tue to Thu, back on Friday.
    const t = {};
    const markDay = (date, state) => {
      const sl = schoolSlots(date, times);
      pupilSlotsForDay(5, sl[0].w, sl[0].day, times, roster).forEach(s => {
        t[[s.w, s.day, s.p, 5].join('|')] = { state, path: 'GROW', subj: s.subject, ts: date.toISOString() };
      });
    };
    markDay(day(2026, 12, 1), 'absent'); markDay(day(2026, 12, 2), 'absent'); markDay(day(2026, 12, 3), 'absent');
    markDay(day(2026, 12, 4), 'got');
    localStorage.setItem(KEYS.tally, JSON.stringify(t));

    // Monday's set as built on Sunday evening: P2 GROW was Art then, it is Science now.
    const mon = day(2026, 12, 7);
    const items = c2ExpandedForDate(mon, {}, {});
    const monPacks = [];
    items.forEach(it => (roster.groups[it.path] || []).forEach(n => {
      const code = (it.slot.p === 2 && it.path === 'GROW') ? 'ART_GROW_A2_W05_P1' : it.code;
      monPacks.push({ pupil: n, period: it.slot.p, pathway: it.path, code, subject: it.slot.p === 2 && it.path === 'GROW' ? 'Creative Arts' : it.subj, sheets: n === 7 ? 4 : 2 });
    }));
    const monSet = { schoolDay: '2026-12-07', week: 6, day: 'Monday', builtAt: '2026-12-06T18:00:00', packs: monPacks };
    const friSet = { schoolDay: '2026-12-04', week: 5, day: 'Friday', builtAt: '2026-12-03T18:00:00', heldPupils: [5],
      packs: [{ pupil: 4, period: 2, pathway: 'GROW', code: 'HUM_GROW_X', subject: 'Humanities', sheets: 3 }, { pupil: 5, period: 2, pathway: 'GROW', code: 'HUM_GROW_X', held: true, sheets: 3 }] };

    // Tiny real PDFs, named and titled with pupil and lesson code. One is missing.
    const pdf = title => '%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]>>endobj\n4 0 obj<</Title(' + title + ')>>endobj\ntrailer<</Root 1 0 R/Info 4 0 R>>\n%%EOF\n';
    const mkFile = (name, text, lm) => ({ kind: 'file', name, getFile: async () => new File([text], name, { lastModified: lm }) });
    const mkDir = (name, kids) => ({ kind: 'directory', name, kids,
      entries: async function* () { for (const k of kids) yield [k.name, k]; },
      getDirectoryHandle: async n => { const k = kids.find(x => x.name === n && x.kind === 'directory'); if (!k) throw new Error('NotFound'); return k; },
      getFileHandle: async n => { const k = kids.find(x => x.name === n && x.kind === 'file'); if (!k) throw new Error('NotFound'); return k; } });
    const missing = monPacks.find(pk => pk.period === 3 && pk.pupil === 1);
    const pdfs = monPacks.filter(pk => pk !== missing).map(pk => {
      const nm = 'P0' + pk.pupil + '_' + pk.code + '.pdf';
      return mkFile(nm, pdf('Pupil ' + pk.pupil + ' ' + pk.code), 1000);
    });
    const monDir = mkDir('Mon set', [mkFile('manifest.json', JSON.stringify(monSet), 1000), mkDir('packs', pdfs)]);
    const friDir = mkDir('Fri set', [mkFile('manifest.json', JSON.stringify(friSet), Date.now() + 9e9)]);
    const root = mkDir('Sets', [friDir, monDir]);

    const before = document.getElementById('tomorrowSubhead').textContent;
    const cands = await c2CollectManifestFiles(root);
    const res = await c2LoadManifestCandidates(cands);
    renderAll();
    const model = c2BuildMorningListModel(new Date());
    const held = [...c2HeldPupilsSet(new Date())];
    const exc = model.exceptions.map(e => e.kind + ': ' + e.text);

    // Tuesday's set, loaded the evening before: the copier list counts it.
    const tue = day(2026, 12, 8);
    const tueItems = c2ExpandedForDate(tue, {}, {});
    const tuePacks = [];
    tueItems.forEach(it => (roster.groups[it.path] || []).forEach(n => tuePacks.push({ pupil: n, period: it.slot.p, pathway: it.path, code: it.code, subject: it.subj, sheets: n === 7 ? 5 : 2, held: n === 8 })));
    const tueSet = { schoolDay: '2026-12-08', week: 6, day: 'Tuesday', builtAt: '2026-12-07T17:00:00', packs: tuePacks };
    const tuePdfs = tuePacks.map(pk => mkFile('P0' + pk.pupil + '_' + pk.code + '.pdf', pdf('Pupil ' + pk.pupil + ' ' + pk.code), 1));
    await c2LoadManifestCandidates([{ file: new File([JSON.stringify(tueSet)], 'manifest.json'), dir: mkDir('Tue', tuePdfs) }]);
    renderAll();
    const after = document.getElementById('tomorrowSubhead').textContent;
    const expectPrint = tuePacks.filter(pk => !pk.held);
    return {
      chosen: model.manifest && model.manifest.dateISO,
      loadMsg: res.msg,
      held,
      heldExc: exc.filter(x => x.startsWith('held_pack')),
      changed: exc.filter(x => x.startsWith('changed_lesson')),
      pdf: exc.filter(x => x.startsWith('pdf_problem')),
      headline: document.getElementById('morningListCounts').textContent,
      before, after,
      want: expectPrint.length + ' packs to print · ' + tuePacks.filter(pk => pk.held).length + ' held · ' + expectPrint.reduce((a, pk) => a + pk.sheets, 0) + ' sheets',
      groupSize: (roster.groups.GROW || []).length
    };
  });

  check('Monday chosen although Friday\'s file looks newer', r.chosen, '2026-12-07');
  check('Friday set named as not used', /Not used: Fri 4 Dec \(different day\)/.test(r.loadMsg), true);
  check('old hold released: Pupil 5 is not held on Monday', [r.held.includes(5), r.heldExc.length], [false, 0]);
  check('changed lesson named with rebuild count', r.changed, ['changed_lesson: Monday P2 changed from Creative Arts to Science. Rebuild ' + r.groupSize + ' packs.']);
  check('missing PDF named', r.pdf.some(x => /^pdf_problem: Rebuild P3 Science for Pupil 1 \(file missing\)\.$/.test(x)), true);
  check('old-lesson PDFs flagged, not passed', r.pdf.filter(x => /built for the old lesson/.test(x)).length, r.groupSize);
  check('headline counts checked PDFs, never "verified" without a check', /^\d+ of \d+ PDFs checked, /.test(r.headline), true);
  check('copier says estimated before a set exists', /Estimated from the class list/.test(r.before), true);
  check('copier uses the checked set: packs, holds, sheets', [r.after.includes(r.want), /checked set/.test(r.after)], [true, true]);
  check('no page errors', errs, []);
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  await b.close();
  process.exit(fails ? 1 : 0);
})();
