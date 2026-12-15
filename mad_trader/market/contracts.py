"""Provider-neutral contracts for bitemporal market data."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Context, Decimal, ROUND_HALF_EVEN
from enum import Enum
from fractions import Fraction
from typing import Protocol

from ..domain import Bar, Contract, Currency, Instrument, Price, require, utc


@dataclass(frozen=True)
class Origin(Contract):
    source: str
    record_id: str
    revision: int
    available_at: datetime

    def __post_init__(self):
        super().__post_init__()
        require(self.revision > 0, "positive revision required")


@dataclass(frozen=True)
class Listing(Contract):
    instrument_id: str
    instrument: Instrument
    exchange: str
    effective_at: datetime
    member: bool
    origin: Origin

    def __post_init__(self):
        super().__post_init__()
        require(self.exchange == "XNYS", "unsupported exchange")


@dataclass(frozen=True)
class Observation(Contract):
    instrument_id: str
    bar: Bar
    origin: Origin

    def __post_init__(self):
        super().__post_init__()
        require(self.bar.available_at == self.origin.available_at, "availability mismatch")


class ActionType(Enum):
    SPLIT = "split"
    REVERSE = "reverse_split"
    DIVIDEND = "cash_dividend"


@dataclass(frozen=True)
class CorporateAction(Contract):
    instrument_id: str
    action_id: str
    kind: ActionType
    effective_at: datetime
    origin: Origin
    value: Decimal
    currency: Currency

    def __post_init__(self):
        super().__post_init__()
        Price(self.value, self.currency)
        if self.kind is ActionType.SPLIT:
            require(self.value > 1, "expected shares ratio above one")
        elif self.kind is ActionType.REVERSE:
            require(self.value < 1, "expected shares ratio below one")


@dataclass(frozen=True)
class ScheduledDividend(CorporateAction):
    payable_at: datetime

    def __post_init__(self):
        super().__post_init__()
        require(self.kind is ActionType.DIVIDEND and self.payable_at >= self.effective_at,
                "invalid dividend schedule")


class Quality(Enum):
    VALID = "valid"
    UNSEALED = "unsealed"
    MISSING = "missing"
    DUPLICATE = "duplicate"
    CONFLICT = "conflict"
    INVALID = "invalid"
    STALE = "stale"
    BOUNDARY = "outside_session"
    UNKNOWN = "unknown_calendar"
    UNSUPPORTED = "unsupported_instrument"
    OUT_OF_ORDER = "out_of_order"


@dataclass(frozen=True)
class Issue(Contract):
    state: Quality
    instrument_id: str
    at: datetime
    detail: str


@dataclass(frozen=True)
class Sample(Contract):
    raw: Observation
    adjusted_open: Price
    adjusted_high: Price
    adjusted_low: Price
    adjusted_close: Price
    applied: tuple


def adjust(raw: Observation, actions: tuple[CorporateAction, ...], as_of: datetime) -> Sample:
    """Back-adjust prior OHLC to the split basis known at the query cutoff."""
    require(raw.origin.available_at <= utc(as_of), "future observation")
    applied = []
    factor = Fraction(1)
    for action in sorted(actions, key=lambda a: (a.effective_at, a.action_id)):
        if (action.instrument_id != raw.instrument_id or action.origin.available_at > as_of
                or not raw.bar.end <= action.effective_at <= as_of
                or action.kind is ActionType.DIVIDEND):
            continue
        require(action.currency == raw.bar.instrument.currency, "currency mismatch")
        factor *= Fraction(action.value)
        applied.append(action)

    def adjusted(price: Price) -> Price:
        # Round once, in integer units of 10^-8, with exact ties to even.
        units = round(Fraction(price.amount) * 100_000_000 / factor)
        context = Context(prec=32, rounding=ROUND_HALF_EVEN)
        return Price(Decimal(units).scaleb(-8, context=context), price.currency)

    bar = raw.bar
    prices = (bar.open, bar.high, bar.low, bar.close)
    return Sample(raw, *(adjusted(p) for p in prices), tuple(applied))


@dataclass(frozen=True)
class Snapshot(Contract):
    instrument_id: str
    start: datetime
    end: datetime
    interval_seconds: int
    as_of: datetime
    samples: tuple
    issues: tuple
    actions: tuple

    @property
    def complete(self) -> bool:
        return self.end <= self.as_of and not any(
            i.state in (Quality.MISSING, Quality.UNKNOWN, Quality.UNSUPPORTED) for i in self.issues)


@dataclass(frozen=True)
class Coverage:
    source: str
    release: int
    sealed_through: datetime
    cutoff: datetime
    checksum: str

    @property
    def beyond_seal(self) -> bool:
        return self.cutoff > self.sealed_through


@dataclass(frozen=True)
class DecisionMark:
    coverage: Coverage
    quality: Quality
    raw: Observation | None
    actions: tuple[CorporateAction, ...]


class MarketDataProvider(Protocol):
    def identity(self) -> dict: ...
    def announcements(self, instrument_id: str, as_of: datetime) -> tuple[CorporateAction, ...]: ...
    @property
    def sealed_through(self) -> datetime: ...
    def coverage(self, as_of: datetime) -> Coverage: ...
    def mark(self, instrument_id: str, as_of: datetime, interval: int = 300) -> DecisionMark: ...
    @property
    def capabilities(self) -> frozenset[str]: ...
    def discover(self, effective: datetime, as_of: datetime) -> tuple[Listing, ...]: ...
    def history(self, instrument_id: str, as_of: datetime) -> tuple[Observation, ...]: ...
    def snapshot(self, instrument_id: str, start: datetime, end: datetime,
                 as_of: datetime, interval: int = 300) -> Snapshot: ...
    def quality(self, as_of: datetime) -> tuple[Issue, ...]: ...
