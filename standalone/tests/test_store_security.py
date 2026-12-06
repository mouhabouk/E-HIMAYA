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


class BackupKeyTest(unittest.TestCase):
    """Two store keys, always two (platform 1.9.0, Yamen: «لدينا مفتاحين في الحالات»): a stolen key is revoked and
    replaced; a new key is accepted only in place of a revoked one; a platform offline meanwhile catches up."""

    def test_a_stolen_key_is_revoked_and_replaced(self):
        import json
        import shutil

        from ehimaya.publish import add_backup, publish, rotate
        from ehimaya.store import endorse, key_id, keygen, sign
        from ehimaya.platform import Platform
        w, w2 = World("sqlite"), World("sqlite")
        try:
            keys, cat_dir = w.dev / "keys", w.dev / "store"
            # two platforms installed with the first store.pub only (as /etc/ehimaya/store.pub): P follows every
            # catalogue, «late» stays offline through both rotations; each has its own database
            for name in ("p", "late"):
                (w.tmp / name).mkdir()
                shutil.copy(keys / "store.pub", w.tmp / name / "store.pub")
            P = Platform(w.home, w.db_url, store=Store(str(cat_dir), w.tmp / "p" / "store.pub"))
            late = Platform(w2.home, w2.db_url, store=Store(str(cat_dir), w.tmp / "late" / "store.pub"))
            late.catalogue()
            first = key_id((keys / "store.pub").read_bytes())
            # the backup key: made and introduced by the signing key; P learns it from the catalogue alone
            b1 = add_backup(w.dev)["backup_key"]
            P.catalogue()
            # the signing key is stolen: the backup revokes it and endorses its replacement
            shutil.copy(keys / "store-signing.key", w.tmp / "stolen.key")
            r = rotate(w.dev, first)
            self.assertEqual((r["signed_by"], r["revoked"]), ("backup", first))
            self.assertNotEqual(r["new_key"], first)
            self.assertTrue((keys / "revoked" / f"{first}-store-signing.key").exists())
            P.catalogue()
            self.assertEqual(P.setting("store.revoked_keys"), [first])
            # the new signing key signs the next catalogues
            publish(w.dev)
            self.assertTrue(P.catalogue())
            # the thief signs a newer catalogue with the stolen key: refused, whatever its sequence
            real = {n: (cat_dir / n).read_text() for n in ("catalogue.json", "catalogue.sig")}
            doc = json.loads(real["catalogue.json"])
            forged = {k: v for k, v in doc.items() if k != "key_events"} | {"sequence": doc["sequence"] + 100}
            (cat_dir / "catalogue.json").write_text(json.dumps(forged))
            (cat_dir / "catalogue.sig").write_text(json.dumps(sign(forged, (w.tmp / "stolen.key").read_bytes())))
            with self.assertRaisesRegex(Exception, "revoked"):
                P.catalogue()
            # nor can the thief bring a third key with it, nor can anyone add a key without revoking one
            third = keygen(w.tmp / "third")
            grab = dict(doc, key_events=doc["key_events"] + [endorse((w.tmp / "third" / "store.pub").read_bytes(), (keys / "store-signing.key").read_bytes())])
            (cat_dir / "catalogue.json").write_text(json.dumps(grab))
            (cat_dir / "catalogue.sig").write_text(json.dumps(sign(grab, (keys / "store-signing.key").read_bytes())))
            with self.assertRaisesRegex(Exception, "only replaces a revoked one"):
                P.catalogue()
            self.assertTrue(third["key_id"])
            for n, text in real.items():
                (cat_dir / n).write_text(text)
            # then the backup key is stolen in turn: the new signing key revokes it and endorses a new backup
            r2 = rotate(w.dev, b1)
            self.assertEqual(r2["signed_by"], "signing")
            self.assertTrue(P.catalogue())
            self.assertEqual(sorted(P.setting("store.revoked_keys")), sorted([first, b1]))
            # the platform offline through both rotations catches up from the events, in order
            self.assertTrue(late.catalogue())
            self.assertEqual(sorted(late.setting("store.revoked_keys")), sorted([first, b1]))
            # a platform installed after the rotations, with the keys of that day, reads the same catalogue
            self.assertTrue(w.platform().catalogue())
            # a key the platform does not know is refused
            doc = json.loads((cat_dir / "catalogue.json").read_text())
            (cat_dir / "catalogue.sig").write_text(json.dumps(sign(doc, (w.tmp / "third" / "store-signing.key").read_bytes())))
            with self.assertRaisesRegex(Exception, "another key"):
                P.catalogue()
        finally:
            for x in ("P", "late"):
                if x in locals():
                    locals()[x].engine.dispose()
            w2.close()
            w.close()
