"""Canonical synthetic accounting instructions and exact portfolio projections."""

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from decimal import Decimal
from fractions import Fraction

from ..domain import AssetClass, Contract, Currency, Portfolio, require


def encode(value) -> str:
    def convert(item):
        if isinstance(item, Fraction):
            return str(item)
        if isinstance(item, datetime):
            return item.isoformat(timespec="microseconds").replace("+00:00", "Z")
        raise TypeError(type(item).__name__)
    return json.dumps(value, default=convert, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def number(text: str, places: int = 8) -> Fraction:
    require(type(text) is str and re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,%d})?" % places, text),
            f"expected nonnegative decimal string with at most {places} places")
    return Fraction(Decimal(text))


def identifier(text: str) -> str:
    require(type(text) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,96}", text),
            "invalid identifier")
    return text


def display(value: Fraction, places: int = 2) -> str:
    """Round half away from zero without binary floating point."""
    scale = 10 ** places
    units = (abs(value) * scale + Fraction(1, 2)) // 1
    sign = "-" if value < 0 and units else ""
    return f"{sign}{units // scale}.{units % scale:0{places}d}"


@dataclass(frozen=True)
class Scope(Contract):
    experiment: str
    portfolio: Portfolio

    def __post_init__(self):
        super().__post_init__()
        identifier(self.experiment)

    @property
    def key(self):
        return self.experiment, self.portfolio.value


# Closed wire schema. All amounts are unsigned base-10 strings, never floats.
_FIELDS = {
    "open": "capital instruments",
    "reserve_cash": "instrument reservation amount",
    "reserve_sell": "instrument reservation quantity",
    "release": "reservation",
    "buy": "instrument reservation fill quantity price fee",
    "sell": "instrument reservation fill quantity price fee",
    "split": "instrument action effective ratio",
    "reconcile_split": "instrument action effective ratio reason",
    "announce": "instrument action effective rate",
    "declare": "instrument action effective payable rate",
    "entitle": "action",
    "pay": "action",
    "correct_dividend": "action rate reason",
    "correct_fee": "fill fee reason",
}


@dataclass(frozen=True)
class Event(Contract):
    event_id: str
    key: str
    at: datetime
    kind: str
    payload: dict
    currency: str = "USD"

    def __post_init__(self):
        super().__post_init__()
        identifier(self.event_id)
        identifier(self.key)
        Currency(self.currency)
        require(self.kind in _FIELDS and self.payload.keys() == set(_FIELDS[self.kind].split()),
                "unknown event or incorrect fields")
        for name, value in self.payload.items():
            if name in ("instrument", "action", "reservation", "fill"):
                identifier(value)
            elif name == "instruments":
                require(type(value) is dict and value, "instrument registry required")
                for symbol, asset in value.items():
                    identifier(symbol)
                    AssetClass(asset)
            else:
                require(type(value) is str and value.strip(), f"invalid {name}")

    def wire(self) -> str:
        return encode(asdict(self))


@dataclass
class Lot:
    fill: str
    quantity: Fraction
    basis: Fraction

    @property
    def unit_cost(self):
        return self.basis / self.quantity


@dataclass
class Hold:
    instrument: str
    cash: bool
    remaining: Fraction


@dataclass
class Dividend:
    instrument: str
    effective: datetime
    rate: Fraction
    eligible: Fraction | None = None
    paid: bool = False


@dataclass(kw_only=True)
class ScheduledIncome(Dividend):
    announced: datetime
    payable: datetime
    paid_at: datetime | None = None


@dataclass
class State:
    scope: tuple[str, str]
    initial: Fraction
    instruments: dict[str, str]
    cash: Fraction
    fees: dict[str, Fraction] = field(default_factory=dict)
    realized: Fraction = Fraction()
    lots: dict[str, list[Lot]] = field(default_factory=dict)
    holds: dict[str, Hold] = field(default_factory=dict)
    dividends: dict[str, Dividend] = field(default_factory=dict)
    splits: dict[str, tuple[str, datetime, Fraction]] = field(default_factory=dict)
    ownership: dict[str, list[tuple[datetime, Fraction]]] = field(default_factory=dict)
    sequence: int = 0
    event_digest: str = "0" * 64

    @property
    def state_digest(self):
        return sha(encode(asdict(self)))

    @property
    def settled(self):
        return Fraction(round(self.cash * 100), 100)

    @property
    def residual(self):
        return self.cash - self.settled

    @property
    def reserved(self):
        return sum((h.remaining for h in self.holds.values() if h.cash), Fraction())

    @property
    def available(self):
        # A cent-rounded balance may be slightly below an exact existing hold.
        # The hold remains fully backed by economic cash including its residual.
        return max(Fraction(), min(self.cash, self.settled) - self.reserved)

    @property
    def transaction_costs(self):
        return sum(self.fees.values(), Fraction())

    def income(self, paid: bool):
        return sum((d.eligible * d.rate for d in self.dividends.values()
                    if d.eligible is not None and d.paid == paid), Fraction())

    @property
    def receivable(self):
        return self.income(False)

    def quantity(self, instrument):
        return sum((l.quantity for l in self.lots.get(instrument, [])), Fraction())

    def sell_reserved(self, instrument):
        return sum((h.remaining for h in self.holds.values()
                    if not h.cash and h.instrument == instrument), Fraction())

    def basis(self, instrument):
        return sum((l.basis for l in self.lots.get(instrument, [])), Fraction())

    def average_cost(self, instrument):
        qty = self.quantity(instrument)
        return self.basis(instrument) / qty if qty else None

    def reconcile(self):
        require(self.cash >= self.reserved, "negative available cash")
        require(all(h.remaining >= 0 for h in self.holds.values()), "negative reservation")
        for symbol in self.instruments:
            quantity = self.quantity(symbol)
            require(quantity >= self.sell_reserved(symbol), "oversold position")
            changes = self.ownership.get(symbol, [])
            require(quantity == (changes[-1][1] if changes else 0), "holdings mismatch")
            require(all(l.quantity > 0 and l.basis > 0 for l in self.lots.get(symbol, [])),
                    "invalid lot")
        basis = sum(self.basis(s) for s in self.instruments)
        require(self.settled + self.residual + basis == self.initial + self.realized + self.income(True),
                "cash and basis mismatch")
