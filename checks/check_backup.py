"""Read-only audit of the original GitHub ZIP from the download delivery branch.
Run with Python 3.9+ and the path of the downloaded GitHub ZIP as an argument.
"""
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha1,sha256
import sys

PIN="321f35bd3049dbcc690422da74691b0e94f1925a1d6f1a22ce4065a119d525cd"

def audit(file,inventory):
    problems=[]
    seen=set()
    with ZipFile(file) as z:
        roots={i.filename.split('/',1)[0] for i in z.infolist() if '/' in i.filename and not i.is_dir()}
        if len(roots)!=1:
            raise ValueError('Expected the original GitHub ZIP with a single release directory')
        prefix=next(iter(roots))+'/downloads/'
        count=total=0
        for i in z.infolist():
            if not i.filename.startswith(prefix) or i.is_dir():continue
            path=i.filename[len(prefix):]
            if path in seen or path not in inventory:
                problems.append('Duplicate or unexpected file '+sha256(path.encode()).hexdigest()[:16])
                continue
            seen.add(path)
            size,expected=inventory[path]
            if i.file_size!=size:
                problems.append('Length mismatch '+sha256(path.encode()).hexdigest()[:16])
                continue
            digest=sha1(f'blob {size}\0'.encode(),usedforsecurity=False)
            n=0
            with z.open(i) as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b''):
                    digest.update(chunk)
                    n+=len(chunk)
            if digest.hexdigest()!=expected or n!=size:
                problems.append('File mismatch '+sha256(path.encode()).hexdigest()[:16])
                continue
            count+=1
            total+=size
        problems.extend('Missing '+sha256(p.encode()).hexdigest()[:16] for p in sorted(inventory.keys()-seen))
        if problems:raise ValueError(str(len(problems))+' problems. First ten follow.\n'+'\n'.join(problems[:10]))
    return count,total

def main():
    raw=Path(__file__).with_name('downloads.tsv').read_bytes()
    if sha256(raw).hexdigest()!=PIN:raise ValueError('Inventory changed. Use the original verification kit.')
    data={}
    for line in raw.decode('utf-8').splitlines():
        n,h,p=line.split('\t')
        data[p]=(int(n),h)
    if len(data)!=5086 or sum(v[0] for v in data.values())!=1002147146:raise ValueError('Incomplete inventory')
    if len(sys.argv)!=2:raise ValueError('Usage: python check_backup.py <GitHub ZIP file>')
    count,total=audit(Path(sys.argv[1]),data)
    print(f'PASS. Verified {count:,} downloads and {total:,} bytes. The archive was not extracted.')
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('Verification stopped.',e,file=sys.stderr)
        sys.exit(1)
