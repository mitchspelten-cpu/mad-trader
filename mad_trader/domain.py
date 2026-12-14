"""Version 1 domain values. No provider, persistence or execution dependencies."""

import re
from dataclasses import dataclass, field, fields
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from typing import get_type_hints


class Currency(Enum):
    USD = "USD"


class AssetClass(Enum):
    STOCK = "stock"
    ETF = "etf"


class Portfolio(Enum):
    CONSERVATIVE = "conservative"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"
    CONSENSUS = "consensus"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def utc(value: datetime) -> datetime:
    require(type(value) is datetime and value.tzinfo is timezone.utc,
            "expected an aware UTC datetime")
    return value


@dataclass(frozen=True, kw_only=True)
class Contract:
    version: int = 1

    def __post_init__(self):
        # All v1 fields are concrete types. Reject bool-as-int and implicit casts.
        types = get_type_hints(type(self))
        for item in fields(self):
            value = getattr(self, item.name)
            expected = types[item.name]
            require(type(value) is expected, f"{item.name} requires {expected.__name__}")
            if expected is datetime:
                utc(value)
            elif expected is str:
                require(bool(value.strip()) and value == value.strip(), f"invalid {item.name}")
            elif expected is Decimal:
                require(value.is_finite(), f"nonfinite {item.name}")
        require(self.version == 1, "unsupported contract version")


@dataclass(frozen=True)
class Instrument(Contract):
    symbol: str
    asset: AssetClass
    currency: Currency
    leveraged: bool = False

    def __post_init__(self):
        super().__post_init__()
        require(bool(re.fullmatch(r"[A-Z]{1,8}(?:\.[A-Z])?", self.symbol)), "invalid symbol")
        require(not self.leveraged, "leveraged instruments are unsupported")


def check_scale(value: Decimal, places: int) -> None:
    # Validate exactly, including under a caller's low-precision Decimal context.
    require(value.adjusted() < 16 and value.as_tuple().exponent >= -places,
            f"maximum 16 integer and {places} fractional digits")


@dataclass(frozen=True)
class Money(Contract):
    amount: Decimal
    currency: Currency

    def __post_init__(self):
        super().__post_init__()
        check_scale(self.amount, 2)


@dataclass(frozen=True)
class Price(Contract):
    amount: Decimal
    currency: Currency

    def __post_init__(self):
        super().__post_init__()
        check_scale(self.amount, 8)
        require(self.amount > 0, "price must be positive")


@dataclass(frozen=True)
class Quantity(Contract):
    shares: Decimal

    def __post_init__(self):
        super().__post_init__()
        check_scale(self.shares, 8)
        require(self.shares > 0, "quantity must be positive")


@dataclass(frozen=True)
class Bar(Contract):
    instrument: Instrument
    start: datetime
    interval_seconds: int
    available_at: datetime
    open: Price
    high: Price
    low: Price
    close: Price
    volume: Decimal

    @property
    def end(self) -> datetime:
        return self.start + timedelta(seconds=self.interval_seconds)

    def __post_init__(self):
        super().__post_init__()
        require(0 < self.interval_seconds <= 86400, "invalid bar interval")
        require(self.available_at - self.start >= timedelta(seconds=self.interval_seconds),
                "bar available before completion")
        prices = (self.open, self.high, self.low, self.close)
        require(all(p.currency == self.instrument.currency for p in prices), "currency mismatch")
        require(all(self.low.amount <= p.amount <= self.high.amount for p in prices),
                "inconsistent OHLC range")
        check_scale(self.volume, 8)
        require(self.volume >= 0, "negative volume")


@dataclass(frozen=True)
class ExperimentManifest(Contract):
    experiment_id: str
    start: datetime
    as_of: datetime
    input_sha256: str
    interval_seconds: int = 300
    starting_capital: Money = field(default_factory=lambda: Money(Decimal("100.00"), Currency.USD))

    def __post_init__(self):
        super().__post_init__()
        require(self.start < self.as_of, "invalid experiment window")
        require(0 < self.interval_seconds <= 86400, "invalid experiment interval")
        require(self.starting_capital.amount > 0, "capital must be positive")
        require(bool(re.fullmatch("[0-9a-f]{64}", self.input_sha256)), "invalid input digest")

    def initial_balances(self) -> dict[Portfolio, Money]:
        return {portfolio: self.starting_capital for portfolio in Portfolio}


class Action(Enum):
    BUY = "buy"
    REDUCE = "reduce_only"


@dataclass(frozen=True)
class StrategyProposal(Contract):
    proposal_id: str
    portfolio: Portfolio
    instrument: Instrument
    action: Action
    quantity: Quantity
    proposed_at: datetime
    evidence_available_at: datetime
    rationale: str

    def __post_init__(self):
        super().__post_init__()
        require(self.evidence_available_at <= self.proposed_at, "future evidence")


@dataclass(frozen=True)
class RiskDecision(Contract):
    decision_id: str
    proposal: StrategyProposal
    approved: bool
    decided_at: datetime
    reason: str

    def __post_init__(self):
        super().__post_init__()
        require(self.proposal.proposed_at <= self.decided_at, "decision before proposal")


@dataclass(frozen=True)
class Authorization(Contract):
    authorization_id: str
    decision: RiskDecision
    expires_at: datetime
    stop_generation: int

    def __post_init__(self):
        super().__post_init__()
        require(self.decision.approved, "vetoed proposal")
        require(self.decision.decided_at < self.expires_at, "invalid expiry")
        require(self.stop_generation >= 0, "invalid stop generation")


@dataclass(frozen=True)
class SimulatedOrder(Contract):
    order_id: str
    authorization: Authorization
    submitted_at: datetime

    def __post_init__(self):
        super().__post_init__()
        permit = self.authorization
        require(permit.decision.decided_at <= self.submitted_at < permit.expires_at,
                "order outside authorization window")


@dataclass(frozen=True)
class SimulatedFill(Contract):
    fill_id: str
    order: SimulatedOrder
    filled_at: datetime
    price: Price
    quantity: Quantity

    def __post_init__(self):
        super().__post_init__()
        proposal = self.order.authorization.decision.proposal
        require(self.filled_at >= self.order.submitted_at, "fill before order")
        require(self.quantity.shares <= proposal.quantity.shares, "oversized fill")
        require(self.price.currency == proposal.instrument.currency, "currency mismatch")
