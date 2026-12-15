"""Pure first-round strategies and a closed response vocabulary."""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from fractions import Fraction as F

from ..accounting.model import Scope, display, encode, number, sha
from ..domain import Portfolio, require
from ..risk.policy import Proposal
from .features import Evidence

AGENTS = ("conservative", "balanced", "aggressive")
INSTRUCTIONS = {
    "conservative": "Seek an established, orderly confirmed trend. Reject weak participation.",
    "balanced": "Combine trend and momentum or bounded range pullbacks. Check reward versus risk.",
    "aggressive": "Seek accelerating momentum and volume-supported breakouts. Exit reversals quickly.",
}
REASONS = frozenset("trend confirmed quiet pullback reward breakout acceleration weak_volume "
                    "reversal wait missing conflict timeout failure invalid budget agreement "
                    "no_majority protection cash ownership overextended volatile unsafe late missing_response".split())
DIRECTION = {"BUY": "up", "REDUCE_ONLY": "down", "HOLD": "neutral", "ABSTAIN": "none"}


@dataclass(frozen=True)
class Account:
    available: str
    shares: str


@dataclass(frozen=True)
class Request:
    experiment: str
    agent: str
    evidence: Evidence
    account: Account

    @property
    def key(self):
        return sha(encode(asdict(self)))


@dataclass(frozen=True)
class Decision:
    agent: str
    version: str
    experiment: str
    decision_id: str
    at: str
    instrument: str
    regime: str
    evidence: str
    direction: str
    action: str
    quantity: str
    limit: str
    stop: str
    fee: str
    horizon_bars: int
    score: int
    reasons: tuple[str, ...]
    risks: tuple[str, ...]
    invalidation: tuple[str, ...]
    expires: str


def decide(req, action, reason, score=0, size="0", limit="", stop="", fee="0"):
    e = req.evidence
    horizons = dict(conservative=8, balanced=5, aggressive=2, consensus=4)
    expiry = datetime.fromisoformat(e.cutoff) + timedelta(seconds=10)
    return Decision(req.agent, getattr(req, "version", "strategy.1"), req.experiment, req.key, e.cutoff, e.instrument,
                    e.regime, e.key, DIRECTION[action], action, size, limit, stop, fee,
                    horizons[req.agent], score, (reason,), ("gap", "liquidity"),
                    ("stale", "trend_reversal") if req.agent != "aggressive" else ("stale", "momentum_loss"),
                    expiry.isoformat())


def validate(req, row, at):
    require(type(row) is Decision and type(row.action) is str and row.action in DIRECTION,
            "unsupported response")
    expected = decide(req, row.action, "wait")
    for key in ("agent", "version", "experiment", "decision_id", "at", "instrument", "regime",
                "evidence", "direction", "expires", "horizon_bars", "risks", "invalidation"):
        require(getattr(row, key) == getattr(expected, key), "inconsistent decision identity")
    require(datetime.fromisoformat(row.at) <= at < datetime.fromisoformat(row.expires),
            "expired decision")
    require(type(row.horizon_bars) is int, "invalid horizon")
    require(type(row.score) is int and 0 <= row.score <= 100 and type(row.reasons) is tuple
            and 1 <= len(row.reasons) <= 3 and all(r in REASONS for r in row.reasons), "invalid rationale")
    if row.action == "HOLD":
        require(F(req.account.shares) > 0, "holding requires ownership")
    if row.action == "BUY":
        require(set(row.reasons) <= {"confirmed", "trend", "pullback", "reward", "breakout",
                                     "acceleration", "agreement", "unsafe"}, "contradictory entry")
    if row.action == "REDUCE_ONLY":
        require(set(row.reasons) <= {"reversal", "agreement", "volatile"}, "contradictory exit")
    if row.action in ("ABSTAIN", "HOLD"):
        require((row.quantity, row.limit, row.stop, row.fee) == ("0", "", "", "0"), "inactive terms")
    else:
        require(req.evidence.regime != "insufficient" and req.evidence.raw and number(row.limit) > 0
                and number(row.quantity) > 0 and number(row.fee) >= 0, "missing or invalid terms")
        if row.action == "BUY":
            require(0 < number(row.stop) < min(number(row.limit), F(req.evidence.raw)), "bad stop")
        else:
            require(row.stop == "" and number(row.quantity) <= F(req.account.shares), "unowned shares")
    return row


def proposal(req, row, now):
    validate(req, row, now)
    if row.action in ("BUY", "REDUCE_ONLY"):
        return Proposal(Scope(req.experiment, Portfolio(row.agent)), row.decision_id, row.decision_id,
                        row.instrument, row.action.lower(), row.quantity, row.limit, row.fee, row.stop)


def conservative(f, regime):
    if regime in ("bearish", "high_volatility") or f["close"] < f["sma"]:
        return "exit", "reversal", 75
    if (regime == "bullish" and f["close"] > f["ema"] and f["macd"] > 0
            and f.get("rsi", 0) >= 60 and f["relative_volume"] >= 1
            and f["volatility"] < F("0.008") and f["atr"] < f["close"] / 50):
        return "enter", "confirmed", 85
    return "pass", "wait", 20


def balanced(f, regime):
    if regime in ("bearish", "high_volatility") or f["momentum"] < -2 * f["atr"]:
        return "exit", "reversal", 70
    risk = max(F("0.10"), F("1.5") * f["atr"])
    if regime == "bullish" and f["momentum"] >= risk * F("1.5") and f["macd"] > 0:
        return "enter", "trend", 75
    if regime == "range" and f.get("rsi", 100) < 48 and f["close"] < f["sma"]:
        reward = f["resistance"] - f["close"]
        if reward >= F("1.5") * risk:
            return "enter", "pullback", 65
    return "pass", "wait", 30


def aggressive(f, regime):
    if regime == "high_volatility" or f["fast_momentum"] < 0:
        return "exit", "reversal", 85
    if f["breakout"] and f["relative_volume"] >= F("1.3") and f["fast_momentum"] > 0:
        return "enter", "breakout", 90
    if f["acceleration"] > 0 and f["fast_momentum"] > 0 and f["relative_volume"] >= 1:
        return "enter", "acceleration", 72
    return "pass", "weak_volume", 20


def analyze(req):
    e = req.evidence
    if e.regime == "insufficient":
        return decide(req, "ABSTAIN", "missing")
    f = {k: F(v) for k, v in e.features}
    index = AGENTS.index(req.agent)
    signal, reason, score = (conservative, balanced, aggressive)[index](f, e.regime)
    price, held = F(e.raw), F(req.account.shares)
    if signal == "exit" and held:
        return decide(req, "REDUCE_ONLY", reason, score, display(held, 8),
                      display(price * F("0.96"), 8), fee="0.01")
    if held:
        return decide(req, "HOLD", "wait", score)
    if signal != "enter":
        return decide(req, "ABSTAIN", reason, score)
    distance = max(F("0.10"), f["atr"] * (2, F("1.5"), 1)[index])
    limit = price * F("1.01")
    if price <= distance or (type(req) is Request and F(req.account.available) < limit * F("0.25") + F("0.01")):
        return decide(req, "ABSTAIN", "cash")
    return decide(req, "BUY", reason, score, ("0.40", "0.75", "1.25")[index],
                  display(limit, 8), display(price - distance, 8), "0.01")
