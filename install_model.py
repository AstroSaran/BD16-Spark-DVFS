"""Install the versioned training output locally. Refuse unknown formats or overwriting another run."""
from pathlib import Path
from evaluate import read,dump,evaluate,scenarios,select
import hashlib,json,zipfile,argparse,shutil,tempfile
from portable import read_model
PIN='6fbac354cf18f5ae1b493e1a33b8ecfc55ba89105807c3e1fbbb8c0800e9f5b8'
def install(archive,out,sha):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=sha:raise ValueError('Model ZIP digest mismatch')
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        with zipfile.ZipFile(archive) as z:
            if sum(m.file_size for m in z.infolist())>100_000_000:raise ValueError('Unexpected size')
            for m in z.infolist():
                p=Path(m.filename)
                if (p.is_absolute() or p.drive or '..' in p.parts or '\\' in m.filename or
                    p.suffix not in ('.json','.jsonl','.csv','.txt') or
                    (len(p.parts)>1 and p.parent!=Path('models'))):raise ValueError('Invalid archive member')
                z.extract(m,root)
        events=[json.loads(r) for r in (root/'events.jsonl').read_text().splitlines()]
        hashes={r['model']:r['sha256'] for r in events if r['event']=='registered'}
        run=json.loads((root/'training.json').read_text())['run']
        if not hashes:raise ValueError('Empty model registry')
        for name,h in hashes.items():
            if not name.isalnum():raise ValueError('Invalid model name')
            path=root/'models'/(name+'.json')
            if hashlib.sha256(path.read_bytes()).hexdigest()!=h or read_model(path)['run']!=run:
                raise ValueError('Unverified model')
        if out.exists():raise FileExistsError('Choose a fresh directory using --out')
        shutil.copytree(root,out)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--zip',type=Path,default=Path('BD16_Cloud_Models.zip'))
    a.add_argument('--out',type=Path,default=Path('run'))
    a.add_argument('--sha',default=PIN)
    args=a.parse_args()
    if not args.out.exists():install(args.zip,args.out,args.sha)
    else:
        raise SystemExit('Output already exists. Use serve.py or install into a new --out folder.')
    select(args.out,Path('results'))
    evaluate(args.out,scenarios(Path('results'),Path('worker-results'),Path('transfer-results'),
                                 Path('full-results') if Path('full-results').is_dir() else None))
    print('Ready. Run python -S serve.py --out',args.out,'--open')
