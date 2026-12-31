"""Rebuild 5,040 additional policy replays and 156 aggregate rows for Chapter 5.
Run python -S install_model.py once in a fresh clone before this script.
"""
from pathlib import Path
from statistics import mean,stdev,median
import sys,csv,json,collections,itertools,math
base=Path(__file__).resolve().parent
d=base/'run'/'evaluation'
sys.path.insert(0,str(base.resolve()))
import replay,engine,portable
files=base/'run';sets={'Later':'results','Workers':'worker-results','Unseen':'transfer-results','Full':'full-results'}
def rows(n):
    with (files/'evaluation'/n).open(newline='') as f:return list(csv.DictReader(f))
orig=rows('trials.csv')
table={(t['split'],t['workload'],int(t['stride']),int(t['repeat']),float(t['beta']),t['policy']):t for t in orig}
assert len(table)==4320
new=[]
registry=engine.load_bundle(files)
for label,folder in sets.items():
    profile=portable.profile(base/folder)
    for job,stride in engine.cases(profile):
        calibrated=engine.forecast(profile,job,stride)
        model=engine.forecast(profile,job,stride,registry[1]['XGBoost'])
        for beta in [1.2,1.5,2.0]:
            for rep in range(9 if label=='Later' else 4,14):
                key=(label,job,stride,rep,beta)
                rec=table[key+('Fixed',)]
                deadline=float(rec['deadline_ms'])
                def register(pol,ms,en):
                    if key+(pol,) in table:
                        prev=table[key+(pol,)]
                        assert abs(ms-float(prev['ms']))<1e-6 and abs(en-float(prev['joules']))<1e-6 and int(prev['late'])==(ms>deadline)
                        return
                    new.append(dict(split=label,workload=job,stride=stride,repeat=rep,beta=beta,policy=pol,deadline_ms=deadline,ms=ms,joules=en,late=int(ms>deadline),ref_j=rec['ref_j']))
                obs=[{k:r['stage']._replace(ms=r['observed'][rep]) for k,r in stage.items()} for stage in calibrated[1]]
                for pol in ['StaticPPW','OpenLoop','NoDeadline','DVFS','Joint','Fixed','Size']:
                    ms,en,_=replay.simulate(calibrated[0],obs,pol,deadline)
                    register(pol,ms,en)
                for g,pol in zip([0,.1,.2,.3],['XGB0','XGB10','XGB20','Selected']):
                    result,_=engine.simulate(model,rep,beta,guard=g)
                    register(pol,result['ms'],result['joules'])
    print('Validated',label,len(new),flush=True)
assert len(new)==5040
with (d/'ablation.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(new[0]));w.writeheader();w.writerows(new)
g=collections.defaultdict(list)
for x in orig+new:g[x['split'],str(x['beta']),x['policy']].append(x)
summary=[]
for (s,b,p),r in sorted(g.items()):
    t=[float(x['ms']) for x in r];e=[float(x['joules']) for x in r];ref=[float(x['ref_j']) for x in r];n=len(r);delta=[a-y for a,y in zip(ref,e)]
    z=dict(split=s,beta=b,policy=p,n=n,mean_j=mean(e),sd_j=stdev(e),saving=100*(1-sum(e)/sum(ref)),late=sum(int(x['late']) for x in r),mean_ms=mean(t),win=sum(v>1e-6 for v in delta),p95=sorted(t)[math.ceil(.95*n)-1])
    summary.append(z)
    if s=='Full' or (s=='Unseen' and b=='1.5'):print(s,b,p,*(round(z[k],2) for k in ['mean_j','sd_j','saving','late','mean_ms','win','p95']))
(d/'ablation.json').write_text(json.dumps(summary))
assert len(summary)==156
print('Verified',len(orig)+len(new),'replay cases and',len(summary),'summary rows')
for b in ['1.5','2.0']:
 for control in ['Fixed','Size','Joint']:
    trial=g['Full',b,'Selected']
    x={a['workload']:[] for a in trial}
    for a in trial:
        v=float(table['Full',a['workload'],1,int(a['repeat']),float(b),control]['joules'])-float(a['joules'])
        x[a['workload']].append(v)
    print(b,control,'less selected',[(k,round(mean(y),4),len([v for v in y if v>1e-6])) for k,y in x.items()])
    vals=[mean(t) for t in x.values() if abs(mean(t))>1e-6]
    rank=[sorted(map(abs,vals)).index(abs(v))+1 for v in vals]
    obsstat=sum(u for u,v in zip(rank,vals) if v>0)
    stat=min(obsstat,sum(rank)-obsstat)
    refstats=[sum(r*i for r,i in zip(rank,sgn)) for sgn in itertools.product([0,1],repeat=len(vals))]
    p=sum(min(k,sum(rank)-k)<=stat for k in refstats)/len(refstats)
    print('Paired at workload level',stat,p)
