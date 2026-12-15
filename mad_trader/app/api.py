"""Loopback-only local application, no broker or order command surface."""
import json
import fcntl
from contextlib import asynccontextmanager
from datetime import datetime, UTC
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import FastAPI, Request, Query, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from . import auth, session
from .research import ask, structured_request, Desk
from ..execution.scenario import clock

supervisor = session.Supervisor()
from .store import HOME, db, initialize, load, encode, now
from .jobs import Manager, request
from .views import Filters, Zone, Period, project, productivity

manager = Manager()
BASE = "/api/v1"


@asynccontextmanager
async def lifespan(app):
    import asyncio
    if (HOME/"QUARANTINE").exists():
        raise RuntimeError("Restore requires independent reconciliation")
    initialize()
    with (HOME/"operator.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manager.recover()
        session.recover(HOME)
        app.state.desk = Desk()
        async def supervise():
            while True:
                await asyncio.sleep(1)
                manager.reap()
                supervisor.reap(HOME)
        task = asyncio.create_task(supervise())
        try:
            yield
        finally:
            task.cancel()
            supervisor.reap(HOME,True)
            manager.close()


app = FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None)


def error(code):
    return JSONResponse({"error":"Local request rejected" if code<500 else "Local data unavailable"},code)


@app.middleware("http")
async def boundary(r:Request, call_next):
    h = r.headers
    host = h.get("host")
    if len(h.getlist("host")) != 1 or host not in auth.HOSTS or len(h.getlist("origin"))>1 or h.get("origin",( "https://" if auth.TLS else "http://")+host)!=("https://" if auth.TLS else "http://")+host:
        return error(403)
    if h.get("sec-fetch-site","none") not in ("same-origin","none"):
        return error(403)
    if r.method=="POST" and r.url.query:
        return error(400)
    if len(r.url.query)>2048:
        return error(413)
    if r.method != "GET":
        if r.method!="POST" or h.get("x-mad-local")!="draft-or-simulation" or not h.get("origin"):
            return error(403)
        if h.get("content-type")!="application/json" or "transfer-encoding" in h:
            return error(415)
        if len(h.get("content-length",""))>5 or not h.get("content-length","").isdigit() or int(h["content-length"])>8192:
            return error(413)
    try:
        action = r.url.path.removeprefix(BASE+"/")
        command = r.method=="POST" and action!="login"
        if command:
            status = auth.admit(r,action,await r.body())
            if status:
                return error(status)
        elif r.method=="GET" and r.url.path.startswith(BASE) and action!="session" and not auth.session(r):
            return error(401)
        response = await call_next(r)
        if command:
            with db() as c:
                body = json.loads(await r.body()) if response.status_code<400 else {}
                ref = body.get("id") or body.get("review") or body.get("kind") if isinstance(body,dict) else None
                c.execute("UPDATE commands SET target=target||?, outcome=? WHERE id=?",
                          ("/"+str(ref) if ref else "",str(response.status_code),r.headers["x-command"]))
    except Exception:
        return error(500)
    response.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",
        "Content-Security-Policy":"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'"})
    return response


@app.exception_handler(RequestValidationError)
async def invalid(r,e):
    return error(422)


@app.exception_handler(ValueError)
async def unavailable(r,e):
    return error(409)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True,str_max_length=180)


class Login(Strict):
    password: Annotated[str, Field(max_length=128)]


@app.post(BASE+"/login")
def login(d:Login):
    pair = auth.login(d.password)
    if not pair:
        return error(401)
    response = JSONResponse({"csrf":pair[1]})
    response.set_cookie(auth.COOKIE,pair[0],httponly=True,secure=auth.TLS,samesite="strict",max_age=3600)
    return response


@app.get(BASE+"/session")
def current(r:Request):
    row = auth.session(r)
    with db() as c:
        return {"csrf":row[0] if row else None,"enrolled":bool(c.execute("SELECT 1 FROM owner").fetchone())}


@app.post(BASE+"/logout")
def logout(r:Request):
    with db() as c:
        c.execute("DELETE FROM sessions WHERE token=?",(auth.digest(r.cookies[auth.COOKIE]),))
    response = JSONResponse({})
    response.delete_cookie(auth.COOKIE,secure=auth.TLS,httponly=True,samesite="strict")
    return response


class Preferences(Strict):
    zone: Zone = "Europe/Amsterdam"
    period: Period = "All time"
    selected: str = ""
    density: Literal["Comfortable","Compact"] = "Comfortable"
    chart: Literal["Equity","Return"] = "Equity"
    rows: Literal[5,10,20] = 5


Amount = Annotated[str, Field(pattern=r"^(?:0|[1-9][0-9]{0,9})(?:\.[0-9]{1,8})?$")]
Id = Annotated[str, Field(pattern="^[a-f0-9]{32}$")]


class Draft(Strict):
    id: Id | None = None
    account: Literal["Offline demo"] = "Offline demo"
    currency: Literal["USD","EUR"]
    amount: Amount
    expires: str

    @model_validator(mode="after")
    def check(self):
        from fractions import Fraction
        expiry = datetime.fromisoformat(self.expires)
        if not expiry.tzinfo or expiry <= datetime.now(UTC) or Fraction(self.amount)<=0:
            raise ValueError("Check expiry and amount")
        return self


class Funding(Draft):
    purpose: Literal["Auto allocation","Long-term investment","Dividend investment","Executive Order","Retain cash"]
    reference: Id | None = None
    method: Literal["Unavailable"] = "Unavailable"


class Instruction(Draft):
    instrument: Annotated[str,Field(min_length=1,pattern=r"^[\w .-]{1,60}$")]
    target: Literal["Amount","Quantity"]
    budget: Amount
    funding: Literal["Available cash","Future deposit"]
    reference: str
    constraints: str
    horizon: Literal["Intraday","Swing","Position","Long-term","Dividend"]
    management: Literal["Fully managed by MAD","Owner-directed long-term holding","Monitor only","Sale requires confirmation"]

    @model_validator(mode="after")
    def terms(self):
        from fractions import Fraction
        if not self.instrument.strip() or not Fraction(self.budget) or (
                self.target=="Amount" and Fraction(self.amount)>Fraction(self.budget)):
            raise ValueError("Invalid terms")
        return self


class Research(Strict):
    id: Id | None = None
    message: Annotated[str,Field(min_length=1,max_length=1000)]


class Run(BaseModel):
    id:str
    kind:str
    state:str
    progress:int
    created:str
    requested:str|None
    receipt:str|None
    source:str|None
    digest:str|None


class PlannedPolicy(Strict):
    """Read-only shape for unconfigured capital preferences. No command accepts this."""
    base_currency:Literal["USD","EUR"]|None=None
    reserve:Amount|None=None
    sleeve_bps:dict[str,Annotated[int,Field(ge=0,le=10000)]]|None=None
    horizons:list[Literal["Intraday","Swing","Position","Long-term","Dividend"]]|None=None
    deploy_settled:bool|None=None
    earmarks:dict[Id,Amount]|None=None
    reinvest:bool|None=None
    broker:Literal["Disconnected"]="Disconnected"
    model:Literal["Unavailable"]="Unavailable"
    enabled_agents:list[Literal["conservative","balanced","aggressive","consensus"]]|None=None
    strategy_versions:list[Annotated[str,Field(pattern=r"^strategy\.[a-z0-9.]+$")]]|None=None
    cadence_minutes:Annotated[int,Field(ge=1,le=1440)]|None=None
    universe:list[Annotated[str,Field(pattern="^[A-Za-z0-9_.-]{1,48}$")]]|None=None
    notifications:Literal["Off","Local"]|None=None
    resource_budget:Amount|None=None
    operator_controls:Literal["Unavailable"]="Unavailable"

    @model_validator(mode="after")
    def allocation(self):
        if self.sleeve_bps and sum(self.sleeve_bps.values())>10000:
            raise ValueError("Overlapping capital")
        return self


class Catalog(BaseModel):
    unified:dict[str,JsonValue]
    planned:PlannedPolicy=PlannedPolicy()
    experiments:list[Run]
    drafts:list[dict[str,JsonValue]]
    preferences:Preferences
    capabilities:dict[str,str]


class Book(BaseModel):
    name:str
    equity:str|None
    start:str
    available:str
    reserved:str
    invested:str|None
    paid:str
    receivable:str
    realized:str
    unrealized:str|None
    fees:str
    net:str|None
    change:str|None
    exact:dict[str,str|None]


class Point(BaseModel):
    at:str
    values:dict[str,str|None]
    returns:dict[str,str|None]


class Snapshot(BaseModel):
    id:str
    digest:str
    kind:str
    at:str|None
    status:str
    receipt:str|None
    session:str
    baseline:str|None
    currency:Literal["USD"]="USD"
    books:list[Book]
    history:list[Point]
    groups:dict[str,list[dict[str,JsonValue]]]


class Metric(BaseModel):
    name:str
    value:str|None
    exact:str|None
    reason:str|None
    refs:list[tuple[str,int]]


class Analytics(BaseModel):
    metrics:list[Metric]
    options:dict[str,list[str]]
    reason:str|None=None
    start:str|None=None
    end:str|None=None
    dividends:list[int]=[]
    digest:str


@app.get(BASE+"/health")
def health()->dict[str,str]:
    with db() as c:
        c.execute("SELECT id FROM runs LIMIT 1")
    return {"api":"v1","environment":"offline","time":now()}


@app.get(BASE+"/catalog")
async def catalog()->Catalog:
    manager.reap()
    with db() as c:
        rows = c.execute("""SELECT id,kind,state,progress,created,requested,receipt,source,digest FROM runs
            ORDER BY state='running' DESC,state='recorded' DESC,created DESC LIMIT 100""")
        saved = c.execute("SELECT body FROM prefs").fetchone()
        return Catalog(unified=json.loads(encode(session.snapshot(HOME))),experiments=[dict(x) for x in rows], preferences=json.loads(saved[0]) if saved else Preferences(),
            drafts=[json.loads(r[0]) for r in c.execute("SELECT body FROM drafts ORDER BY rowid DESC LIMIT 100")],
            capabilities=dict(broker="Disconnected",payment="Unavailable",research="Synthetic structured reports",execution="Offline sessions only"))


@app.get(BASE+"/snapshot/{key}")
def snapshot(key:str)->Snapshot:
    row,raw = load(key)
    view = project(row["kind"],raw)
    if any(len(g)>500 for g in view["groups"].values()):
        raise ValueError("Not a bounded report")
    return Snapshot(id=key,digest=row["digest"],kind=row["kind"],**json.loads(encode(view)))


@app.get(BASE+"/events/{key}/{group}")
def events(key:str,group:str,offset:int=Query(0,ge=0),limit:int=Query(25,ge=1,le=100),
           portfolio:str=Query("",max_length=32))->list[dict[str,JsonValue]]:
    rows = snapshot(key).groups.get(group,[])
    return [r for r in rows if not portfolio or r.get("portfolio")==portfolio][offset:offset+limit]


@app.get(BASE+"/productivity/{key}")
def analytics(key:str,q:Annotated[Filters,Query()])->Analytics:
    row,raw = load(key)
    kind = row["kind"]
    result = productivity(kind,project(kind,raw),q)
    return Analytics(digest=row["digest"],**json.loads(encode(result)))


@app.post(BASE+"/preferences")
def preferences(p:Preferences)->Preferences:
    with db() as c:
        if p.selected and not c.execute("SELECT id FROM runs WHERE id=?",(p.selected,)).fetchone():
            raise ValueError("Unknown selection")
        c.execute("INSERT OR REPLACE INTO prefs VALUES(1,?)",(p.model_dump_json(),))
    return p


def persist(kind, draft):
    key = draft.id or uuid4().hex
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        existing = c.execute("SELECT body FROM drafts WHERE id=? AND kind=?",(key,kind)).fetchone()
        if draft.id and not existing:
            raise ValueError("Unknown draft")
        if kind=="funding" and draft.reference and not c.execute(
                "SELECT 1 FROM drafts WHERE id=? AND kind='instruction'",(draft.reference,)).fetchone():
            raise ValueError("Invalid order link")
        result = dict(draft.model_dump(),id=key,kind=kind,state="Draft",confirmation="Unconfirmed",
                      execution="Disabled",created=json.loads(existing[0])["created"] if existing else now(),
                      settlement=None,reconciliation="Unavailable")
        if kind=="research":
            result["analysis"]=ask(draft.message,clock(1).now,app.state.desk)
            result["proposal"]=structured_request(draft.message)
            result["job"]=key
        c.execute("INSERT OR REPLACE INTO drafts VALUES(?,?,?)",(key,kind,encode(result)))
        return json.loads(encode(result))


@app.post(BASE+"/funding")
def funding(d:Funding)->dict[str,JsonValue]:
    return persist("funding",d)


@app.post(BASE+"/instruction")
def instruction(d:Instruction)->dict[str,JsonValue]:
    return persist("instruction",d)


@app.post(BASE+"/research")
def research(d:Research)->dict[str,JsonValue]:
    return persist("research",d)


class Target(Strict):
    id:Id


@app.post(BASE+"/discard")
def discard(d:Target)->Target:
    with db() as c:
        c.execute("DELETE FROM drafts WHERE id=? OR json_extract(body,'$.reference')=? AND kind='funding'",(d.id,d.id))
    return d


class Start(Strict):
    kind:Literal["simulate","learn"]


@app.post(BASE+"/start")
async def start(d:Start)->Target:
    if session.snapshot(HOME)["state"] not in ("Unconfigured","Ready","Canceled"):
        raise ValueError("Isolated session required")
    return Target(id=manager.start(d.kind))


@app.post(BASE+"/stop")
async def stop(d:Target)->Run:
    request(d.id)
    for row in (await catalog()).experiments:
        if row.id==d.id:
            return row
    raise HTTPException(404)


class Review(Strict):
    review: Annotated[str, Field(pattern="^[a-f0-9]{64}$")]


class Confirmation(Review):
    reserve: Annotated[str,Field(pattern=r"^(?:[0-9]|[1-8][0-9])$")]
    cadence: Annotated[int,Field(ge=1,le=8)]
    requests: Annotated[int,Field(ge=1,le=24)] = 24


@app.post(BASE+"/confirm")
async def confirm(d:Confirmation):
    if d.review!=session.TERMS.fingerprint or session.snapshot(HOME)["state"]!="Unconfigured":
        raise ValueError("Invalid terms")
    session.Control(HOME).initialize(d.model_dump())
    return {"state":"Ready"}


@app.post(BASE+"/cancel")
async def cancel(d:Review):
    if d.review!=session.TERMS.fingerprint:
        raise ValueError("Invalid terms")
    session.Control(HOME).append("Canceled",{"actor":"owner","review":d.review})
    return {"state":"Canceled"}


@app.post(BASE+"/authorize")
async def authorize(d:Review):
    with db() as c:
        if c.execute("SELECT 1 FROM runs WHERE state IN ('running','interrupted','failed')").fetchone():
            raise ValueError("Reconcile runs first")
    supervisor.start(HOME,d.review)
    return {"state":"Monitoring"}


@app.post(BASE+"/interrupt")
async def interrupt(d:Strict):
    return session.stop(HOME)


@app.post(BASE+"/quarantine")
async def quarantine(d:Strict):
    if supervisor.child:
        raise ValueError("Worker present")
    return session.quarantine(HOME)


@app.post(BASE+"/reconcile")
async def reconcile(d:Target):
    if manager.worker or supervisor.child:
        raise ValueError("Worker present")
    with db() as c:
        row=c.execute("SELECT kind,state FROM runs WHERE id=?",(d.id,)).fetchone()
        if not row or row["state"] not in ("interrupted","failed"):
            raise ValueError("No interruption")
        receipt=None
        if row["kind"]=="simulate":
            from .jobs import verify_stop, Execution, RiskController, Ledger, market
            from ..replay import SimulationClock, timestamp
            risk=RiskController(Ledger(HOME/(d.id+".sqlite")),d.id,market())
            at=SimulationClock(timestamp(risk.audit()["events"][-1]["at"]))
            risk.halt(at)
            receipt=verify_stop(Execution(risk),at)
        c.execute("UPDATE runs SET state='quarantined',receipt=? WHERE id=?",(receipt,d.id))
    return {"state":"quarantined","receipt":receipt}


app.mount("/",StaticFiles(directory=HOME/"web/dist",html=True,check_dir=False))
