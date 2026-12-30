"""Run in a disposable Debian 13 VM as a regular user with a user systemd instance."""
import hashlib, json, os, socket, statistics, subprocess as sp, sys, tempfile, time
from pathlib import Path
from gi.repository import GLib

def measure_ui():
    loop = GLib.MainLoop()
    stamps = []
    def tick():
        stamps.append(time.monotonic())
        if len(stamps) >= 301:
            loop.quit()
            return False
        return True
    GLib.timeout_add(16, tick)
    loop.run()
    diffs = sorted((b-a)*1000 for a,b in zip(stamps,stamps[1:]))
    print("QA_GLIB p95 p99 max ms", *[round(diffs[i],2) for i in [284,296,299]])

def test(root, binary, tuned):
    name = hashlib.sha256(os.fsencode(root)).hexdigest()[:16]
    units = []
    runtime = root / ("after" if tuned else "before")
    runtime.mkdir(mode=0o700)
    for endpoint in ("systemd", "bus"):
        (runtime/endpoint).symlink_to(Path(os.environ["XDG_RUNTIME_DIR"])/endpoint)
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime))
    sock = runtime/"yaiba/devd.sock"
    daemon = sp.Popen([binary,"daemon"],env=env)
    def cli(*args):
        return json.loads(sp.check_output([binary,*args],env=env,text=True,timeout=35))
    try:
        for i in range(100):
            if sock.exists():
                break
            time.sleep(.05)
        for i in range(6):
            unit = f"yaiba-dev-{name}-heavy{i}.service"
            extra = ["--slice=yaibaprojects.slice","--property=Nice=8"] if tuned else []
            sp.run(["systemd-run","--user","--quiet","--collect","--unit",unit,*extra,
                    "--property=RuntimeMaxSec=200","/usr/bin/python3","-c",
                    "import hashlib;a=bytearray(96*1024**2)\nwhile True: hashlib.sha256(a).digest()"],check=True)
            units.append(unit)
        time.sleep(2)
        print("QA_PHASE", "after" if tuned else "before")
        print(sp.check_output(["systemctl","--user","show",units[0],"-p","Nice,Slice"],text=True))
        assert sp.check_output(["systemctl","--user","is-active",*units],text=True,env=env).split().count("active")==6
        measure_ui()
        times=[]
        for i in range(6):
            start=time.monotonic()
            rows=cli("service","list",str(root),"--json")["services"]
            elapsed=(time.monotonic()-start)*1000
            assert len(rows)==12 and sum(r["active_state"]=="active" for r in rows)==6, rows
            if i:times.append(round(elapsed,2))
        print("QA_LIST_MS",times,"median",statistics.median(times))
        assert sp.check_output(["systemctl","--user","is-active",*units],text=True).split().count("active")==6
        if tuned:
            held=[]
            try:
                for i in range(36):
                    channel=socket.socket(socket.AF_UNIX)
                    channel.settimeout(4)
                    channel.connect(str(sock))
                    held.append(channel)
                assert json.loads(held[-1].recv(4096))["error"]["code"]=="BUSY"
            finally:
                for channel in held:channel.close()
            time.sleep(1)
            assert cli("ping")["status"]=="ready"
            print("QA_OVERLOAD_RECOVERY_OK")
        return statistics.median(times)
    finally:
        if units:sp.run(["systemctl","--user","stop",*units],check=True)
        daemon.terminate()
        daemon.wait(timeout=10)

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        (root/"flake.nix").write_text("{}")
        (root/"flake.lock").write_text("{}")
        (root/"yaiba.toml").write_text("""[project]
name="load"
[environment]
provider="nix"
flake="."
default_profile="default"
[environment.profiles.default]
attribute="default"
"""+''.join(f'[services.heavy{i}]\ncommand=["true"]\n' for i in range(12)))
        old=test(root,sys.argv[1],False)
        new=test(root,sys.argv[2],True)
        assert new < old
        print("QA_SERVICE_PASS",round((1-new/old)*100,1),"% lower median")
