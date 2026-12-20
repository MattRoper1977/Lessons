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
assert.equal(file.bytes,1002147146);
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

for(const tail of ['absent.pdf','absent.pptx','absent.docx','other.txt','%2Ftest.pdf']){
 const url=origin+'/Lessons/Humanities/Teaching_Packs/'+tail;
 const req=new Request(url);
 const res=await handle(req,env,file,r=>{assert.equal(req,r);return new Response('origin')});
 assert.equal(await res.text(),'origin');
}

// An unavailable private replacement must not serve a stale original.
{
 const guarded = new Set([
  "063074ca33cd0d5e27c80a1b5bd840b0c20f0c42c4af0080bfba0353a2d4e861",
  "a9052acecf72e337043f2e12fba1eee2b1521b305f1539780a89a5be26f7f9c5",
  "ca6d161ea11bd57c6e07eb10380650eea0f8145eb84bfd32d2d6b193a9ffef36",
  "71a8c1ea763276460df31bf6cb7ec45358d9055205db58eb064251a752031310",
  "199541902bf567424dcdd84d9e8635c5f046a7245f92c4446f7cb0b83d1d4445",
  "2718f82fec26ef797925759cf8a252e349a9a8ba23ecf378c27d418351a1da11",
  "8be77c9910ca220ffab318405de0cb18c368c71a7abd23c3793c0c91a5d8d794",
  "06343a00133e540fe965452a7584f917cd5381244ab3d0b8b8f554fad52a7c72",
  "7d1847185490ff9e4a65cdfb0ec79db61dfb99d0b1b0ec855f7b47aa3f9a9621",
  "fec165e36704f9859311a0b55e26d4ec45790aae5d7cc7b14e6026206a82095d",
  "ee73560e5db217cbb9b2fa251055ff2d459bc4a718e49b6995bd4ca0361e7d02",
  "ef57de1400a162a050df6d99a0eecb4fc05d0e5459d667245cb7a5950b33e72b",
  "5833aa39db61fdaa2c8d8e3c4292d27e5a39e277c5b0d1cec0f323a6424c7ba8",
  "54b70251bd2da2036cf1893760ce47202a4d816b0b73d99c7c166551612a9344",
  "3660550e55427c4b53c4405a6ecb1689be3137a7bb443ea3be884b5f66e1284b",
  "de3245a01a0498ee609caa7896cda10192de6ee37a5a14d081af804c3a0e9efd",
  "543dc9aa6b90afcf43119758ce53ee85328ee16fea639d30fdcb195aca3ccc3c",
  "7380840de80c801688ce48630258e080fe039c2bf0ce3dbed69539390c4e9981",
  "c42150a850c617fa51cafe830063848205456b2caa08cbfaa45bb2a179f38906",
  "92656292f26b6506b31bd8a3932d123dd6c25a1cee97b237738381ef0afc8316",
  "e056700f00266f4ee19994fb93e8b753cabc94c0a8dec182823a6c37541a9502",
  "2871924681593d3e7e37393ce72077f19652865cf0c0691e3d138d4853dfc64b",
  "019f7779eb8e16a4a5874644aaa7d6521449ca7db049be2dbfe67e6f759c1869"
]);
 const missing={ASSETS:{fetch:()=>new Response(null,{status:404})}};
 const short={ASSETS:{fetch:()=>new Response(new Uint8Array(1))}};
 let reviewed=0, normal=0;
 for(const [key,[,digest]] of Object.entries(file.routes)){
  const req=new Request(origin+encode(key));
  if(guarded.has(digest)){
   for(const failed of [missing,short]){
    const answer=await handle(req,failed,file,unexpected);
    assert.equal(answer.status,502);
    assert.equal(answer.headers.get('cache-control'),'no-store');
   }
   reviewed++;
  }else if(!normal){
   const pass=await handle(req,missing,file,()=>new Response('origin'));
   assert.equal(await pass.text(),'origin');
   normal++;
  }
 }
 assert.equal(reviewed,23);
 assert.equal(normal,1);
 console.log('PASS. All 23 corrected files reject missing or incomplete storage. Unaffected fallback preserved.');
}
