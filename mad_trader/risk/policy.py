"""Immutable simulation profiles and untrusted proposal values."""

from dataclasses import asdict, dataclass

from ..accounting.model import Scope, encode, identifier, sha
from ..domain import Portfolio, require


@dataclass(frozen=True)
class Policy:
    policy_id: str
    version: int
    position_bps: int
    exposure_bps: int
    trade_bps: int
    daily_bps: int
    entries: int
    buffer_bps: int = 0
    gap_bps: int = 100
    fee_bps: int = 100
    lifetime_seconds: int = 30
    age_seconds: int = 60
    open_delay: int = 0
    close_buffer: int = 0
    blocked: tuple[str, ...] = ()

    def __post_init__(self):
        identifier(self.policy_id)
        for key, value in vars(self).items():
            if key not in ("policy_id", "blocked"):
                require(type(value) is int, f"integer required for {key}")
        require(self.version >= 1 and self.entries >= 1, "invalid version or entry count")
        require(0 < self.position_bps <= self.exposure_bps <= 10000, "invalid exposure caps")
        require(0 < self.trade_bps <= self.daily_bps <= 10000, "invalid loss caps")
        require(0 <= self.buffer_bps <= 10000 and 0 < self.gap_bps <= 10000
                and 0 <= self.fee_bps <= 10000, "invalid buffers or fees")
        require(0 < self.lifetime_seconds <= 3600 and 0 < self.age_seconds <= 86400,
                "invalid timing limits")
        require(min(self.open_delay, self.close_buffer) >= 0
                and self.open_delay + self.close_buffer < 23400, "invalid window")
        require(type(self.blocked) is tuple, "immutable restrictions required")
        for symbol in self.blocked:
            identifier(symbol)
        require(tuple(sorted(set(self.blocked))) == self.blocked, "noncanonical restrictions")

    @property
    def digest(self):
        return sha(encode(asdict(self)))


def defaults() -> dict[Portfolio, Policy]:
    return {
        Portfolio.CONSERVATIVE: Policy("conservative", 1, 1000, 4000, 50, 100, 3),
        Portfolio.BALANCED: Policy("balanced", 1, 2000, 7000, 100, 200, 6),
        Portfolio.AGGRESSIVE: Policy("aggressive", 1, 3000, 9000, 200, 400, 12),
        Portfolio.CONSENSUS: Policy("consensus", 1, 1500, 6000, 75, 150, 5),
    }


@dataclass(frozen=True)
class Proposal:
    scope: Scope
    proposal_id: str
    intent_id: str
    instrument: str
    action: str
    quantity: str
    limit: str
    fee: str
    stop: str = ""
    currency: str = "USD"

    def __post_init__(self):
        require(type(self.scope) is Scope, "scope required")
        identifier(self.proposal_id)
        identifier(self.intent_id)
        for name, value in vars(self).items():
            if name != "scope":
                require(type(value) is str and len(value) <= 128, "bounded string fields required")

    def wire(self):
        return {**vars(self), "scope": list(self.scope.key)}
