"""Stress the original 80-case experiment. No measured YARN costs are assumed."""
from pathlib import Path
import csv, math
from engine import forecast, simulate, cases
from portable import profile
from replay import FIXED, save

def study():
    root=Path(__file__).resolve().parent
    data=profile(root/'results')
    original={(r['workload'],int(r['stride']),int(r['repeat']),float(r['beta']),r['policy']):r
              for r in csv.DictReader((root/'results/trials.csv').open())}
    trials=[]
    for job,stride in cases(data):
        prepared=forecast(data,job,stride)
        for beta in (1.2,1.5,2.0):
            for rep in range(4,14):
                ref=original[job,stride,rep,beta,'Fixed']
                for name in ['Size','Joint']:
                    old=original[job,stride,rep,beta,name]
                    result,steps=simulate(prepared,rep,beta,name)
                    assert abs(result['ms']-float(old['ms']))<1e-5
                    assert abs(result['joules']-float(old['joules']))<1e-5
                    nmoves=sum(s['change_ms']>=2 for s in steps)
                    for cost in [2,20,200,1000,2000,5000]:
                        rr,ss=simulate(prepared,rep,beta,name,resize=cost)
                        extra=nmoves*(cost-2)
                        for mode,ms,j,moves in [
                            ('unchanged plan',result['ms']+extra,result['joules']+extra*0.010,nmoves),
                            ('replanned',rr['ms'],rr['joules'],sum(s['change_ms']>=cost for s in ss))]:
                            trials.append(dict(job=job,stride=stride,rep=rep,policy=name,beta=beta,cost_ms=cost,mode=mode,
                                               ms=ms,estimated_j=j,ref_j=float(ref['joules']),changes=moves,
                                               late=int(ms>float(ref['deadline_ms'])+1e-7)))
    grouped={}
    for row in trials:
        key=tuple(row[k] for k in ('beta','policy','cost_ms','mode'))
        grouped.setdefault(key,[]).append(row)
    res=[]
    for (beta,policy,cost,mode),rs in sorted(grouped.items()):
        assert len(rs)==80
        res.append(dict(beta=beta,policy=policy,cost_ms=cost,mode=mode,n=80,
            estimated_saving_pct=100*(1-sum(r['estimated_j'] for r in rs)/sum(r['ref_j'] for r in rs)),
            misses=sum(r['late'] for r in rs),changes=sum(r['changes'] for r in rs)))
    assert len(trials)==5760
    output=root/'evidence'
    output.mkdir(exist_ok=True)
    save(output/'transition_trials.csv',trials)
    save(output/'transition_summary.csv',res)
    for r in res:
        if r['beta']==1.5:print(r['policy'],r['cost_ms'],r['mode'],round(r['estimated_saving_pct'],2),r['misses'],r['changes'])
if __name__=='__main__':study()
