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
                assert gzip.decompress(raw)==Path('run/BD16_Offline.html').read_bytes()
    print('Model, inference and compressed dashboard verified.')
finally:
    server.terminate()
    server.wait(timeout=10)
