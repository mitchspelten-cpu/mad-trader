"""One bounded offline session per private workspace. Never resumed on startup."""
import json
import time
import multiprocessing
from dataclasses import asdict
from datetime import timedelta
from fractions import Fraction as F

from .capital import Account, Flow, Limits
from .instructions import Dividend, Intent, Terms
from .jobs import verify_stop
from .research import ask, Config, Desk, CompatibleMock
from .supervision import Control, Schedule, exclusive, STOP, HALT, CHECK, ACTIVE
from ..accounting.model import encode, sha, display
from ..domain import require
from ..replay import timestamp
from ..execution.runner import (Execution, RiskController, Ledger, Model, Scope, Proposal,
                                Portfolio, SimulationClock, OPEN, market, clock, report)

BOOK = Portfolio.BALANCED
KEY = "unified.010"
TERMS = Terms("owner.1","PINE","XNYS","USD","0.2","10.1","0.01","9.5","20",
              "transfer.1",clock(7).now)


def opening(limits):
    account = Account(limits)
    order = Intent(TERMS)
    early = OPEN-timedelta(days=1)
    account.post(Flow("opening","deposit","75",early,early,"statement","opening"),early)
    order.confirm("owner",TERMS.fingerprint,early)
    pending = Flow("promise","pending","20",early,None,"notice",TERMS.funding)
    account.post(pending,early)
    require(account.available==75 and account.pending==20,"pending deposit recognized")
    settled = Flow("matched","deposit","20",OPEN,OPEN,"receipt",TERMS.funding)
    require(order.match(account,[settled],OPEN) and not account.post(settled,OPEN),"duplicate")
    dividend = Dividend("income.1","BASK",early-timedelta(days=1),early,"6","1")
    dividend.receipt(account,Flow("paid","dividend","5",OPEN,OPEN,"statement",dividend.id),OPEN)
    require(account.settled==100 and account.available==75 and not account.pending,"cash mismatch")
    account.sealed = True
    return account,order,dividend


def controller(root):
    return RiskController(Ledger(root/"unified.sqlite"),KEY,market())


def unified(engine):
    return next(b for b in report(engine)["portfolios"] if b["portfolio"]==BOOK.value)


def attempt(engine,at,key,symbol,qty,limit,stop):
    proposal = Proposal(Scope(KEY,BOOK),key,key,symbol,"buy",qty,limit,"0.01",stop)
    result = engine.risk.evaluate(proposal,at)
    if result["status"]=="authorized":
        engine.submit(result["permit"],proposal,at)
    return result["status"]


def run(root,pace=0,make_clock=clock):
    with exclusive(root):
        control = Control(root)
        rows = control.read()
        require(rows[-1]["state"] in {"Monitoring",STOP} and len(rows)<=3,"admission lost")
        config = rows[0]["evidence"]
        require(config["review"]==TERMS.fingerprint,"review mismatch")
        account,order,dividend = opening(Limits(reserve=config["reserve"]))
        plan = Schedule({"research":config["cadence"]},8)
        risk = controller(root)
        provider = market()
        # The inherited risk registry requires four slots. Only BOOK is addressable here.
        risk._ledger.initialize(KEY,OPEN,{x.instrument_id:x.instrument for x in provider.discover(OPEN,OPEN)},
                                {p:display(account.settled) if p==BOOK else "0.01" for p in Portfolio})
        at = SimulationClock(OPEN)
        risk.start(at,execution=Model())
        engine = Execution(risk)
        trace,analysis,timeout = [],{},None
        desk = Desk(Config(requests=config.get("requests",24)))
        research = []
        try:
            for i in range(1,9):
                if pace:
                    time.sleep(pace)
                next_clock = make_clock(i)
                mark = provider.mark("S1",next_clock.now)
                tasks = plan.due(next_clock,mark.raw is not None)
                if "research" in tasks:
                    research.append(ask("invest PINE",next_clock.now,desk,str(mark.raw.bar.close.amount)))
                if control.status()==STOP:
                    break
                with control.transaction() as c:
                    events,_ = control.verify(c)
                    if events[-1]["state"]==STOP:
                        break
                    parent = multiprocessing.parent_process()
                    require((not parent or parent.is_alive()) and events[-1]["state"] in ACTIVE,
                            "stale worker")
                    require("evaluation" in tasks,"closed session")
                    at = next_clock
                    engine.tick(at)
                    outcome = "monitor"
                    if i==1:
                        analysis = research[0]
                        if analysis["consensus"]=="buy" and account.allocate("auto","balanced","S1","0.2","10.1","0.01"):
                            outcome = attempt(engine,at,"auto","S1","0.2","10.1","9.5")
                    if i==3 and dividend.reinvest(account,"original","BASK","0.2","8.1"):
                        outcome = attempt(engine,at,"reinvest.income.1","S2","0.2","8.1","7.5")
                    if i==5 and order.reserve(account,at.now):
                        outcome = attempt(engine,at,TERMS.id,"S1",TERMS.quantity,TERMS.limit,TERMS.stop)
                    if i==7:
                        outcome = attempt(engine,at,"unsafe.fixture","S1","20","10.1","9.5")
                        require(outcome=="vetoed","unsafe fixture admitted")
                    if i==8:
                        late = CompatibleMock({"choices":[{"message":{"content":"{}"}}],"elapsed_ms":500})
                        timeout = Desk(Config(provider="compatible-mock"),late).vote("Balanced",{},at.now)
                    if i in (2,4,6):
                        book = unified(engine)
                        for fill in book["fills"]:
                            if fill["side"]=="sell":
                                account.proceeds[fill["fill"]] = F(fill["price"])*F(fill["quantity"])-F(fill["fee"])
                        for key in list(account.holds):
                            actual = account.cash-book["cash"]
                            require(actual==sum((F(f["price"])*F(f["quantity"])+F(f["fee"])
                                    for f in book["fills"] if f["side"]=="buy"),F())-
                                    sum(x[2] for x in account.spent.values()),"unmatched cost")
                            account.finish(key,actual)
                            if key==TERMS.id and actual:
                                order.complete(account)
                    trace.append(dict(step=i,at=at.now,tasks=tasks,outcome=outcome,cash=account.cash))
                if control.status()==STOP:
                    break
                try:
                    control.append("Running",trace[-1])
                except ValueError:
                    if control.status()!=STOP:
                        raise
                    break
            if control.status()!=STOP:
                try:
                    control.append(CHECK,{"reason":"synthetic interruption","step":len(trace)})
                    risk.interrupt()
                    control.append(STOP,{"reason":"end of bounded session"})
                except ValueError:
                    if control.status()!=STOP:
                        raise
            receipt = verify_stop(engine,at)
            reopened = Execution(controller(root))
            book = unified(reopened)
            require(report(reopened)["receipt"]==receipt and not book["reserved"],"unverified halt")
            for key in list(account.holds):
                account.finish(key,account.cash-book["cash"])
            require(account.cash==book["cash"] and book["reconciled"],"ledger discrepancy")
            data = dict(currency="USD",opening=account.settled,cash=account.cash,available=account.available,
                        pending=account.pending,reserved=book["reserved"],equity=book["ending"],
                        earmarks=account.earmarks,sleeves=account.spent,proceeds=account.proceeds,positions=book["positions"],
                        basis={s:risk._ledger.reconstruct(Scope(KEY,BOOK)).basis(s) for s in ("S1","S2")},
                        session_return=(book["ending"]/account.settled-1 if book["ending"] is not None else None),
                        realized=book["realized"],unrealized=book["unrealized"],fees=book["fees"],
                        flows=[asdict(x) for x in account.flows.values()],dividend=dividend.income(account,at.now),
                        instruction=order.history,confirmation=order.confirmation,analysis=analysis,
                        research=research,provider_timeout=timeout,trace=trace,receipt=receipt,reconciliation=CHECK,
                        decisions=book["decisions"],fills=book["fills"],ledger=book["ledger"])
            control.append(HALT,{"report":data,"digest":sha(encode(data))})
            return data
        finally:
            risk.interrupt()


def snapshot(root):
    control = Control(root)
    base = dict(terms=asdict(TERMS),review=TERMS.fingerprint)
    if not control.path.exists() and not control.witness.exists() and not (root/"unified.sqlite").exists():
        return dict(base,state="Unconfigured")
    try:
        rows = control.read()
        last = rows[-1]
        state = control.status()
        result = dict(base,state=state,config=rows[0]["evidence"],heartbeat=last["at"])
        if state==HALT:
            if "quarantine" in last["evidence"]:
                proof = last["evidence"]["quarantine"]
                book = report(Execution(controller(root)))
                require(book["receipt"]==proof["receipt"] and book["audit_digest"]==proof["digest"],
                        "missing quarantine evidence")
                return dict(result,quarantine=proof)
            data = last["evidence"]["report"]
            require(sha(encode(data))==last["evidence"]["digest"],"changed report")
            engine = Execution(controller(root))
            book = unified(engine)
            require(book["ledger"]==data["ledger"] and report(engine)["receipt"]==data["receipt"]
                    and book["cash"]==F(data["cash"]),"restore mismatch")
            result.update(last["evidence"])
            def usd(amount):
                return display(F(amount),4)+" USD" if amount is not None else None
            data["display"] = dict(
                summary=dict(equity=usd(data["equity"]),cash=usd(data["cash"]),
                             available=usd(data["available"]),fills=len(data["fills"]),
                             risk_vetoes=sum(d["status"]=="vetoed" for d in data["decisions"])),
                capital=dict(settled=usd(data["cash"]),pending=usd(data["pending"]),
                             reserved=usd(data["reserved"]),earmarked=usd(sum(map(F,data["earmarks"].values()))),
                             available=usd(data["available"])),
                dividend={k:usd(v) for k,v in data["dividend"].items()},
                sleeves={v[0]:usd(v[2]) for v in data["sleeves"].values()})
        return json.loads(encode(result))
    except Exception:
        return dict(base,state=CHECK)


def stop(root):
    control = Control(root)
    if control.status() in ACTIVE|{CHECK,"Stop unconfirmed","Failed"}:
        control.append(STOP,{"actor":"owner"})
    return snapshot(root)


def quarantine(root):
    """Explicit post-crash closure. Never grants admission or clears a halt."""
    with exclusive(root):
        control = Control(root)
        state = control.read()[-1]["state"]
        require(state in {CHECK,STOP,"Stop unconfirmed"},"no interrupted session")
        if state!=STOP:
            control.append(STOP,{"actor":"owner","reason":"reconciliation"})
        require((root/"unified.sqlite").is_file(),"missing ledger")
        risk = controller(root)
        at = SimulationClock(timestamp(risk.audit()["events"][-1]["at"]))
        risk.halt(at)
        engine = Execution(risk)
        receipt = verify_stop(engine,at)
        audit = report(engine)
        require(not unified(engine)["reserved"] and receipt==audit["receipt"],"incomplete halt")
        proof = dict(receipt=receipt,digest=audit["audit_digest"],state=CHECK)
        control.append(HALT,{"quarantine":proof})
        return proof


def recover(root):
    control = Control(root)
    if control.path.exists():
        try:
            last = control.read()[-1]["state"]
            if last==STOP:
                control.append("Stop unconfirmed",{"reason":"worker missing"})
            elif last in ACTIVE:
                control.append(CHECK,{"reason":"service restarted"})
        except Exception:
            return  # Unverifiable storage remains quarantined by snapshot.


class Supervisor:
    child = None

    def start(self,root,review):
        import multiprocessing
        require(review==TERMS.fingerprint and snapshot(root)["state"]=="Ready","review required")
        Control(root).append("Monitoring",{"actor":"owner","review":review})
        self.child = multiprocessing.get_context("spawn").Process(target=run,args=(root,1))
        self.child.start()
        self.deadline = time.monotonic()+30

    def reap(self,root,closing=False):
        if not self.child:
            return
        if closing or time.monotonic()>self.deadline:
            try:
                stop(root)
            finally:
                self.child.join(3)
                if self.child.is_alive():
                    self.child.terminate()
                    self.child.join(2)
                if self.child.is_alive():
                    self.child.kill()
                    self.child.join(2)
        if not self.child.is_alive():
            self.child.join()
            self.child = None
            recover(root)
