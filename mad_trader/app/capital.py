"""One USD settlement journal. The execution ledger consumes its sealed opening once."""
from dataclasses import dataclass, field
from datetime import datetime
from fractions import Fraction as F
from typing import Literal

from ..accounting.model import number, identifier
from ..domain import require

HORIZONS = {
    # entry enabled, maximum sessions, overnight permitted, protective management
    "Intraday": (True,1,False,True), "Swing": (False,5,True,True),
    "Position": (False,60,True,True), "Long-term": (False,None,True,False),
    "Dividend": (False,None,True,False),
}


@dataclass(frozen=True)
class Flow:
    id: str
    kind: Literal["pending","deposit","withdrawal","correction","dividend","conversion"]
    amount: str
    at: datetime
    settled: datetime | None
    evidence: str
    reference: str
    currency: str = "USD"
    account: str = "unified"
    reconciled: bool = True

    def __post_init__(self):
        for text in (self.id,self.evidence,self.reference):
            identifier(text)
        require(self.kind in {"pending","deposit","withdrawal","correction","dividend","conversion"}
                and self.account=="unified" and self.currency in {"USD","EUR"}
                and type(self.reconciled) is bool and number(self.amount,2)>0,"invalid flow")
        require(self.at.utcoffset() is not None and
                ((self.settled is None and self.kind=="pending") or
                 (self.kind!="pending" and self.settled is not None and
                  self.settled.utcoffset() is not None and self.settled>=self.at)),"settlement timestamp")


@dataclass(frozen=True)
class Limits:
    reserve: str = "10"
    symbol_cap: str = "15"
    exposure: str = "40"
    sleeves: tuple = ("balanced","income","owner")

    def __post_init__(self):
        require(number(self.exposure,2)>=number(self.symbol_cap,2)>0 and number(self.reserve,2)>=0
                and set(self.sleeves)<={"balanced","income","owner"},"policy")


@dataclass
class Account:
    limits: Limits = Limits()
    flows: dict = field(default_factory=dict)
    earmarks: dict = field(default_factory=dict)
    holds: dict = field(default_factory=dict)
    spent: dict = field(default_factory=dict)
    proceeds: dict = field(default_factory=dict)
    sealed: bool = False
    blocked: bool = False

    def post(self,event,now,earmark=None):
        require(type(event) is Flow and event.at<=now,"future event")
        if event.id in self.flows:
            if self.flows[event.id]!=event:
                self.blocked=True
                raise ValueError("conflicting event")
            return False
        require(not self.sealed and not self.blocked,"closed settlement batch")
        if (event.currency!="USD" or event.kind=="conversion" or not event.reconciled
                or (event.settled and event.settled>now)
                or any(x.kind==event.kind and x.reference==event.reference for x in self.flows.values())):
            self.blocked=True
            raise ValueError("reconciliation required")
        amount = number(event.amount)
        if event.kind=="withdrawal":
            require(amount<=self.available,"overdraw")
        if earmark:
            require(event.kind in {"deposit","dividend"} and earmark not in self.earmarks,"bad assignment")
            self.earmarks[identifier(earmark)] = amount
        self.flows[event.id] = event
        return True

    @property
    def settled(self):
        return sum((number(e.amount)*(-1 if e.kind=="withdrawal" else 1)
                    for e in self.flows.values() if e.settled),F())

    @property
    def pending(self):
        matched = {e.reference for e in self.flows.values() if e.kind=="deposit"}
        return sum((number(e.amount) for e in self.flows.values()
                    if e.kind=="pending" and e.reference not in matched),F())

    @property
    def cash(self):
        return self.settled+sum(self.proceeds.values())-sum(x[2] for x in self.spent.values())

    @property
    def available(self):
        return self.cash-sum(self.earmarks.values())-sum(x[2] for x in self.holds.values())

    def allocate(self,key,sleeve,symbol,quantity,limit,fee,horizon="Intraday",source=None):
        require(self.sealed and not self.blocked and key not in self.holds and key not in self.spent,
                "inactive or duplicate allocation")
        require(sleeve in self.limits.sleeves and symbol in {"S1","S2"} and HORIZONS.get(horizon,(False,))[0],
                "unsupported policy")
        cost = number(quantity)*number(limit)+number(fee)
        rows = [*self.spent.values(),*self.holds.values()]
        budget = self.earmarks.get(source,F()) if source else self.available
        if (number(quantity)*number(limit)<1 or cost>budget or
                self.cash-sum(x[2] for x in self.holds.values())-cost<number(self.limits.reserve) or
                sum(x[2] for x in rows if x[1]==symbol)+cost>number(self.limits.symbol_cap) or
                sum(x[2] for x in rows)+cost>number(self.limits.exposure)):
            return False
        if source:
            self.earmarks[source]-=cost
        self.holds[identifier(key)] = (sleeve,symbol,cost,source)
        return True

    def finish(self,key,actual):
        sleeve,symbol,budget,source = self.holds[key]
        require(type(actual) is F and 0<=actual<=budget,"fill outside reservation")
        if source:
            self.earmarks[source]+=budget-actual
        self.spent[key] = (sleeve,symbol,actual,source)
        del self.holds[key]
        require(self.available>=0,"unbacked cash")


def returns(opening,closing,flows,valuations):
    """Linked subperiods and single-period IRR when all capital arrived at inception."""
    if not opening or closing is None or len(flows)!=len(valuations):
        return None,None
    factor,base = F(1),opening
    for amount,before in zip(flows,valuations,strict=True):
        if before is None or base<=0:
            return None,None
        factor *= F(before,base)
        base = before+amount
    return (factor*F(closing,base)-1 if base>0 else None,
            F(closing,opening)-1 if not flows else None)


def period_irr(opening,closing,contributions,periods):
    """Equal-period investor IRR for nonnegative contributions, rounded to 8 decimals."""
    if (type(periods) is not int or not 1<=periods<=366 or not opening or opening<0
            or closing is None or closing<=0 or any(type(t) is not int or not 0<t<periods
            or amount is None or amount<0 for t,amount in contributions)):
        return None
    low,high = F(),max(F(1),F(closing,opening))
    for _ in range(80):
        factor = (low+high)/2
        value = opening*factor**periods+sum(amount*factor**(periods-t) for t,amount in contributions)
        if value<closing:
            low = factor
        else:
            high = factor
    return round(high-1,8)
