"""Exercise the real local HTTP server with bounded processes and clean shutdown."""
import urllib.request as web, urllib.error, sys, json, gzip, threading, queue
from pathlib import Path
from unittest.mock import patch
import serve

def check(url,record):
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
    if record:
        (Path('run')/'live_windows.json').write_text(json.dumps(log,indent=2))

if __name__=='__main__':
    record='--record' in sys.argv
    active=queue.Queue()
    class InspectableServer(serve.ThreadingHTTPServer):
        def serve_forever(self):
            active.put(self)
            super().serve_forever()
    with patch.object(serve,'ThreadingHTTPServer',InspectableServer), patch.object(sys,'argv',['serve.py','--port','0']):
        service=threading.Thread(target=serve.main,daemon=True)
        service.start()
        server=active.get(timeout=30)
        try:
            check('http://127.0.0.1:'+str(server.server_port)+'/',record)
        finally:
            server.shutdown()
            service.join(timeout=30)
            assert not service.is_alive()
    print('PASS stopped HTTP listener and joined worker pool.')
