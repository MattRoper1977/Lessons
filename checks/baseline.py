"""One-off, read-only comparison of the 2026-12-20 store with the published downloads.

Run after node build.mjs and node check.mjs. The listed URLs all come from
the pinned, public build. No crawling or redirects. Stop on rate limiting.
"""
import concurrent.futures
import hashlib
import http.client
import json
from pathlib import Path
import threading
import time
from urllib.parse import quote

doc=json.loads(Path('dist/manifest.json').read_bytes())
assert doc['tree']=='a2284e1b5a1653efa4dd4aec166507fd704e90ee'
rows=list(doc['routes'].items())
assert len(rows)==5086 and sum(info[0] for _,info in rows)==1002147146
local=threading.local()
clock=threading.Lock()
halt=threading.Event()
last=0

def compare(item):
    global last
    name,(size,expected)=item
    assert name.startswith('/Lessons/') and '..' not in name.split('/')
    url=quote(name,safe='/')
    ref=hashlib.sha256(name.encode()).hexdigest()[:16]
    for attempt in range(3):
        try:
            with clock:
                # At most eight downloads started in any second, across all threads.
                time.sleep(max(0,last+.13-time.monotonic()))
                if halt.is_set(): raise ValueError('Comparison halted')
                last=time.monotonic()
            if not getattr(local,'conn',None):
                local.conn=http.client.HTTPSConnection('madebymatt.uk',timeout=40)
            local.conn.request('GET',url,headers={'Accept-Encoding':'identity','User-Agent':'MadeByMatt-Lessons-Release-Check/1'})
            r=local.conn.getresponse()
            if r.status==429:
                halt.set()
                raise ValueError('Rate limited. Stop this comparison.')
            if r.status in (500,502,503,504):raise OSError('Temporary response '+str(r.status))
            if r.status!=200:
                raise ValueError(f'Unexpected status {r.status} for {ref}')
            h=hashlib.sha256()
            count=0
            while True:
                data=r.read(min(1024*256,size+1-count))
                if not data:break
                count+=len(data)
                if count>size:raise ValueError('Too many bytes for '+ref)
                h.update(data)
            if count!=size or h.hexdigest()!=expected:
                raise ValueError('Bytes differ for '+ref)
            return count
        except (http.client.HTTPException,OSError):
            if getattr(local,'conn',None):local.conn.close()
            local.conn=None
            if attempt==2:raise
            time.sleep(1+2*attempt)
        except Exception:
            halt.set()
            raise

total=0
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as workers:
    for offset in range(0,len(rows),100):
        batch=rows[offset:offset+100]
        total+=sum(workers.map(compare,batch))
        if offset%500==0:print('Compared live files',offset+len(batch),flush=True)
assert total==doc['bytes']
print('LIVE DOWNLOAD PASS',len(rows),total,'bytes. All original HTTPS addresses match, with no redirects.')
