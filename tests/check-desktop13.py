"""Run /usr/bin/python3 -B tests/check-desktop13.py ROOT on the extracted shell."""
import ctypes
import os
from pathlib import Path
import pty
import runpy
import select
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch, Mock

root = Path(sys.argv.pop(1)).resolve()
gui = root/'usr/share/yaiba-shell'
sys.path.insert(0, str(gui))
import hypr
import control_hub as hub
import projects
import view
import workspace
import updater

repo = Path(__file__).resolve().parents[1]


def win(n, rank=1, desktop=3, terminal=True):
    return dict(address=hex(n), pid=n, workspace=desktop, rank=rank, terminal=terminal)


class Checks(unittest.TestCase):
    def test_events(self):
        for line, expected in {
            'activewindowv2>>abc': ('focus','0xabc'),
            'activewindowv2>>': ('focus', None),
            'activewindowv2>>0xafe': ('focus','0xafe'),
            'openwindow>>abc,2,foot,Terminal': ('forget','0xabc'),
            'closewindow>>abc': ('forget','0xabc'),
            'activewindowv2>>0;print(2)': None,
            'custom>>yaiba-terminal':'yaiba-terminal',
            'custom>>yaiba-mode-3':'yaiba-mode-3',
            'workspacev2>>3,3':3,
        }.items():
            self.assertEqual(hypr.event(line), expected)

    def test_priority_and_boundary(self):
        h = hypr.FocusHistory()
        h.record('0x2', 0)
        h.record('0x3', 1)
        h.record('0x1', 2)
        windows = [win(4, 3, 5), win(3, 4, 5), win(5, 1, 2, False),
                   win(2, 2, 4), win(6, 8), win(1, 0)]
        self.assertEqual([w["pid"] for w in h.order(windows,3,121)], [1,3,2,6,4,5])
        self.assertEqual(h.age('0x2',121),120)
        self.assertGreater(h.age('0x2',121.1),120)
        self.assertEqual(h.age("0x1",250),0)

    def test_repeated_switches(self):
        h = hypr.FocusHistory()
        rows = [win(i+1,i+1,i%10) for i in range(500)]
        for t in range(10000):
            h.record(hex(t),t)
        self.assertLessEqual(len(h.last),1024)
        self.assertEqual(len(h.order(rows,2,10001)),500)

    def test_window_data(self):
        raw = [None, dict(mapped=True,address="foo"),dict(address="0xb",mapped=False),
               {"mapped": True,"class":"foot","pid":77,"address":"0xc","title":"a\0b",
                "focusHistoryID":0,"workspace":{"id":3}}]
        with patch.object(hypr,'query',return_value=raw):
            self.assertEqual(hypr.clients(),[("0xc","ab")])
            self.assertTrue(hypr.window_list()[0]['terminal'])
        with patch.object(hypr,'ctl') as ctl:
            with self.assertRaises(ValueError):
                hypr.close_window('0x0";print()',77)
            with self.assertRaises(ValueError):
                hypr.close_window('0x123',0)
            ctl.assert_not_called()
            hypr.close_window('0x123',77)
            self.assertIn("w.pid == 77",ctl.call_args.args[1])

    def test_cleanup_protections(self):
        with tempfile.TemporaryDirectory() as tmp:
            ticket=Path(tmp)/'ticket'
            os.mkfifo(ticket)
            fd=os.open(ticket,os.O_RDWR|os.O_NONBLOCK)
            try:
                h=hypr.FocusHistory()
                pool=hypr.TerminalPool()
                pool.jobs[3]=(Mock(poll=lambda:None),('demo',3),ticket,0)
                self.assertTrue(pool.project_open('demo'))
                self.assertFalse(pool.project_open('other'))
                h.record('0x3',1)
                h.record('0x1',60)
                windows=[win(1,0),win(3,1)]
                pool.clean(windows,h,500)
                pool.auto=True
                pool.clean(windows,h,180)
                pool.clean([win(3,0)],h,500)
                pool.clean([win(3,1)],h,500)
                pool.clean([win(1,0),win(3,1,3,False)],h,500)
                self.assertFalse(select.select([fd],[],[],0)[0])
                pool.clean(windows,h,181)
                self.assertEqual(os.read(fd,8),b'x')
                ticket.unlink()
                pool.clean(windows,h,300)
                self.assertFalse(select.select([fd],[],[],0)[0])
            finally:
                os.close(fd)

    def session(self,shell):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"wait"
            os.mkfifo(path)
            (Path(temp)/'.zshrc').touch()
            master,slave=pty.openpty()
            code = """import sys,types,pwd
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import hypr
pwd.getpwuid=lambda _:types.SimpleNamespace(pw_shell=sys.argv[3])
hypr.await_input(Path(sys.argv[2]))
"""
            with subprocess.Popen(['/usr/bin/python3','-ISB','-c',code,str(gui),str(path),shell or ''],
                                  stdin=slave,stdout=slave,stderr=slave,
                                  env=dict(HOME=temp,TERM='xterm',PATH='/usr/bin:/bin')) as child:
                os.close(slave)
                try:
                    self.assertTrue(select.select([master],[],[],3)[0])
                    self.assertIn(b"Standby",os.read(master,4096))
                    time.sleep(.04)
                    if shell:
                        os.write(master,b'p')
                        time.sleep(.12)
                        self.assertFalse(path.exists())
                        os.write(master,b"rintf 'ready-%d\\n' 42\nexit\n")
                    else:
                        fd=os.open(path,os.O_WRONLY|os.O_NONBLOCK)
                        os.write(fd,b'x')
                        os.close(fd)
                    self.assertEqual(child.wait(timeout=4),0)
                    self.assertEqual(path.exists(),not bool(shell))
                    if shell:
                        self.assertIn(b"ready-42",os.read(master,8192))
                finally:
                    if child.poll() is None:
                        child.kill()
                    os.close(master)

    def test_bash_input(self):
        self.session('/bin/bash')

    @unittest.skipUnless(Path('/bin/zsh').exists(),'requires Zsh')
    def test_zsh_input(self):
        self.session('/bin/zsh')

    def test_real_standby_exit(self):
        self.session(None)

    def test_project_terminal(self):
        pool=hypr.TerminalPool()
        pool.jobs={n:(Mock(poll=lambda:None),("other" if n==1 else "project",3),None,0)
                   for n in (1,2,3)}
        order=[win(1),win(2,2),win(3,3)]
        self.assertEqual(pool.preferred("project",order),"0x2")
        self.assertEqual(pool.preferred("project",order[::-1]),"0x3")
        self.assertIsNone(pool.preferred("missing",order))
        self.assertEqual(pool.preferred("project",[win(2,1,1)]),"0x2")

    def test_recent_closed(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(hypr.time,"monotonic",return_value=10) as clock:
            pool=hypr.TerminalPool()
            d=Path(tmp)/"standby"
            d.mkdir()
            pool.jobs[3]=(Mock(poll=lambda:0),("demo",3),d/"gone",1)
            self.assertEqual(pool.reopenable(),["demo"])
            clock.return_value=130
            self.assertEqual(pool.reopenable(),["demo"])
            clock.return_value=130.01
            self.assertEqual(pool.reopenable(),[])
            d.mkdir()
            os.mkfifo(d/"unused")
            pool.jobs[4]=(Mock(poll=lambda:0),("idle",3),d/"unused",1)
            self.assertEqual(pool.reopenable(),[])

    def test_services(self):
        rows=[dict(name=str(i),active_state='inactive',ports=[]) for i in range(300)]
        rows[9]["active_state"]="active"
        rows[5]["active_state"]="failed"
        rows[3]["ports"]=[{"tcp_listening":True}]
        self.assertEqual([s['name'] for s in projects.visible_services(rows,"",False)],['9','3','5'])
        self.assertEqual(len(projects.visible_services(rows,"",True)),300)
        self.assertEqual(projects.visible_services(rows,"204",False),[rows[204]])

    def test_batched_status(self):
        a,b="yaiba-agent-a.service","yaiba-agent-b.service"
        with patch.object(hub.services,"command",side_effect=[
            '[{"unit_file":"yaiba-agent-a.service"},{"unit_file":"yaiba-agent-b.service"},{"unit_file":"other"}]',
            f"Id={a}\nActiveState=inactive\n\nActiveState=active\nId={b}"]) as call:
            self.assertEqual(hub.agents(),[(b,"active"),(a,"inactive")])
            self.assertEqual(call.call_count,2)
            self.assertEqual(call.call_args.args[2],"show")

    def test_progress(self):
        disk=runpy.run_path(str(repo/"packaging/live/yaiba-disk"))
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/"stage"
            token="a"*32
            phase=disk["phase"]
            phase.__globals__.update(STATUS=target,PROGRESS=token)
            for name in (*hub.INSTALL_STEPS,"stopped"):
                phase(name)
                self.assertEqual(hub.installation_step(token,target),name)
                self.assertIsNone(hub.installation_step('other',target))
            target.write_text(token+' unknown')
            self.assertIsNone(hub.installation_step(token,target))
            phase.__globals__.update(STATUS=target/'missing')
            phase('verify')

    def test_inventory(self):
        import json
        state=json.loads((root/updater.STATE).read_text())
        self.assertEqual(state['version'], int(os.environ.get("YAIBA_TEST_SHELL", "13")))
        files = updater.inventory(root)
        # The companion has a separate dpkg inventory. Require all
        # entries when it is also extracted in this test directory.
        if (root/"usr/lib/yaiba-desktop/standby").is_file():
            extra = {"usr/lib/yaiba-desktop/standby", "usr/lib/yaiba-desktop/yaiba-disk",
                     "usr/lib/yaiba-desktop/yaiba-setup", "usr/share/applications/yaiba-mimeapps.list",
                     "usr/share/doc/yaiba-desktop-integration/copyright",
                     "usr/lib/yaiba-desktop/prepare-shutdown",
                     "usr/lib/systemd/system-generators/yaiba-live",
                     "usr/lib/systemd/system-shutdown/yaiba-virtio",
                     "usr/lib/systemd/system/yaiba-live-shutdown.service"}
            self.assertEqual(set(files) - set(state["files"]), extra)
            for name in extra:
                self.assertEqual(files.pop(name)[0], 0o755 if name.startswith("usr/lib/") and not name.endswith(".service") else 0o644)
        self.assertEqual(files,state["files"])

    def test_lua(self):
        lib=ctypes.CDLL("liblua5.4.so.0")
        lib.luaL_newstate.restype=ctypes.c_void_p
        lua=ctypes.c_void_p(lib.luaL_newstate())
        try:
            lib.luaL_openlibs(lua)
            stub=b"""
local function token(...) return {} end
local api = setmetatable({}, {__index=function() return token end})
hl = setmetatable({dsp=setmetatable({window=api},{__index=function() return token end})}, {__index=function() return token end})
"""
            self.assertEqual(lib.luaL_loadstring(lua,stub+(gui/'hyprland.lua').read_bytes()),0)
            self.assertEqual(lib.lua_pcallk(lua,0,0,0,0,None),0)
        finally:
            lib.lua_close(lua)

    def test_css(self):
        for flags in range(16):
            view.theme(*(bool(flags & (1<<i)) for i in range(4)))

    def test_svg(self):
        for icon in view.ICONS:
            pix=view.svg(view.symbol_svg(icon,22).replace("COLOR","#abcdef"),22,22)
            self.assertEqual(pix.get_width(),22)

    def test_slice_cancellation(self):
        w=workspace.Workspace.__new__(workspace.Workspace)
        w.dev=False
        w.actions=Mock()
        w.content=Mock(get_children=lambda:[])
        w.scroll=Mock()
        w.render_source=0
        w.data=([],[],False)
        w.find=Mock(active=lambda:False)
        steps=[]
        def rows():
            for n in range(240):
                steps.append(n)
                yield
        w.home=Mock(render_rows=rows)
        w.populate()
        self.assertEqual(len(steps),16)
        self.assertGreater(w.render_source,0)
        w.clear()
        self.assertEqual(w.render_source,0)
        time.sleep(.025)
        ctx=workspace.GLib.MainContext.default()
        while ctx.pending():
            ctx.iteration(False)
        self.assertEqual(len(steps),16)

    def test_cycle_all_windows(self):
        rows=[win(1,0), win(2,1), win(3,3), win(4,2,2,False)]
        with tempfile.TemporaryDirectory() as tmp, patch.object(hypr,"focus") as focus:
            ring=Path(tmp)/"switch.json"
            for active,expected in [(1,2),(2,3),(3,4),(4,1)]:
                for w in rows:
                    w["rank"]=0 if w["pid"]==active else w["pid"]
                hypr.cycle(rows,time.monotonic(),ring)
                focus.assert_called_with(hex(expected))
            rows.pop()
            hypr.cycle(rows,time.monotonic(),ring)
            focus.assert_called_with("0x1")

    def test_unknown_history_never_cleans(self):
        h=hypr.FocusHistory()
        pool=hypr.TerminalPool()
        pool.auto=True
        pool.jobs[3]=(Mock(poll=lambda:None),("demo",3),Path("/no-ticket"),500)
        pool.release=Mock()
        rows=[win(1,0),win(3,1)]
        pool.clean(rows,h,1000)
        h.last["0x3"]=499
        pool.clean(rows,h,1000)
        h.last["0x3"]=600
        pool.clean([*rows,win(4,0)],h,1000)
        pool.release.assert_not_called()
        pool.clean(rows,h,1000)
        pool.release.assert_called_once()

    def test_recover_and_reject_recycled_pid(self):
        import json
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,XDG_RUNTIME_DIR=tmp):
            d=hypr.runtime()/"term-z"
            d.mkdir()
            pid=os.getpid()
            stamp=hypr.process_identity(pid)
            for offset in (0,1):
                (d/"owner").write_text(json.dumps([pid,stamp+offset,tmp,2,0,None]))
                pool=hypr.TerminalPool()
                self.assertEqual(pool.project_open(Path(tmp)),offset==0)
            (d/"owner").write_text("bad")
            self.assertFalse(hypr.TerminalPool().jobs)

    def test_detached_session_filter(self):
        name="y"+"f"*24
        out=f"0 {name} /a b\n1 y{'1'*24} /live\n0 bogus /tmp\n0 {name} relative"
        with patch.object(Path,"exists",return_value=True),patch.object(subprocess,"run",return_value=Mock(stdout=out)):
            self.assertEqual(hypr.detached_sessions(),{name:Path("/a b")})

    def test_process_usage(self):
        rows=hypr.usage([win(os.getpid()),win(-1)])
        self.assertIn("MiB",rows[0]["usage"])
        self.assertNotIn("usage",rows[1])

    def test_native_gate(self):
        gate=root/"usr/lib/yaiba-desktop/standby"
        with tempfile.TemporaryDirectory() as tmp:
            if not gate.exists():
                gate=Path(tmp)/"standby"
                subprocess.run(["cc","-Wall","-Werror",repo/"packaging/desktop13/standby.c","-o",gate],check=True)
            for use in (True,False):
                ticket=Path(tmp)/"ticket"
                os.mkfifo(ticket)
                master,slave=pty.openpty()
                with subprocess.Popen([gate,ticket],stdin=slave,stdout=slave,stderr=slave,
                                      env=dict(HOME=tmp,TERM="xterm",PATH="/usr/bin:/bin")) as child:
                    os.close(slave)
                    try:
                        self.assertTrue(select.select([master],[],[],3)[0])
                        self.assertIn(b"Standby",os.read(master,4096))
                        if use:
                            os.write(master,b"p")
                            for _ in range(100):
                                if not ticket.exists():break
                                time.sleep(.01)
                            self.assertFalse(ticket.exists())
                            os.write(master,b"rintf 'gate-%d\\n' 42\nexit\n")
                        else:
                            hypr.TerminalPool.release(ticket)
                        self.assertEqual(child.wait(timeout=4),0)
                        if use:self.assertIn(b"gate-42",os.read(master,8192))
                        else:self.assertTrue(ticket.exists())
                    finally:
                        if child.poll() is None:child.kill()
                        os.close(master)

    def test_task_stop_and_output_cap(self):
        from threading import Timer,Event
        stop=Event()
        info={"root":"/"}
        with patch.object(projects,"task_command",return_value=(["/bin/sleep","30"],"test")):
            timer=Timer(.1,stop.set)
            timer.start()
            self.assertEqual(projects.run_task(info,"test",stop),"Task stopped")
            timer.join()
            with self.assertRaises(ValueError):projects.run_task(info,"test",stop)
        with patch.object(projects,"task_command",return_value=([sys.executable,"-c",
                 "import sys;print('a'*300000);print('b'*300000,file=sys.stderr)"],"test")):
            result=projects.run_task(info,"test",Event())
            self.assertEqual(result.count("[truncated]"),2)
            self.assertLess(len(result),132000)

    def test_busy_workers_reserve_stop(self):
        from threading import Event
        block,started,stopped=Event(),Event(),Event()
        pool=workspace.Workers(1,1)
        other=workspace.Workers(1,1)
        results=[]
        try:
            pool.submit(lambda:(started.set(),block.wait(4)),results.append)
            self.assertTrue(started.wait(1))
            pool.submit(lambda:None,results.append)
            pool.submit(lambda:None,results.append)
            other.submit(stopped.set,results.append)
            self.assertTrue(stopped.wait(1))
            ctx=workspace.GLib.MainContext.default()
            while ctx.pending():ctx.iteration(False)
            self.assertTrue(any(isinstance(v,RuntimeError) for v in results))
            self.assertEqual(pool.running,1)
        finally:
            block.set()
            pool.queue.join()

    def test_resource_guard(self):
        import hashlib
        unit="yaiba-dev-"+hashlib.sha256(b"/work").hexdigest()[:16]+"-web.service"
        fields="ActiveState=active\nTransient=yes\nCPUWeight=[not set]\nMemoryHigh=infinity"
        with patch.object(hub.services,"command",return_value=fields) as command:
            with self.assertRaises(ValueError):projects.economy("/work","x",unit,True)
            command.assert_not_called()
            projects.economy("/work","web",unit,True)
            args=command.call_args.args
            self.assertIn("CPUWeight=25",args)
            command.return_value="ActiveState=active\nTransient=yes\nCPUWeight=25\nMemoryHigh=100"
            with self.assertRaises(ValueError):projects.economy("/work","web",unit,False)
            command.return_value="ActiveState=active\nTransient=yes\n"+"\n".join(args[-2:])
            projects.economy("/work","web",unit,False)
            self.assertIn("MemoryHigh=infinity",command.call_args.args)

    def test_gui_secrets_and_resume(self):
        with patch.object(subprocess,"Popen") as start:
            sample="test-private-input"
            hub.submit_install("a"*32,{"password":sample})
            self.assertNotIn(sample,str(start.call_args))
            self.assertTrue(start.call_args.kwargs["start_new_session"])
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"stage"
            for step in (*hub.INSTALL_STEPS,"stopped"):
                path.write_text("a"*32+" "+step)
                self.assertEqual(hub.live_stage(path),("a"*32,step))
            path.write_text("bad done")
            self.assertEqual(hub.live_stage(path),(None,None))

if __name__=="__main__":
    unittest.main(verbosity=2)
