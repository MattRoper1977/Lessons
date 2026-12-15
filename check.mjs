import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import {handle,rangeOf} from './handler.mjs';
import {RELEASE} from './build.mjs';
const file=JSON.parse(fs.readFileSync('dist/manifest.json'));
const origin='https://madebymatt.uk', staging='https://mbm-lesson-downloads.example';
const env={ASSETS:{async fetch(r){
  const url=new URL(r.url);
  assert.match(url.pathname,/^\/[a-f0-9]{64}-\d+\.bin$/);
  assert.equal(url.search,'');
  for(const h of ['authorization','cookie','referer'])assert(!r.headers.has(h));
  return new Response(fs.readFileSync('dist/assets'+url.pathname));
}}};
const unexpected=()=>{throw Error('Origin request from download route')};
const get=(path,init={})=>handle(new Request(origin+path,init),env,file,unexpected);
const sha=x=>createHash('sha256').update(x).digest('hex');
const encode=p=>p.split('/').map(encodeURIComponent).join('/');
assert.equal(file.tree,RELEASE);
assert.equal(file.count,5086);
assert.equal(file.bytes,1035505987);
let files=0,total=0,edge=0,pdfs=0,encoded=0;
for(const [p,[n,digest]] of Object.entries(file.routes)){
  const path=encode(p);
  const q=path+'?download=1&v=2';
  const result=await get(q,{headers:{cookie:'fake',authorization:'test-only',referer:'https://example.invalid/'}});
  assert.equal(result.status,200,p);
  assert.equal(result.headers.get('X-MBM-Store'),RELEASE);
  assert.equal(+result.headers.get('content-length'),n);
  const bytes=Buffer.from(await result.arrayBuffer());
  assert.equal(bytes.length,n,p);
  assert.equal(sha(bytes),digest,p);
  assert.deepEqual(bytes,fs.readFileSync('downloads/'+p.slice('/Lessons/'.length)),p);
  const head=await get(path,{method:'HEAD'});
  assert.equal(+head.headers.get('content-length'),n);
  assert.equal(head.body,null);
  if(p.endsWith('.pdf')||n>file.chunk){
    const start=n>file.chunk?file.chunk-8:0, end=Math.min(n-1,start+31);
    const partial=await get(q,{headers:{range:'bytes='+start+'-'+end}});
    assert.equal(partial.status,206);
    assert.equal(partial.headers.get('content-range'),'bytes '+start+'-'+end+'/'+n);
    assert.deepEqual(Buffer.from(await partial.arrayBuffer()),bytes.subarray(start,end+1));
    if(n>file.chunk)edge++;
    if(p.endsWith('.pdf')){assert.equal(result.headers.get('content-type'),'application/pdf');pdfs++}
  }
  if(p!==path)encoded++;
  files++;total+=bytes.length;
}
assert.equal(files,file.count);assert.equal(total,file.bytes);
const sample=encode(Object.keys(file.routes)[0]);
const head=await get(sample,{method:'HEAD'});
assert.equal((await get(sample,{headers:{'If-None-Match':head.headers.get('etag')}})).status,304);
assert.equal((await get(sample,{headers:{Range:'bytes=0-10','If-Range':'"old"'}})).status,200);
assert.equal((await get(sample,{headers:{Range:'bytes=999999999-'}})).status,416);
assert.deepEqual(rangeOf('bytes=-5',12),[7,11,206]);
assert.deepEqual(rangeOf('bytes=9-',12),[9,11,206]);
assert.deepEqual(rangeOf('bytes=-0',12),[0,0,416]);
assert.deepEqual(rangeOf('bytes=1-3,5-7',12),[0,11,200]);
for(const path of ['/Lessons/','/Lessons/subject.html?subject=science','/Lessons/kits/class_tools/My_tools.html','/spring-1/','/Lessons/no-file.pdf','/Lessons/%ZZ','/Lessons/a%2Fb.zip']){
 const req=new Request(origin+path);
 const pass=await handle(req,env,file,async actual=>{assert.equal(actual,req);return new Response('original')});
 assert.equal(await pass.text(),'original');
 assert.equal((await handle(new Request(staging+path),env,file,unexpected)).status,404);
}
assert.equal((await handle(new Request(staging+sample),{ASSETS:{fetch:()=>new Response(null,{status:404})}},file,unexpected)).status,502);
console.log('PASS', JSON.stringify({files,total,encoded,pdfs,edge,head:files,queries:files}));
