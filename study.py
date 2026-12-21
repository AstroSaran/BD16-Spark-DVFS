"""BD16 stage-time study. Hold out families during tuning and later repetitions at evaluation."""
import argparse, json, time, os, sys, hashlib, math, random, platform, tempfile, warnings
from pathlib import Path
from importlib.metadata import version, PackageNotFoundError
from datetime import datetime, timezone
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from portable import FIELDS, profile, predict, read_model
from replay import save
SEED=24067
REGISTRY=['Ridge','ExtraTrees','GradientBoosting','XGBoost','LightGBM','CatBoost']
DEV=list(range(4,9))
TEST=list(range(9,14))

def digest(path): return hashlib.sha256(Path(path).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
def write(path,obj):
    path=Path(path)
    tmp=path.with_suffix('.part')
    tmp.write_text(json.dumps(obj,separators=(',',':'),allow_nan=False)+'\n')
    tmp.replace(path)
def versions():
    out={'python':platform.python_version()}
    for p in ['numpy','scikit-learn','optuna','xgboost','xgboost-cpu','lightgbm','catboost','scipy']:
        try: out[p]=version(p)
        except PackageNotFoundError: pass
    return out
def now(): return datetime.now(timezone.utc).isoformat()

def make(name,p):
    common=dict(random_state=SEED)
    if name=='Ridge': return make_pipeline(StandardScaler(),Ridge(**p))
    if name=='ExtraTrees': return ExtraTreesRegressor(n_jobs=1,**common,**p)
    if name=='GradientBoosting': return GradientBoostingRegressor(loss='huber',**common,**p)
    if name=='XGBoost':
        from xgboost import XGBRegressor
        return XGBRegressor(tree_method='hist',n_jobs=1,base_score=0.,**common,**p)
    if name=='LightGBM':
        from lightgbm import LGBMRegressor
        return LGBMRegressor(n_jobs=1,verbosity=-1,deterministic=True,force_col_wise=True,**common,**p)
    if name=='CatBoost':
        from catboost import CatBoostRegressor
        return CatBoostRegressor(random_seed=SEED,thread_count=1,verbose=False,allow_writing_files=False,**p)
    raise ValueError(name)
def suggest(name,trial):
    if name=='Ridge': return dict(alpha=trial.suggest_float('alpha',.1,500.,log=True))
    p=dict(n_estimators=trial.suggest_int('n_estimators',16,80,step=8),
           max_depth=trial.suggest_int('max_depth',1,4))
    if name!='ExtraTrees': p['learning_rate']=trial.suggest_float('learning_rate',.015,.22,log=True)
    if name in ('ExtraTrees','GradientBoosting'):
        p['min_samples_leaf']=trial.suggest_int('min_samples_leaf',2,9)
        p['max_features']=trial.suggest_float('max_features',.4,1.)
    if name=='LightGBM': p['min_child_samples']=trial.suggest_int('min_child_samples',3,12)
    if name=='XGBoost': p['min_child_weight']=trial.suggest_int('min_child_weight',2,9)
    if name=='CatBoost': p['l2_leaf_reg']=trial.suggest_float('l2_leaf_reg',.5,10.)
    return p

def export(name,m):
    # Numeric trees only, with prediction parity validated before registration.
    if name=='Ridge':
        s,r=m.steps[0][1],m.steps[1][1]
        w=r.coef_/s.scale_
        return dict(kind='linear',weights=w.tolist(),bias=float(r.intercept_-w@s.mean_))
    def sk(t,i,scale):
        if t.children_left[i]<0: return float(t.value[i,0,0]*scale)
        return [int(t.feature[i]),float(t.threshold[i]),sk(t,t.children_left[i],scale),sk(t,t.children_right[i],scale)]
    def lgb(n):
        if 'leaf_value' in n:return n['leaf_value']
        return [n['split_feature'],float(n['threshold']),lgb(n['left_child']),lgb(n['right_child'])]
    def xgb(n):
        if 'leaf' in n:return n['leaf']
        by={x['nodeid']:x for x in n['children']}
        return [int(n['split'][1:]),float(np.float32(n['split_condition'])),xgb(by[n['yes']]),xgb(by[n['no']])]
    def cat(t,d,idx,scale):
        splits=t['splits'] or []
        if d==len(splits):return scale*t['leaf_values'][idx]
        s=splits[d]
        return [s['float_feature_index'],s['border'],cat(t,d+1,idx,scale),cat(t,d+1,idx+(1<<d),scale)]
    b=0.
    if name=='ExtraTrees': trees=[sk(e.tree_,0,1/len(m.estimators_)) for e in m.estimators_]
    if name=='GradientBoosting':
        b=float(m.init_.constant_.ravel()[0])
        trees=[sk(e[0].tree_,0,m.learning_rate) for e in m.estimators_]
    if name=='LightGBM':trees=[lgb(t['tree_structure']) for t in m.booster_.dump_model()['tree_info']]
    if name=='XGBoost':trees=[xgb(json.loads(t)) for t in m.get_booster().get_dump(dump_format='json')]
    if name=='CatBoost':
        with tempfile.TemporaryDirectory() as tmp:
            f=str(Path(tmp)/'cb.json')
            m.save_model(f,format='json')
            z=json.loads(Path(f).read_text())
        scale,bias=z['scale_and_bias']
        b=bias[0]
        trees=[cat(t,0,0,scale) for t in z['oblivious_trees']]
    return dict(kind='forest',bias=b,trees=trees,strict=name=='XGBoost',float32=name!='LightGBM')

def metrics(y,p):
    y=np.asarray(y,dtype=float).ravel()
    p=np.asarray(p,dtype=float).ravel()
    a=np.abs(y-p)
    return dict(n=len(y),mae_ms=float(a.mean()),rmse_ms=float(np.sqrt(np.mean(a*a))),
                wape_pct=float(100*a.sum()/y.sum()),log_mae=float(abs(np.log(p/y)).mean()),
                p90_ae_ms=float(np.quantile(a,.9)))
def native(m,X,base):
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',message='X does not have valid feature names')
        return np.exp(np.clip(m.predict(X),-.7,.7))*base
def score(y,p,groups):
    vals=[]
    for g in sorted(set(groups)):
        ix=groups==g
        a=metrics(y[ix],np.repeat(p[ix],y.shape[1]))
        vals.append(.5*a['log_mae']+.005*a['wape_pct'])
    return float(np.mean(vals))
def train(folder,out,trials=16,basic=False):
    start=time.perf_counter()
    out.mkdir(parents=True,exist_ok=True)
    models=out/'models'
    models.mkdir(exist_ok=True)
    rows=profile(folder)
    keys=list(rows)
    groups=np.array([k[0] for k in keys])
    X=np.array([r['x'] for r in rows.values()])
    base=np.array([r['stage'].ms for r in rows.values()])
    dev=np.array([[r['observed'][i] for i in DEV] for r in rows.values()])
    target=np.log(np.median(dev,axis=1)/base)
    names=REGISTRY[:3] if basic else REGISTRY
    config=dict(seed=SEED,variables=FIELDS,schema=1,platform=platform.system(),versions=versions(),
                data={f:digest(folder/f) for f in ('spark2.csv','spark4.csv')},
                code={f:digest(f) for f in ('study.py','portable.py','replay.py')},
                models=names,optimizer='seeded random' if basic else 'Optuna TPE',calibration=[1,2,3],development=DEV,
                test=TEST,folds=sorted(set(groups.tolist())),units=len(keys))
    run=hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest()[:16]
    if (out/'config.json').exists() and json.loads((out/'config.json').read_text())!=config:
        raise ValueError('Different code, data or environment. Choose a new output directory.')
    write(out/'config.json',config)
    log=out/'events.jsonl'
    def event(**kw):
        with log.open('a') as f: print(json.dumps(dict(utc=now(),run=run,**kw)),file=f)
    event(event='start',trials=trials)
    if not basic:
        import optuna
        optuna.logging.set_verbosity(optuna.logging.ERROR)
    class RandomTrial:
        def __init__(self,i):self.rng=random.Random(SEED+i)
        def suggest_int(self,k,a,b,step=1):return self.rng.choice(list(range(a,b+1,step)))
        def suggest_float(self,k,a,b,log=False):
            return math.exp(self.rng.uniform(math.log(a),math.log(b))) if log else self.rng.uniform(a,b)
    def cross(name,p):
        pred=base.copy()
        for g in config['folds']:
            idx=groups==g
            m=make(name,p).fit(X[~idx],target[~idx])
            pred[idx]=native(m,X[idx],base[idx])
        return pred
    history=[]
    params={}
    forecasts={'Median':base}
    for name in names:
        checkpoint=out/(name+'.json')
        records=json.loads(checkpoint.read_text()) if checkpoint.exists() else []
        if not basic:
            # Recreate each study from completed trials, with deterministic per-trial sampler seeds.
            study=optuna.create_study(direction='minimize')
            for r in records:
                study.add_trial(optuna.trial.create_trial(params=r['params'],value=r['loss'],
                    distributions={k:optuna.distributions.json_to_distribution(d) for k,d in r['dist'].items()}))
        for i in range(len(records),trials):
            t=time.perf_counter()
            if basic: trial=RandomTrial(i)
            else:
                study.sampler=optuna.samplers.TPESampler(seed=SEED+i,n_startup_trials=5)
                trial=study.ask()
            p=suggest(name,trial)
            pred=cross(name,p)
            loss=score(dev,pred,groups)
            if not basic:study.tell(trial,loss)
            dist={} if basic else {k:optuna.distributions.distribution_to_json(d) for k,d in trial.distributions.items()}
            r=dict(model=name,trial=i,loss=loss,params=p,dist=dist,seconds=time.perf_counter()-t)
            records.append(r)
            write(checkpoint,records)
            event(event='trial',model=name,trial=i,loss=loss)
        history.extend([dict(model=name,trial=r['trial'],loss=r['loss'],parameters=json.dumps(r['params']),seconds=r['seconds']) for r in records])
        best=min(records,key=lambda r:r['loss'])
        params[name]=best['params']
        forecasts[name]=cross(name,params[name])
        print(name,best['loss'],params[name],flush=True)
    forecasts['Ensemble']=np.exp(np.mean([np.log(forecasts[n]) for n in names],axis=0))
    save(out/'search.csv',history)
    write(out/'params.json',params)
    save(out/'validation.csv',[dict(workload=k[0],stride=k[1],stage=k[2],slots=k[3],**{n:float(p[i]) for n,p in forecasts.items()}) for i,k in enumerate(keys)])
    all_metrics=[]; folds=[]; parity={}; fitted={}; cost=[]
    for name,p in forecasts.items():
        t=time.perf_counter()
        if name=='Median':
            m={'kind':'linear','weights':[0.]*len(FIELDS),'bias':0.}
            ref=base
        elif name=='Ensemble':
            m={'kind':'mean','members':[fitted[n] for n in names]}
            ref=np.exp(np.mean([np.log([predict(fitted[n],r) for r in rows.values()]) for n in names],axis=0))
        else:
            fitted_model=make(name,params[name]).fit(X,target)
            ref=native(fitted_model,X,base)
            m=export(name,fitted_model)
        fitted[name]=m
        file=models/(name+'.json')
        write(file,dict(format=1,features=FIELDS,name=name,run=run,model=m))
        fit_ms=1000*(time.perf_counter()-t)
        m=read_model(file)['model']
        t=time.perf_counter_ns()
        for _ in range(20): pred=np.array([predict(m,r) for r in rows.values()])
        us=(time.perf_counter_ns()-t)/20000/len(rows)
        parity[name]=float(np.max(np.abs(pred-ref)))
        if not np.allclose(ref,pred,rtol=2e-5,atol=1e-5):raise AssertionError((name,parity[name]))
        cost.append(dict(model=name,bytes=file.stat().st_size,fit_export_ms=fit_ms,portable_us_per_stage=us,parity_max_ms=parity[name]))
        all_metrics.append(dict(model=name,split='family_cv',objective=score(dev,p,groups),**metrics(dev,np.repeat(p,len(DEV)))))
        for g in config['folds']:
            idx=groups==g
            folds.append(dict(model=name,held_out=g,**metrics(dev[idx],np.repeat(p[idx],len(DEV)))))
        event(event='registered',model=name,sha256=digest(file),parity=parity[name])
    save(out/'comparison.csv',all_metrics)
    save(out/'folds.csv',folds)
    save(out/'overhead.csv',cost)
    write(out/'training.json',dict(run=run,finished=now(),seconds=time.perf_counter()-start,
          process_cpu_s=time.process_time(),logical_cpus=os.cpu_count(),trials=len(history),
          rows=len(keys)*len(DEV),versions=config['versions'],execution=os.getenv('GITHUB_RUN_ID','interactive')))
    print('Checked numeric model reloads',parity,flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--folder',type=Path,default=Path('results'))
    a.add_argument('--out',type=Path,default=Path('run'))
    a.add_argument('--trials',type=int,default=16)
    a.add_argument('--basic',action='store_true')
    args=a.parse_args()
    train(args.folder,args.out,args.trials,args.basic)
