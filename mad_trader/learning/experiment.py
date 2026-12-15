"""Single-use research books. Every decision uses the ordinary independent risk path."""

from dataclasses import asdict, dataclass
from datetime import timedelta

from ..accounting.journal import Ledger
from ..accounting.model import encode, number, sha
from ..domain import Portfolio, require
from ..execution.engine import Execution
from ..execution.model import Model
from ..execution.report import report
from ..intelligence.coordinator import Coordinator, Settings
from ..intelligence.providers import Deterministic, Failure, Recorded
from ..replay import SimulationClock
from ..risk.controller import RiskController
from ..risk.policy import defaults
from .analysis import analyze, passive
from .data import generate


@dataclass(frozen=True)
class Conditions:
    model: Model = Model()
    capital: str = "100"
    latency: int = 1
    common: bool = False
    fault: str = ""

    def __post_init__(self):
        require(type(self.model) is Model and number(self.capital, 2) > 0
                and type(self.latency) is int and 1 <= self.latency <= 9
                and type(self.common) is bool and self.fault in
                ("", "timeout", "failure", "stop", "interruption"), "invalid research settings")


def evaluate(path, spec, candidate=None, conditions=Conditions(), *, name="research", cancel=None):
    require(not path.exists(), "research requires fresh storage")
    data = generate(spec)
    symbol = spec.symbol
    instrument = data.discover(spec.opening, spec.opening)[0].instrument
    model, lag = conditions.model, conditions.model.report_seconds - 1
    ledger = Ledger(path)
    ledger.initialize(name, spec.opening, {symbol: instrument}, {p: conditions.capital for p in Portfolio})
    risk = RiskController(ledger, name, data)
    policies = defaults()
    if conditions.common:
        policies = {p: policies[Portfolio.BALANCED] for p in Portfolio}
    risk.start(spec.clock(spec.warmup, lag), profiles=policies, execution=model,
               research_version=candidate.version if candidate else None)
    engine = Execution(risk)
    coordinator = Coordinator(engine, Settings(deadline=conditions.latency), candidate=candidate)
    for i in range(10, 15):
        if cancel and cancel.is_set():
            raise InterruptedError("research canceled")
        now = spec.clock(i, lag)
        engine.tick(now)
        if i == 11 and conditions.fault in ("stop", "interruption"):
            if conditions.fault == "interruption":
                risk.interrupt()
                try:
                    Execution(RiskController(Ledger(path), name, data))
                except ValueError as exc:
                    require("OPERATOR_RECONCILIATION_REQUIRED" in str(exc), "unexpected interruption")
                else:
                    raise ValueError("unsafe process recovery")
            require(engine.halt(now)["status"] == "halted", "unconfirmed stop")
            break
        if i == 11 and spec.family == "corrected":
            engine.tick(SimulationClock(now.now + timedelta(seconds=15)))
        if i not in (10, 12):
            continue
        batch = coordinator.capture(symbol, now)
        adapter = Deterministic()
        if conditions.fault in ("timeout", "failure"):
            adapter = Recorded({r.key: Failure(conditions.fault) for r in batch[1].values()})
        answers = coordinator.respond(batch, adapter)
        due = spec.clock(i, lag + conditions.latency)
        engine.tick(due)
        coordinator.settle(batch, answers, due)
    summary = report(engine)
    rows = risk.audit()["events"]
    reference = passive(data, spec, model, conditions.capital, conditions.latency, last=i)
    metrics = analyze(summary, rows, reference)
    binding = dict(episode=asdict(spec), dataset=data.identity(), conditions=asdict(conditions),
                   policies={p.value: v.digest for p, v in policies.items()},
                   availability=[r.origin.available_at for r in data.data.observations],
                   opening=spec.opening, end=spec.clock(14, 20).now,
                   first_price=str(data.data.observations[0].bar.open.amount),
                   final_mark=str(data.mark(symbol, summary['at']).raw.bar.close.amount)
                   if data.mark(symbol, summary['at']).raw else None)
    return dict(matched=sha(encode(binding)), binding=binding, audit=summary["audit_digest"],
                version=candidate.version if candidate else "strategy.1", status=summary["status"],
                **metrics)
