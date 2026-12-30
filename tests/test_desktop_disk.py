from io import BytesIO
from pathlib import Path
import runpy
import unittest

disk = runpy.run_path(str(Path(__file__).resolve().parents[1]/"packaging/live/yaiba-disk"))


class DiskTests(unittest.TestCase):
    def setUp(self):
        self.target = dict(path="/dev/vda", type="disk", ro=False, rm=False, fstype=None,
                           pttype=None, mountpoints=[None], size=disk["MINIMUM"])

    def test_candidate(self):
        self.assertTrue(disk["candidate"](self.target))
        for key, value in (("path", "/dev/vda1"), ("ro", True), ("rm", True), ("fstype", "ext4"),
                           ("pttype", "gpt"), ("mountpoints", ["/"]), ("children", [{}]), ("size", 1)):
            with self.subTest(key=key):
                self.assertFalse(disk["candidate"]({**self.target, key: value}))

    def test_zero_required(self):
        n = 4*1024**2
        disk["verify_zero"](BytesIO(bytes(n+1)), n+1)
        with self.assertRaises(ValueError):
            disk["verify_zero"](BytesIO(bytes(n)+b"x"), n+1)

    def test_short_read(self):
        with self.assertRaises(ValueError):
            disk["verify_zero"](BytesIO(b""), 1)

    def test_no_reserved_identity(self):
        for name in ("yaiba", "root", "a:b", "-option", "../dev"):
            with self.assertRaises(ValueError):
                disk["identity"](name)

    def test_partition(self):
        self.assertEqual(disk["part"]("/dev/vda", 3), "/dev/vda3")
        self.assertEqual(disk["part"]("/dev/nvme0n1", 3), "/dev/nvme0n1p3")

    def test_reject_arbitrary_source(self):
        for dev in ("/dev/sda", "/dev/sda1", "/dev/../vda3", "/tmp/file"):
            with self.assertRaises(ValueError):
                disk["recovery"](dev, None)

    def test_bad_form_never_writes(self):
        from unittest.mock import patch, Mock
        install=disk["install"]
        media=Mock()
        media.__truediv__=Mock(return_value=Mock())
        child=media.__truediv__.return_value
        child.is_file.return_value=True
        child.read_text.return_value="YAIBA Live Desktop 0.2.0-rc2 amd64"
        identity=["254:0",8*1024**3,None,"8"]
        form=dict(identity=identity,password="sample-value-12",repeat="sample-value-12",confirm="install /dev/vda")
        runner=Mock(side_effect=AssertionError("unexpected external command"))
        with patch.dict(install.__globals__,dict(MEDIA=media,inspect=lambda path:tuple(identity),
                                               identity=lambda name:None,run=runner)):
            for updates in [dict(identity=[*identity[:3],"9"]),dict(confirm="install /dev/vdb"),
                            dict(repeat="wrong"),dict(password="bad",repeat="bad"),
                            dict(password="ab:cd12345678",repeat="ab:cd12345678")]:
                with self.assertRaises(ValueError):
                    install("/dev/vda","qa",{**form,**updates})
            runner.assert_not_called()
