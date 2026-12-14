"""Independently worked accounting examples and recovery tests."""

import json
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from mad_trader.accounting.demo import OPEN, CHECKPOINTS, market, scenario
from mad_trader.accounting.journal import Ledger
from mad_trader.accounting.model import Event, Scope, display
from mad_trader.accounting.valuation import combined, maximum_drawdown, value
from mad_trader.domain import Portfolio
from mad_trader.replay import timestamp


def event(name, kind, at=OPEN, **details):
    return Event(name, name, at, kind, details)


def cash(amount="100", ref="r", at=OPEN):
    return event(ref, "reserve_cash", at, instrument="S1", reservation=ref, amount=amount)


def fill(name="f", qty="1", price="10", fee="0", ref="r", kind="buy", at=OPEN):
    return event(name, kind, at, instrument="S1", reservation=ref, fill=name,
                 quantity=qty, price=price, fee=fee)


def sell_hold(qty, ref="s", at=OPEN):
    return event(ref, "reserve_sell", at, instrument="S1", reservation=ref, quantity=qty)


def release(ref, at=OPEN):
    return event("end-" + ref, "release", at, reservation=ref)


class Accounting(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "book.sqlite"
        self.db = Ledger(self.path)
        self.scope = Scope("experiment", Portfolio.BALANCED)
        self.market = market()
        self.registry = {l.instrument_id: l.instrument for l in self.market.discover(OPEN, OPEN)}
        self.db.initialize("experiment", OPEN, self.registry)

    def post(self, *records):
        return self.db.post(self.scope, *records)

    def read(self):
        return self.db.reconstruct(self.scope)

    def test_isolation_across_experiments_and_portfolios(self):
        self.db.initialize("second", OPEN, self.registry, {Portfolio.BALANCED: "25.03"})
        self.post(cash("10"), fill())
        for p in Portfolio:
            other = self.db.reconstruct(Scope("second", p))
            self.assertEqual(other.initial, F("25.03") if p == Portfolio.BALANCED else 100)
            self.assertFalse(other.lots or other.holds or other.fees)
            if p != Portfolio.BALANCED:
                self.assertEqual(self.db.reconstruct(Scope("experiment", p)).cash, 100)
        self.assertEqual(self.db.post(Scope("second", Portfolio.BALANCED), cash("10"), fill()).cash,
                         F("15.03"))

    def test_failed_initialization_is_atomic(self):
        with self.assertRaises(ValueError):
            self.db.initialize("x", OPEN, self.registry, {Portfolio.CONSENSUS: "0"})
        with self.assertRaises(ValueError):
            self.db.reconstruct(Scope("x", Portfolio.CONSERVATIVE))
        self.db.initialize("x", OPEN, self.registry)

    def test_insufficient_cash_and_duplicate_hold(self):
        held = self.post(cash("80"))
        self.assertEqual((held.cash, held.reserved, held.available), (100, 80, 20))
        for bad in (cash("20.01", "r2"), fill(price="80", fee="0.01"),
                    replace(cash(), event_id="other", key="other")):
            with self.assertRaises(ValueError):
                self.post(bad)
            self.assertEqual(self.read(), held)
        self.assertEqual(self.post(release("r")).available, 100)

    def test_insufficient_shares_and_partial_release(self):
        self.post(cash(), fill(), sell_hold("0.75"))
        with self.assertRaises(ValueError):
            self.post(sell_hold("0.26", "s2"))
        with self.assertRaises(ValueError):
            self.post(fill("bad", "0.76", ref="s", kind="sell"))
        state = self.post(fill("ok", "0.25", ref="s", kind="sell"))
        self.assertEqual(state.sell_reserved("S1"), F("0.5"))
        self.assertEqual(self.post(release("s")).sell_reserved("S1"), 0)

    def test_event_and_fill_idempotency(self):
        state = self.post(cash(), fill())
        self.assertEqual(self.post(cash(), fill()), state)
        for bad in (replace(fill(), key="other"), replace(fill(), key="other", event_id="other"),
                    fill(price="12"), replace(fill(), event_id="new")):
            with self.assertRaises(ValueError):
                self.post(bad)
            self.assertEqual(self.read().state_digest, state.state_digest)

    def test_invalid_inputs_and_unsupported_assets(self):
        for text in ("NaN", "-1", "inf", "0.000000001", "0", "1e2"):
            with self.assertRaises(ValueError):
                self.post(cash(), fill(qty=text))
        for bad in (lambda: cash(0.1), lambda: replace(cash(), version=2),
                    lambda: replace(cash(), currency="EUR"),
                    lambda: self.post(replace(cash(), payload={**cash().payload, "instrument": "BAD"}))):
            with self.assertRaises(ValueError):
                bad()
        self.assertEqual(self.read().sequence, 1)

    def test_concurrent_reservations_cannot_overspend(self):
        barrier = Barrier(2)

        def compete(name):
            writer = Ledger(self.path)
            barrier.wait(timeout=5)
            try:
                writer.post(self.scope, cash("60", name))
                return "accepted"
            except ValueError as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(compete, ["left", "right"]))
        self.assertCountEqual(outcomes, ["accepted", "insufficient available cash"])
        self.assertEqual(self.read().available, 40)

    def test_atomic_failure_after_first_write(self):
        before = self.read()
        with self.assertRaisesRegex(ValueError, "insufficient reservation"):
            self.post(cash("5"), fill())
        self.assertEqual(self.read(), before)
        self.assertEqual(len(self.db.history(self.scope)), 1)

    def test_fifo_fee_allocation_and_exact_disposals(self):
        # 3 shares for 30.01, then 2 for 40.02. Sell one plus three.
        self.post(cash(), fill("a", "3", "10", "0.01"), fill("b", "2", "20", "0.02"),
                  release("r"), sell_hold("4"))
        first = self.post(fill("c", "1", "15", "0.01", "s", "sell"))
        self.assertEqual(first.realized, F("14.99") - F(3001, 300))
        state = self.post(fill("d", "3", "15", "0.02", "s", "sell"))
        self.assertEqual(state.cash, F("89.94"))
        self.assertEqual(state.realized, F("9.95"))
        self.assertEqual(state.transaction_costs, F("0.06"))
        self.assertEqual(state.basis("S1"), F("20.01"))
        self.assertEqual(state.lots["S1"][0].fill, "b")

    def test_subcent_residuals_and_rounding(self):
        state = self.post(cash(), fill(qty="0.5", price="0.01"))
        self.assertEqual((state.cash, state.settled, state.residual),
                         (F("99.995"), 100, -F("0.005")))
        self.assertEqual(state.available, 0)
        state = self.post(fill("p2", "0.5", "0.02"), release("r"))
        self.assertEqual((state.settled, state.residual), (F("99.98"), F("0.005")))
        self.assertEqual(display(state.cash), "99.99")
        self.assertEqual(display(F("-0.005")), "-0.01")
        state = self.post(cash("1", "tiny"), fill("p3", "0.00000001", "0.00000001", ref="tiny"))
        self.assertEqual(state.cash, F("99.985") - F(1, 10**16))
        state.reconcile()

    def test_compensating_fee_and_historical_sequence(self):
        old = self.post(cash("11"), fill(fee="0.02"), release("r"))
        state = self.post(event("fix", "correct_fee", fill="f", fee="0.01", reason="fixture error"))
        self.assertEqual(state.cash - old.cash, F("0.01"))
        self.assertEqual(state.transaction_costs, F("0.01"))
        self.assertEqual(self.db.reconstruct(self.scope, OPEN, old.sequence), old)
        with self.assertRaises(ValueError):
            self.post(cash("1", "late", OPEN - timedelta(seconds=1)))

    def test_split_reverse_and_precision(self):
        self.post(cash("10"), fill())
        at = CHECKPOINTS[0]
        record = event("split", "split", at, instrument="S1", action="a", ratio="2",
                       effective="2026-03-06T14:35:01Z")
        after = self.post(record)
        self.assertEqual((after.quantity("S1"), after.basis("S1"), after.average_cost("S1")), (2, 10, 5))
        with self.assertRaises(ValueError):
            self.post(replace(record, key="dup", event_id="dup"))
        reverse = event("back", "split", CHECKPOINTS[1], instrument="S1", action="b",
                        ratio="0.25", effective="2026-03-09T13:35:01Z")
        after = self.post(reverse)
        self.assertEqual((after.quantity("S1"), after.basis("S1")), (F("0.5"), 10))
        with self.assertRaisesRegex(ValueError, "fractional entitlement"):
            self.post(event("tiny", "split", CHECKPOINTS[2], instrument="S1", action="tiny",
                            ratio="0.00000001", effective="2026-03-10T13:35:01Z"))
        self.assertEqual(self.read(), after)

    def test_late_split_and_correction(self):
        self.post(cash("10"), fill())
        details = dict(instrument="S1", action="split", ratio="2", effective="2026-03-06T14:35:01Z")
        with self.assertRaises(ValueError):
            self.post(event("late", "split", CHECKPOINTS[1], **details))
        old = self.post(event("late", "reconcile_split", CHECKPOINTS[1], **details, reason="late"))
        updated = self.post(event("correct", "reconcile_split", CHECKPOINTS[2],
                                  **{**details, "ratio": "3"}, reason="corrected ratio"))
        self.assertEqual(updated.quantity("S1"), 3)
        self.assertEqual(self.db.reconstruct(self.scope, CHECKPOINTS[1]), old)
        self.post(cash("10", "more", CHECKPOINTS[3]), fill("new", ref="more", at=CHECKPOINTS[3]))
        with self.assertRaisesRegex(ValueError, "intervening"):
            self.post(event("second", "reconcile_split", CHECKPOINTS[3], **details, reason="late"))

    def test_dividend_historical_ownership_and_paid_correction(self):
        self.post(cash("10"), fill(), sell_hold("1"),
                  fill("sale", ref="s", kind="sell", at=CHECKPOINTS[1]))
        self.post(event("late", "announce", CHECKPOINTS[2], action="d", instrument="S1",
                        effective="2026-03-06T14:35:01Z", rate="0.25"))
        earned = self.post(event("earn", "entitle", CHECKPOINTS[2], action="d"))
        self.assertEqual((earned.quantity("S1"), earned.receivable, earned.cash), (0, F("0.25"), 100))
        paid = self.post(event("receipt", "pay", CHECKPOINTS[2], action="d"))
        self.assertEqual((paid.receivable, paid.cash), (0, F("100.25")))
        with self.assertRaises(ValueError):
            self.post(event("twice", "pay", CHECKPOINTS[2], action="d"))
        corrected = self.post(event("fix", "correct_dividend", CHECKPOINTS[3],
                                    action="d", rate="0.20", reason="restatement"))
        self.assertEqual(corrected.cash, F("100.20"))
        self.assertEqual(self.db.reconstruct(self.scope, CHECKPOINTS[2]), paid)

    def test_restart_and_independent_rebuild(self):
        final = self.post(*scenario("0.5"))
        restarted = Ledger(self.path)
        self.assertEqual(restarted.reconstruct(self.scope), final)
        clone = Ledger(self.path.with_name("copy.sqlite"))
        clone.initialize("experiment", OPEN, self.registry)
        rebuilt = clone.post(self.scope, *restarted.history(self.scope)[1:])
        self.assertEqual((final.event_digest, final.state_digest),
                         (rebuilt.event_digest, rebuilt.state_digest))

    def test_process_exit_mid_transaction(self):
        before = self.post(cash("20"))
        code = """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("BEGIN IMMEDIATE")
db.execute("UPDATE heads SET projection='corrupt'")
os._exit(37)
"""
        result = subprocess.run([sys.executable, "-B", "-c", code, str(self.path)])
        self.assertEqual(result.returncode, 37)
        self.assertEqual(Ledger(self.path).reconstruct(self.scope), before)

    def test_projection_corruption_blocks_read_and_write(self):
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE heads SET projection='{}'")
        with self.assertRaisesRegex(ValueError, "projection mismatch"):
            self.read()
        with self.assertRaises(ValueError):
            self.post(cash())

    def test_immutable_journal_and_chain_verification(self):
        with sqlite3.connect(self.path) as db:
            for stmt in ("DELETE FROM journal", "UPDATE journal SET chain='x'"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(stmt)
            db.execute("DROP TRIGGER immutable_update")
            db.execute("UPDATE journal SET chain='bad'")
        with self.assertRaisesRegex(ValueError, "chain"):
            self.read()

    def test_accounting_performance_and_exposure(self):
        self.post(*scenario("0.5"))
        series = [value(self.db, self.scope, self.market, t) for t in CHECKPOINTS]
        self.assertEqual([v.equity for v in series], list(map(F, ["102.23","104.23","103.33","103.33"])))
        last = series[-1]
        self.assertEqual(last.state.cash, F("88.83"))
        self.assertEqual(last.invested, F("14.50"))
        self.assertEqual(last.net, F("3.33"))
        self.assertEqual(last.total_return, F(333, 10000))
        self.assertEqual(last.gross_exposure, F(1450, 10333))
        self.assertEqual(last.state.realized, F("6.97") - F("4.01") - F("4.22") * F(2,7))
        self.assertEqual(last.unrealized, F("14.50") - F("10.01") - F("4.22") * F(5,7))
        self.assertEqual(maximum_drawdown(series), F(90, 10423))
        others = [value(self.db, Scope("experiment", p), self.market, last.at) for p in Portfolio]
        self.assertEqual(combined(others), F("403.33"))
        with self.assertRaises(ValueError):
            combined([last]*4)

    def test_unavailable_marks_and_unapplied_split(self):
        self.post(cash("10"), fill())
        for at, problem in [(CHECKPOINTS[0]-timedelta(seconds=1), "missing"),
                            (OPEN+timedelta(minutes=11), "stale"),
                            (CHECKPOINTS[1], "split_reconciliation"),
                            (OPEN+timedelta(days=10), "unsealed")]:
            result = value(self.db, self.scope, self.market, at)
            self.assertEqual(result.problems["S1"], problem)
            self.assertIsNone(result.equity)
            self.assertIsNone(result.total_return)
            self.assertIsNone(maximum_drawdown([result]))

    def test_historical_valuation_uses_raw_and_preserves_receipt(self):
        records = scenario("0.5")
        self.post(*records[:11])
        early = value(self.db, self.scope, self.market, CHECKPOINTS[0])
        self.post(*records[11:])
        self.assertEqual(value(self.db, self.scope, self.market, CHECKPOINTS[0]), early)
        self.assertEqual(early.marks["S1"].raw.bar.close.amount, 12)
        self.assertEqual(early.marks["S1"].raw.origin.source, "synthetic-accounting")

    def test_sold_position_still_requires_earned_dividend(self):
        self.post(*scenario("0.5")[:12])
        at = CHECKPOINTS[2]
        self.post(sell_hold("0.5", at=at), fill("exit", "0.5", "7", ref="s", kind="sell", at=at))
        missing = value(self.db, self.scope, self.market, at)
        self.assertIsNone(missing.equity)
        self.assertEqual(missing.problems["S1"], "dividend_reconciliation")
        self.post(event("earned", "entitle", at, action="A2"))
        earned = value(self.db, self.scope, self.market, at)
        self.assertEqual(earned.state.receivable, F("0.10"))
        self.assertEqual(earned.equity, F("103.33"))


class DemoTests(unittest.TestCase):
    def test_offline_portfolio_cli(self):
        script = """
import runpy, sys
def deny(name, args):
    if name.startswith('socket.'):
        raise SystemExit(88)
sys.addaudithook(deny)
sys.argv = ['mad_trader', 'portfolio']
runpy.run_module('mad_trader', run_name='__main__')
"""
        cmd = [sys.executable, "-B", "-c", script]
        root = Path(__file__).resolve().parents[1]
        output = subprocess.check_output(cmd, cwd=root)
        self.assertEqual(output, subprocess.check_output(cmd, cwd=root))
        report = json.loads(output)["report"]
        self.assertEqual(report["combined_equity_independent_simulations"], "414.32")
        self.assertTrue(all(p["reconciled"] for p in report["portfolios"]))
