"""Opt-in worker-side CPUFreq cap and package RAPL reader for a dedicated Linux lab.
Run as an unprivileged account with lab-delegated sysfs access via a fixed SSH command.
No automatic installation. No governors, voltages or minimum frequencies are changed.
"""
from pathlib import Path
import json,os,signal,sys,time,socket,hashlib,select

class Meter:
    def __init__(self,cpus,power,allowed,*,fixture_packages=None):
        self.allowed=set(allowed)
        self.policies=sorted(cpus.glob('policy[0-9]*'))
        self.packages=fixture_packages if fixture_packages is not None else [p for p in sorted(power.glob('intel-rapl:*'))
                       if p.name.count(':')==1 and (p/'name').read_text().strip().startswith('package-')]
        if not self.policies or not self.packages:
            raise RuntimeError('CPUFreq policies and Intel RAPL package counters both required')
        self.saved={p:int((p/'scaling_max_freq').read_text()) for p in self.policies}
        self.limits=[int((p/'max_energy_range_uj').read_text()) for p in self.packages]
        if min(self.limits)<=0: raise ValueError('invalid counter range')
        self.active=False
        self.dirty=[]
    def check(self,cap):
        if type(cap)!=int or cap not in self.allowed: raise ValueError('cap not on dedicated node allowlist')
        for p in self.policies:
            if not int((p/'scaling_min_freq').read_text())<=cap<=self.saved[p]:
                raise ValueError('would exceed original policy bounds')
            if int((p/'scaling_max_freq').read_text())!=self.saved[p]:
                raise RuntimeError('policy changed externally')
    def read(self):
        return [int((p/'energy_uj').read_text()) for p in self.packages]
    def begin(self,cap):
        if self.active or self.dirty: raise RuntimeError('already armed')
        self.check(cap)
        self.joules=0
        self.last=self.read()
        self.start=self.prev=time.monotonic()
        self.cap=cap
        self.samples=[]
        self.wraps=0
        try:
            for p in self.policies:
                self.dirty.append(p)
                (p/'scaling_max_freq').write_text(str(cap)+'\n')
                if int((p/'scaling_max_freq').read_text())!=cap:raise RuntimeError('cap rejected')
            self.active=True
            self.sample()
        except BaseException:
            self.restore()
            raise
    def sample(self):
        now=time.monotonic()
        if not self.active or now-self.start>90 or now-self.prev>2:
            raise RuntimeError('expired lease or sampling gap')
        new=self.read()
        for x,y,lim in zip(self.last,new,self.limits):
            if min(x,y)<0 or max(x,y)>lim:raise ValueError('invalid RAPL counter')
            self.wraps+=int(y<x)
            self.joules+=((y-x)%lim)/1e6
        self.last,self.prev=new,now
        if any(int((p/'scaling_max_freq').read_text())!=self.cap for p in self.policies):
            raise RuntimeError('cap changed during stage')
        self.samples.extend(int((p/'scaling_cur_freq').read_text()) for p in self.policies)
    def restore(self):
        self.active=False
        failed=[]
        for p in self.dirty:
            try:
                (p/'scaling_max_freq').write_text(str(self.saved[p])+'\n')
                if int((p/'scaling_max_freq').read_text())!=self.saved[p]:failed.append(p)
            except OSError:failed.append(p)
        self.dirty=failed
        if failed:raise RuntimeError('restore failed, operator check required')
    def end(self):
        try:
            self.sample()
            if self.joules<=0:raise RuntimeError('counter did not advance')
            return dict(package_j=self.joules,seconds=self.prev-self.start,cap_khz=self.cap,
                        samples=len(self.samples),counter_wraps=self.wraps,
                        reported_min_khz=min(self.samples),reported_max_khz=max(self.samples))
        finally:self.restore()

def main():
    import fcntl
    if os.geteuid()==0:raise PermissionError('use a lab-delegated non-root account')
    path=Path('/etc/bd16-exclusive-caps.json')
    meta=path.stat()
    if meta.st_uid!=0 or meta.st_mode & 0o022 or path.is_symlink():raise PermissionError('check lab allowlist')
    lock=path.open()
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    meter=Meter(Path('/sys/devices/system/cpu/cpufreq'),Path('/sys/class/powercap'),json.load(lock))
    def leave(*_):raise SystemExit(1)
    for sig in [signal.SIGTERM,signal.SIGHUP,signal.SIGINT]:signal.signal(sig,leave)
    try:
        print(json.dumps(dict(node=socket.gethostname(),allowed=sorted(meter.allowed),
               boot_hash=hashlib.sha256(Path('/proc/sys/kernel/random/boot_id').read_bytes()).hexdigest(),
               packages=len(meter.packages),original_khz=list(meter.saved.values()))),flush=True)
        while True:
            if not select.select([sys.stdin],[],[],.20)[0]:
                if meter.active:meter.sample()
                continue
            line=sys.stdin.readline()
            if not line:break
            req=json.loads(line)
            if req=='end':reply=meter.end()
            elif req=='close':break
            else:
                meter.begin(req)
                reply={'armed':req}
            print(json.dumps(reply),flush=True)
    finally:meter.restore()

if __name__=='__main__':main()
