// Run the real UI offline. Drive, clock failures and setup files are synthetic.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const path = require('node:path');
const source = path.resolve(process.argv[2] || 'kits/class_tools/My_tools.html');
// These pages refuse eval, and Playwright's own waitForFunction needs it for every look after the first. Ask afresh each time.
async function until(page, what, look, arg) {
  for (const end = Date.now() + 30000; Date.now() < end; await new Promise(r => setTimeout(r, 50))) if (await page.evaluate(look, arg)) return;
  throw new Error('Waited 30 seconds for ' + what);
}
(async () => {
  const browser = await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH});
  try {
    for (const [width,term] of [[390,'A2'],[1366,'S1']]) {
      const p = await browser.newPage({viewport:{width,height:800}});
      const errors = [];
      p.on('pageerror',e=>errors.push(e.message));
      const origin = 'https://test.invalid/My_tools.html';
      await p.route('**/*',r=>r.request().url()===origin ?
        r.fulfill({path:source,contentType:'text/html'}) : r.abort());
      await p.goto(origin);
      await until(p,'the setup pack tools',()=>!!window.__mbmBuildSetupPack);
      const passed = await p.evaluate(async term=>{
        let n=0;
        const check=(v,t)=>{if(!v) throw Error(t);n++};
        if(term==='S1')check(window.mbmTerm.switchTo('S1').ok,'switch term');
        const btn=document.getElementById('mbmExportSetupPackBtn');
        const status=document.getElementById('mbmSetupPackStatusMsg');
        const filename='MBM_SETUP_PACK.json';
        const pack=window.__mbmBuildSetupPack(null);
        check(pack.periods.length===6 && pack.week.length>20,'ordinary timetable');
        const th=pack.week.filter(r=>r.day==='Thu');
        check(th.some(r=>r.period===6)===(term==='S1'),'Thursday P6');
        const saved=localStorage.getItem(TIMES), old=times;
        const clock=structuredClone(times);
        clock.starts[0]='09:31'; clock.ends[1]='10:48';
        times=clock; localStorage.setItem(TIMES,JSON.stringify(clock));
        const test=window.__mbmBuildSetupPack(null);
        check(test.periods[0].start==='09:31' && test.dayExtras.some(x=>x.label==='Break' && x.start==='10:48'),'saved times');
        check(window.__mbmBuildTodaySchoolCsv().includes('09:31'),'CSV follows saved clock');
        localStorage.setItem(TIMES,saved); times=old;
        const sentinel='mbm_exit_tally_v1';
        localStorage.setItem(sentinel,'{}');
        const fire=async()=>{
          btn.click(); btn.click();
          for(let i=0;i<200 && btn.disabled;i++)await new Promise(r=>setTimeout(r,5));
          check(!btn.disabled && !document.getElementById('mbmCopyTodayCsvBtn').disabled,'restored buttons');
          return status.textContent;
        };
        const cases=['ok','new','duplicate','renamed','copy','unreadable','bad-json','bad-schema','bad-period','bad-date',
          'private','listing','incomplete','drift','moved','access','clock','readback','unreadable-after','wrong-id','failed-write','changed-after'];
        for(const kind of cases){
          let writes=0, reads=0, lists=0, got, options, target;
          const current=structuredClone(pack);
          current.packVersion=7;
          current.settings={compact:true,nested:{zoom:2}};
          current.terms.push({termCode:'SU2',week1Monday:'2027-06-07',weeksCount:7});
          current.links.lessonsHub='https://test.invalid/lessons/';
          if(kind==='bad-schema')current.schema='unknown';
          if(kind==='bad-period')current.periods[0].end='27:00';
          if(kind==='bad-date')current.terms[0].week1Monday='bad';
          if(kind==='private')current.settings.pupils=[];
          if(kind==='clock')localStorage.setItem(TIMES,'{}');
          const entry={id:'a',version:'41',name:filename,mimeType:'application/json'};
          window.__mbmDriveLive={
            getState:()=>({cfg:{folderId:'test'},hasTokenInMemory:true,hasFullDriveScope:kind!=='access'}),
            listDriveFolderItems:async(f,opt)=>{
              lists++;
              if(!opt.completeSetupList||kind==='listing')throw Error('listing');
              if(kind==='incomplete')return [null];
              if(kind==='new' && !writes)return [];
              if(kind==='duplicate')return [entry,{...entry,id:'b'}];
              if(kind==='copy')return [{...entry,name:'Copy of '+filename}];
              if(kind==='renamed')return [{...entry,name:'MBM_SETUP_PACK (2).json'}];
              if(lists>1 && kind==='drift')return [{...entry,version:'42'}];
              if(lists>1 && kind==='moved')return [];
              return [{...entry,version:writes?(kind==='changed-after'?'43':'42'):'41'}];
            },
            downloadDriveText:async()=>{
              reads++;
              if(kind==='unreadable'||(writes&&kind==='unreadable-after'))throw Error('read');
              if(kind==='bad-json')return '{';
              return writes && kind!=='readback'?got:JSON.stringify(current);
            },
            uploadBinaryToDriveFolder:async(f,name,blob,mime,id,opt)=>{
              writes++; options=opt; target=id;
              if(kind==='failed-write')throw Error('write');
              got=await blob.text();
              return {id:kind==='wrong-id'?'b':'a',version:'42'};
            }
          };
          const msg=await fire();
          localStorage.setItem(TIMES,saved);
          if(kind==='ok'||kind==='new'){
            check(writes===1 && /Drive copy checked/.test(msg) && /unconfirmed/.test(msg),kind+' status');
            const v=JSON.parse(got);
            if(kind==='ok'){
              check(target==='a'&&reads===2&&options.checkedSetup.version==='41'&&v.packVersion===8,'update readback');
              check(v.settings.nested.zoom===2 && v.links.lessonsHub===current.links.lessonsHub &&
                 v.terms.some(t=>t.termCode==='SU2'),'retain links, settings and terms');
            }else check(options.newSetupOnly&&!target&&reads===1&&v.packVersion===1,'create only');
          }else if(['readback','unreadable-after','wrong-id','failed-write','changed-after'].includes(kind)){
            check(writes===1 && msg.startsWith('Update unconfirmed'),kind+' uncertain');
          }else check(!writes && msg.startsWith('Stopped before writing'),kind+' refusal');
        }
        window.__mbmDriveLive=null;
        const offline=await fire();
        check(offline.startsWith('Download requested'),'offline fallback');
        check(localStorage.getItem(sentinel)==='{}','untouched marks');
        return n;
      },term);
      assert.deepEqual(errors,[]);
      console.log(term,width,passed,'setup checks passed');
      await p.close();
    }
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
