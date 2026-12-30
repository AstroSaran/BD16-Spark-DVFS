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
if __name__=='__main__':
    with SparkContext(conf=SparkConf().setAppName('BD16-YARN-profiles')) as sc:
        sc.setLogLevel('WARN')
        main(sc)
