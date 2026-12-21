// Node 22+. Build only the approved, immutable Lessons download tree.
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
const ASSERT = (ok,msg) => {if (!ok) throw new Error(msg)};
export const RELEASE = '1706bd6e4eb36ec1e5c4f99fd3c7fb56e2d675a4';
export const SOURCE = 'ba81d16e4dab4a206875d497c78165830bad882f';
export const CHUNK = 8*1024*1024;
function git(kind,buf){
  return createHash('sha1').update(kind+' '+buf.length+'\0').update(buf).digest();
}
export function build(root, target, expected={tree:RELEASE,count:5086,bytes:1002168233}){
  ASSERT(!fs.existsSync(target),'Use an empty, new build destination');
  ASSERT(fs.lstatSync(root).isDirectory(),'The download root must be a real directory');
  const dest=path.join(target,'assets');
  fs.mkdirSync(dest,{recursive:true});
  const routes=Object.create(null), seen=new Set(), parts=new Set();
  let total=0;
  function walk(relative){
    const dir=path.join(root,relative);
    const entries=fs.readdirSync(dir,{withFileTypes:true}).map(e=>({name:e.name,isdir:e.isDirectory(),entry:e,sort:Buffer.from(e.name+(e.isDirectory()?'/':''))})).sort((a,b)=>Buffer.compare(a.sort,b.sort));
    const tree=[];
    for(const {name,isdir,entry} of entries){
      ASSERT(name && !name.startsWith('.') && !/[\\\x00-\x1f\x7f]/.test(name) && (isdir || entry.isFile()),'Refusing special file in download tree');
      const p=relative?relative+'/'+name:name, src=path.join(root,p);
      let digest;
      if(isdir){ digest=walk(p) }
      else {
        ASSERT(/\.(?:pptx|docx|pdf|zip)$/.test(p) && !seen.has(p.toLowerCase()),'Unexpected file or case collision: '+createHash('sha256').update(p).digest('hex').slice(0,16));
        seen.add(p.toLowerCase());
        const data=fs.readFileSync(src);
        ASSERT(data.length>0,'Empty download: '+createHash('sha256').update(p).digest('hex').slice(0,16));
        digest=git('blob',data);
        const hash=createHash('sha256').update(data).digest('hex');
        for(let i=0;i*CHUNK<data.length;i++){
          const key=hash+'-'+i+'.bin';
          if(!parts.has(key)) fs.writeFileSync(path.join(dest,key),data.subarray(i*CHUNK,(i+1)*CHUNK),{flag:'wx'});
          parts.add(key);
        }
        routes['/Lessons/'+p]=[data.length,hash];
        total+=data.length;
      }
      tree.push(Buffer.from((isdir?'40000 ':'100644 ')+name+'\0'),digest);
    }
    return git('tree',Buffer.concat(tree));
  }
  const tree=walk('').toString('hex');
  ASSERT(tree===expected.tree && seen.size===expected.count && total===expected.bytes,'Download tree, count or lengths differ from approved snapshot: '+tree);
  ASSERT(parts.size<=20000,'Review the hosting plan before adding more assets');
  const manifest={tree,source:SOURCE,chunk:CHUNK,count:seen.size,bytes:total,routes};
  fs.writeFileSync(path.join(target,'manifest.json'),JSON.stringify(manifest)+'\n');
  console.log('Storage release',tree,seen.size,'URLs',total,'bytes',parts.size,'stored parts');
  return manifest;
}
if(process.argv[1] && path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const here=path.dirname(fileURLToPath(import.meta.url));
  build(path.join(here,'downloads'),path.join(here,'dist'));
}
