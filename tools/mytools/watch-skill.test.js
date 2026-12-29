// TA watches the skill: two pupils at most, two taps with Undo, the bell count, "first go"
// next time, another chance carried to a later lesson, and the Monday view. Fictional pupils.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails=0; const check=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(!ok)fails++; console.log((ok?'PASS ':'FAIL ')+n+' -> '+JSON.stringify(g).slice(0,400)+(ok?'':' want '+JSON.stringify(w)));};
(async () => {
  const b = await chromium.launch(); const errs=[];
  const p = await b.newPage({viewport:{width:1366,height:768}}); p.on('pageerror', e=>errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:10:00') });
  await p.goto('file://' + path.resolve(TARGET));
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1','1'); localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({pupils:{BUILD:['Pupil 1','Pupil 2','Pupil 3'],GROW:['Pupil 4','Pupil 5','Pupil 6'],LAUNCH:['Pupil 7','Pupil 8']}})); });
  await p.reload(); await p.waitForTimeout(800);
  const open = async () => p.evaluate(async () => {
    document.getElementById('roomBriefDetails').open = true;
    document.querySelector('[data-brief-pane="handover"]').click();
    await new Promise(r=>setTimeout(r,50));
    __mbmTa.fill();
  });
  await open();
  const r1 = await p.evaluate(async () => {
    const skill = document.getElementById('taMomentSkill').value;
    document.getElementById('taMomentSkill').value = 'Zero the scales with the empty bowl on';
    const who = document.getElementById('taMomentWho'); who.value = who.options[1].value;
    const who2 = document.getElementById('taMomentWho2'); who2.value = who2.options[2].value;
    document.getElementById('taMomentShowBtn').click();
    await new Promise(r=>setTimeout(r,50));
    const blocks = document.querySelectorAll('#taCardTaps [data-ta-pupil]').length;
    const n1 = +who.value;
    const bell0 = document.getElementById('taCardBell').textContent;
    document.querySelector('#taCardTaps [data-ta-pupil="' + n1 + '"] [data-ta-tap="prompt"]').click();
    await new Promise(r=>setTimeout(r,30));
    document.querySelector('#taCardTaps [data-ta-pupil="' + n1 + '"] [data-ta-extra="Pointed to display"]').click();
    const ob = __mbmObs.read().items.slice(-1)[0];
    const bell1 = document.getElementById('taCardBell').textContent;
    const find = document.querySelector('[data-ta-find="' + n1 + '"]');
    find.click();
    const offer = document.querySelector('[data-ta-chance-offer="' + n1 + '"]')?.textContent || '';
    document.querySelector('[data-ta-chance-accept="' + n1 + '"]').click();
    const chances = JSON.parse(localStorage.getItem('mbm_chances_v1')).items;
    return { skill, blocks, n1, bell0, bell1, ob: { n: ob.n, how: ob.how, skill: ob.skill, helped: ob.helped, code: !!ob.code, iso: ob.iso }, offer, chance: chances[0] };
  });
  console.log('   ' + r1.bell0 + ' -> ' + r1.bell1 + ' | ' + r1.offer);
  check('skill filled from the plan, two pupils at most', [!!r1.skill, r1.blocks], [true, 2]);
  check('two taps: dated observation with pupil, lesson, skill and support', [r1.ob.how, r1.ob.skill, r1.ob.helped, r1.ob.code, r1.ob.iso], ['prompt', 'Zero the scales with the empty bowl on', ['Pointed to display'], true, '2026-12-07']);
  check('bell count moves when a pupil is checked', [/^(\d+) present · 0 checked · \1 still to observe$/.test(r1.bell0), /^\d+ present · 1 checked · \d+ still to observe$/.test(r1.bell1)], [true, true]);
  check('find another chance offers a later lesson and stores it', [/ask Pupil \d+ to show you zero the scales/.test(r1.offer), !!r1.chance && r1.chance.done === false], [true, true]);
  // Undo removes the observation
  const r2 = await p.evaluate(async () => {
    const before = __mbmObs.read().items.length;
    document.querySelector('[data-ta-undo]').click();
    return [before, __mbmObs.read().items.length];
  });
  check('Undo straight after removes it', r2[1], r2[0] - 1);
  // record again then next time: "give the first go"
  await p.evaluate(async () => { const n = __mbmTa.read(); });
  await p.evaluate(async () => { const n1 = +document.getElementById('taMomentWho').value; document.querySelector('#taCardTaps [data-ta-pupil="' + n1 + '"] [data-ta-tap="prompt"]').click(); });
  // jump to the chance lesson
  const at = r1.chance.at;
  const parts = at.iso.split('-').map(Number);
  const startOf = await p.evaluate((p) => times.starts[p - 1], at.p);
  const [hh, mm] = startOf.split(':').map(Number);
  await p.clock.setSystemTime(new Date(parts[0], parts[1] - 1, parts[2], hh, mm + 5));
  await p.evaluate(() => renderAll());
  await open();
  const r3 = await p.evaluate(async (n1) => {
    const who = document.getElementById('taMomentWho'); who.value = String(n1);
    document.getElementById('taMomentShowBtn').click(); if (document.getElementById('taMomentCard').hidden) document.getElementById('taMomentShowBtn').click();
    await new Promise(r=>setTimeout(r,50));
    const c = __mbmTa.read(); const ctxS = currentActiveSlot(new Date()).slot;
    return { chance: document.querySelector('[data-ta-chance="' + n1 + '"]')?.textContent || '', next: document.querySelector('[data-ta-next="' + n1 + '"]')?.textContent || '', dbg: [ctxS && ctxS.day, ctxS && ctxS.p, document.getElementById('taCardTaps').textContent.slice(0,200), JSON.parse(localStorage.getItem('mbm_chances_v1')).items[0].at] };
  }, r1.n1);
  console.log('   ' + r3.chance + ' | ' + r3.next);
  check('the chance shows in that lesson\'s TA brief', /^Another chance: .*ask Pupil \d+ to show you/.test(r3.chance), true);
  check('next time: give them the first go before prompting', /Give them the first go before prompting/.test(r3.next), true);
  const r4 = await p.evaluate(async (n1) => {
    document.querySelector('#taCardTaps [data-ta-pupil="' + n1 + '"] [data-ta-tap="indep"]').click();
    const ch = JSON.parse(localStorage.getItem('mbm_chances_v1')).items[0];
    document.getElementById('obsDetails').open = true;
    document.getElementById('obsMondayBtn').click();
    const can = [...document.querySelectorAll('[data-ws-sec="can"] summary')].map(x => x.textContent);
    return { done: ch.done, can };
  }, r1.n1);
  console.log('   ' + r4.can.join(' / '));
  check('chance closes once they show it', r4.done, true);
  check('weekly view: progress story names prompt then independent', r4.can.some(x => /after a prompt.* on Monday and independently on Wednesday\.$/.test(x)), true);
  check('no page errors', errs, []);
  console.log(fails?fails+' FAILED':'ALL PASS'); await b.close(); process.exit(fails?1:0);
})();
