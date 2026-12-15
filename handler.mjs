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
export async function handle(request,env,manifest,origin=fetch){
  const url=new URL(request.url);
  if(!['GET','HEAD'].includes(request.method) || !url.pathname.startsWith('/Lessons/') || /%2f|%5c/i.test(url.pathname))return original(request,url,origin);
  let key;
  try {key=decodeURIComponent(url.pathname)}catch{return original(request,url,origin)}
  if(!Object.hasOwn(manifest.routes,key))return original(request,url,origin);
  const [size,hash]=manifest.routes[key], tag='"'+hash+'"', ext=key.substring(key.lastIndexOf('.')+1);
  const headers=new Headers({'Content-Type':types[ext],'ETag':tag,'Accept-Ranges':'bytes',
    'Access-Control-Allow-Origin':'*','Cache-Control':'public, max-age=600, must-revalidate, no-transform',
    'X-Content-Type-Options':'nosniff','X-MBM-Store':manifest.tree});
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
    if(url.hostname==='madebymatt.uk')return original(request,url,origin);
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
