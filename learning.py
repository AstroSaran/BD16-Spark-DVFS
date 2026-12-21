"""Descriptive learning curves using tuned parameters. Never touch evaluation repetitions."""
from study import *
import itertools
def curves(folder,archive):
    cfg=json.loads((folder/'config.json').read_text())
    params=json.loads((folder/'params.json').read_text())
    rows=profile(archive)
    X=np.array([r['x'] for r in rows.values()])
    groups=np.array([k[0] for k in rows])
    base=np.array([r['stage'].ms for r in rows.values()])
    y=np.array([[r['observed'][i] for i in DEV] for r in rows.values()])
    target=np.log(np.median(y,axis=1)/base)
    details=[]
    for name,p in params.items():
        for held in cfg['folds']:
            pool=[g for g in cfg['folds'] if g!=held]
            for n in range(1,len(pool)+1):
                for combo in itertools.combinations(pool,n):
                    ix=np.isin(groups,combo)
                    model=make(name,p).fit(X[ix],target[ix])
                    pred=native(model,X,base)
                    for split,mask in [('train',ix),('validation',groups==held)]:
                        details.append(dict(model=name,families=n,profile_count=int(ix.sum()),jobs='+'.join(combo),held=held,split=split,
                            **metrics(y[mask],np.repeat(pred[mask],len(DEV)))))
    save(folder/'learning.csv',details)
    print(len(details),'learning-curve measurements')
if __name__=='__main__':curves(Path(sys.argv[1] if len(sys.argv)>1 else 'run'),Path('results'))
