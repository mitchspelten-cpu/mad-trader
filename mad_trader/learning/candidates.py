"""Versioned, allowlisted research requests and training-only hypothesis contracts."""

import json
from dataclasses import asdict, dataclass, replace
from fractions import Fraction as F
from typing import Protocol

from ..accounting.model import display, encode, number, sha
from ..domain import Portfolio, require
from ..intelligence.features import VERSION
from ..intelligence.strategy import Request, decide
from ..replay import timestamp


@dataclass(frozen=True)
class Parameters:
    allocation_bps: int = 700
    loss_bps: int = 30
    volume_pct: int = 100
    min_score: int = 60
    votes: int = 2

    def __post_init__(self):
        bounds = dict(allocation_bps=(100, 1500), loss_bps=(5, 75), volume_pct=(50, 200),
                      min_score=(50, 95), votes=(2, 3))
        for key, value in vars(self).items():
            low, high = bounds[key]
            require(type(value) is int and low <= value <= high, "unapproved parameter")


@dataclass(frozen=True)
class Candidate:
    agent: str
    parameters: Parameters
    hypothesis: str
    created: str
    parent: str = "strategy.1"
    feature: str = VERSION

    def __post_init__(self):
        Portfolio(self.agent)
        timestamp(self.created)
        require(type(self.parameters) is Parameters and self.parent == "strategy.1"
                and self.feature == VERSION and len(self.hypothesis) == 64, "invalid version")

    @property
    def key(self):
        return sha(encode(asdict(self)))

    @property
    def version(self):
        return "strategy.2." + self.key


@dataclass(frozen=True)
class ResearchRequest(Request):
    equity: str | None
    step: str
    parameters: Parameters
    version: str


def size(equity, cash, limit, stop, fee, step, parameters):
    """Risk and notional requests only. Policy and protective costs remain independent."""
    if equity is None:
        return F()
    price, floor, increment = number(limit), number(stop), number(step)
    require(price > floor > 0 and increment > 0, "invalid sizing bounds")
    value = F(equity)
    cap = min((F(cash) - number(fee)) / price, value * parameters.allocation_bps / 10000 / price,
              (value * parameters.loss_bps / 10000 - number(fee)) / (price - floor))
    return max(F(), cap // increment * increment)


def revise(request, row, poll=None):
    if row.action != "BUY":
        return row
    params = request.parameters
    if poll and len(poll["groups"]["BUY"]) < params.votes:
        return decide(request, "ABSTAIN", "no_majority")
    volume = F(dict(request.evidence.features)["relative_volume"])
    if volume * 100 < params.volume_pct or row.score < params.min_score:
        return decide(request, "ABSTAIN", "weak_volume" if volume * 100 < params.volume_pct else "wait")
    qty = size(request.equity, request.account.available, row.limit, row.stop,
               row.fee, request.step, params)
    if poll:
        qty = min(qty, F(row.quantity))
    return replace(row, quantity=display(qty, 8)) if qty else decide(request, "ABSTAIN", "cash")


@dataclass(frozen=True)
class Training:
    agent: str
    observations: int
    losses: int
    abstentions: int
    evidence: tuple[str, ...]
    cutoff: str

    @property
    def key(self):
        return sha(encode(asdict(self)))


class HypothesisProvider(Protocol):
    def recommend(self, summary: Training) -> str: ...


class Rules:
    def recommend(self, summary):
        changes = {
            "conservative": Parameters(volume_pct=115 if summary.losses else 100),
            "balanced": Parameters(allocation_bps=850, min_score=70),
            "aggressive": Parameters(allocation_bps=1000, volume_pct=140),
            "consensus": Parameters(votes=3),
        }
        return encode(asdict(changes[summary.agent]))


class RecordedHypotheses:
    def __init__(self, responses):
        self.responses = dict(responses)

    def recommend(self, summary):
        return self.responses[summary.key]


class Generator:
    def __init__(self, provider, calls=8, tokens=16000):
        require(type(provider) in (Rules, RecordedHypotheses), "offline research adapters only")
        require(type(calls) is type(tokens) is int and 0 <= calls <= 100 and 0 <= tokens <= 1000000,
                "invalid research budget")
        self.provider, self.calls, self.tokens = provider, calls, tokens

    def propose(self, summary):
        require(type(summary) is Training and summary.observations == len(summary.evidence) > 0,
                "training evidence required")
        budget = len(encode(asdict(summary))) + 512
        require(self.calls > 0 and self.tokens >= budget, "hypothesis budget exhausted")
        self.calls -= 1
        self.tokens -= budget
        response = self.provider.recommend(summary)
        require(type(response) is str and len(response.encode()) <= 512, "response too large")
        fields = json.loads(response)
        require(type(fields) is dict and fields.keys() == vars(Parameters()).keys()
                and encode(fields) == response, "invalid hypothesis schema")
        params = Parameters(**fields)
        change = {"conservative": "Scale by equity and require participation",
                  "balanced": "Require stronger evidence for pullbacks",
                  "aggressive": "Filter weak breakout participation",
                  "consensus": "Require unanimous entry support"}[summary.agent]
        hypothesis = dict(parent="strategy.1", training=asdict(summary), change=change,
                          proposed=fields, benefit="May reduce exposure to weak signals",
                          disadvantage="May miss advances or change turnover",
                          requirements=["chronological validation", "unseen test", "stress", "operator review"],
                          created=summary.cutoff)
        hypothesis["id"] = sha(encode(hypothesis))
        return hypothesis, Candidate(summary.agent, params, hypothesis["id"], summary.cutoff)
