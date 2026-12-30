"""Verify actual executor profiles on YARN and compare cold/warm action times."""
import os,socket,time,json,urllib.request
from pathlib import Path
from pyspark import SparkConf,SparkContext,TaskContext
from pyspark.resource import ResourceProfileBuilder,ExecutorResourceRequests,TaskResourceRequests
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'Accept':'application/json'}),timeout=8) as r:
        return json.load(r)
def observe(it):
    start=time.monotonic_ns()
    p=TaskContext.get()
    n=cut=0
    for a,b in it:
        n+=1
        cut+=int(a//125000 != b//125000)
    yield (p.stageId(),socket.gethostname(),os.environ['CONTAINER_ID'],n,cut,(time.monotonic_ns()-start)//1000)
def profile(c,m):
    req=ExecutorResourceRequests().cores(c).memory(str(m)+'m').memoryOverhead('384m')
    return ResourceProfileBuilder().require(req).require(TaskResourceRequests().cpus(1)).build
# The three actions form a dependent pipeline. Each action has a single Spark stage.
def blocks(iterator, step, src, dst):
    p=TaskContext.get()
    bins=[0]*8
    for a,b in iterator:
        x,y=a//125000,b//125000
        if step==0:
            if x!=y: bins[x]+=1
        elif step==1:
            if x==src and x!=y: bins[y]+=1
        else:
            if x==dst and y==src: bins[0]+=1
    return bins

def experiment(sc,edges,profiles):
    import statistics as stats,itertools
    # Median action milliseconds, not hardware energy. Charge planned vcore and memory requests.
    shapes=[(1,640),(2,1152)]
    counters={}
    records=[]
    trace={'master':sc.master,'app':sc.applicationId,'spark':sc.version,
           'partitions':[16,1,24],'edges':len(edges),'containers':counters,'jobs':records,
           'units':'ms including orchestration; scoring uses requested vcore- and GiB-ms',
           'hardware_energy':None,'dvfs':False,'logical_workers':2,'physical_hosts':1}
    def elapsed(t):
        return 1000*(time.perf_counter()-t)
    def result(it,k,source,target):
        return [(TaskContext.get().stageId(),socket.gethostname(),os.environ['CONTAINER_ID'],blocks(it,k,source,target))]
    def run(policy,rep,deadline=None,cal=None):
        start=time.perf_counter()
        actions=[]
        source=target=None
        for k in range(3):
            t0=time.perf_counter()
            remaining=None
            if policy=='sizing':
                remaining=deadline*.95-elapsed(start)
                paths=[]
                for path in itertools.product([0,1],repeat=3-k):
                    times=[cal[k+j][p][0] for j,p in enumerate(path)]
                    price=sum(cal[k+j][p][1] for j,p in enumerate(path))
                    paths.append((sum(times),price,path))
                acceptable=[x for x in paths if x[0]<=remaining]
                pick=min(acceptable,key=lambda x:(x[1],x[0])) if acceptable else min(paths)
                idx=pick[2][0]
            else:
                idx=0 if policy=='cal-small' else 1
            cores,mem=shapes[idx]
            partitioned=sc.parallelize(edges,[16,1,24][k]).withResources(profiles[idx])
            tasks=partitioned.mapPartitions(lambda it:result(it,k,source,target)).collect()
            bins=list(map(sum,zip(*(x[3] for x in tasks))))
            assert len(set(x[0] for x in tasks))==1
            who=sorted({(row[1],row[2]) for row in tasks})
            for node,cid in who:
                if cid not in counters:
                    meta=get('http://'+node+':8042/ws/v1/node/containers/'+cid)['container']
                    counters[cid]=[node,int(meta['totalVCoresNeeded']),int(meta['totalMemoryNeededMB'])]
                assert counters[cid]==[node,cores,mem+384]
            if k==0: source=bins.index(max(bins))
            if k==1: target=bins.index(max(bins))
            actions.append(dict(id=tasks[0][0],profile=profiles[idx].id,index=idx,elapsed=round(elapsed(t0),3),
                                containers=[cid for _,cid in who],value=max(bins),
                                remaining=None if remaining is None else round(remaining,3)))
        total=elapsed(start)
        rec={'policy':policy,'repeat':rep,'wall_ms':round(total,3),'deadline_ms':deadline,
              'late':total>deadline if deadline else None,'actions':actions,'blocks':[source,target]}
        records.append(rec)
        assert [r['value'] for r in actions]==checks and [source,target]==[s,d]
        print('YJOB',policy,rep,round(total,1),rec['late'],[r['index'] for r in actions],flush=True)
        return rec
    a=blocks(edges,0,None,None)
    s=a.index(max(a))
    b=blocks(edges,1,s,None)
    d=b.index(max(b))
    checks=[max(a),max(b),blocks(edges,2,s,d)[0]]
    for rep in range(3):
        for name in (['cal-small','cal-large'] if rep%2==0 else ['cal-large','cal-small']):
            run(name,rep)
    cal=[]
    for k in range(3):
        opts=[]
        for i,name in enumerate(['cal-small','cal-large']):
            seq=[r['actions'][k] for r in records if r['policy']==name]
            c,m=shapes[i]
            opts.append([stats.median(x['elapsed'] for x in seq),
                         stats.median(x['elapsed']*len(x['containers'])*(c+(m+384)/1024) for x in seq)])
        cal.append(opts)
    trace['calibration']=cal
    deadline=round(1.5*sum(row[1][0] for row in cal),3)
    for rep in range(5):
        for name in (['fixed','sizing'] if rep%2==0 else ['sizing','fixed']):
            run(name,rep,deadline,cal)
    assert len({c[0] for c in counters.values()})==2
    Path('adaptive.json').write_text(json.dumps(trace,indent=2))
    for i,r in enumerate(records):print('BDROW',i,json.dumps(r,separators=(',',':')))
    print('BDMETA',json.dumps({k:v for k,v in trace.items() if k!='jobs'},separators=(',',':')))

def main(sc):
    assert sc.master=='yarn' and sc.applicationId.startswith('application_')
    edges=[tuple(map(int,x.split())) for x in Path('/bench/50.tsv').read_text().splitlines()]
    assert len(edges)==102101
    baseline=sum(a//125000!=b//125000 for a,b in edges)
    record=dict(app=sc.applicationId,master=sc.master,spark=sc.version,source='web-Google stride 50',edges=len(edges),experiments=[])
    profiles=[profile(1,640),profile(2,1152)]
    for i in [0,0,1,1,0]:
        cores,heap=[(1,640),(2,1152)][i]
        resource=profiles[i]
        start=time.perf_counter()
        rdd=sc.parallelize(edges,24).withResources(resource)
        tasks=rdd.mapPartitions(observe).collect()
        elapsed=(time.perf_counter()-start)*1000
        assert sum(row[3] for row in tasks)==len(edges) and sum(row[4] for row in tasks)==baseline
        containers=[]
        for host,cid in sorted({(row[1],row[2]) for row in tasks}):
            info=get('http://'+host+':8042/ws/v1/node/containers/'+cid)['container']
            cont={'node':host,'cid':cid,'mb':int(info['totalMemoryNeededMB']),'vcores':int(info['totalVCoresNeeded'])}
            print('ALLOCATION',cont,flush=True)
            assert cont['mb']==heap+384 and cont['vcores']==cores
            containers.append(cont)
        row=dict(stage=tasks[0][0],profile=resource.id,request=[cores,heap],duration_ms=round(elapsed,2),cut=baseline,containers=containers)
        record['experiments'].append(row)
        print('STAGE',row['stage'],row['duration_ms'],flush=True)
    assert len({c['node'] for row in record['experiments'] for c in row['containers']})==2
    Path('allocation.json').write_text(json.dumps(record,indent=2))
    print('EVIDENCE',json.dumps(record),flush=True)
    experiment(sc,edges,profiles)
    import dag
    dag.run(sc,edges,profiles,get)
if __name__=='__main__':
    with SparkContext(conf=SparkConf().setAppName('BD16-YARN-profiles')) as sc:
        sc.setLogLevel('WARN')
        main(sc)
