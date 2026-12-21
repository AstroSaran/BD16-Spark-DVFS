"""Test local HTTP with actual workers. No external requests."""
import urllib.request as web,urllib.error,subprocess,sys,json,gzip
from pathlib import Path
p=subprocess.Popen([sys.executable,'-u','-S','serve.py','--port','0'],stdout=subprocess.PIPE,text=True)
try:
    url=p.stdout.readline().strip()
    client=web.build_opener(web.ProxyHandler({}))
    raw=client.open(web.Request(url,headers={'Accept-Encoding':'gzip'}),timeout=15).read()
    payload=json.loads(gzip.decompress(raw).split(b'const D=',1)[1].split(b', $=id=>',1)[0])
    token=payload['connection']['key']
    assert payload['connection']['engine']=='Python'
    def send(job,n,slots,secret=token):
        headers={'Content-Type':'application/json','X-BD16':secret,'Origin':url[:-1]}
        req=web.Request(url+'api/batch',data=json.dumps(dict(job=job,n=n,slots=slots)).encode(),headers=headers)
        return json.load(client.open(req,timeout=30))
    log=[]
    for job,expected in [('PageRank',39),('InDegree',381),('CrossBlock',89222)]:
        for slots in (2,4):
            result=send(job,102101,slots)
            assert result['answer']==expected and result['engine']=='Python'
            print('PASS',job,slots,result['ms'],result['detail'],flush=True)
            log.append(dict(job=job,**result))
    for slots,secret,code in ((12,token,400),(2,'missing',403)):
        try:send('PageRank',102101,slots,secret)
        except urllib.error.HTTPError as e:assert e.code==code
        else:raise AssertionError('Invalid request accepted')
    if '--record' in sys.argv:
        (Path('run')/'live_windows.json').write_text(json.dumps(log,indent=2))
finally:
    p.terminate()
    p.wait(10)
