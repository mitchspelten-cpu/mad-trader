"""Reviewed synthetic instructions have no broker capabilities."""
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from fractions import Fraction as F

from .capital import HORIZONS, Flow
from ..accounting.model import encode, identifier, number, sha
from ..domain import require


class FundingCapability(StrEnum):
    PORTAL = "official portal"
    SESSION = "hosted session"
    MANUAL = "verified instructions"
    UNSUPPORTED = "unsupported"


FUNDING = FundingCapability.UNSUPPORTED
LISTINGS = {"PINE":("S1","XNYS","USD"),"BASK":("S2","XNYS","USD")}
NEXT = {"Draft":"Awaiting owner action","Awaiting owner action":"Pending settlement",
        "Pending settlement":"Settled and matched","Settled and matched":"Allocation pending",
        "Allocation pending":"Allocated"}


@dataclass(frozen=True)
class Terms:
    id: str
    symbol: str
    exchange: str
    currency: str
    quantity: str
    limit: str
    fee: str
    stop: str
    budget: str
    funding: str
    expires: datetime
    horizon: str = "Intraday"
    owner: str = "owner"

    def __post_init__(self):
        identifier(self.id)
        identifier(self.funding)
        require(self.owner=="owner" and self.symbol in LISTINGS and
                LISTINGS[self.symbol][1:]==(self.exchange,self.currency) and
                self.expires.utcoffset() is not None and self.horizon in HORIZONS and
                number(self.quantity)>0 and 0<number(self.stop)<number(self.limit) and
                number(self.quantity)*number(self.limit)+number(self.fee)<=number(self.budget,2),
                "review terms")

    @property
    def fingerprint(self):
        return sha(encode(asdict(self)))


class Intent:
    def __init__(self,terms):
        self.terms = terms
        self.history = ["Draft"]
        self.confirmation = None

    @property
    def state(self):
        return self.history[-1]

    def _advance(self):
        self.history.append(NEXT[self.state])

    def confirm(self,actor,reviewed,at):
        require(self.state=="Draft" and actor==self.terms.owner and at<self.terms.expires
                and reviewed==self.terms.fingerprint and HORIZONS[self.terms.horizon][0],"review required")
        self.confirmation = (actor,reviewed,at)
        self._advance()

    def cancel(self):
        require(self.state in NEXT,"terminal")
        self.history.append("Canceled")

    def match(self,account,events,at):
        require(self.state in {"Awaiting owner action","Pending settlement"}
                and self.confirmation[1]==self.terms.fingerprint,"unconfirmed change")
        if at>=self.terms.expires:
            self.history.append("Expired")
            return False
        if self.state=="Awaiting owner action":
            self._advance()
        matches = {}
        for e in events:
            if e.reference!=self.terms.funding or e.kind!="deposit" or e.at>at or e.settled>at:
                continue
            if (matches.setdefault(e.id,e)!=e or e.currency!=self.terms.currency or
                    number(e.amount)!=number(self.terms.budget) or not e.reconciled
                    or e.at<self.confirmation[2] or len(matches)>1):
                account.blocked = True
                self.history.append("Reconciliation required")
                return False
        if not matches:
            return False
        require(account.post(next(iter(matches.values())),at,self.terms.id),"already assigned")
        self._advance()
        self._advance()
        return True

    def reserve(self,account,at):
        t = self.terms
        require(self.state=="Allocation pending" and self.confirmation[1]==t.fingerprint,"review required")
        if at>=t.expires:
            self.history.append("Expired")
            return False
        return account.allocate(t.id,"owner",LISTINGS[t.symbol][0],t.quantity,t.limit,t.fee,t.horizon,t.id)

    def complete(self,account):
        require(self.state=="Allocation pending" and account.spent[self.terms.id][2]>0,"missing fill")
        self._advance()


@dataclass(frozen=True)
class Dividend:
    id: str
    symbol: str
    announced: datetime
    entitled: datetime
    gross: str
    tax: str | None

    def receipt(self,account,event:Flow,at):
        require(self.symbol in LISTINGS and self.announced<=self.entitled<=event.at and
                event.kind=="dividend" and event.reference==self.id and
                number(event.amount)<=number(self.gross) and
                (self.tax is None or number(self.gross)-number(self.tax)==number(event.amount)),
                "unmatched net receipt")
        return account.post(event,at,self.id)

    def reinvest(self,account,destination,symbol,quantity,limit,held=(),approved=()):
        permitted = {"original":{self.symbol},"existing":set(held),
                     "new":set(approved),"strategy":set(approved)}
        require(symbol in permitted.get(destination,set()),"destination unavailable")
        return account.allocate("reinvest."+self.id,"income",LISTINGS[symbol][0],
                                quantity,limit,"0.01",source=self.id)

    def income(self,account,at):
        paid = sum((number(e.amount) for e in account.flows.values()
                    if e.kind=="dividend" and e.reference==self.id and e.settled<=at),F())
        return dict(gross=self.gross if at>=self.announced else None,tax=self.tax if paid else None,
                    receivable=number(self.gross) if at>=self.entitled and not paid else F(),paid=paid,
                    reserved=sum((v[2] for v in account.holds.values() if v[3]==self.id),F()),
                    reinvested=sum((v[2] for v in account.spent.values() if v[3]==self.id),F()),
                    remaining=account.earmarks.get(self.id,F()))
