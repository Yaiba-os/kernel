"""Exercise session supervision, virtual monitor changes, and a read-only live probe."""
from pathlib import Path
from unittest.mock import Mock, patch
import contextlib, io, runpy, unittest, sys
sys.path.insert(0,str(Path(sys.argv.pop(1)).resolve()/'usr/share/yaiba-shell'))
import supervisor, hypr
probe=runpy.run_path(str(Path(__file__).with_name("desktop-live16.py")))

class Session(unittest.TestCase):
    def test_bounded_restarts(self):
        endpoint=Mock()
        endpoint.is_socket.return_value=True
        launch=Mock(return_value=9)
        delays=[]
        with contextlib.redirect_stderr(io.StringIO()):
            status=supervisor.supervise(endpoint,launch,clock=lambda:0,sleep=delays.append)
        self.assertEqual((status,launch.call_count,delays),(1,5,[1,2,4,8]))

    def test_logout_no_retry(self):
        endpoint=Mock()
        endpoint.is_socket.side_effect=[True,False]
        launch=Mock(return_value=9)
        wait=Mock()
        self.assertEqual(supervisor.supervise(endpoint,launch,sleep=wait),0)
        wait.assert_not_called()
        launch.assert_called_once()

    def test_resume(self):
        endpoint=Mock()
        endpoint.is_socket.return_value=True
        launch=Mock(side_effect=[1,1,1,0])
        times=iter([0,1,2,3,4,78,80])
        delays=[]
        with contextlib.redirect_stderr(io.StringIO()):
            status=supervisor.supervise(endpoint,launch,clock=lambda:next(times),sleep=delays.append)
        self.assertEqual((status,delays),(0,[1,2,1]))

    def test_virtual_hotplug(self):
        base=[dict(name='built-in',width=1920,height=1080,scale=1)]
        extra=[dict(name='external',width=3840,height=2160,scale=2,transform=3)]
        with patch.object(hypr,'query',side_effect=[base,base+extra,extra,[],base]):
            self.assertIn('built-in',hypr.monitors())
            self.assertIn('1080 x 1920',hypr.monitors())
            self.assertNotIn('built-in',hypr.monitors())
            self.assertEqual(hypr.monitors(),'No active output')
            self.assertIn('built-in',hypr.monitors())

    def test_monitor_privacy(self):
        fake='[{"width":1920,"height":1080,"serial":"private","name":"sensitive"}]'
        devices=probe['devices']
        with patch.dict(devices.__globals__,query=lambda argv:fake if argv[0]=='hyprctl' else None):
            result=devices()
        self.assertEqual(result['displays'][0]['width'],1920)
        self.assertNotIn('private',repr(result))
        self.assertNotIn('sensitive',repr(result))

    def test_live_process_change_fails(self):
        observe=probe['observe']
        with patch.dict(observe.__globals__,shell_stats=lambda:None),contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit):
                observe(.02)

if __name__=='__main__':
    unittest.main(verbosity=2)
