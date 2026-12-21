"""A real execution smoke test for independent two- and four-partition runs."""
import sys, json
from live_compute import Live,JOBS

def check(spark):
    run=Live(spark)
    try:
        for job in JOBS:
            answers=[]
            for slots in (2,4):
                r=run.batch({'n':102101,'slots':slots,'job':job})
                print(json.dumps(dict(job=job,**r)),flush=True)
                assert len(r['work'])==slots and r['ms']>0 and len(r['steps'])==(3 if job=='PageRank' else 1)
                assert not spark or len(r['jobs'])==len(r['steps'])
                answers.append(r['answer'])
            assert answers[0]==answers[1]
        for req in ({},{'job':'CrossBlock','slots':22,'n':510504},{'job':'bad','slots':2,'n':102101}):
            try:run.batch(req)
            except ValueError:continue
            raise AssertionError('Invalid batch accepted')
    finally:run.close()
if __name__=='__main__':check('--spark' in sys.argv)
