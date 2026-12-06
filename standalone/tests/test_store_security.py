"""The security review of the store (platform 1.9.0): what the platform refuses before anything reaches its disk."""
import io
import stat
import unittest
import zipfile
from unittest import mock

from ehimaya import store
from ehimaya.platform import PlatformError
from ehimaya.store import Store, StoreError, check_package
from tests.test_platform import World


def pkg(*entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data, mode in entries:
            i = zipfile.ZipInfo(name)
            i.external_attr = (mode or stat.S_IFREG | 0o644) << 16
            z.writestr(i, data)
    return buf.getvalue()


def check(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        check_package(z)


class StoreSecurityTest(unittest.TestCase):
    def test_packages_that_would_escape_or_explode(self):
        check(pkg(("manifest.toml", b"x", None), ("static/a.svg", b"<svg/>", None)))
        for name in ("../evil.py", "/etc/passwd", "a/../../b", "..\\\\evil.py", "C:/evil.py", "a\\\\b.py"):
            with self.assertRaises(StoreError, msg=name):
                check(pkg((name, b"x", None)))
        with self.assertRaises(StoreError):  # a link that would point outside
            check(pkg(("models.py", b"/etc/shadow", stat.S_IFLNK | 0o777)))
        with mock.patch.object(store, "MAX_UNPACKED", 1000), self.assertRaises(StoreError):
            check(pkg(("big.bin", b"0" * 2000, None)))
        with mock.patch.object(store, "MAX_ENTRIES", 3), self.assertRaises(StoreError):
            check(pkg(*[(f"f{i}", b"", None) for i in range(4)]))

    def test_the_store_over_plain_http_or_too_big(self):
        with self.assertRaisesRegex(StoreError, "HTTPS"):
            Store("http://store.example.tn", None).catalogue()
        w = World("sqlite")
        try:
            s = Store(str(w.dev / "store"), w.dev / "keys" / "store.pub")
            self.assertTrue(s.catalogue()["addons"])
            with mock.patch.object(store, "MAX_BYTES", 10), self.assertRaisesRegex(StoreError, "larger"):
                s.catalogue()
        finally:
            w.close()

    def test_a_refused_package_leaves_the_installed_system_as_it_was(self):
        w = World("sqlite")
        try:
            P = w.P
            P.install(["citizens"], by="admin@pc.tn")
            from ehimaya import audit
            lines = audit.search(P, op="store", addon="citizens")["lines"]
            self.assertEqual([(x["login"], x["changes"]["action"][1]) for x in lines], [("admin@pc.tn", "install")])
            folder = P.addons_dir / "citizens"
            before = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if "__pycache__" not in p.parts)
            for bad in (pkg(("../x.py", b"x", None)), b"not a zip"):
                with self.assertRaises(PlatformError):
                    P._extract("citizens", bad)
            after = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if "__pycache__" not in p.parts)
            self.assertEqual(before, after)
            self.assertFalse((P.addons_dir / ".citizens.new").exists())
            self.assertFalse((P.addons_dir.parent / "x.py").exists())
        finally:
            w.close()
