// Paperwork (weekly plan and IEDP words) does its drawing when it is first opened, not while the page opens.
// Opening it by its summary, by the More menu button or by the #paperwork link draws it in full. The returning
// slips count on the register strip is worked out once per minute or data change, and still follows new data.
// Fictional data only.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + JSON.stringify(got).slice(0, 220)); };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const open = async (hash) => {
    const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
    await p.clock.install({ time: new Date('2026-11-24T09:35:00') });
    await p.goto('file://' + TARGET);
    await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); });
    await p.goto('file://' + TARGET + (hash || '')); await p.reload(); await p.clock.runFor(3000);
    return p;
  };
  const size = p => p.evaluate(() => { const d = document.getElementById('paperwork'); return { open: d.open, nodes: d.querySelectorAll('*').length, cards: d.querySelectorAll('[id^="pwBankPlan_"], .pw-card, [data-pw-pupil]').length }; });

  let p = await open();
  const start = await size(p);
  check('closed at start: Paperwork has not drawn its cards', start.open === false && start.nodes < 400, start);
  await p.evaluate(() => { document.querySelector('#paperwork > summary').click(); }); await p.clock.runFor(600);
  const opened = await size(p);
  check('opening it by its summary draws it in full', opened.open === true && opened.nodes > start.nodes + 300, opened);
  const full = opened.nodes;
  await p.context().close();

  p = await open();
  await p.click('#mbmMoreBtn'); await p.click('#jumpPaperworkBtn'); await p.clock.runFor(800);
  const viaMenu = await size(p);
  check('the Paperwork button in More opens and draws it', viaMenu.open === true && viaMenu.nodes === full, [viaMenu, full]);
  await p.context().close();

  p = await open('#paperwork');
  const viaHash = await size(p);
  check('arriving on #paperwork opens and draws it', viaHash.open === true && viaHash.nodes === full, [viaHash, full]);
  await p.context().close();

  p = await open();
  const btn = () => p.evaluate(() => { const e = document.getElementById('aaaOpenReturningSlipsBtn'); return e ? [e.hidden, e.textContent.trim()] : null; });
  const before = await btn();
  await p.evaluate(() => {
    const marks = {}; for (const n of [1, 2]) marks['3|Monday|1|Pupil ' + n] = { state: 'missed', ts: '2026-11-16T10:00:00Z' };
    localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({ pupils: { BUILD: ['Pupil 1', 'Pupil 2', 'Pupil 3'], GROW: ['Pupil 4', 'Pupil 5', 'Pupil 6'], LAUNCH: ['Pupil 7', 'Pupil 8'] }, marks }));
    if (typeof renderAll === 'function') renderAll();
  });
  await p.clock.runFor(25000);
  const after = await btn();
  const direct = await p.evaluate(() => window.__mbmRetCountMemo ? window.__mbmRetCountMemo.count : null);
  check('the returning slips button exists and its count is remembered', before !== null && direct !== null, [before, after, direct]);
  check('the button matches the remembered count after new data arrives', after[0] === (direct === 0) && (direct === 0 || after[1].indexOf(String(direct)) !== -1), [after, direct]);
  check('no page errors', errs.length === 0, errs);
  await p.context().close();
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
