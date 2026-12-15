"""Scripted offline replay. The runner never synthesizes terminal sales."""

from pathlib import Path
from tempfile import TemporaryDirectory

from ..accounting.journal import Ledger
from ..accounting.model import Scope, encode, sha
from ..domain import Portfolio, require
from ..replay import SimulationClock
from ..risk.controller import RiskController
from ..risk.policy import Proposal
from .engine import Execution
from .model import Model
from .report import report
from .scenario import OPEN, SCRIPT, clock, market


def run_script(path, provider, steps, model=Model(), halt=False, restart=None):
    experiment = "synthetic-run"
    try:
        ledger = Ledger(path)
        ledger.initialize(experiment, OPEN, {l.instrument_id: l.instrument
                                            for l in provider.discover(OPEN, OPEN)})
        risk = RiskController(ledger, experiment, provider)
        risk.start(SimulationClock(OPEN), execution=model)
        engine = Execution(risk)
        verified = []
        for index, (now, proposals) in enumerate(steps, 1):
            engine.tick(now)
            for portfolio in Portfolio:
                for key, *terms in proposals:
                    proposal = Proposal(Scope(experiment, portfolio), key, key, *terms)
                    decision = risk.evaluate(proposal, now)
                    if decision["status"] == "authorized":
                        engine.submit(decision["permit"], proposal, now)
            if index == restart:
                before = report(engine)
                risk = RiskController(Ledger(path), experiment, provider)
                engine = Execution(risk)
                require(before == report(engine), "restart mismatch")
                verified.append(index)
        if halt:
            receipt = engine.halt(now)
            if receipt["status"] == "STOP_UNCONFIRMED":
                return dict(status="failed", error=receipt["status"])
            engine = Execution(RiskController(Ledger(path), experiment, provider))
            require(engine.tick(now)["status"] == "halted", "stop lost")
        return dict(report(engine), restart_checks=verified)
    except Exception as error:
        return dict(status="failed", error=type(error).__name__, detail=str(error))


def scenario():
    with TemporaryDirectory() as folder:
        return run_script(Path(folder) / "simulation.sqlite", market(),
                          [(clock(i), SCRIPT.get(i, [])) for i in range(1, 11)],
                          halt=True, restart=2)


def demonstrate():
    result = scenario()
    print(encode({"report": result, "sha256": sha(encode(result))}))
    if result["status"] == "failed":
        raise SystemExit(1)
