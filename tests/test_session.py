import tempfile
import unittest
from pathlib import Path
from fractions import Fraction as F
from mad_trader.app import session as s


class Session(unittest.TestCase):
    def begin(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory()))
        c = s.Control(path)
        c.initialize(dict(review=s.TERMS.fingerprint,reserve="10",cadence=5))
        c.append("Monitoring","owner")
        return path

    def test_digest(self):
        path=self.begin()
        a=s.run(path)
        self.assertEqual(a["sleeves"]["owner.1"][2],F("2.014"))
        self.assertEqual(a["cash"],F("95.3468"))
        self.assertEqual(a["equity"],F("99.3468"))
        self.assertEqual(a["provider_timeout"],"abstain")
        self.assertEqual(a["trace"][6]["outcome"],"vetoed")
        self.assertEqual(s.snapshot(path)["state"],s.HALT)
        self.assertEqual(s.sha(s.encode(a)),s.sha(s.encode(s.run(self.begin()))))
        with self.assertRaises(ValueError):
            s.run(path)
        (path/"unified.sqlite").write_bytes(b"bad")
        self.assertEqual(s.snapshot(path)["state"],s.CHECK)

    def test_stop_before_tick(self):
        path=self.begin()
        s.stop(path)
        s.stop(path)
        self.assertEqual(s.run(path)["fills"],[])
        self.assertEqual(s.snapshot(path)["state"],s.HALT)

    def test_restart(self):
        path=self.begin()
        s.recover(path)
        self.assertEqual(s.snapshot(path)["state"],s.CHECK)
        with self.assertRaises(ValueError):
            s.run(path)

    def test_worker_killed_with_open_order(self):
        import multiprocessing
        import time
        path=self.begin()
        child=multiprocessing.get_context("spawn").Process(target=s.run,args=(path,0.5))
        child.start()
        try:
            until=time.monotonic()+8
            while s.Control(path).status()!="Running" and time.monotonic()<until:
                time.sleep(.02)
            self.assertEqual(s.Control(path).status(),"Running")
        finally:
            child.kill()
            child.join(3)
        s.recover(path)
        self.assertEqual(s.snapshot(path)["state"],s.CHECK)
        proof=s.quarantine(path)
        self.assertEqual(s.snapshot(path)["quarantine"],proof)
        self.assertEqual(s.snapshot(path)["state"],s.HALT)
        self.assertFalse(s.unified(s.Execution(s.controller(path)))["reserved"])

    def test_missing_acknowledgement(self):
        path=self.begin()
        s.stop(path)
        s.recover(path)
        self.assertEqual(s.snapshot(path)["state"],"Stop unconfirmed")
        with self.assertRaises(ValueError):
            s.quarantine(path)

    def test_request_exhaustion(self):
        path=Path(self.enterContext(tempfile.TemporaryDirectory()))
        c=s.Control(path)
        c.initialize(dict(review=s.TERMS.fingerprint,reserve="10",cadence=2,requests=1))
        c.append("Monitoring","owner")
        result=s.run(path)
        self.assertEqual(result["analysis"]["consensus"],"abstain")
        self.assertNotIn("auto",result["sleeves"])
        self.assertEqual(len(result["research"]),4)

    def test_stop_race_after_reservation(self):
        import multiprocessing
        import time
        path=self.begin()
        child=multiprocessing.get_context("spawn").Process(target=s.run,args=(path,0.5))
        child.start()
        try:
            until=time.monotonic()+8
            while s.Control(path).status()!="Running" and time.monotonic()<until:
                time.sleep(.02)
            s.stop(path)
            child.join(5)
            self.assertEqual(child.exitcode,0)
            result=s.snapshot(path)
            self.assertEqual(result["state"],s.HALT)
            self.assertEqual(result["report"]["reserved"],"0")
            self.assertFalse(result["report"]["fills"])
        finally:
            if child.is_alive():
                child.kill()
                child.join(3)

    def test_database_failure(self):
        path=self.begin()
        (path/"control.sqlite").write_bytes(b"corrupt")
        self.assertEqual(s.snapshot(path)["state"],s.CHECK)
        import sqlite3
        with self.assertRaises(sqlite3.DatabaseError):
            s.run(path)
        self.assertFalse((path/"unified.sqlite").exists())
