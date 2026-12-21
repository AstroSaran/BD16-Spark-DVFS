"""Training and validation figures. Uses saved data only."""
import csv,sys,json,statistics
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from evaluate import read
def plots(folder):
    out=folder/'figures'
    out.mkdir(exist_ok=True)
    mpl.rcParams.update({'font.size':10,'axes.titleweight':'bold','axes.spines.top':False,'axes.spines.right':False,
        'axes.spines.left':False,'axes.edgecolor':'#cfdae0','axes.labelcolor':'#3d5669','xtick.color':'#3d5669',
        'ytick.color':'#3d5669','axes.titlecolor':'#122b42','figure.facecolor':'#ffffff'})
    def export(fig,name):
        fig.tight_layout(pad=2)
        fig.savefig(out/(name+'.png'),dpi=165,bbox_inches='tight')
        plt.close(fig)
    cols=['#057a75','#e16d3a','#3e71b9','#81489e','#945020','#243950']
    rows=read(folder/'search.csv')
    cv=read(folder/'comparison.csv')
    names=list(dict.fromkeys(r['model'] for r in rows))
    fig,(a,b)=plt.subplots(1,2,figsize=(12,4.8),gridspec_kw={'width_ratios':[1.3,1]})
    for c,name in zip(cols,names):
        values=[float(r['loss']) for r in rows if r['model']==name]
        a.step(range(1,len(values)+1),[min(values[:i+1]) for i in range(len(values))],where='post',label=name,c=c,lw=2)
    a.set(title='Best validation loss by trial',xlabel='Completed trials',ylabel='Grouped loss')
    a.legend(fontsize=8,ncol=2,frameon=False)
    a.grid(axis='y',alpha=.2)
    cv.sort(key=lambda r:float(r['wape_pct']))
    b.barh([r['model'] for r in cv],[float(r['wape_pct']) for r in cv],color=['#057a75' if i==0 else '#b2c9d7' for i in range(len(cv))])
    b.set(title='Validation error across families',xlabel='Weighted absolute percentage error (%)')
    b.invert_yaxis()
    export(fig,'optimization')
    if (folder/'learning.csv').is_file():
        data=read(folder/'learning.csv')
        fig,axes=plt.subplots(2,3,figsize=(12,6.3),sharey=True)
        for name,a in zip(names,axes.flat):
            for split,c in [('train',cols[0]),('validation',cols[1])]:
                vals=[statistics.mean(float(r['wape_pct']) for r in data if r['model']==name and r['split']==split and int(r['families'])==i) for i in (1,2,3)]
                a.plot((1,2,3),vals,'o-',c=c,lw=2,label=split.capitalize())
            a.set(title=name,xticks=(1,2,3),xlabel='Families in training',ylabel='Mean WAPE (%)')
            a.grid(axis='y',alpha=.2)
        axes.flat[0].legend(frameon=False,fontsize=8)
        export(fig,'learning')
    data=read(folder/'evaluation'/'summary.csv')
    sets=list(dict.fromkeys(r['split'] for r in data))
    fig,axes=plt.subplots(1,len(sets),figsize=(4*len(sets),4.9),squeeze=False,sharey=True)
    for s,a in zip(sets,axes.flat):
        for c,name in zip(cols,['Fixed','Size','Joint','Margin','Forecast','Selected']):
            pts=[r for r in data if r['split']==s and r['policy']==name]
            a.plot([float(r['saving_pct']) for r in pts],[float(r['miss_pct']) for r in pts],'o-',color=c,label=name,lw=1.6,ms=5)
        a.set(title=s,xlabel='Estimated energy saving (%)')
        a.grid(alpha=.2)
    axes[0,0].set_ylabel('Missed deadlines (%)')
    axes[0,0].legend(frameon=False,fontsize=8)
    export(fig,'policies')
if __name__=='__main__':plots(Path(sys.argv[1] if len(sys.argv)>1 else 'run'))
