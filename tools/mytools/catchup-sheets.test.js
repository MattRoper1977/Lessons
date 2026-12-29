// Run with node tools/mytools/catchup-sheets.test.js. Only synthetic local records are used.
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const dir = path.resolve(process.argv[2] || path.join(__dirname, '../../kits/class_tools'));
const origin = 'https://tools.test/';
const slot = '4|BUILD|Science|1';
const scheduled = 'SCI_BUILD_A2_W03_L2', substitute = 'SCI_BUILD_A2_W05_L2';
async function run(browser, tool) {
  const quick = tool === 'Quick_capture';
  const ctx = await browser.newContext({ viewport: quick ? {width:390,height:844} : {width:1366,height:768},
    timezoneId:'Europe/London', serviceWorkers:'block', offline:true });
  const html = fs.readFileSync(path.join(dir, tool+'.html'), 'utf8');
  const errors = [];
  let probe = false;
  await ctx.route('**/*', r => {
    if (r.request().url() !== origin + tool + '.html') return r.abort();
    // Expose closure-local methods on the final isolated load solely for the exhaustive matrix.
    const body = probe && quick ? html.replace('function missedLessons(n,w){',
      'Object.assign(window,{PRELOAD,lessonCode,catchupSheetLink});function missedLessons(n,w){') : html;
    return r.fulfill({body, contentType:'text/html;charset=utf-8'});
  });
  try {
    const p=await ctx.newPage();
    p.on('pageerror',e=>errors.push(e.message));
    await p.clock.setFixedTime(new Date('2026-11-25T09:05:00Z'));
    await p.addInitScript(()=>localStorage.setItem('mbm_page_tour_done_v1','1'));
    await p.goto(origin + tool + '.html');
    async function show({code, absent, history=false, extras={}, links={}, pack}={}) {
      await p.evaluate(({code, absent, history, extras, links, pack})=>{
        const base={path:'BUILD',subj:'Science',lesson:1};
        const marks={'4|Monday|3|Pupil 1':{...base,state:'missed',code}};
        const key='4|Monday|3|1'+(history?'|2026-01-05':'');
        const tallies=absent?{[key]:{...base,state:'absent',code:absent,...extras}}:{};
        localStorage.setItem('mbm_exit_tally_v1',JSON.stringify(tallies));
        localStorage.setItem('mbm_catchup_tracker_v1',JSON.stringify({pupils:{BUILD:['Pupil 1']},marks,links}));
        if(pack)localStorage.setItem('mbm_term_pack_override_v1',JSON.stringify({termCode:'A2',preload:pack}));
        else localStorage.removeItem('mbm_term_pack_override_v1');
      },{code,absent,history,extras,links,pack});
      await p.reload();
      return p.evaluate(quick=>{
        const state=()=>['mbm_exit_tally_v1','mbm_catchup_tracker_v1'].map(k=>localStorage.getItem(k)).join('|');
        const before=state();
        if(quick) document.getElementById('absence-refresh').click();
        else {
          document.getElementById('morningCheckinDetails').open=true;
          document.querySelector('[data-cu-filter="open"]').click();
        }
        const box=document.querySelector(quick?'#absenceCards':'#morningReadyList');
        if(before!==state())throw Error('Reading an absence changed a mark');
        return {label:box.textContent, urls:Array.from(box.querySelectorAll('a'),a=>a.href)};
      },quick);
    }
    const expect=async(opts,codes)=>{
      const {label,urls}=await show(opts);
      assert.deepEqual(urls.map(u=>u.split('/').pop()),codes.map(c=>c+'.html'),tool);
      for(const c of codes)assert(label.includes(c),tool+' label '+c);
    };
    await expect({code:scheduled},[scheduled]);
    await expect({code:substitute},[substitute]);
    await expect({absent:substitute,extras:{lessonDate:'2026-11-23',termCode:'A2'}},[substitute]);
    const fallback=(await show()).urls;
    assert.equal(fallback.length,1);
    for(const extras of [{lessonDate:'2026-01-05'},{mockWeekNoCatchup:true},{termCode:'S1'}])
      assert.deepEqual((await show({absent:substitute,extras})).urls,fallback);
    const historical=await show({absent:substitute,history:true});
    assert(historical.urls.includes(fallback[0]));
    if(quick) assert.equal(historical.urls.length,2);
    const custom='https://example.org/staff';
    for(const key of [slot,'4|ALL|Science|1'])
      assert.deepEqual((await show({code:substitute,links:{[key]:custom}})).urls,[custom]);
    assert.deepEqual((await show({code:substitute,links:{[slot]:'javascript:void(0)'}})).urls,[]);
    assert.deepEqual((await show({code:substitute,pack:{[slot]:custom}})).urls,[custom]);
    assert.deepEqual((await show({code:substitute,pack:{}})).urls,[]);
    probe=true;
    await show();
    const matrix=await p.evaluate(quick=>{
      let drive=0,publicCount=0;
      const bad=[],friday=[],previous=[];
      for(const [k,orig] of Object.entries(PRELOAD)){
        const [w,g,s,n]=k.split('|');
        const code=quick ? lessonCode(+w,g,s,+n,+n) : (activeSlotCodes()[k]||lessonCodeCalendar(+w,g,s,+n,+n));
        const resolve=c=>quick ? catchupSheetLink(k,[w,'ALL',s,n].join('|'),c,{}) : safeCatchupSheetUrl(+w,g,s,+n,{},c);
        if(resolve('UNKNOWN_A2_W99')!==orig)bad.push(k+' fallback');
        if(orig.startsWith('https://drive.google.com/')){
          drive++;
          if(resolve(code)!==orig)bad.push(k+' Drive');
        }else{
          publicCount++;
          const name=code.replace(/ /g,'_')+'.html',u=resolve(code);
          if(!orig.endsWith('/'+name))previous.push(k);
          if(!u.startsWith('https://madebymatt.uk/Lessons/')||!u.endsWith('/'+name))bad.push(k+' '+code+' '+u);
        }
        if(['3|LAUNCH|Careers|1','3|GROW|Humanities|1','3|BUILD|Vocational|1'].includes(k))friday.push(code);
      }
      return {drive,publicCount,bad,friday,previous:previous.length};
    },quick);
    assert.deepEqual(matrix.bad,[]);
    assert.equal(matrix.drive,44);
    assert.equal(matrix.publicCount,156);
    assert.deepEqual(matrix.friday.sort(),['CAREERS_LAUNCH_A2_W02','HUM_GROW_A2_W02','VOC_BUILD_A2_W02']);
    assert.deepEqual(errors,[]);
    console.log(tool, matrix.previous, 'calendar differences corrected. All 156 public and 44 Drive slots passed.');
  } finally { await ctx.close(); }
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || undefined});
  try {for(const tool of ['My_tools','Quick_capture'])await run(browser,tool);}
  finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
