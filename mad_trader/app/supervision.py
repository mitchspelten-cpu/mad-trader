"""One-way offline sessions. A crash between journal and witness commits quarantines both."""
import fcntl
import json
import sqlite3
import os
from contextlib import contextmanager, closing
from datetime import datetime, UTC
from pathlib import Path

from ..accounting.model import encode, sha
from ..domain import require
from ..market.calendar import SyntheticCalendar

ACTIVE = {"Monitoring","Market closed","Researching","Running"}
STOP = "Emergency stop requested"
HALT = "Emergency stopped"
CHECK = "Reconciliation required"
TRANSITIONS = {
    "Unconfigured":{"Ready"}, "Ready":{"Monitoring",STOP,"Canceled"}, "Canceled":set(),
    **{s:ACTIVE|{"Paused","Degraded","Failed",STOP,CHECK} for s in ACTIVE},
    "Paused":{STOP,CHECK}, "Degraded":{STOP,CHECK}, "Failed":{STOP,CHECK},
    STOP:{HALT,"Stop unconfirmed"}, "Stop unconfirmed":{STOP,CHECK},
    CHECK:{STOP}, HALT:set(),
}
TASKS = {"surveillance":1,"evaluation":1,"portfolio":1,"research":5,
         "allocation":2,"dividends":3,"learning":10,"health":1}


class Schedule:
    def __init__(self,cadence=None,limit=120):
        self.every = TASKS | (cadence or {})
        require(self.every.keys()==TASKS.keys() and all(type(v) is int and 1<=v<=1440
                for v in self.every.values()) and type(limit) is int and 1<=limit<=1440,"budget")
        self.limit,self.last,self.count = limit,None,0

    def due(self,clock,available=True):
        at = clock.now
        require(not self.last or at>=self.last,"clock regression")
        if at==self.last:
            return []
        require(self.count<self.limit,"session exhausted")
        self.last = at
        self.count += 1
        if not available or SyntheticCalendar().status(at)!="open":
            return ["health"]
        return [task for task,n in self.every.items() if (self.count-1)%n==0]


@contextmanager
def exclusive(root):
    with (Path(root)/"execution.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


class Control:
    def __init__(self,root):
        self.root = Path(root)
        self.path = self.root/"control.sqlite"
        self.witness = self.root/"control.tip"
        if os.environ.get("MAD_WITNESS") and self.root==Path(os.environ["MAD_HOME"]).resolve():
            self.witness = Path(os.environ["MAD_WITNESS"])/"control.tip"
            require(self.witness.is_absolute() and not self.witness.resolve().is_relative_to(self.root),
                    "independent witness required")

    def initialize(self,config=None):
        require(not self.path.exists() and not self.witness.exists(),"existing session")
        with closing(sqlite3.connect(self.path)) as c,c:
            c.execute("CREATE TABLE history(body TEXT,tip TEXT)")
        self.append("Ready",config or {"release":"010"},initial=True)

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)) as c,c:
            c.execute("BEGIN IMMEDIATE")
            yield c

    def verify(self,c):
        rows = []
        tip = ""
        for body,stored in c.execute("SELECT * FROM history ORDER BY rowid"):
            tip = sha(tip+body)
            require(tip==stored,"corrupt checkpoint")
            rows.append(json.loads(body))
        require(rows and self.witness.read_text()==tip,"restore quarantine")
        return rows,tip

    def read(self):
        with self.transaction() as c:
            return self.verify(c)[0]

    def append(self,state,evidence,initial=False):
        with self.transaction() as c:
            if initial:
                require(not c.execute("SELECT 1 FROM history").fetchone(),"already initialized")
                previous,tip = "Unconfigured",""
            else:
                rows,tip = self.verify(c)
                previous = rows[-1]["state"]
            require(state in TRANSITIONS[previous] and evidence,"invalid transition")
            body = encode(dict(state=state,at=datetime.now(UTC),evidence=evidence))
            tip = sha(tip+body)
            c.execute("INSERT INTO history VALUES(?,?)",(body,tip))
            # Advance independent witness first. An incomplete transaction blocks readmission.
            with self.witness.open("w") as out:
                out.write(tip)
                out.flush()
                os.fsync(out.fileno())

    def status(self):
        try:
            last = self.read()[-1]
            if last["state"] in ACTIVE|{STOP} and (datetime.now(UTC)-
                    datetime.fromisoformat(last["at"])).total_seconds()>30:
                return "Stop unconfirmed" if last["state"]==STOP else CHECK
            return last["state"]
        except (ValueError,OSError,sqlite3.Error,KeyError):
            return CHECK
