// The opening screen's print preparation line and the print desk must tell the same story. In Spring 1 a lesson with a
// rebuilt board prints no pupil pack, so the line gives the desk's own two counts: packs, and pupils on rebuilt cards.
// "To review" counts pack rows only. Checked on every teaching day from 5 January to 12 February 2027.
// The staff sheet for a rebuilt lesson also says, once, that the set has a hexagon card with a shorter sequence that
// nobody gets automatically. Pupil cards and pack lessons never say it. Autumn is unchanged. Fictional data only.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0;
const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + String(JSON.stringify(got)).slice(0, 300)); };
const S1 = { w1Monday: '2027-01-04', skipW1Mon: false, termCode: 'S1', weeksCount: 6 };
const HEX = 'The set also has a hexagon card with a shorter sequence. Nobody gets it automatically: offer it, at your choice, to a pupil who needs a shorter start.';
const MARKER = 'Print its cards with the Rebuilt cards link and give each pupil the card with their marker.';

async function open(b, when, term) {
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const p = await ctx.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(e.message));
  await p.clock.install({ time: new Date(when) });
  await p.goto('file://' + TARGET);
  await p.evaluate(term => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); if (term) localStorage.setItem('mbm_term_config_v1', JSON.stringify(term)); }, term || null);
  await p.reload(); await p.clock.runFor(3000);
  return p;
}
const lineOf = p => p.evaluate(() => [...document.querySelectorAll('#teachingDay p, #teachingDay div, #teachingDay span')]
  .filter(x => !x.children.length && /pack entries|No pupil packs/.test(x.textContent)).map(x => x.textContent));
// These pages refuse eval, and Playwright's own waitForFunction needs it for every look after the first, so it fails
// whenever the answer is late. This asks the page afresh each time instead.
async function until(page, what, look) {
  for (const end = Date.now() + 15000; Date.now() < end; await new Promise(r => setTimeout(r, 50))) if (await page.evaluate(look)) return;
  throw new Error('Waited 15 seconds for ' + what);
}
// The desk's own words for a date, read from its review window, and the staff sheet and pupil cards it would print.
async function desk(p, iso, print) {
  await p.evaluate(iso => { window.print = () => {}; mbmPupilPrint.day(iso); }, iso);
  await p.clock.runFor(3000);
  // The count first reads "0 of 0 packs" while the rows are on their way. The staff sheet button only switches on once they are in.
  await until(p, 'the review window rows for ' + iso, () => { const d = document.querySelector('#mbmSpringPackDialog iframe'), q = s => d && d.contentDocument && d.contentDocument.querySelector(s);
    return !!q('#count') && / packs/.test(q('#count').textContent) && !q('#staff').disabled; });
  const out = await p.evaluate(print => {
    const doc = document.querySelector('#mbmSpringPackDialog iframe').contentDocument, q = s => doc.querySelector(s);
    doc.defaultView.print = () => {};
    const out = { count: q('#count').textContent };
    if (print) {
      if (!q('#preview').disabled) { q('#preview').click(); out.cards = [...doc.querySelectorAll('#printArea article')].map(a => a.innerText); q('#back').click(); } else out.cards = [];
      q('#staff').click();
      out.sheet = [...doc.querySelectorAll('#printArea section.guide')].map(g => ({ head: g.querySelector('.strip').textContent, lead: g.querySelector('h2 + p').innerText.replace(/\s+/g, ' '),
        html: g.querySelector('h2 + p').innerHTML, text: g.innerText.replace(/\s+/g, ' '), hexes: g.querySelectorAll('svg[aria-label="Hexagon marker"]').length,
        hexSize: [...g.querySelectorAll('svg[aria-label="Hexagon marker"]')].map(s => s.getAttribute('width') + 'x' + s.getAttribute('height')).join() }));
    }
    return out;
  }, !!print);
  await p.evaluate(() => document.querySelector('#mbmSpringPackDialog').close());
  // The window is taken away a moment after it closes. Wait, so the next date never reads this one.
  await p.clock.runFor(500);
  await until(p, 'the review window for ' + iso + ' to go', () => !document.getElementById('mbmSpringPackDialog'));
  return out;
}
// Worked out apart from the page's own line: pack rows still to review, and the rows skipped, for a date.
const review = (p, iso) => p.evaluate(iso => { const m = mbmNextPrep.model(iso);
  return { review: m.rows.filter(r => r.status !== 'unchanged' && !mbmLessonLinks(r.code).rebuilt).length, all: m.rows.filter(r => r.status !== 'unchanged').length, skipped: m.skipped }; }, iso);

(async () => {
  const b = await chromium.launch();
  try {
  const days = [];
  for (let d = new Date('2027-01-05T12:00:00Z'); d <= new Date('2027-02-12T12:00:00Z'); d.setUTCDate(d.getUTCDate() + 1))
    if (d.getUTCDay() >= 1 && d.getUTCDay() <= 5) days.push(d.toISOString().slice(0, 10));
  check('29 teaching days from 5 January to 12 February', days.length === 29, days.length);
  const seen = { mixed: 0, packsOnly: 0, cardsOnly: 0, reviewDiffers: 0 }, wrong = [], errors = [];
  let staffDay = null;
  for (const iso of days) {
    const p = await open(b, iso + 'T08:00:00', S1);
    const line = await lineOf(p), d = await desk(p, iso), r = await review(p, iso);
    const m = /^(\d+) of (\d+) packs(?: · (\d+) on rebuilt cards)?$/.exec(d.count) || [];
    const packs = +m[1], onCards = +(m[3] || 0);
    const want = !packs && onCards ? 'No pupil packs · ' + onCards + ' on rebuilt cards.'
      : packs + ' pack entries' + (onCards ? ' · ' + onCards + ' on rebuilt cards' : '') + ' · ' + r.review + ' to review · ' + r.skipped + ' skipped. Confirm printing in the preview.';
    if (!m.length || m[1] !== m[2] || line.length !== 1 || line[0] !== want) wrong.push([iso, line, d.count, want]);
    if (packs && onCards) { seen.mixed++; if (!staffDay) staffDay = iso; } else if (packs) seen.packsOnly++; else if (onCards) seen.cardsOnly++;
    if (r.review !== r.all) seen.reviewDiffers++;
    errors.push(...p.errs);
    await p.context().close();
  }
  check('on every teaching day the opening screen gives the desk’s own counts, and reviews pack rows only', wrong.length === 0, wrong.slice(0, 3));
  check('those days include ones with packs and rebuilt cards together, and ones where counting every row would be wrong', seen.mixed > 0 && seen.reviewDiffers > 0, seen);
  check('no page errors on any of those mornings', errors.length === 0, errors.slice(0, 3));

  // A day on which every lesson taught has a rebuilt board: the line says so and stops there.
  let p = await open(b, '2027-01-05T08:00:00', S1);
  const rebuiltPeriods = await p.evaluate(() => schoolSlots(new Date('2027-01-05T12:00:00'), times).filter(s => (s.path === 'ALL' ? PATHWAYS : [s.path]).every(g => mbmLessonLinks(c1SlotTaughtInfo(s, g).taughtCode).rebuilt)).map(s => s.p));
  const others = await p.evaluate(() => schoolSlots(new Date('2027-01-05T12:00:00'), times).map(s => s.p));
  await p.evaluate(({ others, keep }) => { const o = {}; for (const per of others) if (!keep.includes(per)) o['S1|W1|Tuesday|P' + per] = { mode: 'off' }; write('mbm_slot_overrides_v1', o); }, { others, keep: rebuiltPeriods });
  await p.reload(); await p.clock.runFor(3000);
  const onlyLine = await lineOf(p), onlyDesk = await desk(p, '2027-01-05');
  const om = /^0 of 0 packs · (\d+) on rebuilt cards$/.exec(onlyDesk.count);
  check('when every lesson left that day is rebuilt the line reads "No pupil packs" with the desk’s count and nothing more', rebuiltPeriods.length > 0 && !!om && onlyLine.length === 1 && onlyLine[0] === 'No pupil packs · ' + om[1] + ' on rebuilt cards.', [rebuiltPeriods, onlyDesk.count, onlyLine]);
  // The other way round: with the rebuilt periods closed instead, only packs are left and the rebuilt part is left out.
  await p.evaluate(keep => { const o = {}; for (const per of keep) o['S1|W1|Tuesday|P' + per] = { mode: 'off' }; write('mbm_slot_overrides_v1', o); }, rebuiltPeriods);
  await p.reload(); await p.clock.runFor(3000);
  const packLine = await lineOf(p), packDesk = await desk(p, '2027-01-05'), packReview = await review(p, '2027-01-05');
  const pm = /^(\d+) of \1 packs$/.exec(packDesk.count);
  check('when no lesson left that day is rebuilt the line leaves the rebuilt part out', !!pm && +pm[1] > 0 && packLine.length === 1 &&
    packLine[0] === pm[1] + ' pack entries · ' + packReview.review + ' to review · ' + packReview.skipped + ' skipped. Confirm printing in the preview.', [packDesk.count, packLine]);
  // The term as planned, seen from the first morning: the count the line uses is the count the review opens with, on every day.
  await p.evaluate(() => write('mbm_slot_overrides_v1', {}));
  await p.reload(); await p.clock.runFor(3000);
  const planned = { mixed: 0, packsOnly: 0, cardsOnly: 0 }, off = [];
  for (const iso of days) {
    const c = await p.evaluate(iso => mbmPupilPrint.dayCount(iso), iso), d = await desk(p, iso);
    if (!c || d.count !== c.packs + ' of ' + c.packs + ' packs' + (c.onCards ? ' · ' + c.onCards + ' on rebuilt cards' : '')) off.push([iso, c, d.count]);
    else planned[c.packs && c.onCards ? 'mixed' : c.packs ? 'packsOnly' : 'cardsOnly']++;
  }
  check('across the planned term the line’s count is the review’s own count on all 29 days, with and without rebuilt lessons', off.length === 0 && planned.mixed > 0 && planned.packsOnly > 0, [planned, off.slice(0, 2)]);
  check('no page errors in those checks', p.errs.length === 0, p.errs);
  await p.context().close();

  // The staff sheet. Rebuilt lessons get the hexagon line once each, straight after the marker sentence, with a small hexagon drawn.
  p = await open(b, staffDay + 'T08:00:00', S1);
  const printed = await desk(p, staffDay, true);
  const rebuilt = printed.sheet.filter(g => /Rebuilt lesson · /.test(g.lead)), packs = printed.sheet.filter(g => !rebuilt.includes(g));
  check('that day’s staff sheet has rebuilt lessons and pack lessons', rebuilt.length > 0 && packs.length > 0, [staffDay, rebuilt.length, packs.length]);
  check('each rebuilt lesson says the set has a hexagon card, straight after the marker sentence', rebuilt.every(g => g.lead.includes(MARKER + ' ' + HEX + ' The tasks and answers are on the lesson’s own staff sheet in its Drive folder.')), rebuilt.map(g => g.lead.slice(0, 80)));
  check('once for each lesson, with one small hexagon drawn beside the word', rebuilt.every(g => g.text.split(HEX).length === 2 && g.hexes === 1 && g.hexSize === '14x14' && /<svg [^>]*aria-label="Hexagon marker"[^>]*>.*<\/svg> hexagon card/.test(g.html))
    && new Set(rebuilt.map(g => g.head)).size === rebuilt.length, rebuilt.map(g => [g.hexes, g.hexSize]));
  check('a pack lesson’s staff section never mentions it', packs.every(g => !/hexagon/i.test(g.text) && g.hexes === 0), packs.length);
  check('and no pupil card does', printed.cards.length > 0 && printed.cards.every(t => !/hexagon/i.test(t)), printed.cards.length);
  check('no page errors while printing', p.errs.length === 0, p.errs);
  // Every rebuilt set really has that card. Only when this run is on the repository's own page.
  const root = path.resolve(path.dirname(TARGET), '../..'), inRepo = fs.existsSync(path.join(root, 'Art'));
  const sets = await p.evaluate(() => [...new Set(Object.keys(MBM_S1_BANK).concat(tcLauncherCodes, Object.values(QQ).flat()))].filter(c => mbmLessonLinks(c).rebuilt).map(c => mbmLocalLessonPath(c).replace(/_Board\.html$/, '_give_out_cards.html')));
  const HEXCARD = '<path d="M11 2l8 4.5v9L11 20l-8-4.5v-9z" fill="#2e8b57"/>';
  const lacking = !inRepo ? [] : sets.filter(f => { const file = path.join(root, f); if (!fs.existsSync(file)) return true; const h = fs.readFileSync(file, 'utf8');
    return h.split(HEXCARD).length !== 2 || (h.match(/<div class="pg card"><div class="head"><b>[^<]* · short sequence<\/b>/g) || []).length !== 1; });
  check('all 19 rebuilt sets on the spring timetable have exactly one hexagon card with a short sequence', sets.length === 19 && lacking.length === 0, [sets.length, lacking]);
  await p.context().close();

  // Autumn: the line is as it was.
  p = await open(b, '2026-11-24T08:00:00', null);
  const autumn = await lineOf(p);
  check('in Autumn the line keeps its old wording', autumn.length === 1 && /^\d+ pack entries · \d+ to review · \d+ skipped\. Confirm printing in the preview\.$/.test(autumn[0]), autumn);
  check('no page errors in Autumn', p.errs.length === 0, p.errs);
  await p.context().close();
  } finally { await b.close(); }
  console.log(fails ? 'FAILED ' + fails : 'ALL PASS');
  process.exitCode = fails ? 1 : 0;
})().catch(e => { console.error(e); process.exitCode = 1; });
