"""Portable numeric model format. Offline prediction requires only Python."""
import csv, json, math, statistics as stats
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
from replay import Stage

FIELDS = ['log_ms','spread','last_over_first','cpu_ratio','log_read','log_write',
          'log_peak','gc_fraction','parallel_efficiency','slots','position','stages','log_edges']
def profile(folder):
    data=defaultdict(dict)
    for slots in (2,4):
        with (Path(folder)/f'spark{slots}.csv').open(newline='') as f:
            for r in csv.DictReader(f):
                rep=int(r['repeat'])
                if not rep: continue
                key=(r['workload'],int(r['stride']),int(r['stage']),slots)
                if int(r['slots'])!=slots or int(r['tasks'])!=8 or rep in data[key]:
                    raise ValueError('Duplicate or invalid stage')
                data[key][rep]={k:float(r[k]) for k in ('stage_ms','cpu_ns','executor_ms','read_bytes','write_bytes','peak_bytes','gc_ms')}
    if not data: raise ValueError('Empty trace')
    rows={}
    for key,raw in sorted(data.items()):
        job,stride,i,c=key
        n=1+max(k[2] for k in data if k[:2]==key[:2])
        if any((job,stride,j,s) not in data for j in range(n) for s in (2,4)):
            raise ValueError('Missing stage variant')
        cal=[raw[j] for j in (1,2,3)]
        def med(k): return stats.median(r[k] for r in cal)
        t=med('stage_ms')
        if t<=0: raise ValueError('Nonpositive calibration time')
        u=max(0,min(1,stats.median(r['cpu_ns']/max(1,r['executor_ms']*1e6) for r in cal)))
        minimum=448+2*c*max(r['peak_bytes'] for r in cal)/2**20
        if minimum>1024: raise ValueError('No eligible heap')
        ms=[r['stage_ms'] for r in cal]
        x=[math.log(t),(max(ms)-min(ms))/t,ms[-1]/max(1,ms[0]),u,
           *[math.log1p(med(k)) for k in ('read_bytes','write_bytes','peak_bytes')],
           med('gc_ms')/max(1,med('executor_ms')),med('executor_ms')/(t*c),
           c,i/max(n-1,1),n,math.log((5105039+stride-1)//stride)]
        rows[key]={'x':x,'stage':Stage(t,u,minimum),
                   'observed':{r:v['stage_ms'] for r,v in raw.items() if r>=4}}
    return rows

def response(model,x):
    kind=model['kind']
    if kind=='mean': return stats.mean(response(m,x) for m in model['members'])
    if kind=='linear': return model['bias']+sum(a*b for a,b in zip(x,model['weights']))
    if kind=='forest':
        import struct
        if model.get('float32'):
            x=[struct.unpack('f',struct.pack('f',v))[0] for v in x]
        y=model['bias']
        for node in model['trees']:
            while isinstance(node,list):
                i,t,left,right=node
                node=left if (x[i]<t if model.get('strict') else x[i]<=t) else right
            y+=node
        return y
    raise ValueError('Unknown model')
def predict(model,entry):
    x=entry['x']
    if len(x)!=len(FIELDS) or not all(map(math.isfinite,x)): raise ValueError('Input schema')
    return entry['stage'].ms*math.exp(max(-0.7,min(0.7,response(model,x))))

def read_model(path):
    m=json.loads(Path(path).read_text())
    if m['features']!=FIELDS or m['format']!=1: raise ValueError('Model/schema mismatch')
    return m
