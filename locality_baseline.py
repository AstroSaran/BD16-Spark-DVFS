"""An independent interpretation of the PUBLIC ABSTRACT, not an IEEE replication.
Synthetic nodes and block locations only. No scheduling on the YARN test cluster.
Run: python -S locality_baseline.py
"""
from dataclasses import dataclass,asdict
from itertools import combinations
from pathlib import Path
import json,random

@dataclass(frozen=True)
class Node:
    name:str
    rack:str
    rate:float   # arbitrary work units per second
    watts:float  # assumed active power
    blocks:tuple

NODES=(Node('A','east',9,54,(0,1,2,3)),Node('B','east',6,29,(4,5)),
       Node('C','west',11,72,(2,4,6,7)),Node('D','west',7,35,(0,5,8)),
       Node('E','north',5,24,(1,6,9)),Node('F','north',12,88,(3,7,8,9)))
JOBS=((0,1,2,3,4,0,2,3),(5,6,7,8,9,6,7,8),(0,4,8,2,5,9,3,7))

def features(nodes,job):
    req=set(job)
    out={}
    for n in nodes:
        local=req.intersection(n.blocks)
        rack=set().union(*(x.blocks for x in nodes if x.rack==n.rack)) & req
        out[n.name]=(n.rate/n.watts,len(local),len(rack))
    return out

def shortlist(nodes,job,k,method,seed):
    feat=features(nodes,job)
    size=len(set(job))
    max_ppw=max(v[0] for v in feat.values())
    def score(n):
        ppw,l,r=feat[n.name]
        return ppw/max_ppw+l/size+r/size
    if method=='random':
        return tuple(random.Random(seed).sample(list(nodes),k))
    if method=='greedy':
        return tuple(sorted(nodes,key=lambda n:(-score(n),n.name))[:k])
    if method!='pareto':raise ValueError(method)
    # Compare candidate pools by mean PPW and union of covered data, without
    # counting a replica twice. Equal normalized weights break ties on the front.
    pv={}
    for group in combinations(nodes,k):
        racks={n.rack for n in group}
        local=set().union(*(n.blocks for n in group))
        rack=set().union(*(n.blocks for n in nodes if n.rack in racks))
        pv[group]=(sum(feat[n.name][0] for n in group)/(k*max_ppw),
                   len(local & set(job))/size,len(rack & set(job))/size)
    front=[g for g,v in pv.items() if not any(u!=v and all(a>=b for a,b in zip(u,v)) for u in pv.values())]
    return max(front,key=lambda g:sum(pv[g]))

def schedule(nodes,job,method,seed,deadline=4.0):
    group=shortlist(nodes,job,2,method,seed)
    free={n:0.0 for n in group}
    rows=[]
    for i,b in enumerate(job):
        def option(n):
            place='node' if b in n.blocks else 'rack' if any(b in x.blocks for x in nodes if x.rack==n.rack) else 'remote'
            duration=(3+(b%5))/n.rate+{'node':0,'rack':.12,'remote':.40}[place]
            end=free[n]+duration
            joules=duration*n.watts
            # Penalize projected tardiness in J using an explicit 80 J/s weight.
            return (joules+80*max(0,end-deadline),end,n.name,joules,place,n)
        _,end,_,j,where,n=min(map(option,group))
        rows.append(dict(task=i,block=b,node=n.name,access=where,start_s=free[n],end_s=end,estimated_active_j=j))
        free[n]=end
    return dict(pool=[n.name for n in group],method=method,seed=seed,tasks=rows,
                makespan_s=max(free.values()),estimated_active_j=sum(r['estimated_active_j'] for r in rows),
                deadline_s=deadline,tardy_s=max(0,max(free.values())-deadline))

def main():
    runs=[]
    for i,job in enumerate(JOBS):
        for method in ['greedy','random','pareto']:
            for seed in range(30 if method=='random' else 1):
                runs.append(dict(job=i,**schedule(NODES,job,method,seed)))
    out={'scope':'illustration on synthetic fixtures only, not measured, not an exact IEEE reproduction',
         'source':'https://doi.org/10.1109/TGCN.2023.3347276','nodes':[asdict(x) for x in NODES],
         'jobs':JOBS,'runs':runs}
    for method in ('greedy','random','pareto'):
        chosen=[r for r in runs if r['method']==method]
        print(method,len(chosen),sum(r['tardy_s']>0 for r in chosen),
              round(sum(r['estimated_active_j'] for r in chosen)/len(chosen),2),
              [sum(t['access']==w for r in chosen for t in r['tasks']) for w in ['node','rack','remote']])
    file=Path(__file__).parent/'evidence'/'locality_demo.json'
    file.parent.mkdir(exist_ok=True)
    file.write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
