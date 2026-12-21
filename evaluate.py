"""Select once on development data. Evaluate on later repeats and independent Spark runs."""
from engine import forecast,simulate,load_bundle,policies,cases,options
from portable import predict,profile,read_model
from replay import BETAS,save,summarize
import csv, json, time, math, statistics, sys, hashlib, argparse, platform
from pathlib import Path
from collections import defaultdict

def read(file):
    with file.open(newline='') as f:return list(csv.DictReader(f))
def dump(file,obj):
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,indent=2)+'\n')
    tmp.replace(file)
def digest(file):
    return hashlib.sha256(Path(file).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
def select(folder,archive):
    config=json.loads((folder/'config.json').read_text())
    for f,v in config['data'].items():
        if digest(archive/f)!=v:raise ValueError('Wrong calibration source')
    sources=profile(archive)
    cv=read(folder/'validation.csv')
    scores={r['model']:float(r['objective']) for r in read(folder/'comparison.csv')}
    delays={r['model']:float(r['portable_us_per_stage']) for r in read(folder/'overhead.csv')}
    train=json.loads((folder/'training.json').read_text())
    results=[]
    # Only 4-8 of the original archive. No worker traces or later repetitions.
    for name,loss in scores.items():
        oof={(r['workload'],int(r['stride']),int(r['stage']),int(r['slots'])):float(r[name]) for r in cv}
        assert set(oof)==set(sources)
        for guard in (0.,.10,.20,.30):
            energy=ref=late=n=0
            for job,stride in cases(sources):
                p=forecast(sources,job,stride,overrides=oof)
                for beta in BETAS:
                    for rep in config['development']:
                        base,_=simulate(p,rep,beta,'Fixed')
                        result,_=simulate(p,rep,beta,guard=guard)
                        n+=1
                        energy+=result['joules']
                        ref+=base['joules']
                        late+=result['late']
            cost=energy/ref+2*late/n+loss+delays[name]/10000
            results.append(dict(model=name,guard=guard,cv_loss=loss,mean_energy_ratio=energy/ref,late=late,n=n,
                                inference_us=delays[name],cost=cost))
    save(folder/'selection_grid.csv',results)
    best=min(results,key=lambda r:r['cost'])
    base=min((r for r in results if r['model']=='Median'),key=lambda r:r['cost'])
    spec=dict(run=train['run'],name=best['model'],guard=best['guard'],median_guard=base['guard'],
              forecast=min(scores,key=scores.get),development=best,
              criterion='energy ratio + 2 * miss fraction + CV loss + portable microseconds / 10000')
    dump(folder/'selection.json',spec)
    print('Frozen',spec,flush=True)
    return spec

def evaluate(folder,scenarios):
    out=folder/'evaluation'
    out.mkdir(exist_ok=True)
    bundle=load_bundle(folder)
    models={f.stem:read_model(f)['model'] for f in sorted((folder/'models').glob('*.json'))}
    predictions=[]; metrics=[]; trials=[]; stages=[]; resources=[]; stress=[]
    for split,path,reps in scenarios:
        t=time.perf_counter()
        rows=profile(path)
        for name,m in models.items():
            err=[]; truth=[]
            for k,r in rows.items():
                p=predict(m,r)
                for rep in reps:
                    y=r['observed'][rep]
                    err.append(abs(p-y));truth.append(y)
                    predictions.append(dict(split=split,model=name,workload=k[0],stride=k[1],stage=k[2],slots=k[3],repeat=rep,
                                            pred_ms=p,true_ms=y))
            metrics.append(dict(split=split,model=name,n=len(err),mae_ms=statistics.mean(err),
                rmse_ms=math.sqrt(statistics.mean(v*v for v in err)),wape_pct=100*sum(err)/sum(truth),
                p90_ae_ms=statistics.quantiles(err,n=10,method='inclusive')[8]))
        for job,stride in cases(rows):
            configs={p:(forecast(rows,job,stride,m),policy,g) for p,(policy,m,g) in policies(bundle).items()}
            for beta in BETAS:
                for rep in reps:
                    context=dict(split=split,workload=job,stride=stride,repeat=rep,beta=beta)
                    for name,(x,policy,g) in configs.items():
                        start=time.perf_counter_ns()
                        r,trace=simulate(x,rep,beta,policy,g)
                        dt=(time.perf_counter_ns()-start)/1000
                        if name=='Fixed':ref=r['joules']
                        trials.append(dict(**context,policy=name,**r,ref_j=ref,planner_us=dt))
                        stages.extend(dict(**context,policy=name,**s) for s in trace)
                        if name=='Selected':
                            for base,resize in ((5,2),(20,2),(10,20)):
                                fixed,_=simulate(x,rep,beta,'Fixed',base=base,resize=resize)
                                sensitivity,_=simulate(x,rep,beta,policy,g,base,resize)
                                stress.append(dict(**context,base_w=base,resize_ms=resize,**sensitivity,ref_j=fixed['joules']))
        resources.append(dict(split=split,profiles=len(rows),jobs=len(cases(rows))*len(reps),
            elapsed_s=time.perf_counter()-t,platform=platform.system(),python=platform.python_version(),
            input2=digest(path/'spark2.csv'),input4=digest(path/'spark4.csv')))
        print(split,resources[-1],flush=True)
    for f,data in [('predictions',predictions),('scores',metrics),('trials',trials),('decisions',stages),
          ('resources',resources),('summary',summarize(trials,('split','beta','policy'))),
          ('by_job',summarize(trials,('split','workload','stride','beta','policy'))),
          ('sensitivity',summarize(stress,('split','beta','base_w','resize_ms')))]:
        save(out/(f+'.csv'),data)
    print(len(trials),'policy runs',len(stages),'decisions',options.cache_info())
def scenarios(archive,worker,transfer,scale=None):
    s=[('Later',archive,range(9,14))]
    if worker:s.append(('Workers',worker,range(4,14)))
    if transfer:s.append(('Unseen',transfer,range(4,14)))
    if scale:s.append(('Full',scale,range(4,14)))
    return s

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=Path('run'))
    ap.add_argument('--archive',type=Path,default=Path('results'))
    ap.add_argument('--worker',type=Path)
    ap.add_argument('--transfer',type=Path)
    ap.add_argument('--scale',type=Path)
    ap.add_argument('--select-only',action='store_true')
    args=ap.parse_args()
    select(args.out,args.archive)
    if not args.select_only:evaluate(args.out,scenarios(args.archive,args.worker,args.transfer,args.scale))
