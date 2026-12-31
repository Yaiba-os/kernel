"""Measure GTK work and main-loop delay on an isolated 160-file directory."""
from pathlib import Path
import tempfile, sys, time, statistics, json, resource, os
from types import SimpleNamespace
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'usr/share/yaiba-shell'))
import workspace, view
from view import Gtk
from gi.repository import GLib

clock=time.monotonic
def percentile(values, fraction):
    data=sorted(values)
    return round(data[int((len(data)-1)*fraction)],2)
def rss():
    return int(Path('/proc/self/status').read_text().split('VmRSS:')[1].split()[0])

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for n in range(160):
        (root/f"نمونه-{n:04d}.txt").write_text("fixture")
    desk=SimpleNamespace(width=1100,height=780,project=root,windows={})
    view.theme(False,True)
    w=workspace.Workspace(desk)
    w.window.show_all()
    ctx=GLib.MainContext.default()
    stamps, loads, memory = [],[],[]
    def heartbeat():
        stamps.append(clock())
        return True
    source=GLib.timeout_add(10,heartbeat)
    begin=clock()
    t0=time.process_time()
    for n in range(12):
        t=clock()
        w.browse(root)
        while w.pending or w.render_source:
            ctx.iteration(False)
            time.sleep(.0005)
            if clock()-t>8:
                raise TimeoutError("Directory never finished rendering.")
        assert len(w.actions.items)==160
        loads.append((clock()-t)*1000)
        memory.append(rss())
    GLib.source_remove(source)
    elapsed=clock()-begin
    w.window.close()
    gaps=[(y-x)*1000 for x,y in zip(stamps,stamps[1:])]
    assert len(gaps)>10
    print(json.dumps(dict(cycles=len(loads),rows_per_cycle=160,refresh_median_ms=percentile(loads,.5),
        refresh_p95_ms=percentile(loads,.95),heartbeat_10ms_interval_p95_ms=percentile(gaps,.95),
        max_gap_ms=round(max(gaps),2),rss_kib=memory,elapsed=round(elapsed,2),
        cpu_one_core_pct=round((time.process_time()-t0)*100/elapsed,2))))
