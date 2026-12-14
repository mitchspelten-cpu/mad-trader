"""Regression coverage for the version 1 offline contracts."""

import json
import subprocess
import sys
import unittest
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal as D, localcontext
from pathlib import Path
from tempfile import TemporaryDirectory

from mad_trader.domain import (
    Action, AssetClass, Authorization, Currency, ExperimentManifest, Money, Portfolio,
    Price, Quantity, RiskDecision, SimulatedFill, SimulatedOrder, StrategyProposal,
)
from mad_trader.replay import (
    SimulationClock, canonical, digest, read_bars, replay, timestamp, visible_bars,
)
from mad_trader.stop import EmergencyStop


ROOT = Path(__file__).resolve().parents[1]
LINES = (ROOT / "mad_trader/data/synthetic.jsonl").read_text().splitlines()
START = timestamp("2026-01-05T14:30:00Z")
END = timestamp("2026-01-05T14:41:00Z")
BARS = visible_bars(read_bars(LINES), END)
INPUT = "48d89ae5a70721bdb6a5bac8c69095de5bb08afcb66667dfd1d7dc2ac7ad643d"
OUTPUT = "351b4926f71590708eb6899eabe500d33cfd19a827fb782b29122b997121e430"
RUN = ExperimentManifest("test", START, END, INPUT)
USD = Currency.USD


def events(bars=BARS, manifest=RUN):
    return list(replay(bars, manifest, SimulationClock(START)))


class DomainTests(unittest.TestCase):
    def test_independent_portfolios(self):
        balances = RUN.initial_balances()
        self.assertEqual({p.value for p in balances},
                         {"conservative", "balanced", "aggressive", "consensus"})
        self.assertEqual(set(balances.values()), {Money(D("100"), USD)})
        balances[Portfolio.BALANCED] = Money(D("25"), USD)
        self.assertEqual(balances[Portfolio.CONSENSUS].amount, D(100))
        changed = replace(RUN, starting_capital=Money(D("12.34"), USD))
        self.assertEqual(changed.initial_balances()[Portfolio.AGGRESSIVE].amount, D("12.34"))

    def test_decimal_precision_and_currency(self):
        with localcontext() as context:
            context.prec = 2
            q = Quantity(D("0.12345678"))
            self.assertEqual(q.shares, D("0.12345678"))
            self.assertEqual(canonical(q), b'{"shares":"0.12345678","version":1}\n')
            self.assertEqual(canonical(Price(D("10.10"), USD)), canonical(Price(D("10.1"), USD)))
        for invalid in [0.1, True, D("-1"), D("0"), D("NaN"), D("sNaN"), D("Infinity"),
                        D("-Infinity"), D("0.000000001")]:
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                Quantity(invalid)
        with self.assertRaises(ValueError):
            Price(D("12.3"), "EUR")
        with self.assertRaises(ValueError):
            Money(D("0.001"), USD)

    def test_manifest_validation(self):
        for changes in (dict(version=2), dict(start=END), dict(interval_seconds=True),
                        dict(as_of=datetime(2026, 1, 1)), dict(input_sha256="bad"),
                        dict(starting_capital=Money(D("-5"), USD)), dict(experiment_id=" ")):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(RUN, **changes)

    def test_trade_records_are_only_validated_values(self):
        q = Quantity(D("0.25"))
        proposal = StrategyProposal("p", Portfolio.BALANCED, BARS[0].instrument,
                                    Action.BUY, q, END, START, "synthetic")
        decision = RiskDecision("d", proposal, True, END, "fixture")
        permit = Authorization("a", decision, END + timedelta(seconds=1), 0)
        order = SimulatedOrder("o", permit, END)
        fill = SimulatedFill("f", order, END, BARS[0].close, q)
        self.assertIn(b'"shares":"0.25"', canonical(fill))
        for record, changes in [
            (proposal, dict(action="short")), (proposal, dict(evidence_available_at=permit.expires_at)),
            (decision, dict(decided_at=START)), (decision, dict(approved=1)),
            (permit, dict(decision=replace(decision, approved=False))),
            (order, dict(submitted_at=permit.expires_at)),
            (fill, dict(quantity=Quantity(D("0.26")))), (fill, dict(filled_at=START)),
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(record, **changes)


class ReplayTests(unittest.TestCase):
    def test_order_and_golden_hashes(self):
        self.assertEqual(digest(BARS), INPUT)
        result = events(reversed(BARS))
        self.assertEqual([e.sequence for e in result], [1, 2, 3, 4])
        self.assertEqual([e.bar.instrument.symbol for e in result], ["FUND", "SYN", "FUND", "SYN"])
        self.assertEqual({e.bar.instrument.asset for e in result}, {AssetClass.ETF, AssetClass.STOCK})
        self.assertEqual(digest(result), OUTPUT)

    def test_future_and_late_data(self):
        cutoff = BARS[1].available_at
        early = replace(RUN, as_of=cutoff, input_sha256=digest(BARS[:2]))
        late = replace(BARS[-1], available_at=END + timedelta(days=1))
        self.assertEqual(events(BARS[:2], early), events(BARS + [late], early))
        self.assertEqual(events()[:2], events(BARS, early))
        self.assertEqual(events(BARS + [late]), events())
        with self.assertRaisesRegex(ValueError, "future information"):
            SimulationClock(BARS[0].end).observe(BARS[0])

    def test_clock(self):
        clock = SimulationClock(START)
        self.assertEqual(clock.advance(START), clock)
        with self.assertRaises(ValueError):
            clock.advance(END).advance(START)
        with self.assertRaises(ValueError):
            list(replay(BARS, RUN, SimulationClock(END)))

    def test_configurable_interval(self):
        bars = [replace(BARS[0], interval_seconds=60)]
        manifest = replace(RUN, interval_seconds=60, input_sha256=digest(bars))
        self.assertEqual(events(bars, manifest)[0].bar.end, START + timedelta(minutes=1))
        with self.assertRaisesRegex(ValueError, "interval mismatch"):
            events(bars, replace(manifest, interval_seconds=300))

    def test_reject_before_first_emission(self):
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            next(replay(BARS[:-1], RUN, SimulationClock(START)))
        repeated = BARS + [BARS[-1]]
        with self.assertRaisesRegex(ValueError, "duplicate bar"):
            next(replay(repeated, replace(RUN, input_sha256=digest(repeated)), SimulationClock(START)))

    def test_invalid_input(self):
        valid = json.loads(LINES[0])
        for key, value in [
            ("version", 2), ("leveraged", True), ("asset", "option"), ("currency", "EUR"),
            ("symbol", ""), ("high", "0.5"), ("close", "NaN"), ("low", "Infinity"),
            ("volume", "-1"), ("open", 0.1), ("interval_seconds", 0),
            ("start", "2026-02-30T00:00:00Z"), ("start", "2026-01-05T14:35:00"),
            ("available_at", valid["start"]), ("unexpected", True),
        ]:
            with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, "line 1"):
                list(read_bars([json.dumps({**valid, key: value})]))
        for key in valid:
            row = valid.copy()
            del row[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                list(read_bars([json.dumps(row)]))
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            list(read_bars(['{"asset":"stock","asset":"etf"}']))

    def test_demo_twice(self):
        command = [sys.executable, "-B", "-m", "mad_trader"]
        first = subprocess.check_output(command, cwd=ROOT)
        self.assertEqual(first, subprocess.check_output(command, cwd=ROOT))
        self.assertEqual(first, b"".join(map(canonical, events())) +
                         f"input_sha256={INPUT}\nevents_sha256={OUTPUT}\n".encode())


class StopTests(unittest.TestCase):
    def test_persistent_stop_and_no_restart(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "run.sqlite"
            guard = EmergencyStop(path)
            self.assertTrue(guard.stopped)
            guard.start_new_run()
            self.assertFalse(guard.stopped)
            stream = replay(BARS, RUN, SimulationClock(START), stop=guard)
            self.assertEqual(next(stream).sequence, 1)
            operator = EmergencyStop(path)
            self.assertTrue(operator.stopped)
            operator.halt()
            with self.assertRaisesRegex(RuntimeError, "halted"):
                next(stream)
            self.assertTrue(guard.stopped)
            with self.assertRaises(FileExistsError):
                EmergencyStop(path).start_new_run()

    def test_missing_or_corrupt_state_fails_closed(self):
        with TemporaryDirectory() as folder:
            for name in ("missing", "corrupt"):
                path = Path(folder) / name
                guard = EmergencyStop(path)
                guard.start_new_run()
                if name == "missing":
                    path.unlink()
                else:
                    path.write_bytes(b"bad database")
                self.assertTrue(guard.stopped)
