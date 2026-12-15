"""Finite research vocabulary. No raw document, browser text or tool reaches inference."""
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction as F
from typing import Protocol

from .instructions import LISTINGS
from ..accounting.model import encode, sha, number, identifier
from ..domain import require

KINDS = {"price","technical","action","identity","statement","fundamental","news","economic","sentiment"}
ROLES = {"Conservative":"preservation","Balanced":"diversification",
         "Aggressive":"momentum","Consensus":"disagreement"}
VOTES = {"buy","hold","abstain"}


@dataclass(frozen=True)
class Evidence:
    source: str
    symbol: str
    kind: str
    published: datetime
    available: datetime
    provenance: str
    value: str
    category: str = "fact"
    quality: str = "verified"
    freshness: int = 300

    def eligible(self,symbol,now):
        return (self.symbol==symbol and symbol in LISTINGS and self.kind in KINDS
                and self.category in {"fact","estimate","opinion"} and self.quality=="verified"
                and self.published.utcoffset() is not None and self.published<=self.available<=now
                and 0<self.freshness<=86400 and (now-self.available).total_seconds()<=self.freshness)


@dataclass(frozen=True)
class Config:
    provider: str = "deterministic"
    model: str = "fixture.1"
    deadline_ms: int = 200
    input_bytes: int = 2048
    output_bytes: int = 150
    requests: int = 24
    per_agent: int = 6
    tokens: int = 20000
    daily: str = "0"
    monthly: str = "0"
    price: str | None = None
    retries: int = 0
    schema: str = "assessment.1"

    def __post_init__(self):
        identifier(self.model)
        require(self.provider in {"deterministic","recorded","compatible-mock"}
                and self.schema=="assessment.1" and self.retries in (0,1)
                and all(type(n) is int and 0<n<=100000 for n in (self.deadline_ms,self.input_bytes,
                self.output_bytes,self.requests,self.per_agent,self.tokens)),"provider bounds")
        number(self.daily)
        number(self.monthly)
        if self.price is not None:
            number(self.price)


class Provider(Protocol):
    def respond(self,prompt:str,deadline:int)->tuple[str,int,str|None]: ...


class Recorded:
    def __init__(self,records):
        self.records = records

    def respond(self,prompt,deadline):
        return self.records[sha(prompt)]


class CompatibleMock:
    def __init__(self,response):
        self.response = response

    def respond(self,prompt,deadline):
        return self.response["choices"][0]["message"]["content"],self.response["elapsed_ms"],None


class Rules:
    def respond(self,prompt,deadline):
        data = json.loads(prompt)
        role = data["role"]
        action = "hold" if role=="Conservative" else "buy"
        if role=="Consensus":
            action = "buy" if data["peers"].count("buy")>=2 and "abstain" not in data["peers"] else "abstain"
        return encode({"action":action,"reason":ROLES[role]}),1,None


class Desk:
    def __init__(self,config=Config(),provider=None):
        self.config = config
        self.provider = provider or Rules()
        require(type(self.provider)=={"deterministic":Rules,"recorded":Recorded,
                "compatible-mock":CompatibleMock}[config.provider],"offline provider only")
        self.cache,self.calls,self.spend = {},Counter(),Counter()
        self.failures,self.tokens = 0,0
        self.log = []

    def vote(self,role,frame,at,peers=()):
        c = self.config
        prompt = encode(dict(role=role,frame=frame,peers=peers,schema=c.schema,model=c.model))
        key = sha(prompt)
        if key in self.cache:
            return self.cache[key]
        units = len(prompt.encode())+c.output_bytes
        windows = (at.date().isoformat(),at.strftime("%Y-%m"))
        estimate = number(c.price)*units if c.price is not None else None
        for attempt in range(c.retries+1):
            if (self.calls.total()>=c.requests or self.calls[role]>=c.per_agent or self.failures>=3
                    or len(prompt.encode())>c.input_bytes or self.tokens+units>c.tokens
                    or any(self.spend[w]+(estimate or 0)>number(cap)
                           for w,cap in zip(windows,(c.daily,c.monthly)))):
                self.log.append(dict(agent=role,result="budget or circuit open"))
                break
            self.calls[role]+=1
            self.tokens+=units
            for w in windows:
                self.spend[w]+=estimate or 0
            try:
                raw,elapsed,actual = self.provider.respond(prompt,c.deadline_ms)
                require(type(elapsed) is int and 0<=elapsed<=c.deadline_ms and
                        type(raw) is str and len(raw.encode())<=c.output_bytes,"deadline or size")
                obj = json.loads(raw)
                require(set(obj)=={"action","reason"} and obj["reason"]==ROLES[role]
                        and obj["action"] in VOTES and encode(obj)==raw,"invalid assessment")
                if actual is not None:
                    require(estimate is not None and number(actual)<=estimate,"unexpected cost")
                self.log.append(dict(agent=role,result=obj["action"],reason=obj["reason"],
                                     estimated=estimate,reported=actual,request=key))
                self.cache[key] = obj["action"]
                return obj["action"]
            except (ValueError,TypeError,KeyError,IndexError,TimeoutError):
                self.failures+=1
                self.log.append(dict(agent=role,result="invalid or late",request=key))
        self.cache[key]="abstain"
        return "abstain"

    def assess(self,symbol,items,at):
        eligible = [e for e in items if e.eligible(symbol,at) and e.category=="fact"
                    and e.kind=="price" and e.source=="synthetic" and re.fullmatch(r"[0-9.]{1,12}",e.value)]
        if len(eligible)!=1 or not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,8})?",eligible[0].value) or number(eligible[0].value)<=0:
            return dict(consensus="abstain",missing="Unique fresh synthetic price required")
        e = eligible[0]
        frame = dict(symbol=symbol,price=e.value,at=e.available,ref=identifier(e.provenance))
        first = {role:self.vote(role,frame,at) for role in list(ROLES)[:3]}
        objections = {role:"downside" if vote=="hold" else "missing" if vote=="abstain"
                      else "opportunity cost" for role,vote in first.items()}
        final = {role:self.vote(role,frame,at,tuple(first.values())) for role in first}
        decision = self.vote("Consensus",frame,at,tuple(final.values()))
        if "abstain" in (*first.values(),*final.values()) or list(final.values()).count("buy")<2:
            decision="abstain"
        return dict(first=first,objections=objections,revised=final,consensus=decision,
                    evidence=frame,risks="Shared synthetic price, correlated errors and no fundamentals",
                    provider=self.config.provider,model=self.config.model,requests=self.calls.total(),
                    token_bound=self.tokens,usage=self.log.copy(),horizon="Intraday",
                    compatibility="Requires settled cash, allocation and independent authorization",
                    missing="No external fundamentals, news, trend history or valuation")


def ask(message,at,desk=None,price=None):
    tokens = set(re.findall(r"[A-Z0-9]+",message.upper()))
    names = tokens.intersection(LISTINGS)
    action = next((name for word,name in (("buy","Executive Order draft"),("deposit","Funding intent"),
        ("monitor","Monitoring intent"),("watch","Watchlist"),("invest","Proposed investment"))
                   if word.upper() in tokens),"Research only")
    if len(names)!=1:
        return dict(intent=action,missing="Resolve one synthetic symbol, PINE or BASK. External research unavailable.",
                    consensus="abstain")
    symbol = names.pop()
    price = price or {"PINE":"10","BASK":"8"}[symbol]
    item = Evidence("synthetic",symbol,"price",at,at,"fixture."+symbol,price)
    return dict(intent=action,identity=LISTINGS[symbol],**(desk or Desk()).assess(symbol,[item],at))


def structured_request(message):
    """Parse only draft fields. Preserve unresolved identity for human review."""
    tokens = set(re.findall(r"[A-Z0-9]+",message.upper()))
    names = tokens.intersection(LISTINGS)
    amounts = re.findall(r"\b(USD|EUR)\s+([0-9]{1,10}(?:\.[0-9]{1,2})?)\b",message.upper())
    symbol = next(iter(names)) if len(names)==1 else None
    currency,budget = amounts[0] if len(amounts)==1 else (None,None)
    return dict(symbol=symbol,listing=LISTINGS.get(symbol),currency=currency,budget=budget,
                reference="Future deposit" if "DEPOSIT" in tokens else None,
                confirmation="Unconfirmed",execution="Disabled")
