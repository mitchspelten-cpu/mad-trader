"""One foreground simulation at a time. Only its admitted worker touches the ledger."""
from contextlib import nullcontext
import multiprocessing
import time
from uuid import uuid4

from .store import HOME, db, save, now
from .record import holdings
from .store import sha, encode
from tempfile import TemporaryDirectory
from pathlib import Path


class Cancellation:
    def __init__(self,key):
        self.key = key

    def is_set(self):
        return pending(self.key)

from ..execution.runner import (Execution, RiskController, Ledger, Model, Scope, Proposal,
                                Portfolio, SimulationClock, SCRIPT, OPEN, market, clock, report)


def update(key, state, progress):
    with db() as c:
        c.execute("UPDATE runs SET state=?,progress=? WHERE id=?", (state,progress,key))


def pending(key):
    with db() as c:
        parent = multiprocessing.parent_process()
        return (parent is not None and not parent.is_alive()) or bool(c.execute("SELECT requested FROM runs WHERE id=?", (key,)).fetchone()[0])


def verify_stop(engine, at):
    receipt = engine.halt(at)
    audit = engine.risk.audit()
    last = audit["events"][-1]
    if (audit["halted"] and last["status"] == "halted" and last["receipt"]
            and last["receipt"] == receipt.get("receipt")):
        return last["receipt"]
    raise ValueError("Stop unconfirmed")


def simulate(path, key, paced=True):
    data = market()
    ledger = Ledger(path)
    ledger.initialize(key,OPEN,{l.instrument_id:l.instrument for l in data.discover(OPEN,OPEN)})
    risk = RiskController(ledger,key,data)
    risk.start(SimulationClock(OPEN),execution=Model())
    engine = Execution(risk)
    at = SimulationClock(OPEN)
    try:
        for i in range(1,11):
            if paced:
                update(key,"running", (i-1)*10)
                until = time.monotonic()+1.5
                while time.monotonic()<until and not pending(key):
                    time.sleep(.08)
                if pending(key):
                    break
            # Linearize a complete synthetic tick against a durable stop request.
            with db() if paced else nullcontext() as gate:
                if paced:
                    gate.execute("BEGIN IMMEDIATE")
                    if pending(key):
                        break
                at = clock(i)
                engine.tick(at)
                for p in Portfolio:
                    for ref,*terms in SCRIPT.get(i,[]):
                        if paced and pending(key):
                            break
                        proposal = Proposal(Scope(key,p),ref,ref,*terms)
                        result = risk.evaluate(proposal,at)
                        if result["status"] == "authorized" and not (paced and pending(key)):
                            engine.submit(result["permit"],proposal,at)
        # The approved script always finishes with an independent, durable halt.
        receipt = verify_stop(engine,at)
        result = report(engine)
        result.update(holdings=holdings(ledger,key,data,at.now), timeline=risk.audit()["events"])
        if result["receipt"] != receipt:
            raise ValueError("Receipt mismatch")
        return result
    finally:
        risk.interrupt()


def work(key, kind):
    try:
        if kind == "learn":
            update(key,"running",10)
            from ..learning.lab import example
            with TemporaryDirectory() as folder:
                data = example(Path(folder),Cancellation(key))
                digest = sha(encode(data))
            if pending(key):
                update(key,"canceled",0)
            else:
                save(key,kind,data,digest,"completed")
        else:
            data = simulate(HOME / (key+".sqlite"),key)
            save(key,kind,data,data["audit_digest"],"halted",data["receipt"])
    except InterruptedError:
        update(key,"canceled",0)
    except Exception:
        update(key,"failed",0)


def request(key):
    with db() as c:
        c.execute("UPDATE runs SET requested=coalesce(requested,?) WHERE id=? AND state='running'",
                  (now(),key))


class Manager:
    worker = None
    key = None

    def recover(self):
        with db() as c:
            c.execute("UPDATE runs SET state='interrupted' WHERE state='running'")

    def reap(self):
        if self.worker and self.worker.is_alive():
            elapsed = time.monotonic()-self.started
            if elapsed>180:
                request(self.key)
            if elapsed>190:
                self.worker.terminate()
            if elapsed>195:
                self.worker.kill()
        if self.worker and not self.worker.is_alive():
            self.worker.join()
            self.worker = None
            self.recover()

    def start(self,kind):
        self.reap()
        if self.worker:
            raise ValueError("Already running")
        self.key = key = uuid4().hex
        with db() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM runs WHERE state IN ('running','interrupted','failed')").fetchone():
                raise ValueError("Reconciliation required")
            c.execute("INSERT INTO runs(id,kind,state,progress,created) VALUES(?,?,'running',0,?)",
                      (key,kind,now()))
        self.worker = multiprocessing.get_context("spawn").Process(target=work,args=(key,kind))
        self.started = time.monotonic()
        self.worker.start()
        return key

    def close(self):
        if self.worker:
            request(self.key)
            self.worker.join(5)
            if self.worker.is_alive():
                self.worker.terminate()
                self.worker.join(2)
            if self.worker.is_alive():
                self.worker.kill()
                self.worker.join(2)
            self.reap()
