"""Forecast-driven receding-horizon replay. All watts, frequency effects and resizing are modeled."""
from pathlib import Path
import math, json, time
from functools import lru_cache
from statistics import mean
from replay import choices, frontier, estimate, transition, FIXED, SAFETY, Stage
from portable import profile,predict,read_model

@lru_cache(maxsize=256)
def options(stages,policy,last,base,resize):
    # A cached table is independent of the instantaneous budget.
    paths={last:[(0.,0.,())]}
    for pair in stages:
        stage={2:pair[0],4:pair[1]}
        new={}
        for cfg in choices(stage,policy):
            t,e=estimate(stage[cfg.slots],cfg,base)
            records=[]
            for prev,entries in paths.items():
                dt=transition(prev,cfg,resize)
                records.extend((tt+t+dt,ee+e+dt*base/1000,path+(cfg,)) for tt,ee,path in entries)
            new[cfg]=list(frontier(records))
        paths=new
    return tuple(frontier([p for group in paths.values() for p in group]))

def forecast(rows,job,stride,model=None,overrides=None):
    n=1+max(k[2] for k in rows if k[:2]==(job,stride))
    pred=[]; obs=[]
    for i in range(n):
        pair={}
        for c in (2,4):
            k=job,stride,i,c
            r=rows[k]
            t=overrides[k] if overrides is not None else predict(model,r) if model else r['stage'].ms
            if t<=0 or not math.isfinite(t):raise ValueError('Invalid forecast')
            pair[c]=r['stage']._replace(ms=t)
        pred.append(pair)
        obs.append({c:rows[job,stride,i,c] for c in (2,4)})
    return pred,obs

def simulate(prepared,rep,beta,policy='Joint',guard=0.,base=10.,resize=2.):
    pred,obs=prepared
    deadline=beta*sum(s[4]['stage'].ms for s in obs)
    profile=tuple(tuple(s[c]._replace(ms=s[c].ms*(1+guard)) for c in (2,4)) for s in pred)
    last=FIXED
    elapsed=energy=0.
    trace=[]
    for i,stage in enumerate(obs):
        table=options(profile[i:],policy,last,base,resize)
        budget=SAFETY*deadline-elapsed
        # Times increase strictly and energies decrease on this frontier.
        plan=next((p for p in reversed(table) if p[0]<=budget),table[0])
        cfg=plan[2][0]
        delay=transition(last,cfg,resize)
        # Only the chosen setting's held-out time becomes visible after the choice.
        s=stage[cfg.slots]
        actual=s['stage']._replace(ms=s['observed'][rep])
        ms,j=estimate(actual,cfg,base)
        j+=base*delay/1000
        elapsed+=ms+delay
        energy+=j
        trace.append(dict(stage=i,slots=cfg.slots,heap_mib=cfg.heap,f=cfg.f,
            change_ms=delay,stage_ms=ms,stage_j=j,elapsed_ms=elapsed,slack_ms=deadline-elapsed,
            observed_ms=actual.ms,predicted_ms=pred[i][cfg.slots].ms,
            forecast_plan_ms=plan[0],fallback=int(plan[0]>budget),cpu=actual.u))
        last=cfg
    return dict(deadline_ms=deadline,ms=elapsed,joules=energy,late=int(elapsed>deadline)),trace

def cases(rows):return sorted(set(k[:2] for k in rows))

def load_bundle(folder):
    folder=Path(folder)
    spec=json.loads((folder/'selection.json').read_text())
    models={n:read_model(folder/'models'/(n+'.json')) for n in {spec['name'],spec['forecast']}}
    if any(m['run']!=spec['run'] or m['name']!=n for n,m in models.items()):
        raise ValueError('Inconsistent registry')
    return spec,{n:m['model'] for n,m in models.items()}

def policies(bundle):
    spec,models=bundle
    return {'Fixed':('Fixed',None,0.),'Size':('Size',None,0.),'Joint':('Joint',None,0.),
            'Margin':('Joint',None,spec['median_guard']),
            'Forecast':('Joint',models[spec['forecast']],0.),
            'Selected':('Joint',models[spec['name']],spec['guard'])}
