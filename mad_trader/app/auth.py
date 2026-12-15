"""One local owner. Enrollment requires filesystem and terminal access."""
import getpass
import hashlib
import hmac
import os
import re
import secrets
import time
import threading
from uuid import uuid4

from .store import db, initialize, now

TLS = os.environ.get("MAD_MODE", "local") == "gateway"
if os.environ.get("MAD_MODE","local") not in {"local","gateway"}:
    raise RuntimeError("Unknown security mode")
HOSTS = {"mad.home.arpa"} if TLS else {"localhost:8765","127.0.0.1:8765"}
if not TLS and os.environ.get("MAD_TEST_PORT")=="8766":
    HOSTS = {"127.0.0.1:8766"}
HASH_SLOT = threading.BoundedSemaphore(1)
COOKIE = "__Host-mad" if TLS else "mad"
RIGHTS = {"preferences":"display","research":"research","discard":"drafts",
          "instruction":"drafts","funding":"funding","start":"simulate","stop":"emergency",
          "cancel":"confirm","quarantine":"recovery","logout":"session","reconcile":"recovery","configure":"configuration",
          "confirm":"confirm","authorize":"simulate","interrupt":"emergency"}
OWNER = frozenset({"read","display","research","drafts","funding","simulate","emergency",
                   "recovery","session","configuration","confirm"})  # No strategy promotion capability.


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=192*1024**2)


def enroll(password):
    if not 15 <= len(password) <= 128:
        raise ValueError("Use 15 to 128 characters")
    salt = secrets.token_bytes(32)
    with db() as c:
        c.execute("INSERT INTO owner VALUES(1,?,?)",(salt,derive(password,salt)))
        audit(c,uuid4().hex,"console","enroll","owner","created")


def audit(c,key,actor,target,evidence,outcome):
    c.execute("INSERT INTO commands VALUES(?,?,?,?,?,?,?)",
              (key,now(),actor,target,evidence,"deny" if actor=="anonymous" else "allow",outcome))


def login(password):
    key = uuid4().hex
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("DELETE FROM attempts WHERE at<=?",(time.time()-300,))
        owner = c.execute("SELECT salt,hash FROM owner").fetchone()
        if not owner or c.execute("SELECT count(*) FROM attempts").fetchone()[0]>=5:
            audit(c,key,"anonymous","login","","blocked")
            return
        c.execute("INSERT INTO attempts VALUES(?)",(time.time(),))
    with HASH_SLOT:
        valid = hmac.compare_digest(derive(password,owner[0]),owner[1])
    with db() as c:
        audit(c,key,"owner" if valid else "anonymous","login","","success" if valid else "invalid")
        if valid:
            c.execute("DELETE FROM attempts")
            token = secrets.token_urlsafe(32)
            csrf = secrets.token_urlsafe(32)
            c.execute("DELETE FROM sessions WHERE expires<=?",(time.time(),))
            c.execute("INSERT INTO sessions VALUES(?,?,?)",(digest(token),csrf,time.time()+3600))
            return token,csrf


def session(request):
    with db() as c:
        return c.execute("SELECT csrf FROM sessions WHERE token=? AND expires>?",
                         (digest(request.cookies.get(COOKIE,"")),time.time())).fetchone()


def admit(request, action, body):
    row = session(request)
    valid = row and hmac.compare_digest(row[0].encode(),request.headers.get("x-csrf","").encode())
    key = request.headers.get("x-command","")
    allowed = valid and RIGHTS.get(action) in OWNER and re.fullmatch("[a-f0-9]{32}",key)
    with db() as c:
        if not allowed:
            audit(c,uuid4().hex,"anonymous",action if action in RIGHTS else "unknown","","rejected")
            return 403 if row else 401
        if not c.execute("INSERT OR IGNORE INTO commands VALUES(?,?,?,?,?,?,?)",
                         (key,now(),"owner",action,hashlib.sha256(body).hexdigest(),"allow","pending")).rowcount:
            return 409


if __name__ == "__main__":
    initialize()
    import sys
    if not sys.stdin.isatty():
        raise SystemExit("Use a private terminal")
    password = getpass.getpass("Enroll local owner (15 to 128 characters): ")
    if password != getpass.getpass("Confirm password: "):
        raise SystemExit("Passwords differ")
    enroll(password)
