"""Exercise the packaged updater with OpenSSL and isolated package extraction only."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT/'usr/share/yaiba-shell'))
import updater as u

def openssl(*args):
    subprocess.run(['/usr/bin/openssl',*args],check=True,capture_output=True)

class Signatures(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tmp=Path(work.name)
        self.private=self.tmp/'test-only.pem'
        self.public=self.tmp/'test.pub'
        openssl('genpkey','-algorithm','ED25519','-out',self.private)
        openssl('pkey','-in',self.private,'-pubout','-out',self.public)
        self.payload=b'fixture payload'
        self.row={'from':16,'to':17,'size':len(self.payload),'sha256':u.sha(self.payload)}
        self.data={'issued':int(time.time())-60,'expires':int(time.time())+1800,
                   'format':1,'latest':17,'package':'yaiba-shell','deltas':[self.row]}
        self.mock=patch.object(u,'trusted_key',return_value=self.public)
        self.mock.start()
        self.addCleanup(self.mock.stop)

    def pair(self):
        index=self.tmp/'manifest'
        index.write_bytes(u.encode(self.data))
        sig=self.tmp/'sig'
        openssl('pkeyutl','-sign','-inkey',self.private,'-rawin','-in',index,'-out',sig)
        return index.read_bytes(),sig.read_bytes()

    def envelope(self):
        data,sig=self.pair()
        with patch.object(u,'fetch',side_effect=[data,sig,self.payload]):
            return u.download(16,17,u.sha(self.payload))

    def test_roundtrip(self):
        self.assertEqual(u.unpack_download(self.envelope(),16,17,u.sha(self.payload)),self.payload)

    def test_unsigned_altered_and_wrong_key(self):
        data,sig=self.pair()
        for raw,signature in ((data,b''),(data+b' ',sig),(data,bytes(64))):
            with self.assertRaises(ValueError):
                u.verify_channel(raw,signature,16)
        openssl('genpkey','-algorithm','ED25519','-out',self.private)
        openssl('pkey','-in',self.private,'-pubout','-out',self.public)
        with self.assertRaises(ValueError):
            u.verify_channel(data,sig,16)

    def test_clock_and_old_channels(self):
        now=int(time.time())
        for start,end in [(now-60,now-5),(now+20,now+100),(now-1,now+40*86400)]:
            self.data.update(issued=start,expires=end)
            with self.assertRaises(ValueError):
                u.verify_channel(*self.pair(),16)
        self.data.update(issued=now-1,expires=now+60)
        with self.assertRaises(ValueError):
            u.verify_channel(*self.pair(),18)

    def test_changed_blob_and_request(self):
        blob=self.envelope()
        for data,n,digest in [(blob[:-1],17,self.row['sha256']), (blob+b'!',17,self.row['sha256']),
                              (blob[:-1]+b'X',17,self.row['sha256']),(blob,19,self.row['sha256']),
                              (blob,17,'0'*64),(b'',17,'0'*64)]:
            with self.assertRaises(ValueError):
                u.unpack_download(data,16,n,digest)

    def test_key_permissions_and_no_fallback(self):
        self.mock.stop()
        with patch.object(u,'PUBLIC_KEY',self.tmp/'absent'),patch.object(u,'fetch') as network:
            with self.assertRaises(ValueError):
                u.check(16)
            network.assert_not_called()
        with patch.object(u,'PUBLIC_KEY',self.public):
            self.public.chmod(0o666)
            with self.assertRaises(ValueError):
                u.trusted_key()

    def test_no_http_redirect(self):
        self.assertIsNone(u.NoRedirect().redirect_request(None,None,302,None,None,None))

class Transactions(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.temp=Path(work.name)
        self.live=self.temp/'installed'
        self.cache=self.temp/'cache'
        self.cache.mkdir()
        shutil.copytree(ROOT,self.live,symlinks=True)
        self.number=self.temp/'version'
        self.number.write_text("16")
        self.script='usr/share/yaiba-shell/style.css'
        self.calls=[]
        for p in [patch.object(u,'ROOT',self.live),patch.object(u,'CACHE',self.cache),
                  patch.object(u,'version',lambda:int(self.number.read_text())),
                  patch.object(u,'install',self.install)]:
            p.start()
            self.addCleanup(p.stop)

    def prepare(self,old,new):
        for dest,n in ((old,16),(new,17)):
            shutil.copytree(ROOT,dest,symlinks=True)
            if n==17:
                with (dest/self.script).open("a") as f:
                    f.write("\n/* test upgrade fixture */\n")
            u.metadata(dest,n,json.loads((ROOT/u.STATE).read_bytes())["control"])

    def install(self,package,downgrade=False):
        assert (self.cache/'pending.json').exists()
        self.calls.append(downgrade)
        subprocess.run(['dpkg-deb','-x',package,self.live],check=True)
        self.number.write_text('16' if downgrade else '17')

    def recover(self,version=None):
        with patch.object(u.subprocess,'check_output',return_value=u.PREFIX+str(version or u.version())):
            u.recover()

    def interrupted(self,point):
        # Terminate only a dedicated test child operating on a temporary root.
        pid=os.fork()
        if pid==0:
            try:
                def stop(package,downgrade=False):
                    if point=='partial':
                        (self.live/self.script).write_text("partial write")
                    if point=='complete':
                        self.install(package)
                    os.kill(os.getpid(),signal.SIGKILL)
                with patch.object(u,'install',stop):
                    u.upgrade(16,17,self.prepare)
            finally:
                os._exit(21)
        _,status=os.waitpid(pid,0)
        self.assertEqual(os.waitstatus_to_exitcode(status),-signal.SIGKILL)
        self.assertTrue((self.cache/'pending.json').is_file())

    def clean(self):
        self.assertFalse((self.cache/'pending.json').exists())
        self.assertEqual(u.version(),16)
        self.assertEqual(u.inventory(self.live),u.inventory(ROOT))

    def test_commit_restore(self):
        u.upgrade(16,17,self.prepare)
        self.assertEqual(u.previous(17),16)
        u.restore(17)
        self.clean()

    def test_kill_before_install(self):
        self.interrupted('before')
        self.recover()
        self.assertEqual(self.calls,[])
        self.clean()

    def test_kill_during_install(self):
        self.interrupted('partial')
        with self.assertRaises(ValueError):
            u.upgrade(16,17,self.prepare)
        self.recover()
        self.assertEqual(self.calls,[True])
        self.clean()

    def test_kill_after_install_before_commit(self):
        self.interrupted('complete')
        self.recover()
        self.assertEqual(u.previous(17),16)
        self.assertEqual(self.calls,[])
        u.restore(17)
        self.clean()

    def test_corrupt_backup_refuses_recovery(self):
        self.interrupted('partial')
        next(self.cache.glob('*.deb')).write_bytes(b'broken')
        with self.assertRaises(ValueError):
            self.recover()
        self.assertTrue((self.cache/'pending.json').exists())
        self.assertEqual(self.calls,[])

    def test_unrelated_release_is_preserved(self):
        self.interrupted('partial')
        with self.assertRaises(ValueError):
            self.recover(19)
        self.assertFalse(self.calls)

    def test_low_disk(self):
        with patch.object(u.shutil,'disk_usage',return_value=shutil._ntuple_diskusage(32,31,1)):
            with self.assertRaises(ValueError):
                u.upgrade(16,17,self.prepare)
        self.assertFalse(self.calls)
        self.clean()

    def test_failed_install_restores_previous_bytes(self):
        def fail(package,downgrade=False):
            if not downgrade:
                (self.live/self.script).write_text("incomplete")
                raise OSError("interrupted unpack")
            self.install(package,True)
        with patch.object(u,'install',fail),self.assertRaises(OSError):
            u.upgrade(16,17,self.prepare)
        self.clean()

    def test_changed_files_before_upgrade(self):
        (self.live/self.script).write_text("local edit")
        with self.assertRaises(ValueError):
            u.upgrade(16,17,self.prepare)
        self.assertFalse(self.calls)
        self.assertEqual((self.live/self.script).read_text(),"local edit")

if __name__=='__main__':
    unittest.main(verbosity=2)
