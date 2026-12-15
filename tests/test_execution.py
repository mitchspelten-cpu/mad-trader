"""Offline economic invariants and adversarial transaction boundaries."""

import json
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from mad_trader.accounting.evidence import market as income
from mad_trader.accounting.journal import Ledger
from mad_trader.accounting.model import Event, Scope, encode, sha
from mad_trader.domain import Currency, Portfolio, Price
from mad_trader.execution.engine import Execution
from mad_trader.execution.model import Model
from mad_trader.execution.report import report
from mad_trader.execution.runner import run_script
from mad_trader.execution.scenario import OPEN, SCRIPT, clock, market
from mad_trader.market.calendar import SyntheticCalendar
from mad_trader.market.provider import SyntheticProvider
from mad_trader.replay import SimulationClock, timestamp
from mad_trader.risk.controller import RiskController, SyntheticHarness
from mad_trader.risk.policy import Proposal
from mad_trader.risk.store import Run


C = Portfolio.CONSERVATIVE
SCOPE = Scope("test", C)
BUY = Proposal(SCOPE, "stock", "stock", *SCRIPT[1][1][1:])


def revised(index, **changes):
    source = market()
    bars = list(source.data.observations)
    row = bars[index - 1]
    fields = {k: Price(Decimal(v), Currency.USD) if k != "volume" else Decimal(v)
              for k, v in changes.items()}
    bars[index - 1] = replace(row, bar=replace(row.bar, **fields))
    return SyntheticProvider(replace(source.data, observations=tuple(bars)))


class EngineTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "execution.sqlite"

    def start(self, model=Model(), data=None):
        self.data = data or market()
        self.ledger = Ledger(self.path)
        self.ledger.initialize("test", OPEN, {l.instrument_id: l.instrument
                                              for l in self.data.discover(OPEN, OPEN)})
        self.risk = RiskController(self.ledger, "test", self.data)
        self.risk.start(SimulationClock(OPEN), execution=model)
        self.engine = Execution(self.risk)
        self.tick(1)

    def state(self, scope=SCOPE):
        return self.ledger.reconstruct(scope)

    def rows(self, status):
        return [r for r in self.risk.audit()["events"] if r["status"] == status]

    def tick(self, i):
        return self.engine.tick(clock(i))

    def submit(self, proposal=BUY, i=1):
        row = self.risk.evaluate(proposal, clock(i))
        self.assertEqual(row["status"], "authorized", row.get("reasons"))
        return self.engine.submit(row["permit"], proposal, clock(i))["order"]

    def test_exact_handoff_and_replay(self):
        self.start()
        token = self.risk.evaluate(BUY, clock(1))["permit"]
        before = self.state()
        self.assertEqual(before.reserved, F("5.06"))
        for key, proposal in [(object(), BUY), (token, replace(BUY, quantity="1")),
                              (token, replace(BUY, scope=Scope("test", Portfolio.BALANCED)))]:
            self.assertEqual(self.engine.submit(key, proposal, clock(1))["status"], "rejected")
        self.engine.submit(token, BUY, clock(1))
        self.assertEqual(self.state(), before)
        self.assertEqual(self.engine.submit(token, BUY, clock(1))["status"], "rejected")
        self.assertEqual([r["order"]["state"] for r in self.rows("order")],
                         ["authorized", "submitted", "pending"])
        self.assertIn("PENDING", self.risk.evaluate(replace(BUY, intent_id="b", proposal_id="b"),
                                                    clock(1))["reasons"])

    def test_harness_has_no_order_authority(self):
        self.start()
        token = self.risk.evaluate(BUY, clock(1))["permit"]
        SyntheticHarness(self.risk).consume(token, BUY, clock(1))
        self.assertEqual(self.engine.submit(token, BUY, clock(1))["status"], "rejected")
        self.tick(2)
        self.assertFalse(self.rows("fill"))
        self.assertEqual(self.state().available, 100)

    def test_transaction_rolls_back_handoff(self):
        self.start()
        token = self.risk.evaluate(BUY, clock(1))["permit"]
        with patch.object(Run, "transition", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.engine.submit(token, BUY, clock(1))
        self.assertFalse(self.rows("consumed"))
        self.assertEqual(self.engine.submit(token, BUY, clock(1))["order"]["state"], "pending")

    def test_partial_liquidity_and_restart(self):
        self.start()
        self.submit()
        self.tick(1)
        self.assertFalse(self.rows("fill"))
        self.tick(2)
        self.assertEqual(self.state().cash, F("97.485"))
        self.assertEqual(self.state().reserved, F("2.545"))
        self.assertEqual(self.state().quantity("S1"), F("0.25"))
        first = self.rows("fill")[0]
        self.assertEqual([first[k][11:19] for k in ("modeled_at", "available_at", "at")],
                         ["14:40:00", "14:40:01", "14:40:02"])
        self.engine = Execution(RiskController(Ledger(self.path), "test", market()))
        self.tick(2)
        self.tick(3)
        self.assertEqual(len(self.rows("fill")), 2)
        self.assertEqual(self.state().quantity("S1"), F("0.5"))
        self.assertEqual(self.state().cash, F("94.98"))
        self.assertEqual(self.state().reserved, 0)
        self.assertEqual(self.state().transaction_costs, F("0.01"))
        samples = [r["metrics"] for r in self.rows("sample")
                   if r["portfolio"] == C.value and r["cause"] == "fill"]
        self.assertEqual([m["entries"] for m in samples], [1, 1])
        self.assertEqual(F(samples[0]["pending_risk"]), F("0.17525"))
        # 0.5 * (10 - 9.5 + 0.1 + 0.019) plus fixed fee.
        self.assertEqual(F(samples[1]["open_risk"]), F("0.3195"))

    def test_execution_rollback_after_posting(self):
        self.start()
        self.submit()
        before = self.state()
        with patch("mad_trader.execution.book.Book.protect", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.tick(2)
        self.assertEqual(self.state(), before)
        self.assertFalse(self.rows("fill"))
        self.tick(2)
        self.assertEqual(len(self.rows("fill")), 1)

    def test_expiration(self):
        self.start(Model(lifetime_seconds=300))
        self.submit()
        self.tick(2)
        self.assertEqual(self.rows("order")[-1]["order"]["state"], "expired")
        self.assertEqual(self.state().available, 100)

    def test_cancel_partial_preserves_guard(self):
        self.start()
        order = self.submit()
        self.tick(2)
        guard = next(o for o in report(self.engine)["portfolios"][0]["orders"] if o["protective"])
        self.assertEqual(F(guard["remaining"]), F("0.25"))
        self.assertEqual(self.engine.cancel(guard["id"], clock(2))["status"], "rejected")
        self.engine.cancel(order["id"], clock(2))
        self.tick(3)
        self.assertEqual(self.state().quantity("S1"), F("0.25"))
        self.assertEqual(self.state().reserved, 0)

    def test_latency_and_no_skips(self):
        self.start(Model(submit_seconds=299))
        self.submit()
        with self.assertRaisesRegex(ValueError, "skipped"):
            self.tick(3)
        self.tick(2)
        self.assertFalse(self.rows("fill"))
        self.tick(3)
        self.assertEqual(len(self.rows("fill")), 1)

    def test_price_boundary(self):
        self.start()
        self.submit(replace(BUY, limit="10.02"))
        self.tick(2)
        self.assertEqual(F(self.rows("fill")[0]["price"]), F("10.02"))

    def test_price_above_cap_deferred(self):
        self.start()
        self.submit(replace(BUY, limit="10.01999999"))
        self.tick(2)
        self.assertFalse(self.rows("fill"))
        self.assertEqual(self.rows("deferred")[0]["reason"], "PRICE")

    def test_fractional_step_and_minimum(self):
        self.start(Model(step="0.1"))
        for qty in ("0.15", "0.01"):
            p = replace(BUY, proposal_id=qty, intent_id=qty, quantity=qty, fee="0")
            self.assertEqual(self.submit(p)["state"], "rejected")
        self.assertEqual(self.state().reserved, 0)

    def test_proportional_fee_cumulative_bound(self):
        self.start(Model(fee_bps=10))
        self.submit(replace(BUY, fee="0.012505"))
        self.tick(2)
        self.tick(3)
        self.assertEqual(self.state().transaction_costs, F("0.012505"))
        self.assertEqual(self.state().reserved, 0)
        self.assertEqual(self.rows("order")[-1]["reason"], "FEE")
        self.assertEqual(self.state().quantity("S1"), F("0.25"))

    def test_protection_resizes_after_partial_reduction(self):
        self.start(Model(liquidity="0.25"))
        self.submit()
        self.tick(2)
        self.tick(3)
        sale = replace(BUY, action="reduce_only", proposal_id="exit", intent_id="exit",
                       stop="", limit="9")
        self.submit(sale, 3)
        self.tick(4)
        guard = next(o for o in report(self.engine)["portfolios"][0]["orders"] if o["protective"])
        self.assertEqual(F(guard["remaining"]), F("0.25"))
        self.assertEqual(self.state().sell_reserved("S1"), F("0.25"))
        self.tick(5)
        self.assertEqual(self.state().quantity("S1"), 0)
        self.assertEqual(self.state().sell_reserved("S1"), 0)

    def test_ambiguous_bar_stop_preempts_sell_and_shares_liquidity(self):
        self.start(Model(liquidity="0.25"), revised(4, low="8"))
        self.submit()
        self.tick(2)
        self.tick(3)
        sale = replace(BUY, action="reduce_only", proposal_id="exit", intent_id="exit",
                       stop="", limit="10.8")
        self.submit(sale, 3)
        self.tick(4)
        self.assertEqual(self.state().quantity("S1"), F("0.25"))
        self.assertEqual(self.state().sell_reserved("S1"), 0)
        self.assertTrue(self.rows("fill")[-1]["protective"])
        self.assertEqual(F(self.rows("fill")[-1]["price"]), F("7.984"))
        self.tick(5)
        self.assertEqual(self.state().quantity("S1"), 0)

    def test_invalid_favorable_entry_rejected(self):
        self.start(data=revised(2, close="9", low="9"))
        self.submit()
        self.tick(2)
        self.assertEqual(self.rows("order")[-1]["reason"], "INVALID_PROTECTION")
        self.assertFalse(self.rows("fill"))
        self.assertEqual(self.state().reserved, 0)

    def test_independent_liquidity(self):
        self.start()
        for p in Portfolio:
            self.submit(replace(BUY, scope=Scope("test", p)))
        self.tick(2)
        self.assertEqual([self.state(Scope("test", p)).cash for p in Portfolio], [F("97.485")] * 4)

    def test_future_low_cannot_affect_first_execution(self):
        self.start(data=revised(3, low="4"))
        self.submit()
        self.tick(2)
        self.assertEqual(self.state().cash, F("97.485"))
        self.assertEqual(self.state().quantity("S1"), F("0.25"))
        self.tick(3)
        self.assertEqual(self.state().quantity("S1"), 0)
        self.assertEqual(self.state().realized, F("-1.527"))
        self.assertTrue(any("DAILY_LOSS" in r["breaches"] for r in self.rows("sample")))

    def test_market_substitution(self):
        self.start()
        self.submit()
        class OtherCalendar(SyntheticCalendar):
            pass
        for provider in [revised(3, low="3"), SyntheticProvider(market().data, OtherCalendar()),
                         SyntheticProvider(market().data, stale_after=timedelta(seconds=30))]:
            with self.assertRaisesRegex(ValueError, "dataset or calendar"):
                Execution(RiskController(Ledger(self.path), "test", provider))
        self.engine.model = Model(fixed="0")
        with self.assertRaisesRegex(ValueError, "assumptions"):
            self.tick(2)

    def test_failed_stop_latches_across_handles(self):
        self.start()
        self.submit()
        other = Execution(RiskController(Ledger(self.path), "test", self.data))
        with patch.object(Run, "transition", side_effect=sqlite3.OperationalError):
            self.assertEqual(self.engine.halt(clock(1))["status"], "STOP_UNCONFIRMED")
        with self.assertRaisesRegex(ValueError, "STOP_UNCONFIRMED"):
            other.tick(clock(2))
        with self.assertRaisesRegex(ValueError, "STOP_UNCONFIRMED"):
            self.risk.evaluate(BUY, clock(1))
        self.assertEqual(self.engine.halt(clock(2))["status"], "halted")
        self.assertEqual(self.state().reserved, 0)

    def race(self, *jobs):
        barrier = Barrier(len(jobs))
        def call(job):
            barrier.wait(timeout=5)
            return job()
        with ThreadPoolExecutor(len(jobs)) as pool:
            list(pool.map(call, jobs))
        stop = self.rows("halted")[0]["sequence"]
        self.assertTrue(all(r["sequence"] < stop for r in self.rows("fill") + self.rows("order")))
        self.assertEqual(self.state().reserved, 0)
        self.assertEqual(Execution(self.risk).tick(clock(3))["status"], "halted")

    def test_stop_submission_race(self):
        self.start()
        token = self.risk.evaluate(BUY, clock(1))["permit"]
        self.race(lambda: self.engine.submit(token, BUY, clock(1)), lambda: self.engine.halt(clock(1)))

    def test_stop_partial_fill_and_cancel_race(self):
        self.start()
        order = self.submit()
        self.tick(2)
        self.race(lambda: self.tick(3), lambda: self.engine.cancel(order["id"], clock(3)),
                  lambda: self.engine.halt(clock(3)))
        self.assertIn(self.state().quantity("S1"), [F("0.25"), F("0.5")])

    def test_model_validation(self):
        for inputs in [dict(step="0"), dict(liquidity="-1"), dict(spread_bps=20000),
                       dict(participation_bps=10001), dict(report_seconds=True), dict(fixed="NaN")]:
            with self.assertRaises(ValueError):
                Model(**inputs)

    def test_split_rebases_protection_and_dividend_settles_separately(self):
        data = market()
        split, dividend = income().data.actions
        split = replace(split, effective_at=clock(3).now)
        dividend = replace(dividend, effective_at=clock(4).now, payable_at=clock(5).now)
        data.data = replace(data.data, actions=(split, dividend))
        self.start(data=data)
        self.submit()
        self.tick(2)
        self.tick(3)
        orders = report(self.engine)["portfolios"][0]["orders"]
        self.assertEqual(orders[0]["state"], "canceled")
        self.assertEqual(self.state().reserved, 0)
        self.assertEqual(self.state().quantity("S1"), F("0.50"))
        self.assertEqual(F(orders[1]["stop"]), F("4.75"))
        self.assertEqual(F(orders[1]["remaining"]), F("0.50"))
        self.tick(4)
        self.assertEqual(self.state().receivable, F("0.10"))
        self.assertEqual(self.state().cash, F("97.485"))
        self.tick(5)
        self.assertEqual(self.state().cash, F("97.585"))
        self.assertEqual(self.state().receivable, 0)

    def test_unsupported_action_blocks_fill(self):
        from mad_trader.market.contracts import CorporateAction
        data = market()
        dividend = income().data.actions[1]
        bad = CorporateAction("S1", "unknown", dividend.kind, clock(2).now,
                              dividend.origin, dividend.value, Currency.USD)
        data.data = replace(data.data, actions=(bad,))
        self.start(data=data)
        self.submit()
        with self.assertRaisesRegex(ValueError, "unsupported dividend"):
            self.tick(2)
        self.assertEqual(self.state().cash, 100)
        self.assertFalse(self.rows("fill"))

    def test_prior_close_is_not_an_opening_mark(self):
        data = market()
        close = timestamp("2026-03-06T21:00:00Z")
        monday = timestamp("2026-03-09T13:30:00Z")
        row = data.data.observations[0]
        last = replace(row, origin=replace(row.origin, record_id="close", available_at=close),
                       bar=replace(row.bar, start=close - timedelta(seconds=300), available_at=close))
        manifest = replace(data.data.manifests[0], sealed_through=monday)
        data.data = replace(data.data, observations=(*data.data.observations[:3], last),
                            manifests=(manifest,))
        self.start(data=data)
        self.submit()
        self.tick(2)
        self.tick(3)
        self.engine.tick(SimulationClock(close + timedelta(seconds=1)))
        self.engine.tick(SimulationClock(monday))
        sample = next(r for r in reversed(self.rows("sample")) if r["portfolio"] == C.value)
        self.assertEqual(F(sample["metrics"]["prior_close"]), F("99.98"))
        self.assertIsNone(sample["metrics"]["start_equity"])
        self.assertIn("NO_BASELINE", sample["breaches"])
        self.assertIsNone(report(self.engine)["portfolios"][0]["ending"])

    def test_zero_liquidity_stop_persists(self):
        self.start(data=revised(3, low="8", volume="0"))
        self.submit()
        self.tick(2)
        self.tick(3)
        self.assertEqual(self.state().quantity("S1"), F("0.25"))
        self.assertEqual(self.rows("order")[-1]["order"]["state"], "triggered")
        self.engine = Execution(RiskController(Ledger(self.path), "test", self.data))
        self.tick(4)
        self.assertEqual(self.state().quantity("S1"), 0)
        self.assertEqual(self.rows("fill")[-1]["authority"], self.rows("protective_grant")[-1]["grant"])

    def test_unavailable_mark_no_terminal_sale(self):
        self.start()
        self.submit()
        for index in range(2, 10):
            self.tick(index)
        result = report(self.engine)
        self.assertEqual(result["status"], "incomplete")
        p = result["portfolios"][0]
        self.assertIsNone(p["unrealized"])
        self.assertIsNone(p["max_drawdown"])
        self.assertEqual(p["positions"]["S1"], F("0.5"))
        self.assertIsNone(p["win_rate"])

    def test_stopped_guard_cannot_execute(self):
        self.start(data=revised(3, low="5"))
        self.submit()
        self.tick(2)
        self.engine.halt(clock(2))
        self.assertEqual(self.tick(3)["status"], "halted")
        self.assertEqual(self.state().quantity("S1"), F("0.25"))
        self.assertEqual(self.state().cash, F("97.485"))
        self.assertEqual(self.state().reserved, 0)
        self.assertEqual(len(self.rows("fill")), 1)

    def test_missing_audit_and_ledger_corruption_fail_closed(self):
        self.start()
        self.submit()
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE heads SET digest='bad'")
        with self.assertRaisesRegex(ValueError, "projection"):
            self.tick(2)
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM risk_runs")
        with self.assertRaisesRegex(ValueError, "missing safety state"):
            self.tick(2)

    def test_restart_rejects_unmatched_posting(self):
        self.start()
        order = self.submit()
        # Emulate an interrupted external restore of only the accounting database.
        with self.ledger._transaction(True) as db:
            state, _ = self.ledger._verified(db, SCOPE)
            self.ledger._append(db, SCOPE, state, Event("side", "side", clock(1).now, "buy", {
                "instrument": "S1", "reservation": order["reservation"], "fill": "side",
                "quantity": "0.1", "price": "10", "fee": "0"}))
        with self.assertRaisesRegex(ValueError, "unmatched execution"):
            Execution(self.risk)
        self.assertEqual(self.engine.halt(clock(1))["status"], "halted")

    def test_restart_rejects_released_backing(self):
        self.start()
        order = self.submit()
        with self.ledger._transaction(True) as db:
            state, _ = self.ledger._verified(db, SCOPE)
            self.ledger._append(db, SCOPE, state, Event("early", "early", clock(1).now,
                                                       "release", {"reservation": order["reservation"]}))
        with self.assertRaisesRegex(ValueError, "unbacked order"):
            self.tick(2)

    def test_sell_floor_deferred_and_reservation_released(self):
        self.start()
        self.submit()
        self.tick(2)
        self.tick(3)
        sale = replace(BUY, action="reduce_only", proposal_id="exit", intent_id="exit",
                       stop="", limit="10.97800001")
        order = self.submit(sale, 3)
        self.tick(4)
        self.assertEqual(self.state().sell_reserved("S1"), F("0.5"))
        self.engine.cancel(order["id"], clock(4))
        self.assertEqual(self.state().sell_reserved("S1"), 0)
        self.assertEqual(self.state().quantity("S1"), F("0.5"))

    def test_same_observation_revision_cannot_reuse_volume(self):
        data = market()
        row = data.data.observations[1]
        late = row.origin.available_at + timedelta(seconds=5)
        revision = replace(row, origin=replace(row.origin, revision=2, available_at=late),
                           bar=replace(row.bar, available_at=late))
        data.data = replace(data.data, observations=(*data.data.observations, revision))
        self.start(data=data)
        self.submit()
        self.tick(2)
        self.engine.tick(SimulationClock(late + timedelta(seconds=1)))
        self.assertEqual(self.state().quantity("S1"), F("0.25"))
        self.assertEqual(len(self.rows("fill")), 1)

    def test_runner_outcomes(self):
        for index, (ticks, expected) in enumerate([
                ([(clock(1), [])], "complete"), ([(clock(1), [SCRIPT[1][1]])], "incomplete"),
                ([(clock(3), [])], "failed")]):
            result = run_script(self.path.with_suffix(f".{index}"), market(), ticks)
            self.assertEqual(result["status"], expected)

    def test_simulation_report_offline(self):
        code = ("import sys,runpy; sys.addaudithook(lambda e,a: sys.exit(99) if "
                "e.startswith('socket.') else None); sys.argv=['mad_trader','simulate']; "
                "runpy.run_module('mad_trader',run_name='__main__')")
        def output():
            return subprocess.check_output([sys.executable, "-B", "-c", code])
        first = output()
        self.assertEqual(first, output())
        payload = json.loads(first)
        result = payload["report"]
        self.assertEqual(payload["sha256"], sha(encode(result)))
        self.assertEqual(result["status"], "halted")
        for p in result["portfolios"]:
            self.assertTrue(p["reconciled"])
            self.assertEqual([F(t["pnl"]) for t in p["trades"]], [F("0.459"), F("-1.533")])
            self.assertEqual(F(p["win_rate"]), F(1, 2))
            self.assertEqual(F(p["realized"]), F("-1.074"))
            self.assertEqual(p["protective_exits"], 1)
            self.assertTrue(p["vetoes"])
            self.assertTrue(any("NO_MARK" in d["reasons"] for d in p["decisions"]))
            held = p["portfolio"] in ("balanced", "aggressive")
            self.assertEqual(F(p["ending"]), F("98.906" if held else "98.926"))
            self.assertEqual(F(p["fees"]), F("0.05" if held else "0.04"))
            self.assertEqual(p["expired"], int(held))
            self.assertEqual(F(p["spread"]), F("0.022" if held else "0.017"))
            self.assertEqual(p["spread"], p["slippage"])
