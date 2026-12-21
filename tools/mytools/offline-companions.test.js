// Real workers and an isolated origin, with the same navigation adapter as publication.
const assert=require('node:assert/strict'),http=require('node:http'),fs=require('node:fs'),path=require('node:path');
const {chromium}=require('playwright');
const dir=path.resolve('kits/class_tools');
const names=["Requests.html","Coverage_map.html","Catch_up_Tracker.html","Quick_capture.html","Missed_last_week.html","Retrieval_builder.html","Class_record.html","Pupil_overview.html","Award_tracker.html","Practical_log.html","Class_names.html"];
let broken=false;
const server=http.createServer((req,res)=>{
  const name=new URL(req.url,'http://localhost/').pathname.slice(1);
  if(![...names,'My_tools.html','my_tools_sw.js'].includes(name)){res.writeHead(404);res.end();return;}
  if(broken && name==='Class_names.html'){res.writeHead(404);res.end();return;}
  let data=fs.readFileSync(path.join(dir,name),'utf8');
  if(name.endsWith('.html')){
    const n=data.lastIndexOf('</body>');
    data=data.slice(0,n)+'<script defer src="/Lessons/assets/catalogue/lesson-navigation.js"></script>'+data.slice(n);
  }
  if(broken && name==='Requests.html')data+='<p>Unexpected extra text</p>';
  res.writeHead(200,{'Content-Type':name.endsWith('.js')?'text/javascript':'text/html; charset=utf-8'});
  res.end(data);
});
(async()=>{
  const browser=await chromium.launch();
  try{
    await new Promise(r=>server.listen(0,'127.0.0.1',r));
    const root='http://127.0.0.1:'+server.address().port+'/';
    const context=await browser.newContext({viewport:{width:390,height:844}});
    const p=await context.newPage();
    const errors=[];
    p.on('pageerror',e=>errors.push(e.message));
    await p.goto(root+'My_tools.html');
    await p.evaluate(()=>{
      localStorage.setItem('test-device-record','fictional-only');
      document.getElementById('offlineHubDetails').open=true;
    });
    await p.waitForFunction(()=>document.getElementById('mbmToolsReport').textContent.startsWith('0 of'));
    const run=async id=>{
      await p.evaluate(id=>document.getElementById(id).click(),id);
      await p.waitForFunction(()=>!document.getElementById('mbmSaveTools').disabled,null,{timeout:80000});
      return p.locator('#mbmToolsReport').textContent();
    };
    const inventory=()=>p.evaluate(async()=>{
      let urls=[];
      for(const k of await caches.keys())if(k.startsWith('mbm-offline-tool-v1:'))
        for(const req of await (await caches.open(k)).keys())urls.push(req.url);
      return urls.sort();
    });
    assert.deepEqual(await inventory(),[]);
    assert.match(await run('mbmSaveTools'),/^11 of 11/);
    const expected=names.map(n=>root+n).sort();
    assert.deepEqual(await inventory(),expected);
    console.log('PASS exactly 11 canonical pages opted in');
    broken=true;
    assert.match(await run('mbmSaveTools'),/^9 of 11/);
    assert.deepEqual(await inventory(),expected);
    const tool=await context.newPage();
    tool.on('pageerror',e=>errors.push(e.message));
    assert.equal((await tool.goto(root+'Class_names.html')).status(),404);
    console.log('PASS changed and missing files refused without deleting previous copies');
    broken=false;
    await context.setOffline(true);
    for(const name of names){
      const r=await tool.goto(root+name+'?source=offline-test',{waitUntil:'domcontentloaded',timeout:12000});
      assert(r.fromServiceWorker(),name);
      assert.equal(r.status(),200);
      await tool.locator('#mbmTermBadge').waitFor({state:'attached',timeout:6000});
      assert(!await tool.getByText('Unexpected extra text').count());
      assert.equal(await tool.evaluate(()=>localStorage.getItem('test-device-record')),'fictional-only');
      console.log('PASS offline',name);
    }
    await tool.close();
    await context.setOffline(false);
    p.once('dialog',d=>d.dismiss());
    await run('mbmRemoveTools');
    assert.deepEqual(await inventory(),expected);
    p.once('dialog',d=>d.accept());
    assert.match(await run('mbmRemoveTools'),/removed/);
    assert.deepEqual(await inventory(),[]);
    assert.equal(await p.evaluate(()=>localStorage.getItem('test-device-record')),'fictional-only');
    assert.deepEqual(errors,[]);
    console.log('PASS cancellation, removal and untouched device record');
  }finally{server.close();await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
