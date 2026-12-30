"""Spark client for a dedicated, isolated YARN lab. See dedicated/README.md."""
from pathlib import Path
import argparse,itertools,statistics,json,os,time,socket,sys
from control import Lab,choose

def main():
    from pyspark import SparkContext
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'yarn-lab'))
    import probe
    parser=argparse.ArgumentParser()
    parser.add_argument('--nodes',nargs='+',required=True)
    parser.add_argument('--khz',nargs=2,type=int,required=True)
    parser.add_argument('--dedicated-lab',action='store_true',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    if len(set(args.khz))!=2 or min(args.khz)<=0:raise ValueError('need two distinct caps')
    edges=[tuple(map(int,x.split())) for x in Path('data/50.tsv').read_text().splitlines()]
    if len(edges)!=102101:raise ValueError('run prepare.py first')
    expected=[]
    src=dst=None
    for i in range(3):
        bins=probe.blocks(edges,i,src,dst)
        expected.append(bins)
        if i==0:src=bins.index(max(bins))
        if i==1:dst=bins.index(max(bins))
    def collect_partition(it,k,s,d):
        from pyspark import TaskContext
        return [(TaskContext.get().stageId(),socket.gethostname(),os.environ['CONTAINER_ID'],probe.blocks(it,k,s,d))]
    def stamp():return time.perf_counter()
    with Path(args.output).open('x') as file,SparkContext.getOrCreate() as sc:
        if sc.master!='yarn':raise RuntimeError('YARN required')
        sc.addPyFile(str(Path(probe.__file__).resolve()))
        pools=[probe.profile(1,640),probe.profile(2,1152)]
        seen={}
        def log(row):
            print(json.dumps(row),file=file,flush=True)
            os.fsync(file.fileno())
        def stage(i,key,s,d):
            shape,cap=key
            tick=stamp()
            with lab.meter(cap) as report:
                rdd=sc.parallelize(edges,[16,1,24][i]).withResources(pools[shape])
                parts=rdd.mapPartitions(lambda it:collect_partition(it,i,s,d)).collect()
            bins=list(map(sum,zip(*(r[3] for r in parts))))
            if bins!=expected[i]:raise ValueError('result mismatch')
            if len({r[0] for r in parts})!=1:raise ValueError('stage mismatch')
            for _,node,cid,_ in parts:
                if node not in report:raise ValueError('unmetered worker')
                if cid not in seen:
                    info=probe.get('http://'+node+':8042/ws/v1/node/containers/'+cid)['container']
                    seen[cid]=[node,int(info['totalVCoresNeeded']),int(info['totalMemoryNeededMB'])]
                if seen[cid]!=[node,shape+1,(1024,1536)[shape]]:raise ValueError('unverified YARN allocation')
            return dict(profile=shape,cap_khz=cap,seconds=stamp()-tick,
                        package_j=sum(m['package_j'] for m in report.values()),workers=report,
                        containers={r[2]:seen[r[2]] for r in parts},stage=parts[0][0],answer=bins)
        options=list(itertools.product((0,1),sorted(args.khz)))
        cal=[{option:[] for option in options} for _ in range(3)]
        with Lab(args.nodes,args.khz) as lab:
            log(dict(application=sc.applicationId,master=sc.master,units='package joules in action windows only',
                     nodes={h:{k:v for k,v in fields.items() if k!='boot_hash'} for h,fields in lab.info.items()}))
            def pipeline(policy,rep,setting=None,budget=None):
                start=stamp()
                rows=[]
                s=d=None
                for i in range(3):
                    key=setting if setting else choose(medians[i:],.95*budget-(stamp()-start))
                    row=stage(i,key,s,d)
                    bins=row['answer']
                    if i==0:s=bins.index(max(bins))
                    if i==1:d=bins.index(max(bins))
                    if policy=='calibrate':cal[i][key].append(row)
                    rows.append(row)
                elapsed=stamp()-start
                log(dict(policy=policy,rep=rep,stages=rows,deadline_s=budget,wall_s=elapsed,
                         package_j=sum(r['package_j'] for r in rows),late=elapsed>budget if budget else None))
            # Prewarm both profiles. Preserve these rows but do not fit them.
            fixed=(1,max(args.khz))
            for idx in (0,1):pipeline('warm',idx,(idx,max(args.khz)))
            for rep in range(3):
                for key in options[::(-1 if rep%2 else 1)]:pipeline('calibrate',rep,key)
            medians=[{key:tuple(statistics.median(x[k] for x in observations) for k in ('seconds','package_j'))
                      for key,observations in c.items()} for c in cal]
            budget=1.5*sum(c[fixed][0] for c in medians)
            for rep in range(5):
                for policy in (('fixed','joint') if rep%2==0 else ('joint','fixed')):
                    pipeline(policy,rep,fixed if policy=='fixed' else None,budget)
            if set(v[0] for v in seen.values())!=set(args.nodes):raise RuntimeError('incomplete participation')
        log(dict(completed=True,restoration_acknowledged=True))
if __name__=='__main__':main()
