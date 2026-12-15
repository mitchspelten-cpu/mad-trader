"""Exact, read-only projections of bounded demonstrations."""
from calendar import monthrange
from datetime import datetime, date, time, timedelta, UTC
from fractions import Fraction as F
from zoneinfo import ZoneInfo
from typing import Literal
from pydantic import BaseModel, ConfigDict

from ..accounting.model import display
from ..market.calendar import SyntheticCalendar

Zone = Literal["Europe/Amsterdam","UTC","America/New_York","Europe/London","Asia/Tokyo"]
Period = Literal["Today","Yesterday","Last 7 days","Current calendar week","Last 30 days",
                 "Current calendar month","Current calendar year","Last 12 months","All time","Custom"]


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=60)
    period: Period = "All time"
    zone: Zone = "Europe/Amsterdam"
    anchor: Literal["Calendar","Simulation"] = "Calendar"
    start: date | None = None
    end: date | None = None
    portfolio: str = ""
    agent: str = ""
    strategy: str = ""
    instrument: str = ""
    asset: str = ""
    horizon: str = ""
    origin: str = ""
    environment: str = ""


DIMENSIONS = list(Filters.model_fields)[5:]


def bounds(q, at, now=None):
    zone = ZoneInfo(q.zone)
    if q.period == "All time":
        return None,None
    current = (datetime.fromisoformat(at) if q.anchor == "Simulation" else now or datetime.now(UTC))
    today = current.astimezone(zone).date()
    lo, hi = today, today+timedelta(days=1)
    if q.period == "Yesterday":
        lo,hi = today-timedelta(days=1), today
    if q.period in ("Last 7 days","Last 30 days"):
        lo = hi-timedelta(days=int(q.period.split()[1]))
    if q.period == "Current calendar week":
        lo -= timedelta(days=today.weekday())
    if q.period == "Current calendar month":
        lo = today.replace(day=1)
    if q.period == "Current calendar year":
        lo = date(today.year,1,1)
    if q.period == "Last 12 months":
        lo = hi.replace(year=hi.year-1,day=min(hi.day,monthrange(hi.year-1,hi.month)[1]))
    if q.period == "Custom":
        lo,hi = q.start,q.end
        if not lo or not hi or hi <= lo:
            raise ValueError("Invalid range")
    return tuple(datetime.combine(d,time(),zone).astimezone(UTC) for d in (lo,hi))


def unique(rows,key):
    result = {}
    for row in rows:
        k = row[key]
        if result.setdefault(k,row) != row:
            raise ValueError("Conflicting event identity")
    return list(result.values())


def elapsed(a,b):
    return F((datetime.fromisoformat(b)-datetime.fromisoformat(a))//timedelta(microseconds=1),1000000)


def money(v):
    if v is None:
        return None
    if 0 < abs(v) < F(1,200):
        return ("+" if v>0 else "-")+"<0.01"
    return display(v)


def series(book):
    return {h["at"]:h.get("metrics",h).get("equity") for h in book["history"]}


def project(kind,raw):
    data = raw.get("summary",raw)
    groups = {}
    def add(group,**row):
        groups.setdefault(group,[]).append(row)

    books = data.get("portfolios",[])
    history = {p["portfolio"]:series(p) for p in books}
    times = sorted(set().union(*(s.keys() for s in history.values())))
    totals = {}
    names = list(history)
    at = data.get("at") or (times[-1] if times else None)
    if kind == "agents":
        for first,debate in zip(raw["individual"]["first"],raw["individual"]["rounds"],strict=True):
            add("Debate",at=debate["at"],outcome=debate["poll"]["majority"],first=first,**{"round":debate})
            e = first["evidence"]
            add("Market",at=first["at"],instrument=e["instrument"],regime=e["regime"],price=e["raw"],evidence=e)
            for name,d in debate["final"].items():
                add("Decisions",**{**d,"instrument":e["instrument"],"at":debate["at"],"portfolio":name,"latency":first["latency"].get(name)})
        add("Comparison",individual=raw["individual"]["comparison"],matched=raw["matched_policy"]["comparison"],
            replay=raw["replay"],provider=raw["individual"]["provider"])
    elif kind == "risk":
        for name,case in raw["cases"].items():
            add("Cases",case=name,details=case)
    elif kind == "learn":
        for fold in raw["folds"]:
            for pair in fold["outcome"]["report"]["pairs"]:
                pair["percent"] = {k:display(100*F(pair[k]),6)+"%" for k in ("baseline_net","candidate_net","passive") if pair.get(k) is not None}
            add("Folds",**fold)
        for k,v in raw["registry"]["evaluations"].items():
            add("Evaluations",id=k,**v)
        for k,v in raw["registry"].items():
            if k != "evaluations":
                add("Registry",item=k,details=v)
        for k,v in raw["stress"].items():
            add("Stress",scenario=k,details=v)
        add("Readiness",eligible=False,reason="Diagnostics not independently validated. Blind custody unavailable.")
        fixture = raw["acceptance_fixture"]
        add("Fixture",label=fixture["label"],activated=fixture["activated"],
            rolled_back=fixture["rolled_back"],outcome=fixture["fold"]["outcome"])
    elif "lines" in raw:
        for line in raw["lines"]:
            if line:
                add("Market",record=line)

    for p in books:
        name = p["portfolio"]
        def post(group, **values):
            add(group,**{**values,"portfolio":name})
        if kind == "portfolio":
            end = p["history"][-1]
            vals = dict(start=p["initial"],equity=end["equity"],available=p["available"],
                        reserved=F(p["settled"])-F(p["available"]),invested=end["invested"],
                        paid=p["dividends_paid"],receivable=end["receivable"])
            for d in p["income"]:
                post("Dividends",**d,at=d["paid_at"] or d["effective"],amount=F(d["eligible"])*F(d["rate"]))
            for event in p["journal"]:
                post("Journal",**event)
        else:
            vals = dict(start=p["starting"],equity=p["ending"],available=F(p["cash"])-F(p["reserved"]),
                        reserved=p["reserved"],invested=p["gross"],paid=p["paid"],receivable=p["receivable"])
        vals.update(realized=p["realized"],unrealized=p["unrealized"],fees=p["fees"])
        totals[name] = {k:F(v) if v is not None else None for k,v in vals.items()}
        for position in data.get("holdings",{}).get(name,[]):
            v = position["market_value"]
            post("Positions",**position,weight=money(100*F(v)/F(vals["equity"])) if v and vals["equity"] else None)
        for h in p["history"]:
            m = h.get("metrics",{})
            post("Samples",**h,readout={k:money(F(m[k])*scale) if m.get(k) is not None else None
                                         for k,scale in (("loss_used",1),("remaining_daily",1),("exposure",100))})
        for d in p.get("decisions",[]):
            post("Risk",**d)
        orders = unique(p.get("orders",[]),"id")
        for o in orders:
            trail = [t for t in data["timeline"] if t["status"]=="order" and t["order"]["id"]==o["id"]]
            post("Orders",**o,at=next((x["at"] for x in trail if x["order"]["state"]=="submitted"),None),trail=trail,
                 ended=trail[-1]["at"] if trail else None)
        pending = {}
        trades = iter(p.get("trades",[]))
        for f in unique(p.get("fills",[]),"fill"):
            o = next(o for o in orders if o["id"]==f["order_id"])
            trail = [t["order"] for t in data["timeline"] if t["status"]=="order"
                     and t["order"]["id"]==o["id"] and f["fill"] in t["order"].get("fills",[])]
            entry = next((t["at"] for t in data["timeline"] if t["status"]=="order" and t["order"]["id"]==o["id"] and t["order"]["state"]=="submitted"),None)
            post("Fills",**f,partial=bool(trail and F(trail[0]["remaining"])),
                 latency=elapsed(entry,f["at"]) if entry else None)
            legs = pending.setdefault(f["instrument"],[])
            legs.append(f)
            if not F(f["position"]):
                trade = next(trades)
                if trade["end"] != f["at"] or trade["instrument"] != f["instrument"]:
                    raise ValueError("Closure mismatch")
                post("Closed trades",**trade,at=f["at"],entry=legs[0]["at"],
                     duration=elapsed(legs[0]["at"],f["at"]),legs=legs,protective=f["protective"])
                pending.pop(f["instrument"])
    points = []
    summaries = []
    if totals:
        totals["Combined"] = {k:sum(v[k] for v in totals.values()) if all(v[k] is not None for v in totals.values())
                              else None for k in next(iter(totals.values()))}
        for name,v in totals.items():
            net = v["equity"]-v["start"] if v["equity"] is not None else None
            v.update(net=net, change=100*net/v["start"] if net is not None and v["start"] else None)
            summaries.append(dict(name=name,**{k:money(x) for k,x in v.items()},exact=v))
        for t in times:
            values = {n:F(h[t]) if h.get(t) is not None else None for n,h in history.items()}
            values["Combined"] = sum(values.values()) if None not in values.values() else None
            points.append(dict(at=t,values=values,returns={k:(v/totals[k]["start"]-1)*100
                               if v is not None and totals[k]["start"] else None for k,v in values.items()}))
    session = SyntheticCalendar().status(datetime.fromisoformat(at)) if at else "unknown"
    return dict(at=at,session=session,books=summaries,history=points,groups=groups,
                status=data.get("status","halted" if data.get("halted") else "historical"),
                receipt=data.get("receipt") or raw.get("cases",{}).get("stop",{}).get("receipt"),baseline=raw.get("retained"))
def productivity(kind, view, q):
    groups = view["groups"]
    if not view["at"] or not view["history"]:
        return dict(metrics=[], options={}, reason="No time-indexed portfolio events in this report.")
    lo, hi = bounds(q,view["at"])
    def inside(t):
        return bool(t and (lo is None or lo <= datetime.fromisoformat(t) < hi))

    options = {k:set() for k in DIMENSIONS}
    def select(group, stamp="at"):
        chosen = []
        for idx,r in enumerate(groups.get(group,[])):
            symbol = r.get("instrument") or r.get("proposal",{}).get("instrument","")
            strategy = {"agents":"strategy.1","simulate":"Script","portfolio":"Accounting"}[kind]
            tags = dict(portfolio=r["portfolio"],agent=r["portfolio"] if kind=="agents" else "",
                        instrument=symbol,asset={"S1":"Stock","S2":"ETF"}.get(symbol,""),
                        environment="Offline simulation",strategy=strategy,
                        horizon="Intraday" if kind!="portfolio" else "",
                        origin="Protective" if r.get("protective") else strategy)
            for k,v in tags.items():
                if v:
                    options[k].add(v)
            if inside(r.get(stamp)) and all(not getattr(q,k) or getattr(q,k)==v for k,v in tags.items()):
                chosen.append(dict(r,ref=[group,idx]))
        return chosen
    decisions = unique(select("Decisions"),"decision_id")
    orders = unique(select("Orders"),"id")
    terminal = select("Orders","ended")
    fills = unique(select("Fills"),"fill")
    closed = select("Closed trades")
    risk = select("Risk")
    dividends = [d for d in select("Dividends","paid_at") if d.get("paid") is True]
    execution = kind in ("agents","simulate")
    metrics = []

    def metric(name, rows, value="count", supported=True, unit="", why="Source events unavailable"):
        if value == "count":
            value = len(rows)
        valid = supported and value is not None
        metrics.append(dict(name=name,value=(str(value) if not unit else money(value)+unit) if valid else None,
                            exact=str(value) if valid else None, reason=None if valid else why,
                            refs=[r["ref"] for r in rows] if valid else []))

    opportunities = {(d["at"],d["instrument"]) for d in decisions}
    metric("Opportunities analyzed",decisions,len(opportunities),kind=="agents")
    for name,action in (("Decisions",None),("Buy","BUY"),
                        ("Sell / reduce","REDUCE_ONLY"),("Hold","HOLD"),("Abstentions","ABSTAIN")):
        metric(name,[r for r in decisions if not action or r["action"]==action],supported=kind=="agents")
    metric("Consensus outcomes",[d for d in decisions if d["portfolio"]=="consensus"],supported=kind=="agents")
    metric("Individual assessments",[d for d in decisions if d["portfolio"]!="consensus"],supported=kind=="agents")
    metric("Risk vetoes",[r for r in risk if r["status"]=="vetoed"],supported=execution)
    metric("Orders submitted",orders,supported=execution)
    executed = {r["order_id"]:r for r in fills}
    metric("Orders executed",list(executed.values()),supported=execution)
    for state in ("canceled","expired"):
        metric("Orders "+state,[o for o in terminal if o["state"]==state],supported=execution)
    metric("Partial fills",[f for f in fills if f["partial"]],supported=execution)
    metric("Total fills",fills,supported=execution)
    metric("Closed trades",closed,supported=execution)
    wins = [r for r in closed if F(r["pnl"])>0]
    metric("Profitable",wins,supported=execution)
    metric("Losing",[r for r in closed if F(r["pnl"])<0],supported=execution)
    metric("Break-even",[r for r in closed if not F(r["pnl"])],supported=execution)
    metric("Win rate",closed,F(len(wins)*100,len(closed)) if closed else None,execution,"%", "No closed trades")
    for title,items,key in (("Average holding",closed,"duration"),("Decision latency",decisions,"latency"),
                            ("Execution latency",fills,"latency")):
        available = [r for r in items if r.get(key) is not None]
        metric(title,available,sum((F(r[key]) for r in available),F())/len(available) if available and len(available)==len(items) else None,
               execution," s","No matching timed observations")
    volume = sum((F(f["quantity"])*F(f["price"]) for f in fills),F())
    for name,amount in (("Volume",volume),("Transaction costs",sum(F(f["fee"]) for f in fills))):
        metric(name,fills,amount,execution," USD")
    books = [b for b in view["books"] if b["name"]!="Combined" and
             all(not k or b["name"]==k for k in [q.agent,q.portfolio])]
    base = sum(F(b["exact"]["start"]) for b in books)
    whole = bool(books and not any([q.origin,q.instrument,q.asset]) and inside(view["at"]) and
                 inside(view["history"][0]["at"]) and (not q.strategy or q.strategy in options["strategy"])
                 and (not q.agent or kind=="agents") and (not q.horizon or q.horizon in options["horizon"])
                 and (not q.environment or q.environment=="Offline simulation"))
    metric("Turnover",fills,100*volume/base if base and whole else None,execution,"%","Requires opening capital for complete books")
    evidence = select("Samples") if whole else []
    for title,k in (("Realized P&L","realized"),("Unrealized at end","unrealized"),("Net P&L","net"),
                    ("Cash allocated at end","invested")):
        if title=="Realized P&L" and execution:
            metric(title,fills,sum(F(f["realized"]) for f in fills),True," USD")
        else:
            amount = sum(F(b["exact"][k]) for b in books) if whole and all(b["exact"][k] is not None for b in books) else None
            metric(title,evidence,amount,whole," USD","Needs complete book valuations across the run")
    entitlements = select("Dividends","effective")
    metric("Entitlements",entitlements,sum(r["amount"] for r in entitlements),kind=="portfolio"," USD")
    metric("Receivable at end",entitlements,sum(F(b["exact"]["receivable"]) for b in books),whole and kind=="portfolio"," USD")
    metric("Dividend income",dividends,sum(r["amount"] for r in dividends),kind=="portfolio"," USD")
    if any(getattr(q,k) and getattr(q,k) not in options[k] for k in options):
        for m in metrics:
            m.update(value=None,exact=None,refs=[],reason="Unsupported filter for this recording")
    return dict(metrics=metrics, options={k:sorted(v) for k,v in options.items()},start=lo,end=hi,
                dividends=[r["ref"][1] for r in select("Dividends")])
