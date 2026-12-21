"""Live graph micro-batches on bounded CPU processes or real PySpark partitions."""
from concurrent.futures import ProcessPoolExecutor
from array import array
from functools import lru_cache
import math
import os
import sys
import time
import threading
import secrets
from pathlib import Path

N = 8192
LIMITS = (102101,510504,1021008,5105039)
JOBS = ('PageRank','InDegree','CrossBlock')

def mix(x):
    x ^= x >> 16
    x = (x * 0x7feb352d) & 0xffffffff
    x ^= x >> 15
    x = (x * 0x846ca68b) & 0xffffffff
    return x ^ (x >> 16)

@lru_cache(maxsize=4)
def partition(n,k,slots):
    a= k*n//slots
    b= (k+1)*n//slots
    dst=array('H',(mix(i+37) % (N if i%5 else 64) for i in range(a,b)))
    return a,dst

def compute(task):
    mode,n,k,slots,rank=task
    t=time.perf_counter()
    cpu=time.process_time()
    a,dst=partition(n,k,slots)
    if mode=='CrossBlock':
        result=sum(((i%N)//1024)!=(b//1024) for i,b in enumerate(dst,a))
    elif mode=='InDegree':
        result=[0]*N
        for b in dst:result[b]+=1
    else:
        result=[0.]*N
        for i,b in enumerate(dst,a):result[b]+=rank[i%N]
    return k,result,(time.perf_counter()-t)*1000,(time.process_time()-cpu)*1000,len(dst)

class Live:
    def __init__(self,use_spark=False):
        self.spark=use_spark
        self.pool=None
        self.session=None
        self.lock=threading.Lock()
        self.secret=secrets.token_urlsafe(24)
        self.state={'phase':'Ready','step':0}
        self.disabled=False

    def info(self):
        s=dict(self.state)
        if self.session:
            track=self.session.sparkContext.statusTracker()
            stages=[]
            for i in track.getActiveStageIds():
                status=track.getStageInfo(i)
                if status:
                    stages.append([int(i),status.numCompletedTasks,status.numTasks])
            s['stages']=stages
        return s

    def start(self):
        if self.spark:
            if self.session is None:
                self.state={'phase':'Starting Spark','step':0}
                os.environ.setdefault('SPARK_LOCAL_IP','127.0.0.1')
                os.environ['PYSPARK_PYTHON']=sys.executable
                from pyspark.sql import SparkSession
                self.session=(SparkSession.builder.master('local[4]').appName('BD16 Live')
                              .config('spark.ui.enabled','false').config('spark.ui.showConsoleProgress','false')
                              .config('spark.driver.bindAddress','127.0.0.1').config('spark.driver.host','127.0.0.1')
                              .config('spark.python.worker.reuse','true').getOrCreate())
                self.session.sparkContext.setLogLevel('ERROR')
                self.session.sparkContext.addPyFile(str(Path(__file__).resolve()))
        elif self.pool is None:
            self.pool=ProcessPoolExecutor(max_workers=4)

    def batch(self,req):
        if not isinstance(req,dict):raise ValueError('Invalid request')
        job,n,slots=req.get('job'),req.get('n'),req.get('slots')
        if type(n)!=int or type(slots)!=int or n not in LIMITS or slots not in (2,4) or job not in JOBS:
            raise ValueError('Unknown workload, size or parallelism')
        if not self.lock.acquire(blocking=False):raise BlockingIOError('A batch is already running')
        try:
            self.start()
            rounds=3 if job=='PageRank' else 1
            start=time.perf_counter()
            rank=[1./N]*N
            work=[0.]*slots
            cpu=[0.]*slots
            ids=[]
            durations=[]
            for step in range(rounds):
                self.state={'phase':'Processing','step':step+1,'total':rounds,'slots':slots}
                t=time.perf_counter()
                weights=None
                if job=='PageRank':
                    weights=[r/(n//N+int(i<n%N)) for i,r in enumerate(rank)]
                tasks=[(job,n,k,slots,weights) for k in range(slots)]
                if self.spark:
                    sc=self.session.sparkContext
                    group=secrets.token_hex(8)
                    sc.setJobGroup(group,'BD16 '+job+' • round '+str(step+1))
                    parts=sc.parallelize(tasks,slots).map(compute).collect()
                    ids.extend(int(i) for i in sc.statusTracker().getJobIdsForGroup(group))
                else:
                    parts=list(self.pool.map(compute,tasks))
                if sum(p[4] for p in parts)!=n:raise RuntimeError('Lost records')
                for k,_,ms,c,rows in parts:
                    work[k]+=ms
                    cpu[k]+=c
                if job=='CrossBlock':
                    answer=sum(p[1] for p in parts)
                    valid=0<=answer<=n
                    detail=f'{answer:,} links cross blocks'
                else:
                    ranks=map(sum,zip(*(p[1] for p in parts)))
                    if job=='PageRank':
                        rank=[.15/N+.85*x for x in ranks]
                        valid=math.isclose(sum(rank),1.,abs_tol=1e-8)
                        answer=max(range(N),key=rank.__getitem__)
                        detail=f'Top node {answer} · mass {sum(rank):.6f}'
                    else:
                        values=list(ranks)
                        valid=sum(values)==n
                        answer=max(values)
                        detail=f'Peak in-degree {answer:,}'
                if not valid:raise RuntimeError('Output check failed')
                durations.append((time.perf_counter()-t)*1000)
            ms=(time.perf_counter()-start)*1000
            return dict(ms=ms,work=work,cpu=cpu,answer=answer,detail=detail,steps=durations,
                        jobs=ids,engine='Spark' if self.spark else 'Python',rows=n,slots=slots)
        finally:
            self.state={'phase':'Ready','step':0}
            self.lock.release()

    def close(self):
        with self.lock:
            if self.pool:self.pool.shutdown(wait=True,cancel_futures=True)
            if self.session:self.session.stop()
