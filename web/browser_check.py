"""Run only with an isolated, newly recorded catalog on the test port."""
import os
import secrets
import subprocess
from mad_trader.app import auth,store

if __name__=="__main__":
    if os.environ.get("MAD_TEST_PORT")!="8766" or not (store.HOME/"browser-test-only").is_file():
        raise SystemExit("Use a disposable MAD_HOME with a browser-test-only marker on port 8766")
    password = secrets.token_hex(24)
    auth.enroll(password)
    subprocess.run(["npm","run","browser"],cwd=store.HOME/"web",check=True,
                   env={**os.environ,"MAD_BROWSER_FIXTURE":password})
