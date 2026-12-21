"""Rebuild the illustrated research brief from the frozen BD16 run."""
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle
from pathlib import Path
import csv,json,statistics,math,textwrap
from evaluate import read
R=Path('run'); E=R/'evaluation'
scores=read(E/'scores.csv');summary=read(E/'summary.csv');cv=read(R/'comparison.csv')
assert json.loads((R/'training.json').read_text())['run']=='8d0d16550dd68ddd'
def pick(rows,**kwargs):return next(r for r in rows if all(r[k]==str(v) for k,v in kwargs.items()))
def val(split,beta,policy):return pick(summary,split=split,beta=beta,policy=policy)
ink='#142f43';mut='#465f71';green='#007769';orange='#ab4e29';pale='#edf5f4';blue='#33669c'
mpl.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'axes.spines.top':False,
'axes.spines.right':False,'axes.spines.left':False,'axes.edgecolor':'#b3c2c9','font.size':9,'text.color':ink,
'xtick.color':mut,'ytick.color':mut,'axes.labelcolor':mut})
pdf=PdfPages('BD16_Results.pdf',metadata={'Title':'BD16 | Spark scheduling under deadline constraints','Author':'BD16 research team'})
def txt(x,y,s,sz=10,c=ink,b=False,**kw):
    return fig.text(x,y,s,fontsize=sz,color=c,fontweight='bold' if b else 'normal',va='top',**kw)
def rect(x,y,w,h,c):fig.add_artist(Rectangle((x,y-h),w,h,transform=fig.transFigure,facecolor=c,edgecolor='none',zorder=-1))
def para(y,s,width=95,sz=10):
    txt(.075,y,'\n'.join(textwrap.wrap(s,width)),sz,mut,linespacing=1.48)
def start(page,title,sub):
    global fig
    fig=plt.figure(figsize=(8.27,11.69))
    rect(0,1,1,.012,green)
    txt(.075,.951,'BD16    /    SPARK SCHEDULING LAB',9,green,True)
    txt(.925,.951,'21 DEC 2026     •     '+str(page).zfill(2)+' / 04',9,mut,True,ha='right')
    txt(.075,.902,title,21,ink,True)
    txt(.075,.859,sub,10.6,mut)
    rect(.075,.061,.85,.001,'#c5d5d8')
    txt(.075,.046,'SPARK 4.0.1     /     STAGE REPLAY',8,mut,True)
    txt(.925,.046,'Modelled energy   •   Measured reference times',8,mut,ha='right')
def end():pdf.savefig(fig);plt.close(fig)
def table(y,heads,rows,xs,rh=.033,marked=(),sz=9):
    rect(.075,y,.85,rh,ink)
    for i,(x,h) in enumerate(zip(xs,heads)):txt(x,y-.009,h,8.1,'white',True,ha='left' if not i else 'right')
    for j,r in enumerate(rows):
        yy=y-(j+1)*rh
        if j in marked:rect(.075,yy,.85,rh,'#ddf2ec')
        elif j%2==0:rect(.075,yy,.85,rh,'#f1f5f7')
        for i,(x,t) in enumerate(zip(xs,r)):txt(x,yy-.008,str(t),sz,green if j in marked else ink,j in marked,ha='left' if not i else 'right')
def heading(y,s):txt(.075,y,s,13,ink,True)
def pct(v):return f'{float(v):.2f}%'
def stat(x,n,desc):
    txt(x,.780,n,20,green,True);txt(x,.743,desc,8.6,mut)
start(1,'When is slowing Spark worth it?','Four evaluation sets compare learned stage forecasts with simpler scheduling rules.')
rect(.075,.804,.85,.099,pale)
stat(.092,'5.11 M','Edges in the full graph');stat(.38,'120','Optuna trials');stat(.645,'4,320','Held-out policy replays')
heading(.666,'At a 1.5× deadline, sizing alone kept all 30 full-graph jobs on time')
para(.627,'The selected XGBoost controller saved 0.80 percentage points more estimated energy than sizing alone. It missed one deadline on CrossBlock by 5.98 ms. At 2.0×, XGBoost saved 28.53% and met all 30 deadlines, close to the original joint planner’s 28.47%.',93)
names={'Fixed':'Fixed reference','Size':'Sizing only','Joint':'Original joint','Margin':'Median + 20%','Forecast':'Ridge forecast','Selected':'XGBoost + 30%'}
rows=[]
for n,label in names.items():
    r=val('Full',1.5,n)
    rows.append([label,f"{float(r['mean_j']):.2f}",f"{float(r['mean_ms']):,.1f}",pct(r['saving_pct']),r['misses']+'/30'])
table(.530,['Full graph · 1.5×','Mean J','Mean ms','Saving','Late'],rows,[.09,.46,.622,.77,.904],.034,(1,5))
txt(.075,.276,'Savings compare total paired joules against fixed settings. Times include modelled switch delays.',8.6,mut)
heading(.229,'The strongest baseline changes with the workload')
para(.193,'For the three unseen jobs on smaller graph samples, the margin-only controller saved 22.99% and XGBoost saved 19.80%. Each missed one of 90 deadlines at 1.5×. This evidence supports reporting both policies. A single learned controller did not dominate across data sizes.',94)
end()
start(2,'Forecast accuracy and transfer','The winning predictor changed when the execution environment and input size changed.')
heading(.808,'Weighted absolute percentage error by split')
rows=[]
for m in ['Median','Ridge','ExtraTrees','GradientBoosting','XGBoost','LightGBM','CatBoost','Ensemble']:
    rows.append([m,pct(pick(cv,model=m)['wape_pct'])]+[pct(pick(scores,model=m,split=s)['wape_pct']) for s in ('Later','Workers','Unseen','Full')])
table(.768,['Model','CV','Later','Workers','Unseen','Full'],rows,[.087,.417,.529,.659,.78,.905],.031,(2,4),8.6)
para(.469,'WAPE is total absolute error divided by total observed time. CV uses the development folds for tuning. The four test columns cover 320, 640, 360 and 120 recorded stage times respectively.',95,9.3)
heading(.395,'Error rose at scale for the validation winner')
para(.359,'Ridge ranked first on the grouped validation objective, but its full-graph WAPE reached 25.48%. Extra Trees had the lowest error on three test sets. We kept the development selection fixed to avoid choosing a winner using the test results.',93)
heading(.257,'How the scheduler was selected')
para(.22,'We scored each forecast with four time margins (0%, 10%, 20%, 30%). The score adds the energy ratio to fixed, twice the miss fraction, the grouped prediction loss and latency in microseconds divided by 10,000. XGBoost with a 30% margin won on the 120 development replays per configuration. The relative weights are research choices, and a different miss penalty can change the ranking.',95,9.8)
end()
start(3,'Learning from a small profile set','Each model predicts a correction to the median of three calibration runs.')
data=read(R/'learning.csv')
search=read(R/'search.csv')
colors=[green,orange,blue,'#925697','#91662f','#253850']
ax=fig.add_axes([.142,.593,.745,.165])
for m,c in zip(dict.fromkeys(r['model'] for r in search),colors):
    y=[float(r['loss']) for r in search if r['model']==m]
    ax.step(range(1,21),[min(y[:i]) for i in range(1,21)],where='post',lw=1.8,label=m,color=c)
ax.set(xticks=[1,5,10,15,20],xlabel='Optuna trial',ylabel='Best validation loss')
ax.grid(axis='y',alpha=.2);ax.legend(fontsize=7.7,frameon=False,ncol=3,loc='upper right')
heading(.815,'Twenty trials per model family')
para(.526,'The loss averages log-scale absolute error and WAPE as a fraction. Each of the four held-out families has equal weight. Extra Trees struggled in this search but transferred well.',95,9.5)
heading(.441,'Development curves with fixed hyperparameters')
for index,model in enumerate(('Ridge','XGBoost','ExtraTrees')):
    a=fig.add_axes([.115+index*.276,.237,.235,.136])
    for split,c in [('train',green),('validation',orange)]:
        yy=[statistics.mean(float(r['wape_pct']) for r in data if r['model']==model and r['split']==split and int(r['families'])==i) for i in (1,2,3)]
        a.plot([1,2,3],yy,'o-',label=split.capitalize(),color=c,ms=4,lw=1.8)
    a.set(xticks=[1,2,3],xlabel='Training families',title=model,ylim=(0,45))
    if not index:a.set_ylabel('WAPE (%)')
    a.grid(axis='y',alpha=.18)
    a.tick_params(labelsize=8)
txt(.075,.169,'● Training',9,green,True);txt(.23,.169,'● Validation',9,orange,True)
para(.138,'Each point averages all eligible family combinations. The profiles come from one archive with 64 stage and slot combinations. Repeats do not create independent feature vectors.',94,9.3)
end()
start(4,'Evidence and limits','Measurements, simulation assumptions and the files needed to repeat the study.')
heading(.808,'What ran in the cloud')
para(.772,'Three new Spark runs used two workers on one Linux VM per run. Two- and four-slot configurations ran separately. The experiments used 560 workload calls and 1,568 stage rows including warm-up and calibration. Each run verified the Stanford SNAP web-Google archive before processing it.',94,9.6)
rows=[]
import re
for label,where in [('Four known jobs','worker'),('Three new jobs','transfer'),('Full graph','full')]:
    text=Path(where+'-results/evidence.txt').read_text()
    wall=re.findall(r'Elapsed .*?\): ([0-9:.]+)',text)
    ram=re.findall(r'Maximum resident set size .*?: (\d+)',text)
    cpus=re.findall(r'Percent of CPU this job got: (\d+%)',text)
    rows.append([label,' / '.join(wall),' / '.join(cpus),' / '.join(f'{int(x)/1024:.0f}' for x in ram)])
table(.665,['Spark run','Wall time · m:ss','CPU use','Peak RSS · MiB'],rows,[.087,.505,.678,.913],.032,(),8.3)
para(.525,'Values show two slots / four slots. GNU time reports peak resident memory per command. It does not sum the concurrent memory of every worker. The separate CPU training process took 6.30 seconds and peaked at 251 MiB. GPU and TPU allocation would add little for 64 tabular profiles.',96,9.3)
heading(.413,'Conditions on the result')
para(.379,'All three new jobs use the original graph. InHistogram groups vertices by in-degree, HubMax finds the largest out-degree, and CrossBlock counts links crossing ID ranges. Each job has three calibration repetitions before testing. This tests transfer after calibration, not cold-start scheduling.',96,9.4)
para(.288,'The model uses dynamic CPU power proportional to frequency cubed. At the full graph’s 2.0× budget, varying base power from 5 W to 20 W moves XGBoost savings from 43.15% to 10.92%. Physical DVFS, RAPL energy, container acquisition and cross-node network effects remain unmeasured.',96,9.4)
heading(.19,'Reproducibility links')
for j,(name,url) in enumerate([('SNAP dataset','https://snap.stanford.edu/data/web-Google.html'),('Training','https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/50838360412'),('Full graph','https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/50839375004'),('Audit','https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/50840905520')]):
    txt(.075+j*.204,.147,name+'  ↗',9,green,True,url=url)
txt(.075,.108,'Model run 8d0d16550dd68ddd   •   Python 3.12   •   Seed 24067   •   Public benchmark data',8.8,mut)
end()
pdf.close()
