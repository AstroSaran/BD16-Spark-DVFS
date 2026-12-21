"""Verify original results, raw measurements, portable model files and every saved test decision."""
import json, math, hashlib, sys, csv, statistics, time
from pathlib import Path
from evaluate import read,digest
from serve import Lab,FIELDS
from verify import verify
from engine import simulate,forecast
from replay import load,simulate as original
from portable import profile
def audit(folder):
    verify()
    start=time.perf_counter()
    cfg=json.loads((folder/'config.json').read_text())
    assert all(digest(k)==v for k,v in cfg['code'].items())
    assert all(digest(Path('results')/k)==v for k,v in cfg['data'].items())
    events=[json.loads(s) for s in (folder/'events.jsonl').read_text().splitlines()]
    latest={r['model']:r['sha256'] for r in events if r['event']=='registered'}
    assert all(digest(folder/'models'/(k+'.json'))==v for k,v in latest.items())
    assert len(latest)==len(cfg['models'])+2
    for path in [Path(x+'-results') for x in ['worker','transfer','full']]:
        if not path.is_dir(): continue
        sigs=[line.split() for line in (path/'evidence.txt').read_text().splitlines() if '  worker-results/spark' in line]
        assert len(sigs)==2 and all(digest(path/Path(f).name)==v for v,f in sigs)
        for c in (2,4):
            raw=read(path/f'spark{c}.csv')
            for r in raw:
                assert float(r['stage_ms'])>0 and int(r['slots'])==c and int(r['tasks'])==8
            # Each algorithm's output check must agree across all repeats and both pool sizes.
        outputs={}
        for c in (2,4):
            for r in read(path/f'spark{c}.csv'):
                k=r['workload'],r['stride']
                outputs.setdefault(k,float(r['check']))
                assert math.isclose(outputs[k],float(r['check']),rel_tol=1e-6)
    full=Path('full-results')
    lab=Lab(folder,Path('results'),Path('worker-results'),Path('transfer-results'),full if full.is_dir() else None)
    assert not set(cfg['folds']) & {k[0] for k in lab.inputs['Unseen'][0]}
    assert set(cfg['development']).isdisjoint(cfg['test'])
    count=0
    # Independent comparison with the repository's original dynamic program.
    for (job,stride),rep,p,actual in load(Path('results'),'spark'):
        if rep!=9:continue
        for mode in ('Fixed','Size','Joint'):
            x=forecast(lab.inputs['Later'][0],job,stride)
            for beta in [1.2,1.5,2.0]:
                r,t=simulate(x,rep,beta,mode)
                ms,j,trace=original(p,actual,mode,beta*sum(a[4].ms for a in p))
                assert abs(ms-r['ms'])<1e-6 and abs(j-r['joules'])<1e-6
                count+=1
    ev=folder/'evaluation'
    trials=read(ev/'trials.csv')
    actions=iter(read(ev/'decisions.csv'))
    total=0
    for r in trials:
        deadline,ref,trace=lab.replay(r['split'],r['workload'],int(r['stride']),int(r['repeat']),float(r['beta']),r['policy'])
        assert abs(deadline-float(r['deadline_ms']))<1e-6 and abs(ref-float(r['ref_j']))<1e-6
        assert abs(sum(s[4] for s in trace)-float(r['joules']))<1e-6
        assert abs(trace[-1][5]-float(r['ms']))<1e-6 and int(r['late'])==int(trace[-1][5]>deadline)
        for i,a in enumerate(trace):
            s=next(actions)
            assert int(s['stage'])==i and all(s[k]==r[k] for k in ('split','workload','stride','repeat','beta','policy'))
            assert all(abs(float(s[k])-v)<1e-5 for k,v in zip(FIELDS,a))
            total+=1
    assert next(actions,None) is None
    print('Checked',len(latest),'model files,',count,'original planner matches,',len(trials),'test trials,',total,'stages.')
    print('Verification seconds',round(time.perf_counter()-start,3))
if __name__=='__main__':audit(Path(sys.argv[1] if len(sys.argv)>1 else 'run'))
