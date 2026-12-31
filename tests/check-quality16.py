"""Regression tests with private files, emulated adapters and in-memory disk samples."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
import io, os, runpy, sys, tempfile, unittest
sys.path.insert(0,str(Path(sys.argv.pop(1)).resolve()/'usr/share/yaiba-shell'))
import model, projects, services, hypr, controls, finder
disk=runpy.run_path(str(Path(__file__).resolve().parents[1]/'packaging/live/yaiba-disk'))

class Quality(unittest.TestCase):
    def setUp(self):
        private=tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.root=Path(private.name)
        env=patch.dict(os.environ, XDG_STATE_HOME=str(self.root),XDG_CONFIG_HOME=str(self.root))
        env.start()
        self.addCleanup(env.stop)

    def test_atomic_commit_failure(self):
        path=self.root/'state'
        services.atomic_text(path,'اول')
        with patch('os.replace',side_effect=OSError('test interruption')),self.assertRaises(OSError):
            services.atomic_text(path,'دوم')
        self.assertEqual(path.read_text(),'اول')
        self.assertEqual(list(self.root.iterdir()),[path])
        self.assertEqual(path.stat().st_mode&0o777,0o600)

    def test_atomic_sync_failure(self):
        path=self.root/'state'
        services.atomic_text(path,'old')
        with patch('os.fsync',side_effect=OSError('no space')),self.assertRaises(OSError):
            services.atomic_text(path,'next')
        self.assertEqual(path.read_text(),'old')
        self.assertEqual(len(list(self.root.iterdir())),1)

    def test_concurrent_favorites(self):
        paths=[self.root/str(i) for i in range(48)]
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda p:model.remember('favorites',p),paths))
        self.assertEqual(set(model.saved_files()['favorites']),set(paths))

    def test_project_history(self):
        paths=[self.root/str(i) for i in range(6)]
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(projects.remember,paths))
        self.assertEqual(set(projects.recent()),set(paths))

    def test_partial_copy_never_visible(self):
        src=self.root/'src'
        dst=self.root/'dst'
        src.mkdir()
        dst.mkdir()
        os.mkfifo(src/'pipe')
        (src/'text').write_text('data')
        with self.assertRaises(ValueError):
            model.transfer_files([src],dst,False)
        self.assertFalse(list(dst.iterdir()))
        self.assertEqual((src/'text').read_text(),'data')

    def test_nested_move_preflight(self):
        src=self.root/'src'
        dst=self.root/'dst'
        src.mkdir()
        dst.mkdir()
        (src/'file').write_text('keep')
        with self.assertRaises(ValueError):
            model.transfer_files([src,src/'file'],dst,True)
        self.assertEqual((src/'file').read_text(),'keep')
        self.assertFalse(list(dst.iterdir()))

    def test_displays(self):
        monitors=[dict(name='left',width=1920,height=1080,scale=1.5,transform=1),
                  dict(name='right',width=3840,height=2160,scale=2),
                  dict(name='bad',width=1,height=500,scale=1e-300),
                  dict(name='lid',width=1280,height=720,disabled=True),None]
        with patch.object(hypr,'query',return_value=monitors):
            self.assertEqual(hypr.monitors(),'left: 720 x 1280 logical, 1.5x\nright: 1920 x 1080 logical, 2x')
            with self.assertRaises(ValueError):
                hypr.full_hd()

    def test_battery_fallback(self):
        bat=self.root/'battery'
        bat.mkdir()
        for name,value in dict(type='Battery',status='Discharging',energy_now='100',energy_full='1000').items():
            (bat/name).write_text(value)
        self.assertEqual(services.battery(self.root),'10% Discharging · Low')
        (bat/'energy_full').write_text("0")
        self.assertEqual(services.battery(self.root),'No battery reported')

    def test_missing_devices(self):
        with patch.object(controls,'run',side_effect=FileNotFoundError("missing controller")):
            for key in controls.CHANNELS:
                self.assertEqual(controls.refresh(key,details=True).text,'Unavailable')

    def test_backlight(self):
        with patch.object(controls,'run',return_value='n/a\nintel,backlight,50,50%,100'):
            self.assertEqual(controls.read("brightness").level,50)
        with patch.object(controls,'run',return_value='intel,backlight,200,200%,100'):
            self.assertIsNone(controls.refresh("brightness").level)

    def test_bluetooth_compatibility(self):
        with patch.object(controls,'run',side_effect=[OSError("unsupported"),'Device AA:BB:CC:11:22:33 Headset']):
            self.assertEqual(list(controls.devices("Paired")),[('AA:BB:CC:11:22:33','Headset')])

    def test_wifi_readback(self):
        uid="aaaaaaaa-1111-2222-3333-aaaaaaaaaaaa"
        with patch.object(controls,'run',side_effect=['enabled',uid+':wifi:wlan0:خانه:۲']):
            self.assertEqual(controls.read("wifi",True).choices,((uid,"خانه:۲",True),))
        with patch.object(controls,'run',side_effect=['','disabled']):
            self.assertTrue(controls.refresh("wifi",("switch",True)).error)

    def test_persian_search_cancel(self):
        for i in range(55):
            (self.root/('کیف'+str(i))).touch()
        scan=finder.Scan(self.root,'كيف')
        rows,more=scan.page()
        self.assertTrue(more)
        self.assertEqual(len(rows),48)
        scan.stop.set()
        self.assertEqual(scan.page(),([],False))

    def test_disk_guards(self):
        blank=dict(path='/dev/vda',type='disk',ro=False,rm=False,children=[],mountpoints=[None],
                   size=8*1024**3,fstype='',pttype='')
        self.assertTrue(disk['candidate'](blank))
        for name,value in dict(path='/dev/vda1',ro=True,rm=True,children=['part'],mountpoints=['/'],
                               size=128,fstype='ext4',pttype='gpt').items():
            self.assertFalse(disk['candidate']({**blank,name:value}))
        disk['verify_zero'](io.BytesIO(bytes(128)),128)
        for bad in (bytes(127),bytes(127)+b'!'):
            with self.assertRaises(ValueError):
                disk['verify_zero'](io.BytesIO(bad),128)

if __name__=='__main__':
    unittest.main(verbosity=2)
