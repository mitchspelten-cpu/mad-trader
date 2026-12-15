import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mad_trader.app import backup, store, session


class Backup(unittest.TestCase):
    def test_roundtrip(self):
        path=Path(self.enterContext(tempfile.TemporaryDirectory()))
        root=path/"home"
        self.enterContext(patch.object(store,"HOME",root))
        store.initialize()
        c=session.Control(root)
        c.initialize(dict(review=session.TERMS.fingerprint,reserve="10",cadence=5))
        c.append("Monitoring","owner")
        session.run(root)
        key,cert,dest=path/"key",path/"cert",path/"sealed"
        subprocess.run(["openssl","req","-newkey","rsa:2048","-nodes","-x509","-days","1",
                        "-subj","/CN=offline-test","-keyout",key,"-out",cert],
                       check=True,stderr=subprocess.DEVNULL)
        release="a"*40
        digest=backup.backup(root,dest,cert,release)
        restored=path/"restore"
        with self.assertRaises(ValueError):
            backup.restore(dest,digest,key,release,path/"old","older")
        backup.restore(dest,digest,key,release,restored,c.witness.read_text())
        self.assertTrue((restored/"QUARANTINE").exists())
        self.assertEqual(session.snapshot(restored)["state"],session.CHECK)
        dest.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            backup.restore(dest,digest,key,release,path/"bad",None)
