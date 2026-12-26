// Rehearse with a fictional class. The check must leave the register and the printer alone.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const source = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
// Served at its real address, not file://: the test browser can drop localStorage saves across a
// reload on file:// pages, as in spring-readiness.test.js. Every other request is refused.
const file = 'https://madebymatt.uk/Lessons/kits/class_tools/My_tools.html';
async function check(browser, width) {
  const ctx = await browser.newContext({ viewport: {width, height: width===390?844:768},
    timezoneId:'Europe/London', offline:true, serviceWorkers:'block' });
  await ctx.route(/^https?:/, route=>route.request().url().split('#')[0]===file
    ? route.fulfill({status:200,contentType:'text/html; charset=utf-8',body:fs.readFileSync(source)})
    : route.abort());
  try {
    const p=await ctx.newPage(), errors=[];
    p.on('pageerror', e=>errors.push(e.message));
    p.on('download', ()=>errors.push('unexpected download'));
    await p.addInitScript(()=>{
      localStorage.setItem('mbm_page_tour_done_v1','1');
      window.print=()=>{throw Error('unexpected print')};
    });
    const at=day=>p.clock.setFixedTime(new Date(day+'T08:00:00Z'));
    const pane=p.locator('#mbmTuesdayCheck');
    const inspect=async()=>{
      const {rows,same}=await p.evaluate(async()=>{
        const state=()=>JSON.stringify(Object.entries(localStorage).sort());
        const before=state(), rows=await mbmPupilPrint.tuesdayCheck();
        return {rows,same:before===state()};
      });
      assert(same,'a rehearsal changed local storage');
      assert.equal(rows.length,5);
      assert.doesNotMatch(JSON.stringify(rows),/QQQ|fixture-|Pupil \d/);
      return rows;
    };
    await at('2026-12-19');
    await p.goto(file);
    assert.equal((await inspect())[0][0],2);
    await pane.locator('summary').click({timeout:5000});
    await pane.locator('[data-check="5"]').waitFor({timeout:5000});
    assert.equal(await pane.locator('[data-status]').count(),5);
    await pane.getByRole('button',{name:'Start Spring 1'}).click();
    await p.locator('#mbmTermNo').click();
    assert.equal(await p.evaluate(()=>termCfg.termCode),'A2');
    await at('2027-01-05');
    assert(await p.evaluate(()=>mbmTerm.switchTo('S1').ok));
    await p.evaluate(()=>{
      const pupils={}, profiles={};
      ['BUILD','GROW','LAUNCH'].forEach((group,i)=>{
        const code=['SCI_BUILD_S1_W05_P1','SCI_GROW_S1_W01_P1','SCI_LAUNCH_S1_W01_L1'][i];
        profiles[i+1]={group};
        pupils[i+1]={group,initials:'QQQ',questions:{[code]:['fixture-first','fixture-second']},
          guarded:i===0, flags:[],r:0,focus:0,paper:'White',subjects:{}};
      });
      localStorage.setItem(KEYS.profile,JSON.stringify({pupils:profiles}));
      localStorage.setItem('mbm_spring_pack_support_v1',JSON.stringify({pupils}));
      localStorage.setItem(EOD_LAST_SAVE_KEY,JSON.stringify({date:'2027-01-04'}));
    });
    await p.reload();
    const rows=await inspect();
    assert.equal(rows[0][0],0);
    assert.match(rows[1][1],/3 of 3/);
    assert.match(rows[2][1],/^1 to confirm/);
    assert.match(rows[3][1],/yesterday/);
    assert.match(rows[4][1],/2 eligible/);
    assert.equal(rows[4][0],0);
    for (const [date,warning,expected] of [
      ['2027-01-04',0,'yesterday'],['2027-01-02',0,'3 days ago'],
      ['2027-01-01',1,'4 days ago'],['2026-12-29',1,'7 days ago'],
      ['2026-12-28',2,'8 days ago']
    ]) {
      await p.evaluate(date=>write(EOD_LAST_SAVE_KEY,{date,at:date+'T19:00:00Z'}),date);
      const backup=(await inspect())[3];
      assert.equal(backup[0],warning);
      assert(backup[1].includes(expected),backup[1]);
    }
    const saved=await p.evaluate(()=>{
      const k='mbm_spring_pack_support_v1', prefs=read(k,{}), original=localStorage.getItem(k);
      delete prefs.pupils[2];
      write(k,prefs);
      return original;
    });
    const partial=await inspect();
    assert.match(partial[1][1],/2 of 3/);
    assert.equal(partial[4][0],1);
    assert.match(partial[4][1],/Check class settings/);
    await p.evaluate(original=>localStorage.setItem('mbm_spring_pack_support_v1',original),saved);
    await pane.locator('summary').click({timeout:5000});
    await pane.locator('[data-check="5"]').waitFor({timeout:5000});
    assert.doesNotMatch(await pane.innerText(),/QQQ|fixture-|Pupil \d/);
    assert(await pane.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    await pane.getByRole('button',{name:'Check again'}).click();
    await pane.locator('[data-check="5"]').waitFor({timeout:5000});
    assert.equal(await p.locator('#mbmSpringPackDialog').count(),0);
    await p.evaluate(()=>{
      write(EOD_LAST_SAVE_KEY,{date:'2027-01-06'});
      const k='mbm_spring_pack_support_v1', prefs=read(k,{});
      for(const x of Object.values(prefs.pupils))x.guarded=true;
      write(k,prefs);
    });
    const held=await inspect();
    assert.equal(held[3][0],2);
    assert.match(held[4][1],/No eligible packs/);
    await p.evaluate(()=>{termCfg.w1Monday='2027-01-11'});
    assert.equal((await inspect())[0][0],2);
    await at('2027-01-06');
    await p.reload();
    assert.equal(await pane.count(),0);
    assert.deepEqual(errors,[]);
    console.log('PASS Tuesday check, counts only, holds, backup dates, term guard and read-only rehearsal at '+width);
  } finally { await ctx.close(); }
}
(async()=>{
  const browser=await chromium.launch();
  try { for(const width of [1366,390]) await check(browser,width); }
  finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
