"""Publish the benchmark data as an editable two-page technical appendix.
Only public project measurements appear here. No student identities are used.
"""
from pathlib import Path
from statistics import median
import json
from docx import Document
from docx.shared import Pt, Mm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.enum.table import WD_TABLE_ALIGNMENT as TableAlign, WD_CELL_VERTICAL_ALIGNMENT as Valign
from docx.oxml import OxmlElement as X
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

out=Path('supplement')
data=json.loads(Path('evidence/yarn_shuffle.json').read_text())
rows=[r for r in data['jobs'] if r['rep']>=0]
pairs=[[next(r for r in rows if r['rep']==p and r['path']==k) for k in ('LLL','LSL')] for p in range(8)]
diffs=[b['wall_ms']-a['wall_ms'] for a,b in pairs]
assert set((x['running_containers'],x['allocated_vcores'],x['allocated_mib']) for x in data['jobs'])=={(6,7,6528)}
assert {x[0] for x in data['containers'].values()}=={'nm2'}
assert {r['late'] for r in rows}=={False}
doc=Document()
doc.core_properties.title='BD-16 | Spark stage profiles in a single YARN job'
doc.core_properties.author='BD-16'
s=doc.sections[0]
s.page_width=Mm(210)
s.page_height=Mm(297)
s.top_margin=Mm(24)
s.bottom_margin=Mm(24)
s.left_margin=Mm(31)
s.right_margin=Mm(26)
s.header_distance=Mm(13)
s.footer_distance=Mm(13)
number=X('w:pgNumType')
number.set(qn('w:start'),'23')
s._sectPr.append(number)
base=doc.styles['Normal']
base.font.name='Times New Roman'
base.font.size=Pt(12)
base.font.color.rgb=RGBColor(0,0,0)
base.paragraph_format.space_after=Pt(5)
base.paragraph_format.line_spacing=1.35
def txt(p,t,sz=12,b=False,i=False):
    r=p.add_run(t)
    r.bold=b
    r.italic=i
    r.font.name='Times New Roman'
    r.font.size=Pt(sz)
    return r
def para(t,size=12,b=False,align=Align.JUSTIFY,space=5,height=1.35,ital=False):
    p=doc.add_paragraph()
    p.alignment=align
    p.paragraph_format.space_after=Pt(space)
    p.paragraph_format.line_spacing=height
    txt(p,t,size,b,ital)
    return p
def head(t):
    p=para(t,13,True,Align.LEFT,3,1.12)
    p.paragraph_format.space_before=Pt(5)
    p.paragraph_format.keep_with_next=True
def caption(t):
    para(t,11,True,Align.CENTER,5,1.1)
def note(t):
    para(t,10.5,False,Align.LEFT,5,1.1,True)
def title(t):
    para(t,15,True,Align.CENTER,10,1.15)
def tabwidth(p):
    p.paragraph_format.tab_stops.add_tab_stop(Mm(152),2)
    p.paragraph_format.line_spacing=1
    p.paragraph_format.space_after=Pt(0)
def line(p,side):
    border=X('w:pBdr')
    e=X('w:'+side)
    for k,v in [('val','single'),('sz','5'),('space','5'),('color','333333')]:e.set(qn('w:'+k),v)
    border.append(e)
    p._p.get_or_add_pPr().append(border)
h=s.header.paragraphs[0]
tabwidth(h)
txt(h,'22AIE312    Big Data Analytics',10,True)
txt(h,'\tProblem ID  BD-16',10,False,True)
line(h,'bottom')
f=s.footer.paragraphs[0]
tabwidth(f)
txt(f,'Spark on YARN    /    Supplementary experiment\t',10)
field=X('w:fldSimple')
field.set(qn('w:instr'),' PAGE ')
f._p.append(field)
line(f,'top')
def table(headers,widths,values):
    t=doc.add_table(rows=0,cols=len(headers))
    t.alignment=TableAlign.CENTER
    t.style='Table Grid'
    t.autofit=False
    for col,w in zip(t.columns,widths):col.width=Mm(w)
    for i,row in enumerate([headers]+values):
        cells=t.add_row().cells
        for c,w,x in zip(cells,widths,row):
            c.width=Mm(w)
            c.vertical_alignment=Valign.CENTER
            p=c.paragraphs[0]
            p.alignment=Align.CENTER
            pf=p.paragraph_format
            pf.space_before=Pt(3.5)
            pf.space_after=Pt(3.5)
            pf.line_spacing=1
            txt(p,str(x),10.5,i==0)
            if i==0:
                e=X('w:shd')
                e.set(qn('w:fill'),'EAEAEA')
                c._tc.get_or_add_tcPr().append(e)
def links(items):
    p=doc.add_paragraph()
    p.alignment=Align.LEFT
    p.paragraph_format.space_before=Pt(4)
    p.paragraph_format.space_after=Pt(3)
    p.paragraph_format.line_spacing=1.2
    for i,(label,url) in enumerate(items):
        if i:txt(p,'     •     ',10)
        link=X('w:hyperlink')
        link.set(qn('r:id'),p.part.relate_to(url,RT.HYPERLINK,is_external=True))
        r=txt(p,label,11)
        r.underline=True
        link.append(r._r)
        p._p.append(link)
repo='https://github.com/AstroSaran/BD16-Spark-DVFS'
branch='/blob/experiment/stage-forecast-20261221/'
title('APPENDIX F    STAGE PROFILES IN ONE YARN JOB')
head('F.1   Experimental question')
para('Can Spark change executor profiles between shuffle stages of one job, and does the application then hold fewer resources? Appendix C tested separate actions. Here, one collect action triggered three stages in Spark 4.0.1 on Hadoop YARN 3.4.1.')
para('The input was a stride-50 sample of 102,101 directed links from web-Google. Spark grouped edges by source vertex, computed each out-degree and counted vertices at each degree. A separate scan verified all nine buckets, covering 101,516 source vertices.')
head('F.2   Paired measurements')
para('A large executor (L) requested two vcores and 1,536 MiB. A small executor (S) requested one vcore and 1,024 MiB. Three warm LLL jobs set the deadline at 1.5 times their median duration. The next eight pairs alternated execution order. We set both paths before submission.')
caption('Table F.1    Driver time from RDD construction through collection')
table(['Pair','First','LLL (ms)','LSL (ms)','Difference (ms)'],[17,22,34,34,45],
[[i+1,'LLL' if a['job']<b['job'] else 'LSL',f"{a['wall_ms']:,.2f}",f"{b['wall_ms']:,.2f}",f"{diffs[i]:+.2f}"] for i,(a,b) in enumerate(pairs)])
note('Difference equals LSL minus LLL before rounding. Negative values favour the mixed path. The driver timer excludes the subsequent verification requests.')
head('F.3   Results')
para(f"Both paths met all eight deadlines of {data['deadline_ms']:,.3f} ms. Median wall time was 1,514.47 ms for LLL and 1,634.73 ms for LSL. The mixed path finished sooner in three pairs. The median within-pair difference was {median(diffs):.2f} ms. This sample provides no consistent speed advantage for the mixed path.")
links([('Graph dataset','https://snap.stanford.edu/data/web-Google.html'),('Workflow record',repo+'/actions/runs/'+str(data['source_run'])),('Paired results',repo+branch+'evidence/yarn_shuffle.json')])
doc.add_page_break()
title('F.4    VERIFYING THE EXECUTOR CHANGE')
para('Job 57 used two separate executor containers. The first and last stages ran on the same large executor. The middle stage used a smaller executor. The original JVM retained its heap.')
caption('Table F.2    Spark event records and YARN allocations for job 57')
job=pairs[0][1]
stageRows=[]
for st in job['stages']:
    cid=next(iter(st['tasks']))
    node,cores,mb=data['containers'][cid]
    stageRows.append([st['stage'],cid[-6:],sum(st['tasks'].values()),cores,f'{mb:,}',f"{st['shuffle_read']:,}",f"{st['shuffle_write']:,}",st['stage_ms']])
table(['Stage','Container','Tasks','Cores','MiB','Read (B)','Write (B)','ms'],[15,24,15,15,16,26,25,16],stageRows)
note('Container IDs are abbreviated to the last six digits. Read and write values refer to shuffle traffic. Stage durations exclude some driver overhead.')
p=doc.add_paragraph()
p.alignment=Align.CENTER
p.paragraph_format.line_spacing=1
p.paragraph_format.space_after=Pt(2)
p.add_run().add_picture(str(out/'job57.png'),width=Mm(149))
note('Figure F.1    The dashboard shows the middle stage of job 57 and its NodeManager record.')
head('F.5   Allocation and energy limits')
para('The ResourceManager reported six running containers, seven allocated vcores and 6,528 MiB after every job. These snapshots include the application master and idle executors. The smaller middle stage did not reduce the allocation observed at job completion.')
para('The two NodeManagers shared one VM. Only nm2 processed this histogram. The run verifies stage-level profile selection. It provides no physical power measurement, CPU frequency intervention or evidence of energy savings across independent machines.')
head('F.6   Dashboard demonstration')
para('Open BD16_Live.html and select YARN, then Pair 1 under the shuffle experiment. Select stage 66 to inspect its container. The accompanying 43-second video also shows the separate delay simulation.',11.5,False,Align.LEFT,3,1.2)
links([('Play the local video','BD16_YARN_Demo.mp4'),('Source and logs',repo+'/tree/'+data['commit']+'/yarn-lab'),('Spark documentation','https://spark.apache.org/docs/4.0.1/running-on-yarn.html')])
doc.save(out/'BD16_YARN_Appendix_F.docx')
