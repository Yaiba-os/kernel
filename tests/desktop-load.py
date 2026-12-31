"""Measure dispatch through the real GLib loop while all general workers are busy."""
from pathlib import Path
from threading import Event
import json, subprocess, sys, time
from collections import deque

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'usr/share/yaiba-shell'))
import workspace
from gi.repository import GLib
seconds = float(sys.argv[2])
workers = int(sys.argv[3])
assert 2 <= seconds <= 72*3600 and 0 <= workers <= 12
pool = getattr(workspace, "navigation", workspace.normal)
ctx = GLib.MainContext.default()
clock = time.perf_counter
samples, stop_latency = deque(maxlen=100000), deque(maxlen=100000)
children = []
load = """import sys,time,zlib
b=bytearray(b'yaiba'*210000)
end=time.monotonic()+float(sys.argv[1])+5
while time.monotonic()<end:
    for _ in range(4): zlib.compress(b, 3)
    time.sleep(.01)
"""
def pump(ready, deadline):
    while not ready():
        if clock() > deadline:
            raise TimeoutError("GLib callback missed its deadline")
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(.0005)

def rss():
    return int(Path("/proc/self/status").read_text().split("VmRSS:")[1].split()[0])
def report(series):
    values=sorted(series)
    return {name:round(values[int((len(values)-1)*quantile)],3)
            for name,quantile in (("median_ms",.5),("p95_ms",.95),("max_ms",1))}
def record(series, stamp, result):
    if isinstance(result, Exception):
        raise result
    series.append((clock()-stamp)*1000)
    return False
try:
    for _ in range(workers):
        children.append(subprocess.Popen([sys.executable,"-I","-c",load,str(seconds)]))
    rounds = 0
    start, cpu, first = clock(), time.process_time(), rss()
    while clock()-start < seconds:
        started = [Event() for _ in range(4)]
        complete = []
        for event in started:
            workspace.normal.submit(lambda e=event: (e.set(), time.sleep(.08))[1],complete.append)
        assert all(e.wait(2) for e in started)
        assert all(p.poll() is None for p in children)
        tick = clock()
        received = []
        def callback(data,stamp=tick):
            record(data[0],stamp,data[1])
            received.append(1)
        pool.submit(lambda: 1, lambda result: callback((samples,result)))
        workspace.control.submit(lambda: 1, lambda result: callback((stop_latency,result)))
        pump(lambda:len(received)==2 and len(complete)==4, tick+3)
        assert complete == [None]*4
        rounds += 1
        if rounds%750==0:
            print(json.dumps(dict(rounds=rounds,rss_kib=rss(),dispatch=report(samples))),flush=True)
    elapsed=clock()-start
    print(json.dumps(dict(duration_s=round(elapsed,2),rounds=rounds,service_load_processes=workers,
          blocked_workers=4,completed_callbacks=rounds*6,dispatch=report(samples),
          stop=report(stop_latency),start_kib=first,end_kib=rss(),
          parent_cpu_one_core_pct=round(100*(time.process_time()-cpu)/elapsed,2),
          sample_window=len(samples)),sort_keys=True),flush=True)
finally:
    for p in children:
        p.terminate()
        p.wait()
