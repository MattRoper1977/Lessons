// Recover the historical addresses from the audited source locally. Never print them.
import {execFileSync} from 'node:child_process';
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import {handle} from './handler.mjs';
const prior=process.argv[2];
assert.match(prior,/^[0-9a-f]{40}$/);
const base=JSON.parse(execFileSync('git',['show',prior+':resources.json'],{maxBuffer:8*1024*1024}));
const m=JSON.parse(fs.readFileSync('dist/manifest.json'));
const origin='https://madebymatt.uk';
const env={ASSETS:{async fetch(r){
 const url=new URL(r.url);
 assert.match(url.pathname,/^\/[a-f0-9]{64}-\d+\.bin$/);
 return new Response(fs.readFileSync('dist/assets'+url.pathname));
}}};
const gone=new Set();
function collect(x) {
 if(typeof x==='string'&&x.startsWith('Humanities/Teaching_Packs/')&&/\.(pdf|pptx|docx)$/.test(x)&&!Object.hasOwn(m.routes,'/Lessons/'+x))gone.add(x);
 else if(x&&typeof x==='object')Object.values(x).forEach(collect);
}
collect(base);
assert.equal(gone.size,8);
const seen=new Set(),hash=b=>createHash('sha256').update(b).digest('hex');
const stop=()=>{throw Error('unexpected fallback')};
for(const old of gone){
 const url=origin+'/Lessons/'+old.split('/').map(encodeURIComponent).join('/')+'?download=1';
 const req=(method='GET',headers={})=>handle(new Request(url,{method,headers}),env,m,stop);
 const res=await req();
 assert.equal(res.status,200);
 const filename=res.headers.get('content-disposition').match(/filename="([^"]+)"/)[1];
 assert.equal(filename.split('.').at(-1),old.split('.').at(-1));
 const dest='/Lessons/'+old.slice(0,old.lastIndexOf('/')+1)+filename;
 assert(Object.hasOwn(m.routes,dest));
 const bytes=Buffer.from(await res.arrayBuffer());
 assert.equal(hash(bytes),m.routes[dest][1]);
 seen.add(dest);
 assert.equal((await req('HEAD')).headers.get('etag'),res.headers.get('etag'));
 assert.equal((await req('GET',{'If-None-Match':res.headers.get('etag')})).status,304);
 const partial=await req('GET',{Range:'bytes=0-7'});
 assert.equal(partial.status,206);
 assert.deepEqual(Buffer.from(await partial.arrayBuffer()),bytes.subarray(0,8));
 const missing=await handle(new Request(url),{ASSETS:{fetch:()=>new Response(null,{status:404})}},m,stop);
 assert.equal(missing.status,502);
}
assert.equal(seen.size,8);
console.log('PASS 8 old bookmarks, exact bytes, HEAD, ranges, validators, safe replacement filenames and missing parts');
