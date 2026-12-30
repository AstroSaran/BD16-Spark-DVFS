"""Driver utilities. Only explicit SSH aliases, known keys and the installed meter."""
import itertools,json,re,select,subprocess,time
from contextlib import ExitStack,contextmanager

def choose(cal,remaining):
    # One dictionary for each remaining stage. (profile,cap) -> (seconds,joules)
    paths=[]
    for path in itertools.product(*cal):
        times,energies=zip(*(stage[key] for stage,key in zip(cal,path)))
        paths.append((sum(times),sum(energies),path))
    feasible=[x for x in paths if x[0]<=remaining]
    return (min(feasible,key=lambda x:(x[1],x[0])) if feasible else min(paths))[2][0]

def receive(proc):
    if not select.select([proc.stdout],[],[],15)[0]:raise TimeoutError('worker acknowledgement')
    data=proc.stdout.readline()
    if not data:raise RuntimeError('worker stopped, check permissions and policy')
    return json.loads(data)

class Lab:
    def __init__(self,hosts,caps):
        if len(set(hosts))<2 or len(set(hosts))!=len(hosts):raise ValueError('distinct nodes required')
        self.stack=ExitStack()
        self.workers={}
        self.info={}
        try:
            for host in hosts:
                if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]*',host):raise ValueError('invalid alias')
                proc=subprocess.Popen(['ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
                    '-o','ConnectTimeout=7','-o','ForwardAgent=no','-o','ClearAllForwardings=yes',host,
                    'python3 -I /opt/bd16/worker_meter.py'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
                self.stack.callback(self.close,proc)
                self.workers[host]=proc
                hello=receive(proc)
                if hello['node']!=host or not set(caps)<=set(hello['allowed']):raise ValueError('node or cap mismatch')
                self.info[host]=hello
            if len(set(i['boot_hash'] for i in self.info.values()))!=len(hosts):
                raise RuntimeError('duplicate boot ID, not independent operating systems')
        except BaseException:
            self.stack.close()
            raise
    @staticmethod
    def close(p):
        p.stdin.close()
        try:p.wait(timeout=8)
        except subprocess.TimeoutExpired:
            p.terminate()
            raise RuntimeError('check worker restoration manually')
        if p.returncode:raise RuntimeError('worker did not exit cleanly, inspect caps')
    def ask(self,msg):
        for p in self.workers.values():
            p.stdin.write(json.dumps(msg)+'\n')
            p.stdin.flush()
        return {h:receive(p) for h,p in self.workers.items()}
    @contextmanager
    def meter(self,cap):
        report={}
        if any(v.get('armed')!=cap for v in self.ask(cap).values()):raise RuntimeError('missing cap ack')
        try:yield report
        finally:report.update(self.ask('end'))
    def __enter__(self):return self
    def __exit__(self,*args):self.stack.close()
