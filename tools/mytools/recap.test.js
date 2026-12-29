// Hinge "Use in recap": a slip becomes a Keep It or Fix It? card in a small file, no names.
const { chromium } = require('playwright');
const path = require('path'); const fs = require('fs');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails=0; const check=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(!ok)fails++; console.log((ok?'PASS ':'FAIL ')+n+' -> '+JSON.stringify(g).slice(0,400)+(ok?'':' want '+JSON.stringify(w)));};
(async () => {
  const b = await chromium.launch(); const errs=[];
  const p = await b.newPage({viewport:{width:1366,height:768}, acceptDownloads:true}); p.on('pageerror', e=>errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:50:00') });
  await p.goto('file://' + path.resolve(TARGET));
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1','1'); localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({pupils:{BUILD:['Pupil 1','Pupil 2','Pupil 3'],GROW:['Pupil 4','Pupil 5','Pupil 6'],LAUNCH:['Pupil 7','Pupil 8']}})); });
  await p.reload(); await p.waitForTimeout(800);
  const r0 = await p.evaluate(async () => {
    const c = currentActiveSlot(new Date()); const s = c.slot; const eff = s.path === 'ALL' ? sharedPath : s.path;
    const code = activeLessonCode(s, eff);
    localStorage.setItem('mbm_hinge_v1', JSON.stringify({ version: 1, lessons: { [code]: { items: mbmBuiltInHinges().GROW_SCI_A2_W04_P2.items } }, log: [] }));
    document.getElementById('midHingeBtn').click();
    await new Promise(r=>setTimeout(r,50));
    return { code, buttons: document.querySelectorAll('[data-recap-slip]').length, status: document.getElementById('midRecapStatus').textContent };
  });
  check('hinge screen offers Use in recap for each slip', [r0.buttons, /No recap cards waiting/.test(r0.status)], [3, true]);
  const r1 = await p.evaluate(async () => {
    document.querySelector('[data-recap-slip="0"]').click();
    const claim = document.getElementById('rcClaim').value, fix = document.getElementById('rcFix').value;
    document.getElementById('rcAddBtn').click();
    return { claim, fix, status: document.getElementById('midRecapStatus').textContent, q: JSON.parse(localStorage.getItem('mbm_recap_queue_v1')).items.length };
  });
  check('prefilled from the slip, one tap adds it', [r1.claim, /^It is a 70% drop\.$/.test(r1.fix), /1 recap card waiting/.test(r1.status), r1.q], ['300 minutes down to 90 minutes is a 30% drop.', true, true, 1]);
  // a card typed with a name in it gets the name taken out of the file
  await p.evaluate(async () => {
    document.querySelector('[data-recap-slip="2"]').click();
    document.getElementById('rcClaim').value = 'Pupil 5 said unused lighting fell by 210%.';
    document.getElementById('rcAddBtn').click();
  });
  const [dl] = await Promise.all([p.waitForEvent('download'), p.click('#midRecapSaveFile')]);
  const file = JSON.parse(fs.readFileSync(await dl.path(), 'utf8'));
  check('file: format, two cards, fix + two wrong fixes + teaching point', [file.format, file.cards.length, file.cards[0].wrong.length, !!file.cards[0].point, /^RECAP_CARDS_2026-12-07\.json$/.test(dl.suggestedFilename())], ['mbm-recap-cards', 2, 2, true, true]);
  check('no pupil identifiers in the file', /Pupil 5/.test(JSON.stringify(file)), false);
  const r2 = await p.evaluate(() => document.getElementById('midRecapStatus').textContent);
  check('after saving, nothing waiting twice', /Saved\. In Keep It or Fix It\?/.test(r2), true);
  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
