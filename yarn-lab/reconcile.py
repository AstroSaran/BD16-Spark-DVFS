"""Independently reconcile Spark listener records with the application's YARN receipts."""
import json,statistics
from pathlib import Path
data=json.loads(Path('histogram-raw.json').read_text())
jobs,stages,traffic={},{},{}
for f in Path('events').rglob('*'):
    if f.is_dir() or f.name.startswith('.') or f.name.endswith('.crc'):continue
    for line in f.open():
        row=json.loads(line)
        kind=row['Event']
        if kind=='SparkListenerJobStart':
            jobs[row['Job ID']]=row['Stage IDs']
        if kind=='SparkListenerStageCompleted':
            s=row['Stage Info']
            stages[s['Stage ID']]=s
        if kind=='SparkListenerTaskEnd':
            m=row.get('Task Metrics',{})
            if row.get('Task End Reason',{}).get('Reason')!='Success':continue
            count=traffic.setdefault(row['Stage ID'],[0,0,0])
            count[0]+=1
            count[1]+=m.get('Shuffle Write Metrics',{}).get('Shuffle Bytes Written',0)
            read=m.get('Shuffle Read Metrics',{})
            count[2]+=read.get('Remote Bytes Read',0)+read.get('Local Bytes Read',0)
for row in data['jobs']:
    assert sorted(jobs[row['job']])==sorted(x['stage'] for x in row['stages'])
    for i,entry in enumerate(row['stages']):
        s=stages[entry['stage']]
        assert s['Resource Profile Id']==entry['profile'],(s.keys(),entry)
        n,w,r=traffic[entry['stage']]
        assert s['Number of Tasks']==n==sum(entry['tasks'].values())
        assert i==2 or w>0
        assert i==0 or r>0
        entry.update(stage_ms=s['Completion Time']-s['Submission Time'],shuffle_write=w,shuffle_read=r)
    row['late']=row['wall_ms']>data['deadline_ms'] if row['rep']>=0 else None
assert len(data['jobs'])==19
for path in ['LLL','LSL']:
    rows=[r for r in data['jobs'] if r['path']==path and r['rep']>=0]
    print('SINGLE',path,len(rows),statistics.median(r['wall_ms'] for r in rows),sum(r['late'] for r in rows),data['deadline_ms'])
Path('histogram.json').write_text(json.dumps(data,indent=2))
print('HIST_META',json.dumps({k:v for k,v in data.items() if k!='jobs'},separators=(',',':')))
for r in data['jobs']:print('HIST_JOB',json.dumps(r,separators=(',',':')))
