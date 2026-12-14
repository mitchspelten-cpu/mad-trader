"""Deterministic synthetic Risk Center example. No orders or fills."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from ..accounting.demo import CHECKPOINTS, OPEN, market
from ..accounting.journal import Ledger
from ..accounting.model import Scope, encode, sha
from ..domain import Portfolio
from ..replay import SimulationClock
from .controller import RiskController, SyntheticHarness
from .policy import Proposal


def example():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "risk.sqlite"
        book = Ledger(path)
        data = market()
        run = "synthetic-risk"
        book.initialize(run, OPEN, {l.instrument_id: l.instrument for l in data.discover(OPEN, OPEN)})
        controller = RiskController(book, run, data)
        clock = SimulationClock(CHECKPOINTS[0])
        controller.start(clock)
        harness = SyntheticHarness(controller)
        cases = {}

        def intent(portfolio, key, quantity="0.5", stop="11.5"):
            return Proposal(Scope(run, portfolio), key, key, "S1", "buy",
                            quantity, "12", "0.01", stop)

        for portfolio in Portfolio:
            proposal = intent(portfolio, "compare", "1.5")
            decision = controller.evaluate(proposal, clock)
            cases[portfolio.value] = decision
            if decision["status"] == "authorized":
                controller.cancel(decision["permit"], proposal, clock)

        small = intent(Portfolio.CONSERVATIVE, "small")
        approved = cases["small_entry"] = controller.evaluate(small, clock)
        cases["dry_consumption"] = harness.consume(approved["permit"], small, clock)
        cases["replay"] = harness.consume(approved["permit"], small, clock)

        for key, quantity, stop in (("exposure", "4", "11.99"), ("cash", "10", "11.99"),
                                    ("daily_loss", "0.5", "8")):
            cases[key] = controller.evaluate(intent(Portfolio.CONSERVATIVE, key, quantity, stop), clock)

        expiring = intent(Portfolio.BALANCED, "expires")
        decision = controller.evaluate(expiring, clock)
        clock = clock.advance(clock.now + timedelta(seconds=30))
        cases["expiration"] = harness.consume(decision["permit"], expiring, clock)

        # Identical requests make the serialized winner independent of thread scheduling.
        barrier = Barrier(2)
        same = intent(Portfolio.AGGRESSIVE, "concurrent")

        def compete(_):
            barrier.wait(timeout=5)
            return controller.evaluate(same, clock)

        with ThreadPoolExecutor(max_workers=2) as pool:
            cases["race"] = sorted(pool.map(compete, range(2)), key=lambda r: r["sequence"])
        clock = clock.advance(clock.now + timedelta(seconds=30))
        cases["stale"] = controller.evaluate(intent(Portfolio.BALANCED, "stale"), clock)
        cases["stop"] = controller.halt(clock)
        restarted = RiskController(Ledger(path), run, data)
        cases["restart"] = restarted.evaluate(intent(Portfolio.CONSENSUS, "after"), clock)
        audit = restarted.audit()
        return {"mode": "synthetic authorization only", "currency": "USD",
                "orders": 0, "fills": 0, "cases": cases, "halted": audit["halted"],
                "generation": audit["generation"], "audit_digest": audit["digest"]}


def demonstrate():
    report = example()
    print(encode({"report": report, "sha256": sha(encode(report))}))
