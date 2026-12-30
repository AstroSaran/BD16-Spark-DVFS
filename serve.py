"""Run python -S serve.py for local inference, or --export to build a disconnected replay."""
import argparse, gzip, json, webbrowser, sys, secrets, traceback
from live_compute import Live
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from engine import forecast,simulate,load_bundle,policies,cases
from portable import profile
from evaluate import read,scenarios
from replay import BETAS
ROOT=Path(__file__).resolve().parent
BASE=ROOT/'run'
FIELDS=['slots','heap_mib','f','stage_ms','stage_j','elapsed_ms','slack_ms','predicted_ms','observed_ms','cpu','change_ms','fallback']

class Lab:
    def __init__(self,folder,archive,worker,transfer,scale=None):
        self.folder=Path(folder)
        self.bundle=load_bundle(self.folder)
        self.policies=policies(self.bundle)
        self.inputs={s:(profile(path),reps) for s,path,reps in scenarios(archive,worker,transfer,scale)}
    def replay(self,split,workload,stride,repeat,beta,policy):
        rows,reps=self.inputs[split]
        if (workload,stride) not in cases(rows) or repeat not in reps or beta not in BETAS:
            raise ValueError('Unknown trial')
        mode,model,guard=self.policies[policy]
        x=forecast(rows,workload,stride,model)
        result,steps=simulate(x,repeat,beta,mode,guard)
        fixed,_=simulate(x,repeat,beta,'Fixed')
        return [result['deadline_ms'],fixed['joules'],[[s[k] for k in FIELDS] for s in steps]]
    def export(self,path,live=False,connection=None):
        ev=self.folder/'evaluation'
        items={}
        def key(r):
            return '|'.join(r[i] for i in ('split','workload','stride','repeat','beta','policy'))
        for r in read(ev/'trials.csv'):
            items[key(r)]=[float(r['deadline_ms']),float(r['ref_j']),[]]
        for r in read(ev/'decisions.csv'):
            items[key(r)][2].append([round(float(r[k]),6) for k in FIELDS])
        meta={s:[[w,k,list(reps)] for w,k in cases(rows)] for s,(rows,reps) in self.inputs.items()}
        payload=dict(trials=items,fields=FIELDS,metadata=meta,policies=list(self.policies),spec=self.bundle[0],
                    summary=read(ev/'summary.csv'),scores=read(ev/'scores.csv'),cv=read(self.folder/'comparison.csv'),
                    search=read(self.folder/'search.csv'),train=json.loads((self.folder/'training.json').read_text()),
                    cost=read(self.folder/'overhead.csv'))
        # A reference time ratio only. The live engine calibrates it to measured local batches.
        priors={}
        _,selected,margin=self.policies['Selected']
        for name,proxy in [('PageRank','PageRank'),('InDegree','InHistogram'),('CrossBlock','CrossBlock')]:
            priors[name]=[]
            for source in ('Workers','Unseen','Full'):
                if source not in self.inputs:continue
                profiles=self.inputs[source][0]
                for workload,stride in cases(profiles):
                    if proxy!=workload:continue
                    pred,_=forecast(profiles,workload,stride,selected)
                    priors[name].append({'n':(5105039+stride-1)//stride,'workload':proxy,
                        'pair':[sum(x[c].ms for x in pred) for c in (2,4)],'split':source})
        payload['priors']=priors
        summary=ROOT/'evidence'/'transition_summary.csv'
        payload['transition']=read(summary) if summary.exists() else []
        payload['yarn']=[json.loads(p.read_text()) for p in [ROOT/'evidence'/name for name in ('yarn_narrow.json','yarn_adaptive.json')] if p.is_file()]
        shuffle=ROOT/'evidence'/'yarn_shuffle.json'
        if shuffle.exists():payload['shuffle']=json.loads(shuffle.read_text())
        path_alloc=ROOT/'evidence'/'yarn_profiles.json'
        payload['alloc']=json.loads(path_alloc.read_text()) if path_alloc.is_file() else {}
        text=(ROOT/'dashboard.html').read_text(encoding='utf-8')
        for name in ('style.css','graph.js','topology.js','app.js'):
            text=text.replace('/*'+name+'*/',(ROOT/'console'/name).read_text(encoding='utf-8'))
        data=json.dumps(payload,separators=(',',':'),allow_nan=False).replace('<','\\u003c')
        path.write_text(text.replace('/*PAYLOAD*/null',data),encoding='utf-8')
        if live:
            # Keep the standalone file complete. The API serves just the selected trajectory.
            payload['trials']={}
            payload['connection']=connection
            payload['search']=[{'model':p['model'],'loss':p['loss']} for p in payload['search']]
            compact=json.dumps(payload,separators=(',',':'),allow_nan=False).replace('<','\\u003c')
            return text.replace('/*PAYLOAD*/null',compact).encode('utf-8')
        return path.read_bytes()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=BASE)
    p.add_argument('--archive',type=Path,default=ROOT/'results')
    p.add_argument('--worker',type=Path,default=ROOT/'worker-results')
    p.add_argument('--transfer',type=Path,default=ROOT/'transfer-results')
    p.add_argument('--scale',type=Path,default=ROOT/'full-results')
    p.add_argument('--export',type=Path)
    p.add_argument('--port',type=int,default=8616)
    p.add_argument('--open',action='store_true')
    p.add_argument('--spark',action='store_true',help='Enable a local[4] Spark engine instead of the Python pool')
    a=p.parse_args()
    lab=Lab(a.out,a.archive,a.worker if a.worker.is_dir() else None,a.transfer if a.transfer.is_dir() else None,a.scale if a.scale.is_dir() else None)
    live=Live(a.spark)
    if a.spark:
        from importlib.util import find_spec
        if find_spec('pyspark') is None: p.error('Install PySpark first or omit --spark')
    html=lab.export(a.export or a.out/'BD16_Offline.html',live=not a.export,
                    connection={'engine':'Spark' if a.spark else 'Python','key':live.secret})
    if a.export:
        print('Exported',a.export,len(html),'bytes')
        return
    compressed=gzip.compress(html,compresslevel=5,mtime=0)
    class Handler(BaseHTTPRequestHandler):
        def reply(self,data,typ='application/json',status=200):
            self.send_response(status)
            if typ=='text/html':
                self.send_header('Vary','Accept-Encoding')
                if 'gzip' in [token.strip().lower() for token in self.headers.get('Accept-Encoding','').split(',')]:
                    data=compressed
                    self.send_header('Content-Encoding','gzip')
            self.send_header('Content-Type',typ+'; charset=utf-8')
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers()
            for i in range(0,len(data),8192):
                self.wfile.write(data[i:i+8192])
        def do_POST(self):
            port=self.server.server_port
            origins={f'http://127.0.0.1:{port}',f'http://localhost:{port}'}
            if self.path!='/api/batch':return self.reply(b'{}',status=404)
            try:
                self.connection.settimeout(15)
                count=int(self.headers.get('Content-Length','0'))
                if count<=0 or count>512:raise ValueError()
                # Drain the bounded body before a 403. Unread bytes can cause a TCP reset on Windows.
                raw=self.rfile.read(count)
                if (self.headers.get('Origin') not in origins or
                        not secrets.compare_digest(self.headers.get('X-BD16','').encode(),live.secret.encode())):
                    return self.reply(b'{}',status=403)
                data=json.loads(raw)
                result=live.batch(data)
                self.reply(json.dumps(result,allow_nan=False).encode())
            except (ValueError,KeyError,TypeError):
                self.reply(b'{"error":"Invalid batch"}',status=400)
            except BlockingIOError:
                self.reply(b'{"error":"A previous batch is finishing. Please retry."}',status=409)
            except (ConnectionAbortedError,BrokenPipeError,ConnectionResetError):pass
            except Exception:
                traceback.print_exc()
                self.reply(b'{"error":"The engine failed. Check the server log or switch to Browser."}',status=500)
        def do_GET(self):
            url=urlparse(self.path)
            if url.path=='/': return self.reply(html,'text/html')
            if url.path=='/api/progress':return self.reply(json.dumps(live.info()).encode())
            if url.path=='/api/model': return self.reply(json.dumps(lab.bundle[0]).encode())
            if url.path!='/api/replay':return self.reply(b'{}',status=404)
            try:
                q=parse_qs(url.query,max_num_fields=6)
                result=lab.replay(q['split'][0],q['workload'][0],int(q['stride'][0]),int(q['repeat'][0]),
                                  float(q['beta'][0]),q['policy'][0])
                return self.reply(json.dumps(result,allow_nan=False).encode())
            except (KeyError,ValueError,IndexError,OverflowError):
                return self.reply(b'{"error":"Unknown trial"}',status=400)
    with ThreadingHTTPServer(('127.0.0.1',a.port),Handler) as server:
        url='http://127.0.0.1:'+str(server.server_port)+'/'
        print(url,flush=True)
        if a.open:webbrowser.open(url)
        import signal,threading
        if threading.current_thread() is threading.main_thread() and sys.platform!='win32':
            signal.signal(signal.SIGTERM,signal.default_int_handler)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:live.close()
if __name__=='__main__':main()
