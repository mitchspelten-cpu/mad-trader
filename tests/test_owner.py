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

    def test_limit(self):
        with store.db() as c:
            c.executemany("INSERT INTO attempts VALUES(?)",[(auth.time.time(),)]*5)
        self.assertEqual(self.send("login",password=self.password).status_code,401)
