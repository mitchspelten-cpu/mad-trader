"""Illustrative exact cost model. All settings are fixed at run registration."""

from dataclasses import dataclass
from fractions import Fraction as F
from math import ceil, floor

from ..accounting.model import number
from ..domain import require
from ..risk.evaluation import portion


@dataclass(frozen=True)
class Model:
    spread_bps: int = 20
    slippage_bps: int = 10
    fixed: str = "0.01"
    fee_bps: int = 0
    minimum: str = "1"
    step: str = "0.01"
    liquidity: str = "10"
    participation_bps: int = 1000
    submit_seconds: int = 2
    report_seconds: int = 1
    lifetime_seconds: int = 900

    def __post_init__(self):
        for key in ("spread_bps", "slippage_bps", "fee_bps", "participation_bps",
                    "submit_seconds", "report_seconds", "lifetime_seconds"):
            v = getattr(self, key)
            require(type(v) is int and 0 <= v <= 10000, "invalid cost or latency")
        require(self.spread_bps + 2 * self.slippage_bps < 20000 and
                self.submit_seconds < self.lifetime_seconds and self.report_seconds < 300
                and self.participation_bps > 0, "invalid timing or rate")
        number(self.fixed)
        number(self.minimum)
        require(number(self.liquidity) >= number(self.step) > 0, "invalid size")

    def capacity(self, volume):
        step = number(self.step)
        return step * (min(number(self.liquidity), portion(F(volume), self.participation_bps)) // step)

    def quote(self, raw, qty, buy, first):
        half = portion(raw, self.spread_bps) / 2
        slip = portion(raw, self.slippage_bps)
        adjusted = raw + (half + slip if buy else -half - slip)
        price = F((ceil if buy else floor)(adjusted * 10**8), 10**8)
        fees = portion(price * qty, self.fee_bps) + (number(self.fixed) if first else 0)
        return price, F(ceil(fees * 10**8), 10**8), half * qty, slip * qty
