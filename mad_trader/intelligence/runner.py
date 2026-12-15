"""Matched offline experiments over the Task 006 simulation coordinator."""

from dataclasses import asdict
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from ..accounting.journal import Ledger
from ..accounting.model import encode, sha
from ..domain import Portfolio, require
from ..execution.engine import Execution
from ..execution.model import Model
from ..execution.report import report
from ..risk.controller import RiskController
from ..risk.policy import defaults
from .coordinator import Coordinator, Settings
from .providers import Deterministic, Failure, Recorded, Reply
from .scenario import OPEN, clock, tape
from .strategy import AGENTS, decide


def compare(summary, rounds):
    result = {}
    for p in summary["portfolios"]:
        name = p["portfolio"]
        decisions = p["decisions"]
        abstain = sum(r["final"][name]["action"] == "ABSTAIN" for r in rounds)
        volume = sum((F(f["quantity"]) * F(f["price"]) for f in p["fills"]), F())
        result[name] = dict(
            net_return=p["ending"] / p["starting"] - 1 if p["ending"] is not None else None,
            turnover=volume / p["starting"], abstention_rate=F(abstain, len(rounds)) if rounds else None,
            veto_rate=F(p["vetoes"], len(decisions)) if decisions else None,
            **{k: p[k] for k in ("starting", "ending", "realized", "unrealized", "max_drawdown",
                                 "fees", "spread", "slippage", "exposure", "trade_count", "fill_count",
                                 "win_rate", "policy", "reconciled")})
    # Matched decision clock, constant principal and no cash yield or transactions.
    cash = [dict(at=r["at"], equity=100) for r in rounds]
    result["cash_only"] = dict(history=cash, reconciled=all(x["equity"] == 100 for x in cash),
                               starting=100, ending=100, net_return=0, realized=0, unrealized=0,
                               max_drawdown=0, turnover=0, fees=0, spread=0, slippage=0,
                               exposure=0, trade_count=0, fill_count=0, win_rate=None, veto_rate=None,
                               abstention_rate=None)
    return result


def experiment(path, *, capital=None, common=False, records=None, unsafe=False,
               settings=Settings(), end=28):
    data = tape()
    ledger = Ledger(path)
    name = "matched"
    ledger.initialize(name, OPEN, {"S1": data.discover(OPEN, OPEN)[0].instrument}, capital)
    risk = RiskController(ledger, name, data)
    policies = defaults()
    if common:
        policies = {p: policies[Portfolio.BALANCED] for p in Portfolio}
    # The first eleven bars are research warm-up, before execution registration.
    risk.start(clock(11), profiles=policies, execution=Model())
    engine = Execution(risk)
    coordinator = Coordinator(engine, settings)
    adapter = Deterministic() if records is None else Recorded(records)
    for index in range(12, end + 1):
        now = clock(index)
        engine.tick(now)
        batch = coordinator.capture("S1", now)
        if batch is None:
            continue
        if unsafe:
            adapter = Recorded({r.key: Reply(encode(asdict(decide(
                r, "BUY", "unsafe", 99, "5", "10.10", "9.80", "0.01"))))
                for a, r in batch[1].items() if a in AGENTS})
        responses = coordinator.respond(batch, adapter)
        due = clock(index, settings.deadline)
        engine.tick(due)
        coordinator.settle(batch, responses, due)
    summary = report(engine)
    audit = risk.audit()
    rows = audit["events"]
    first = [r for r in rows if r["status"] == "first_round"]
    final = [r for r in rows if r["status"] == "debate"]
    votes = sum(r["poll"]["majority"] in ("BUY", "REDUCE_ONLY", "HOLD") for r in final)
    execution = {p["portfolio"]: dict(fills=p["fills"], orders=p["orders"], risk=p["decisions"])
                 for p in summary["portfolios"]}
    missing = any(r["evidence"]["regime"] == "insufficient" for r in first)
    return dict(provider=adapter.identity, status="incomplete" if missing else summary["status"],
                missing_evidence=missing, config=asdict(settings),
                policy_mode="common_balanced" if common else "individual", audit=audit["digest"],
                binding=summary["binding"], first=first, rounds=final, execution=execution,
                comparison=compare(summary, final), agreement=F(votes, len(final)) if final else None)


def recordings(result):
    records = {}
    for row in result["first"]:
        for name, decision in row["initial"].items():
            reason = decision["reasons"][0]
            latency = row["latency"][name]
            failure = reason in ("timeout", "failure", "budget", "missing_response", "invalid", "late")
            records[decision["decision_id"]] = (Failure(reason, latency) if failure
                                                else Reply(encode(decision), latency))
    return records


def outcomes(result):
    """Provider identity changes the audit chain. Compare economic facts separately."""
    fills = {k: [[f[x] for x in ("at", "side", "price", "quantity", "fee", "protective")]
                 for f in v["fills"]] for k, v in result["execution"].items()}
    decisions = {k: [[d["status"], d["reasons"], d["metrics"]] for d in v["risk"]]
                 for k, v in result["execution"].items()}
    return sha(encode([result["comparison"], fills, decisions,
                       [r["initial"] for r in result["first"]], result["rounds"]]))


def example():
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        baseline = experiment(folder / "profiles")
        replay = experiment(folder / "replay", records=recordings(baseline))
        require(outcomes(replay) == outcomes(baseline), "recorded outputs diverged")
        common = experiment(folder / "common", common=True)
        unsafe = experiment(folder / "unsafe", unsafe=True, end=12)
        return dict(mode="offline synthetic research", currency="USD", individual=baseline,
                    matched_policy=common, unsafe_mock=unsafe,
                    replay=dict(provider=replay["provider"], verified=True, audit=replay["audit"],
                                outcomes=outcomes(replay)))


def demonstrate():
    result = example()
    print(encode(dict(report=result, sha256=sha(encode(result)))))
