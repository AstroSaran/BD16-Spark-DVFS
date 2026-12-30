"""One collect action, two actual shuffles, three executor profiles by stage.
Compare predefined paths in an already warm Spark-on-YARN application.
"""
import json, os, socket, operator, hashlib, time, statistics
from collections import Counter
from pathlib import Path
from pyspark import AccumulatorParam, TaskContext

class Audit(AccumulatorParam):
    def zero(self,value):
        return []
    def addInPlace(self,a,b):
        a.extend(b)
        return a

def visit(rows,k,acc):
    ctx=TaskContext.get()
    acc.add([(k,ctx.stageId(),ctx.partitionId(),socket.gethostname(),os.environ['CONTAINER_ID'])])
    if k==0:
        for u,v in rows:yield (u,1)
    elif k==1:
        for u,degree in rows:yield (degree,1)
    else:
        yield from rows

def run(sc,edges,profiles,get):
    sc.addPyFile(str(Path(__file__).resolve()))
    expected=Counter(Counter(u for u,v in edges).values())
    digest=hashlib.sha256(json.dumps(sorted(expected.items())).encode()).hexdigest()
    assert sum(k*v for k,v in expected.items())==len(edges)
    runs=[]
    verified={}
    def trial(path,rep):
        group='degree-'+path+'-'+str(rep)
        sc.setJobGroup(group,'BD16 out-degree histogram '+path)
        requested=[profiles[1 if x=='L' else 0] for x in path]
        events=sc.accumulator([],Audit())
        begin=time.perf_counter()
        base=sc.parallelize(edges,16).withResources(requested[0])
        degrees=base.mapPartitions(lambda xs:visit(xs,0,events)).reduceByKey(operator.add,1)
        degrees=degrees.withResources(requested[1])
        histogram=degrees.mapPartitions(lambda xs:visit(xs,1,events)).reduceByKey(operator.add,8)
        histogram=histogram.withResources(requested[2])
        rows=histogram.mapPartitions(lambda xs:visit(xs,2,events)).collect()
        elapsed=round((time.perf_counter()-begin)*1000,3)
        assert len(rows)==len(expected) and dict(rows)==expected
        ids=sc.statusTracker().getJobIdsForGroup(group)
        assert len(ids)==1,ids
        step=[]
        for k,n in enumerate((16,1,8)):
            entries=[e for e in events.value if e[0]==k]
            assert sorted(r[2] for r in entries)==list(range(n))
            stages=set(e[1] for e in entries)
            assert len(stages)==1
            counts=Counter(r[4] for r in entries)
            for _,_,_,node,cid in entries:
                if cid not in verified:
                    m=get('http://'+node+':8042/ws/v1/node/containers/'+cid)['container']
                    verified[cid]=[node,int(m['totalVCoresNeeded']),int(m['totalMemoryNeededMB'])]
                want=[node,1,1024] if path[k]=='S' else [node,2,1536]
                assert verified[cid]==want,(k,cid,verified[cid],want)
            step.append(dict(stage=next(iter(stages)),profile=requested[k].id,tasks=dict(counts)))
        assert len({v['stage'] for v in step})==3
        # Point-in-time allocations include idle executors and the application master.
        # The test network is isolated and carries no other applications.
        app=get('http://leader:8088/ws/v1/cluster/apps/'+sc.applicationId)['app']
        row=dict(path=path,rep=rep,job=ids[0],wall_ms=elapsed,stages=step,
                 allocated_mib=app.get('allocatedMB'),allocated_vcores=app.get('allocatedVCores'),
                 running_containers=app.get('runningContainers'),answer_sha256=digest)
        runs.append(row)
        print('DAG',path,rep,ids[0],elapsed,row['allocated_mib'],row['allocated_vcores'],flush=True)
    for rep in range(-3,0):trial('LLL',rep)
    deadline=round(1.5*statistics.median(x['wall_ms'] for x in runs),3)
    for rep in range(8):
        for path in (('LLL','LSL') if rep%2==0 else ('LSL','LLL')):
            trial(path,rep)
    data=dict(source='web-Google stride 50',master=sc.master,app=sc.applicationId,edges=len(edges),
              vertices_with_outgoing_edges=sum(expected.values()),buckets=len(expected),spark=sc.version,
              deadline_ms=deadline,containers=verified,jobs=runs,physical_energy_j=None,
              frequency_control=False,host_vms=1,logical_nodemanagers=2)
    Path('histogram-raw.json').write_text(json.dumps(data))
