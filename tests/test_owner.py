import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from mad_trader.app import api, store, jobs, auth


class Owner(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for module in (api,store,jobs):
            self.enterContext(patch.object(module,"HOME",root))
        base = "http://127.0.0.1:8765"
        self.client = self.enterContext(TestClient(api.app,base_url=base))
        self.headers = {"origin":base,"x-mad-local":"draft-or-simulation"}
        self.password = secrets.token_hex(18)
        auth.enroll(self.password)

    def send(self,path,**body):
        return self.client.post(api.BASE+"/"+path,json=body,headers=self.headers)

    def test_auth(self):
        self.assertEqual(self.client.get(api.BASE+"/catalog").status_code,401)
        self.assertEqual(self.send("start",kind="learn").status_code,401)
        self.assertEqual(self.send("login",password="invalid").status_code,401)
        for end in ("logout","expire"):
            csrf = self.send("login",password=self.password).json()["csrf"]
            self.headers["x-command"] = secrets.token_hex(16)
            self.assertEqual(self.send("preferences").status_code,403)
            self.headers["x-csrf"] = csrf
            self.assertEqual(self.send("preferences").status_code,200)
            self.assertEqual(self.send("preferences").status_code,409)
            self.headers["x-command"] = secrets.token_hex(16)
            self.assertEqual(self.send("approve").status_code,403)
            if end=="logout":
                self.assertEqual(self.send("logout").status_code,200)
            else:
                with store.db() as c:
                    c.execute("UPDATE sessions SET expires=0")
            self.assertEqual(self.client.get(api.BASE+"/catalog").status_code,401)

    def test_cancel_before_execution(self):
        csrf=self.send("login",password=self.password).json()["csrf"]
        self.headers.update({"x-csrf":csrf,"x-command":secrets.token_hex(16)})
        review=api.session.TERMS.fingerprint
        self.assertEqual(self.send("confirm",review=review,reserve="10",cadence=1).status_code,200)
        self.headers["x-command"]=secrets.token_hex(16)
        self.assertEqual(self.send("cancel",review=review).status_code,200)
        self.headers["x-command"]=secrets.token_hex(16)
        self.assertEqual(self.send("authorize",review=review).status_code,409)
        self.assertFalse((store.HOME/"unified.sqlite").exists())

    def test_limit(self):
        with store.db() as c:
            c.executemany("INSERT INTO attempts VALUES(?)",[(auth.time.time(),)]*5)
        self.assertEqual(self.send("login",password=self.password).status_code,401)

    def test_command_privilege_and_recovery(self):
        csrf = self.send("login",password=self.password).json()["csrf"]
        self.headers["x-csrf"] = csrf
        def call(name,**body):
            self.headers["x-command"] = secrets.token_hex(16)
            return self.send(name,**body)
        review=api.session.TERMS.fingerprint
        self.assertEqual(call("authorize",review=review).status_code,409)
        self.assertEqual(call("confirm",review=review,reserve="10",cadence=5,owner="model").status_code,422)
        self.assertEqual(call("confirm",review="a"*64,reserve="10",cadence=5).status_code,409)
        self.assertEqual(call("confirm",review=review,reserve="10",cadence=5).status_code,200)
        self.assertEqual(call("confirm",review=review,reserve="20",cadence=5).status_code,409)
        with store.db() as c:
            c.execute("INSERT INTO runs(id,state) VALUES('uncertain','interrupted')")
        self.assertEqual(call("authorize",review=review).status_code,409)
        self.assertEqual(call("start",kind="learn").status_code,409)
        with store.db() as c:
            rows=c.execute("SELECT actor,decision,target,outcome FROM commands WHERE target LIKE 'confirm%'").fetchall()
            self.assertTrue(any(tuple(row)==("owner","allow","confirm/"+review,"200") for row in rows))

    def test_research(self):
        self.headers.update({"x-csrf":self.send("login",password=self.password).json()["csrf"],
                             "x-command":secrets.token_hex(16)})
        response=self.send("research",message="I will deposit EUR 100. Buy Meta shares").json()
        self.assertIsNone(response["proposal"]["symbol"])
        self.assertEqual(response["analysis"]["consensus"],"abstain")
        self.assertEqual(response["proposal"]["execution"],"Disabled")
        self.headers["x-command"]=secrets.token_hex(16)
        response=self.send("research",message="Monitor PINE")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["analysis"]["intent"],"Monitoring intent")
