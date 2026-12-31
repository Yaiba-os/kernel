#!/usr/bin/python3 -I
"""Read-only desktop measurements. No identifiers, project paths or clipboard data."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

def query(args):
    if not shutil.which(args[0]):
        return None
    try:
        return subprocess.check_output(args, timeout=4, stderr=subprocess.DEVNULL,
                                       text=True, errors='replace').strip()
    except (OSError, subprocess.SubprocessError):
        return None

def devices():
    values={}
    try:
        raw=query(['hyprctl','-j','monitors'])
        monitors=json.loads(raw or '[]')
        values['displays']=[{k:m.get(k) for k in ('width','height','scale','refreshRate','transform')}
                            for m in monitors if isinstance(m,dict) and not m.get('disabled')]
    except (TypeError,ValueError):
        values['displays']=None
    values['graphics_drivers']=sorted({p.resolve().name for p in Path('/sys/class/drm').glob('card*/device/driver')})
    values['battery_count']=sum(1 for p in Path('/sys/class/power_supply').glob('*/type')
                                if p.is_file() and p.read_text().strip()=='Battery')
    wifi=query(['nmcli','radio','wifi'])
    values['wifi']=wifi if wifi in ('enabled','disabled') else None
    blue=query(['bluetoothctl','show'])
    values['bluetooth_powered']=None if not blue else 'Powered: yes' in blue
    values['audio_available']=query(['wpctl','get-volume','@DEFAULT_AUDIO_SINK@']) is not None
    values['session']=os.getenv('XDG_SESSION_TYPE') if os.getenv('XDG_SESSION_TYPE') in ('wayland','x11') else None
    values['vm']=query(['systemd-detect-virt'])
    values['package']=query(['dpkg-query','-W','-f=${Version}','yaiba-shell'])
    raw=query(['systemctl','show','--property=FinishTimestampMonotonic','--value'])
    values['boot_to_systemd_finish_s']=round(int(raw)/1e6,2) if raw and raw.isdigit() and int(raw)>0 else None
    return values

def shell_stats():
    for p in Path('/proc').glob('[0-9]*'):
        try:
            if p.stat().st_uid!=os.getuid():
                continue
            cmd=(p/'cmdline').read_bytes().split(b'\0')[:5]
            if not {b'/usr/share/yaiba-shell/shell.py', b'/usr/bin/yaiba-shell', b'yaiba-shell'}.intersection(cmd):
                continue
            stat=(p/'stat').read_text().rsplit(')',1)[1].split()
            ticks=int(stat[11])+int(stat[12])
            rss=int(stat[21])*os.sysconf('SC_PAGE_SIZE')//1024
            return (p.name,stat[19]),ticks,rss
        except (IndexError,ValueError,OSError):
            continue
    return None

def observe(seconds):
    previous=None
    misses=0
    changes=0
    peak=0
    start=time.monotonic()
    while time.monotonic()-start<seconds:
        stats=shell_stats()
        now=time.monotonic()
        if stats is None:
            misses+=1
        else:
            identity,ticks,rss=stats
            peak=max(peak,rss)
            if previous is not None:
                if previous[0]!=identity:
                    changes+=1
                else:
                    percent=100*(ticks-previous[1])/os.sysconf('SC_CLK_TCK')/(now-previous[2])
                    print(json.dumps(dict(elapsed_s=round(now-start,1),rss_kib=rss,
                        cpu_one_core_pct=round(percent,2))),flush=True)
            previous=identity,ticks,now
        time.sleep(min(2,max(0,seconds-(time.monotonic()-start))))
    print(json.dumps(dict(missing_samples=misses,process_changes=changes,peak_rss_kib=peak or None)),flush=True)
    if misses or changes:
        raise SystemExit("Incomplete run or shell restart detected.")

def frames(seconds):
    if not query(['hyprctl','-j','monitors']):
        raise SystemExit('Requires a running Hyprland session.')
    import gi
    gi.require_version("Gtk","3.0")
    from gi.repository import Gtk,GLib
    win=Gtk.Window(title='YAIBA frame clock sample')
    win.set_default_size(480,240)
    win.connect('destroy',lambda *_:Gtk.main_quit())
    area=Gtk.DrawingArea()
    win.add(area)
    samples=[]
    def draw(widget,cr):
        cr.set_source_rgb(.09,.12,.17)
        cr.paint()
        cr.set_source_rgb(.96,.56,.48)
        cr.rectangle((time.monotonic()*110)%max(1,widget.get_allocated_width()-40),90,40,40)
        cr.fill()
    def tick(widget,clock):
        samples.append(clock.get_frame_time()/1e6)
        widget.queue_draw()
        return True
    area.connect('draw',draw)
    area.add_tick_callback(tick)
    win.show_all()
    GLib.timeout_add_seconds(seconds,lambda: (win.destroy(),False)[1])
    Gtk.main()
    if len(samples)<2 or samples[-1]-samples[0]<seconds*.8:
        raise SystemExit("Incomplete frame sample.")
    gaps=sorted((y-x)*1000 for x,y in zip(samples,samples[1:]))
    print(json.dumps(dict(gtk_tick_hz=round(len(gaps)/(samples[-1]-samples[0]),2),
                     p95_gap_ms=round(gaps[int((len(gaps)-1)*.95)],2),frames=len(gaps))))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observe',type=int,default=0)
    parser.add_argument('--frames',type=int,default=0)
    args=parser.parse_args()
    if not 0<=args.observe<=259200 or not 0<=args.frames<=180:
        parser.error("Observation up to 72 hours, frame sample up to 180 seconds.")
    print(json.dumps(devices()),flush=True)
    if args.frames:
        frames(args.frames)
    if args.observe:
        observe(args.observe)
