// Offline preview. All records below are synthetic. No printer or school profile needed.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const source = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
const home = 'https://packs.test/My_tools.html';
async function run(browser, width) {
 const ctx = await browser.newContext({viewport:{width,height:width<600?844:768},timezoneId:'Europe/London',offline:true,serviceWorkers:'block'});
 const errors=[];
 await ctx.route('**/*', r=>r.request().url()===home?r.fulfill({path:source}):r.abort());
 const p=await ctx.newPage();
 p.setDefaultTimeout(6000);
 p.on('pageerror',err=>errors.push(err.message));
 await p.clock.setFixedTime(new Date('2027-02-22T11:10:00Z'));
 await p.addInitScript(()=>{
  if(location.protocol!=='https:')return;
  localStorage.setItem('mbm_page_tour_done_v1','1');
  localStorage.setItem('mbm_term_config_v1',JSON.stringify({termCode:'S2',w1Monday:'2027-02-22',weeksCount:5,skipW1Mon:false}));
  localStorage.setItem('mbm_catchup_tracker_v1',JSON.stringify({pupils:{BUILD:['Pupil 1','Pupil 4','Pupil 7'],GROW:['Pupil 3','Pupil 5'],LAUNCH:['Pupil 2','Pupil 6']},marks:{},links:{}}));
  localStorage.setItem('mbm_pupil_profile_v1',JSON.stringify({pupils:{1:{group:'BUILD',tier:'Supported',note:'PrivateTestOnly',adapt:['Large print','Word bank']},4:{group:'BUILD',tier:'Independent'},7:{group:'BUILD',tier:'Aspire'}}}));
  // The mark has its own id from the start. Without one, the page gives it one when it files its safety copy, a second or more after opening.
  localStorage.setItem('mbm_exit_tally_v1',JSON.stringify({'1|Monday|3|4':{state:'absent',termCode:'S2',uid:'tly-made-up-1'}}));
 });
 await p.goto(home);
 const original=await p.evaluate(()=>[KEYS.profile,KEYS.tally,KEYS.subjectSettings].map(k=>localStorage.getItem(k)));
 const desk=p.locator('#teachingDay'),f=p.frameLocator('#mbmSpringPackDialog iframe');
 const ready=()=>f.locator('#preview:enabled').waitFor();
 const close=async()=>{await f.locator('#close').click();await p.locator('#mbmSpringPackDialog').waitFor({state:'detached'})};
 const select=async k=>{await f.locator('#lesson').selectOption(k);await ready();await f.locator('#rows h2').filter({hasText:k}).first().waitFor()};
 const print=f.locator('#printArea');
 const preview=async()=>{await f.locator('#preview').click();await f.locator('#printArea article').first().waitFor()};
 const summary=await p.evaluate(()=>{
   const codes=[], skipped=[];
   for(let w=1;w<=5;w++)for(const day of DAYS)for(const s of schoolSlots(lessonDate(w,day),times)){
    const c=c1SlotTaughtInfo(s,s.path).taughtCode;
    (mbmPupilPrint.available(s)?codes:skipped).push(c)
   }
   return [codes.length,new Set(codes).size,skipped]
 });
 assert.deepEqual(summary,[133,133,['RSE_LAUNCH_S2_W01','RSE_LAUNCH_S2_W02','RSE_LAUNCH_S2_W04']]);
 await desk.getByRole('button',{name:'Print pupil packs',exact:true}).click();
 await ready();
 assert.match(await f.locator('#summary').innerText(),/Pupil 4 .*out|Pupil 4 on hold/);
 assert.equal(await f.locator('.card').count(),2);
 assert.equal(await f.locator('#row0 .tier select').inputValue(),'0');
 assert.equal(await f.locator('#row1 .tier select').inputValue(),'2');
 await preview();
 const txt=await print.innerText();
 assert.match(txt,/SCI_BUILD_S2_W01_L1/);
 assert.doesNotMatch(txt,/STAFF ONLY|PrivateTestOnly|Pupil 4|Spring 1/);
 assert.equal(await f.locator('#printArea article.large').count(),1);
 assert.equal(await f.locator('#printArea article').count(),2);
 assert.equal(await f.locator('#printArea article.large .number:visible').count(),3);
 assert.equal(await f.locator('#printArea article').first().locator('.number:visible').allTextContents().then(xs=>xs.join(',')),'1,2,3');
 await f.locator('#back').click();
 await f.locator('#row1 .tier select').selectOption('1');
 await preview();
 assert.equal(await f.locator('#printArea article').count(),2);
 await f.locator('#back').click();
 // Prevent an out-of-date class selection from printing.
 await p.evaluate(()=>{const t=JSON.parse(localStorage.getItem(KEYS.tally));t['1|Monday|3|7']={state:'absent',termCode:'S2'};localStorage.setItem(KEYS.tally,JSON.stringify(t));mbmDataVer++});
 await f.locator('#preview').click();
 assert.match(await f.locator('#message').innerText(),/Refresh before printing/);
 assert.equal(await f.locator('#printArea article').count(),0);
 await p.evaluate(t=>{localStorage.setItem(KEYS.tally,t);mbmDataVer++},original[1]);
 await close();
 await p.evaluate(()=>mbmPupilPrint.slot(schoolSlots(new Date(),times)[2],1));
 await ready();
 assert.equal(await f.locator('.card').count(),1);
 await close();
 await desk.getByRole('button',{name:'Spring 2',exact:true}).click();
 await p.locator('#mbmSpring2Menu').getByRole('button',{name:'Spring 2 packs'}).click();
 await ready();
 assert.equal(await f.locator('#lesson option').count(),133);
 await select('SCI_BUILD_S2_W02_L1');
 await preview();
 assert.match(await print.innerText(),/Never look at the Sun/);
 assert.doesNotMatch(await print.innerText(),/Strong purple|Very pale purple/);
 await f.locator('#back').click();
 await select('RSE_LAUNCH_S2_W03');
 await preview();
 assert.match(await print.innerText(),/Letter from W/);
 assert.doesNotMatch(await print.innerText(),/Letter from X|Letter from Y|STAFF ONLY/);
 await f.locator('#back').click();
 await f.locator('.fullLetters').first().check();
 await preview();
 assert.match(await f.locator('#printArea article').first().innerText(),/Letter from X/);
 assert.doesNotMatch(await f.locator('#printArea article').last().innerText(),/Letter from X/);
 await f.locator('#back').click();
 assert(await f.locator('body').evaluate(el=>el.ownerDocument.documentElement.scrollWidth<=el.clientWidth+1));
 await p.evaluate(()=>document.documentElement.dataset.privacyShield='on');
 await p.locator('#mbmSpringPackDialog').waitFor({state:'detached'});
 assert.equal(await p.locator('a[href*="Spring_2_Staff_"]:visible').count(),0);
 await p.evaluate(()=>{document.documentElement.dataset.privacyShield='off';mbmPupilPrint.browse()});
 await ready();
 assert.equal(await f.locator('#lesson option').count(),208);
 await select('SCI_BUILD_S1_W05_P1');
 await preview();
 assert.match(await print.innerText(),/SCI_BUILD_S1_W05_P1/);
 assert.doesNotMatch(await print.innerText(),/Spring 2/);
 await close();
 assert.deepEqual(await p.evaluate(()=>[KEYS.profile,KEYS.tally,KEYS.subjectSettings].map(k=>localStorage.getItem(k))),original);
 assert.deepEqual(errors,[]);
 await ctx.close();
 console.log('PASS Spring 2 packs, absences, single pupil, stale preview, privacy, quiet and Spring 1 at '+width);
}
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined});
 try{for(const w of [1366,390])await run(browser,w)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
