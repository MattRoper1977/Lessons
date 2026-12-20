// Static assets are private to this binding. Only the reviewed original paths resolve.
// No cookies, user-supplied origins, query values or credentials go to storage.
const types={pdf:'application/pdf',zip:'application/zip',docx:'application/vnd.openxmlformats-officedocument.wordprocessingml.document',pptx:'application/vnd.openxmlformats-officedocument.presentationml.presentation'};
export function rangeOf(raw,n){
  if(!raw)return [0,n-1,200];
  const match=/^bytes=(\d*)-(\d*)$/i.exec(raw.trim());
  // HTTP allows a server to ignore an invalid or multi-range request.
  if(!match || !(match[1]||match[2]))return [0,n-1,200];
  const start=match[1]?Number(match[1]):Math.max(0,n-Number(match[2]));
  const end=match[1]&&match[2]?Math.min(n-1,Number(match[2])):n-1;
  if(start>=n || end<start)return [0,0,416];
  return [start,end,206];
}
function original(request,url,origin){
  if(url.hostname==='madebymatt.uk' && url.protocol==='https:')return origin(request);
  return new Response('No matching download',{status:404,headers:{'Cache-Control':'no-store'}});
}
// Only these eight exact retired path digests can select a reviewed replacement.
const formerDownloads = Object.freeze({
  "7a92154e20dd9a157e4cc0c5415e6b05b1e172cc38f70de173bbb18000456066": "/Lessons/Humanities/Teaching_Packs/BUILD/Week_14/BUILD_Humanities_Autumn2_W14_Industry_And_Nature_The_Estuary_Story.pdf",
  "dbf8ab48b31720d2abf6378c7246fb0b482b5bc2b5cb8d5ce953e623a2d62683": "/Lessons/Humanities/Teaching_Packs/BUILD/Week_14/BUILD_Humanities_Autumn2_W14_Industry_And_Nature_The_Estuary_Story.pptx",
  "44e6f42dca3f8a9593b1a08961166edfcfdc8ae550ae21c9602ce304ba75cdec": "/Lessons/Humanities/Teaching_Packs/BUILD/Week_14/BUILD_Humanities_Autumn2_W14_Industry_And_Nature_The_Estuary_Story_Pupil.docx",
  "c190467a8696d767d94a17f0f57f1c54b1c697b9df2b2e4c7ccbb13b5ddc5339": "/Lessons/Humanities/Teaching_Packs/BUILD/Week_14/BUILD_Humanities_Autumn2_W14_Industry_And_Nature_The_Estuary_Story_Pupil.pdf",
  "e7839e3c203b33ad24173a45b2a6383fb0d6bc34e0f9d0c8bf2a2d66c0424daf": "/Lessons/Humanities/Teaching_Packs/BUILD/Week_9/BUILD_Humanities_Autumn2_W9_Meet_The_Lower_River.pdf",
  "dbaf36ab36eddcac406e9f94092a3431a0a6d12eb7f605dc61a542c4706a1078": "/Lessons/Humanities/Teaching_Packs/BUILD/Week_9/BUILD_Humanities_Autumn2_W9_Meet_The_Lower_River.pptx",
  "775d01f178425ccb0422d4caa8be5d05a523431e693ce7581a7a6f629b7871a5": "/Lessons/Humanities/Teaching_Packs/BUILD/Week_9/BUILD_Humanities_Autumn2_W9_Meet_The_Lower_River_Pupil.docx",
  "15c778697ed4558e1761f7f0f8735b6a926cc4a089dc43c4566e39ac0562fe31": "/Lessons/Humanities/Teaching_Packs/BUILD/Week_9/BUILD_Humanities_Autumn2_W9_Meet_The_Lower_River_Pupil.pdf"
});
// A missing corrected object must never fall back to an older unreviewed copy.
const privateReplacements = new Set([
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
export async function handle(request,env,manifest,origin=fetch){
  const url=new URL(request.url);
  if(!['GET','HEAD'].includes(request.method) || !url.pathname.startsWith('/Lessons/') || /%2f|%5c/i.test(url.pathname))return original(request,url,origin);
  let key;
  try {key=decodeURIComponent(url.pathname)}catch{return original(request,url,origin)}
  let renamed=false;
  if(!Object.hasOwn(manifest.routes,key)){
    if(!key.startsWith('/Lessons/Humanities/Teaching_Packs/') || key.length>480 || !/\.(pdf|pptx|docx)$/.test(key))return original(request,url,origin);
    const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(key));
    const id=Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
    if(!Object.hasOwn(formerDownloads,id))return original(request,url,origin);
    key=formerDownloads[id];
    renamed=true;
    if(!Object.hasOwn(manifest.routes,key))return new Response('Unavailable',{status:502,headers:{'Cache-Control':'no-store'}});
  }
  const [size,hash]=manifest.routes[key], tag='"'+hash+'"', ext=key.substring(key.lastIndexOf('.')+1);
  const headers=new Headers({'Content-Type':types[ext],'ETag':tag,'Accept-Ranges':'bytes',
    'Access-Control-Allow-Origin':'*','Cache-Control':'public, max-age=600, must-revalidate, no-transform',
    'X-Content-Type-Options':'nosniff','X-MBM-Store':manifest.tree});
  if(renamed)headers.set('Content-Disposition','attachment; filename="'+key.split('/').at(-1)+'"');
  const inm=request.headers.get('If-None-Match');
  if(inm&&inm.split(',').some(s=>s.trim()==='*'||s.trim().replace(/^W\//,'')===tag))
    return new Response(null,{status:304,headers});
  const ir=request.headers.get('If-Range');
  const [from,to,status]=rangeOf(ir&&ir!==tag?null:request.headers.get('Range'),size);
  if(status===416){
    headers.set('Content-Range','bytes */'+size);
    headers.set('Cache-Control','no-store');
    return new Response(null,{status,headers});
  }
  if(status===206)headers.set('Content-Range','bytes '+from+'-'+to+'/'+size);
  headers.set('Content-Length',String(to-from+1));
  if(request.method==='HEAD')return new Response(null,{status,headers});
  const step=manifest.chunk, first=Math.floor(from/step), last=Math.floor(to/step);
  async function part(i){
    const path='/'+hash+'-'+i+'.bin';
    const r=await env.ASSETS.fetch(new Request(new URL(path,url.origin),{headers:{'Accept-Encoding':'identity'}}));
    if(r.status!==200)throw new Error('Missing storage part');
    const buf=await r.arrayBuffer();
    if(buf.byteLength!==Math.min(step,size-i*step))throw new Error('Incomplete storage part');
    return new Uint8Array(buf,Math.max(0,from-i*step),Math.min(to+1,(i+1)*step)-Math.max(from,i*step));
  }
  let firstPart;
  try {firstPart=await part(first)}catch{
    if(!renamed&&!privateReplacements.has(hash)&&url.hostname==='madebymatt.uk')return original(request,url,origin);
    return new Response('Missing storage part',{status:502,headers:{'Cache-Control':'no-store'}});
  }
  if(first===last)return new Response(firstPart,{status,headers});
  // One buffer at a time, even for files above the individual asset limit.
  const stream=typeof FixedLengthStream==='function'?new FixedLengthStream(to-from+1):new TransformStream();
  const writer=stream.writable.getWriter();
  (async()=>{
    try{
      await writer.write(firstPart);
      firstPart=null;
      for(let i=first+1;i<=last;i++)await writer.write(await part(i));
      await writer.close();
    }catch(e){await writer.abort(e).catch(()=>{})}
  })();
  return new Response(stream.readable,{status,headers});
}
