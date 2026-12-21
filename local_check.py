"""Request an actual replay and compare the served offline dashboard with the exported file."""
import json,subprocess,sys,urllib.request,gzip
from pathlib import Path
server=subprocess.Popen([sys.executable,'-u','-S','serve.py','--port','0'],stdout=subprocess.PIPE,text=True)
try:
    url=server.stdout.readline().strip()
    http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for link in ('api/model','api/replay?split=Full&workload=CrossBlock&stride=1&repeat=10&beta=1.5&policy=Selected',''):
        request=urllib.request.Request(url+link,headers={'Accept-Encoding':'gzip'})
        with http.open(request,timeout=60) as response:
            raw=response.read()
            print(response.status,link or 'HTML',len(raw),flush=True)
            if link.startswith('api/replay'):
                assert abs(json.loads(raw)[2][0][6]+5.978652)<1e-4
            if link=='':
                def payload(b):
                    return json.loads(b.split(b'const D=',1)[1].split(b', $=id=>',1)[0])
                online=payload(gzip.decompress(raw))
                offline=payload(Path('run/BD16_Offline.html').read_bytes())
                assert not online['trials'] and len(offline['trials'])==4320
                for k in ['spec','summary','scores','metadata','cost']:
                    assert online[k]==offline[k]
    print('Model, inference and compressed dashboard verified.')
finally:
    server.terminate()
    server.wait(timeout=10)
