"""Authenticated in-process client and real spawned worker, isolated from owner data."""
import os
import secrets
import tempfile
import time
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory() as folder:
        os.environ["MAD_HOME"] = folder
        for key in ("MAD_TEST_PORT","MAD_WITNESS","MAD_MODE"):
            os.environ.pop(key,None)
        from fastapi.testclient import TestClient
        from . import api, auth
        from .store import encode
        from ..domain import require
        base = "http://127.0.0.1:8765"
        with TestClient(api.app,base_url=base) as client:
            password = secrets.token_hex(24)
            auth.enroll(password)
            headers = {"origin":base,"x-mad-local":"draft-or-simulation"}

            def post(name,**body):
                headers["x-command"] = secrets.token_hex(16)
                response = client.post(api.BASE+"/"+name,json=body,headers=headers)
                response.raise_for_status()
                return response.json()

            headers["x-csrf"] = post("login",password=password)["csrf"]
            review = api.session.TERMS.fingerprint
            post("confirm",review=review,reserve="10",cadence=5)
            post("authorize",review=review)
            deadline = time.monotonic()+35
            while time.monotonic()<deadline:
                result = client.get(api.BASE+"/catalog").json()["unified"]
                if result["state"]==api.session.HALT:
                    break
                time.sleep(.25)
            require(result["state"]==api.session.HALT,"stop unconfirmed")
            post("logout")
        api.session.recover(Path(folder))
        restored = api.session.snapshot(Path(folder))
        require(restored["digest"]==result["digest"],"restart mismatch")
        print(encode(dict(sha256=result["digest"],state=result["state"],
                          report={k:v for k,v in result["report"].items() if k!="display"})))


if __name__=="__main__":
    main()
