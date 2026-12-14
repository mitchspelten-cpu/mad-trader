"""Numerical policy boundaries and transactional adversarial tests."""

import json
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
from datetime import timedelta
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from mad_trader.accounting.demo import OPEN, CHECKPOINTS, market, scenario
from mad_trader.accounting.journal import Ledger
from mad_trader.accounting.model import Event, Scope, encode, sha
from mad_trader.domain import Authorization, Portfolio
from mad_trader.replay import SimulationClock
from mad_trader.risk.controller import RiskController, SyntheticHarness
from mad_trader.risk.policy import Proposal, defaults
from mad_trader.risk.store import Run


NOW = CHECKPOINTS[0]
CLOCK = SimulationClock(NOW)
C = Portfolio.CONSERVATIVE
SCOPE = Scope("test", C)
REQUEST = Proposal(SCOPE, "p", "i", "S1", "buy", "0.5", "12", "0.01", "11.5")


def another(p=REQUEST, key="other", **changes):
    return replace(p, intent_id=key, proposal_id=key, **changes)


def later(seconds):
    return CLOCK.advance(NOW + timedelta(seconds=seconds))


class RiskTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "risk.sqlite"
        self.data = market()
        self.ledger = Ledger(self.path)
        self.registry = {l.instrument_id: l.instrument for l in self.data.discover(OPEN, OPEN)}
        self.ledger.initialize("test", OPEN, self.registry)
        self.controller = RiskController(self.ledger, "test", self.data)
        self.harness = SyntheticHarness(self.controller)

    def start(self, **changes):
        profiles = defaults()
        profiles[C] = replace(profiles[C], **changes)
        self.controller.start(CLOCK, profiles)
        return profiles

    def state(self, scope=SCOPE):
        return self.ledger.reconstruct(scope)

    def evaluate(self, p=REQUEST, clock=CLOCK):
        return self.controller.evaluate(p, clock)

    def test_defaults_and_immutable_configuration(self):
        profiles = self.start()
        self.assertEqual([(p.position_bps, p.exposure_bps, p.trade_bps, p.daily_bps, p.entries)
                          for p in profiles.values()], [
            (1000, 4000, 50, 100, 3), (2000, 7000, 100, 200, 6),
            (3000, 9000, 200, 400, 12), (1500, 6000, 75, 150, 5)])
        original = profiles[C]
        with self.assertRaises(FrozenInstanceError):
            original.entries = 500
        profiles[C] = profiles[Portfolio.AGGRESSIVE]
        with self.assertRaises(ValueError):
            self.controller.start(CLOCK, profiles)
        self.assertEqual(self.evaluate()["policy_hash"], original.digest)
        self.assertNotEqual(replace(original, version=2).digest, original.digest)

    def test_invalid_profiles(self):
        for key, bad in [
            ("position_bps", 4001), ("exposure_bps", 10001), ("trade_bps", 101),
            ("daily_bps", 0), ("buffer_bps", -1), ("gap_bps", 0), ("fee_bps", -1),
            ("entries", True), ("version", 0), ("blocked", ["S1"]),
            ("age_seconds", 0), ("lifetime_seconds", 0), ("close_buffer", 23400),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                replace(defaults()[C], **{key: bad})

    def test_all_profiles_independent_and_consensus_has_no_override(self):
        self.start()
        for p in Portfolio:
            scope = Scope("test", p)
            decision = self.evaluate(replace(REQUEST, scope=scope, quantity="1.5"))
            expected = p in (Portfolio.AGGRESSIVE, Portfolio.BALANCED)
            self.assertEqual(decision["status"] == "authorized", expected)
            self.assertEqual(self.state(scope).reserved, F("18.01") if expected else 0)
        self.assertEqual(self.evaluate(another(scope=Scope("wrong", C)))["status"], "vetoed")

    def test_position_exposure_and_buffer_at_exact_limits(self):
        self.start(position_bps=600, exposure_bps=600, buffer_bps=9400)
        request = replace(REQUEST, fee="0")
        decision = self.evaluate(request)
        self.assertEqual(decision["status"], "authorized")
        self.controller.cancel(decision["permit"], request, CLOCK)
        over = self.evaluate(another(request, quantity="0.50000001"))
        self.assertTrue({"POSITION", "EXPOSURE", "BUFFER"} <= over["reasons"].keys())
        self.assertEqual(self.state().available, 100)

    def test_fee_trade_and_daily_boundary(self):
        self.start(daily_bps=50)
        # 0.5 * (12 - 11.24) + 0.06 gap + 0.06 fees = USD 0.50 exactly.
        request = replace(REQUEST, fee="0.06", stop="11.24")
        row = self.evaluate(request)
        self.assertEqual(F(row["metrics"]["planned_risk"]), F(1, 2))
        self.assertEqual(row["status"], "authorized")
        self.controller.cancel(row["permit"], request, CLOCK)
        over = self.evaluate(another(request, fee="0.06000001"))
        self.assertTrue({"FEE_CAP", "DAILY_LOSS", "TRADE_RISK"} <= over["reasons"].keys())

    def test_rounds_up_cash_hold_and_counts_pending_risk(self):
        self.start()
        request = replace(REQUEST, fee="0.00000001")
        result = self.evaluate(request)
        self.assertEqual(self.state().reserved, F("6.01"))
        second = self.evaluate(another())
        self.assertEqual(F(second["metrics"]["pending_risk"]), F("0.31000001"))
        self.assertEqual(F(second["metrics"]["pending_exposure"]), 6)
        self.assertEqual(F(second["metrics"]["remaining_daily"]), F("0.68999999"))
        self.assertIn("PENDING", second["reasons"])
        self.assertNotIn("permit", second)
        self.assertEqual(self.controller.cancel(result["permit"], request, CLOCK)["status"], "canceled")
        self.assertEqual(self.state().available, 100)

    def test_exact_cash_and_overdraft(self):
        self.start(position_bps=10000, exposure_bps=10000, trade_bps=1000, daily_bps=1000)
        request = replace(REQUEST, quantity="8", limit="12.5", fee="0", stop="11.99")
        # A USD 100 hold fits, but immediate adverse marking breaches concentration.
        row = self.evaluate(request)
        self.assertNotIn("CASH", row["reasons"])
        self.assertIn("EXPOSURE", row["reasons"])
        self.assertIn("CASH", self.evaluate(another(request, fee="0.00000001"))["reasons"])

    def test_multiple_vetoes_and_no_ledger_mutation(self):
        self.start(blocked=("S1",))
        before = self.state()
        row = self.evaluate(replace(REQUEST, quantity="10", fee="10", stop=""))
        self.assertTrue({"CASH", "FEE_CAP", "INSTRUMENT", "POSITION", "EXPOSURE",
                         "TRADE_RISK", "DAILY_LOSS", "PROTECTION"} <= row["reasons"].keys())
        self.assertEqual(row["status"], "vetoed")
        self.assertNotIn("permit", row)
        self.assertEqual(self.state(), before)
        self.assertEqual(self.controller.audit()["events"][-1], row)

    def test_bounds_and_unsupported_proposals(self):
        self.start()
        for n, (change, code) in enumerate([
            ({"action":"short"}, "UNSUPPORTED_ACTION"), ({"quantity":"0"}, "INVALID_QUANTITY"),
            ({"fee":"NaN"}, "INVALID_FEE"), ({"limit":""}, "INVALID_LIMIT"),
            ({"limit":"Infinity"}, "INVALID_LIMIT"), ({"stop":"12"}, "PROTECTION"),
            ({"stop":"0"}, "PROTECTION"), ({"instrument":"option"}, "INSTRUMENT"),
            ({"currency":"EUR"}, "CURRENCY"),
        ]):
            row = self.evaluate(another(key=str(n), **change))
            self.assertIn(code, row["reasons"])
            self.assertNotIn("permit", row)
        self.assertEqual(self.state().sequence, 1)

    def test_session_age_and_open_delay(self):
        self.start(age_seconds=2, open_delay=302)
        self.assertIn("SESSION", self.evaluate()["reasons"])
        row = self.evaluate(another(), later(1))
        self.assertEqual(row["status"], "authorized")
        self.assertIn("STALE_DATA", self.evaluate(another(key="late"), later(2))["reasons"])
        self.assertEqual(self.state().reserved, 0)
        self.assertIn("SESSION", self.evaluate(another(key="close"), later(24000))["reasons"])

    def test_missing_and_unsealed(self):
        self.controller.start(SimulationClock(OPEN))
        self.assertIn("NO_MARK", self.evaluate(clock=SimulationClock(OPEN))["reasons"])
        result = self.evaluate(another(), later(10 * 86400))
        self.assertIn("UNSEALED", result["reasons"])
        self.assertEqual(result["status"], "blocked")

    def test_daily_count_and_session_reset(self):
        self.start(entries=1)
        token = self.evaluate()["permit"]
        self.controller.cancel(token, REQUEST, CLOCK)
        self.assertIn("FREQUENCY", self.evaluate(another())["reasons"])
        next_day = self.evaluate(another(key="next", limit="8", stop="7.5"),
                                 SimulationClock(CHECKPOINTS[1]))
        self.assertEqual(next_day["metrics"]["entries"], 0)
        self.assertEqual(next_day["status"], "authorized")

    def test_no_session_baseline_for_mid_session_initialization(self):
        self.ledger.initialize("late", NOW, self.registry)
        controller = RiskController(self.ledger, "late", self.data)
        controller.start(CLOCK)
        result = controller.evaluate(replace(REQUEST, scope=Scope("late", C)), CLOCK)
        self.assertIn("NO_BASELINE", result["reasons"])

    def test_existing_holdings_open_risk_and_reduce_only(self):
        # Historic accounting fixtures only, loaded before the run is sealed.
        self.ledger.post(SCOPE, *scenario("0.5")[:7])
        self.start(position_bps=100, exposure_bps=200)
        row = self.evaluate()
        self.assertEqual(F(row["metrics"]["open_risk"]), F("19.50"))
        self.assertEqual(F(row["metrics"]["remaining_daily"]), 0)
        self.assertEqual(F(row["metrics"]["base"]), 100)
        self.assertIn("EXPOSURE", row["reasons"])
        sale = another(action="reduce_only", quantity="0.75", stop="")
        over = self.evaluate(another(sale, "bad", quantity="0.75000001"))
        self.assertIn("HOLDINGS", over["reasons"])
        valid = self.evaluate(sale)
        self.assertEqual(valid["status"], "authorized")
        self.assertEqual(self.state().sell_reserved("S1"), F(3, 4))
        self.controller.halt(CLOCK)
        self.assertEqual(self.state().sell_reserved("S1"), 0)
        self.assertEqual(self.state().quantity("S1"), F(3, 4))

    def test_losses_and_fees_not_double_counted(self):
        rows = scenario("0.5")[:10]
        rows[8] = replace(rows[8], payload={**rows[8].payload, "price":"6"})
        self.ledger.post(SCOPE, *rows)
        self.start()
        metrics = self.evaluate()["metrics"]
        # FIFO disposal cost 4.01 + 2/7 of 4.22, proceeds 2.97.
        loss = F("4.01") + F("4.22") * F(2, 7) - F("2.97")
        self.assertEqual(F(metrics["realized_loss"]), loss)
        self.assertEqual(F(metrics["unrealized_loss"]), F("4.22") * F(5, 7) - 3)
        self.assertEqual(F(metrics["loss_used"]), F("2.26"))

    def test_untracked_reservation_and_fixture_writer_lockout(self):
        self.ledger.post(SCOPE, scenario("0.5")[0])
        self.start()
        self.assertIn("UNTRACKED_HOLD", self.evaluate()["reasons"])
        with self.assertRaisesRegex(ValueError, "controlled"):
            Ledger(self.path).post(SCOPE, scenario("0.5")[1])
        self.controller.halt(CLOCK)
        self.assertEqual(self.state().reserved, 0)

    def test_forgery_legacy_object_and_parameter_substitution(self):
        self.start()
        token = self.evaluate()["permit"]
        for fake in ("invented", object.__new__(Authorization)):
            self.assertEqual(self.harness.consume(fake, REQUEST, CLOCK)["status"], "rejected")
        for field, value in (("scope", Scope("test", Portfolio.CONSENSUS)),
                             ("scope", Scope("other", C)), ("instrument", "S2"),
                             ("quantity", "1"), ("limit", "11"), ("fee", "0"),
                             ("stop", "10"), ("action", "reduce_only"), ("intent_id", "x"),
                             ("proposal_id", "x")):
            attempt = self.harness.consume(token, replace(REQUEST, **{field:value}), CLOCK)
            self.assertEqual(attempt["reason"], "INTENT_MISMATCH")
        self.assertEqual(self.harness.consume(token, REQUEST, CLOCK)["status"], "consumed")
        self.assertEqual(self.harness.consume(token, REQUEST, CLOCK)["status"], "rejected")
        self.assertEqual(self.state().cash, 100)
        self.assertEqual(self.state().lots, {})
        self.assertIn("REUSED_ID", self.evaluate()["reasons"])

    def test_expiry_exact_boundary_and_sweep(self):
        self.start(lifetime_seconds=2)
        token = self.evaluate()["permit"]
        self.assertEqual(self.harness.consume(token, REQUEST, later(2))["status"], "expired")
        self.assertEqual(self.state().available, 100)
        self.evaluate(another(), later(3))
        self.assertEqual(self.controller.sweep(later(5))[0]["status"], "expired")
        self.assertFalse(self.controller.sweep(later(5)))

    def test_consumption_before_expiry_and_clock_rollback(self):
        self.start()
        token = self.evaluate()["permit"]
        self.assertEqual(self.harness.consume(token, REQUEST, later(29))["status"], "consumed")
        with self.assertRaisesRegex(ValueError, "clock reversal"):
            self.evaluate(another(), CLOCK)

    def test_changed_evidence_invalidates(self):
        self.start()
        token = self.evaluate()["permit"]
        rows = self.data.data.observations
        self.data.data = replace(self.data.data, observations=tuple(
            replace(r, origin=replace(r.origin, revision=2)) for r in rows))
        result = self.harness.consume(token, REQUEST, CLOCK)
        self.assertEqual(result["reason"], "MARKET_CHANGED")
        self.assertEqual(self.state().reserved, 0)

    def test_changed_verified_state_invalidates(self):
        self.start()
        token = self.evaluate()["permit"]
        # Simulate another trusted writer committing an intervening ledger event.
        with self.ledger._transaction(True) as db:
            state, _ = self.ledger._verified(db, SCOPE)
            self.ledger._append(db, SCOPE, state, Event("side", "side", NOW, "reserve_cash",
                                 {"instrument":"S2", "reservation":"extra", "amount":"1"}))
        self.assertEqual(self.harness.consume(token, REQUEST, CLOCK)["reason"], "STATE_CHANGED")
        self.assertEqual(self.state().reserved, 1)

    def test_policy_generation_and_safety_corruption(self):
        self.start()
        token = self.evaluate()["permit"]
        with sqlite3.connect(self.path) as db:
            for field, value in [("profiles", "{}"), ("generation", 1), ("halted", 1),
                                 ("tip", "invalid")]:
                db.execute(f"UPDATE risk_runs SET {field}=?", (value,))
                db.commit()
                with self.assertRaisesRegex(ValueError, "inconsistent safety state"):
                    self.harness.consume(token, REQUEST, CLOCK)
                if field == "profiles":
                    stored = db.execute("SELECT body FROM risk_log WHERE seq=1").fetchone()[0]
                    db.execute("UPDATE risk_runs SET profiles=?", (encode(json.loads(stored)["profiles"]),))
                elif field != "tip":
                    db.execute(f"UPDATE risk_runs SET {field}=0")
                db.commit()

    def test_missing_run_and_corrupt_ledger(self):
        self.start()
        token = self.evaluate()["permit"]
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE heads SET digest='damaged'")
        with self.assertRaisesRegex(ValueError, "projection mismatch"):
            self.harness.consume(token, REQUEST, CLOCK)
        self.assertIn("LEDGER_UNAVAILABLE", self.evaluate(another())["reasons"])
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM risk_runs")
        with self.assertRaisesRegex(ValueError, "missing safety state"):
            self.evaluate()
        with self.assertRaises(ValueError):
            self.controller.start(CLOCK)

    def test_locked_database_cannot_grant_or_consume(self):
        self.start()
        token = self.evaluate()["permit"]
        connect = sqlite3.connect
        def short_timeout(*args, **kwargs):
            return connect(*args, **{**kwargs, "timeout": 0.01})
        with connect(self.path) as locker:
            locker.execute("BEGIN IMMEDIATE")
            with patch.object(sqlite3, "connect", short_timeout):
                with self.assertRaises(sqlite3.OperationalError):
                    self.evaluate(another())
                with self.assertRaises(sqlite3.OperationalError):
                    self.harness.consume(token, REQUEST, CLOCK)
                with self.assertRaises(sqlite3.OperationalError):
                    self.controller.halt(CLOCK)
        self.assertEqual(self.state().reserved, F("6.01"))
        self.assertEqual(self.controller.halt(CLOCK)["generation"], 1)

    def test_tampered_audit_invalidates_authority(self):
        self.start()
        token = self.evaluate()["permit"]
        with sqlite3.connect(self.path) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM risk_log")
            db.execute("DROP TRIGGER immutable_risk_UPDATE")
            db.execute("UPDATE risk_log SET body='{}' WHERE seq=3")
        with self.assertRaisesRegex(ValueError, "risk chain mismatch"):
            self.harness.consume(token, REQUEST, CLOCK)
        with self.assertRaises(ValueError):
            self.evaluate(another())

    def test_restored_pending_permit_is_single_use(self):
        self.start()
        token = self.evaluate()["permit"]
        restarted = RiskController(Ledger(self.path), "test", market())
        self.assertEqual(self.controller.audit(), restarted.audit())
        outcome = SyntheticHarness(restarted).consume(token, REQUEST, CLOCK)
        self.assertEqual(outcome["status"], "consumed")
        self.assertEqual(self.harness.consume(token, REQUEST, CLOCK)["status"], "rejected")

    def test_master_stop_is_scoped_to_one_experiment(self):
        self.start()
        self.ledger.initialize("other", OPEN, self.registry)
        second = RiskController(self.ledger, "other", self.data)
        second.start(CLOCK)
        second_request = replace(REQUEST, scope=Scope("other", C))
        token = second.evaluate(second_request, CLOCK)["permit"]
        self.controller.halt(CLOCK)
        self.assertEqual(self.state(second_request.scope).reserved, F("6.01"))
        self.assertEqual(SyntheticHarness(second).consume(token, second_request, CLOCK)["status"],
                         "consumed")

    def test_pending_expiry_is_clipped_to_session_policy(self):
        self.start(close_buffer=23400 - 303)
        token = self.evaluate()["permit"]
        self.assertEqual(self.harness.consume(token, REQUEST, later(2))["status"], "expired")
        self.assertIn("SESSION", self.evaluate(another(), later(2))["reasons"])

    def test_entry_budget_does_not_increase_after_profitable_sale(self):
        self.ledger.post(SCOPE, *scenario("0.5")[:10])
        self.start()
        metrics = self.evaluate()["metrics"]
        self.assertGreater(F(metrics["equity"]), 100)
        self.assertEqual(F(metrics["base"]), 100)
        self.assertEqual(F(metrics["daily_limit"]), 1)
        self.assertEqual(F(metrics["open_risk"]), F("13.50"))
        self.assertEqual(F(metrics["remaining_daily"]), 0)

    def test_abort_after_hold_before_audit_and_stop_rollback(self):
        self.start()
        original = Run.append
        def fail(run, at, status, **fields):
            if status in ("authorized", "halted"):
                raise sqlite3.OperationalError("injected failure")
            return original(run, at, status, **fields)
        with patch.object(Run, "append", fail), self.assertRaises(sqlite3.OperationalError):
            self.evaluate()
        self.assertEqual(self.state().sequence, 1)
        self.assertEqual(len(self.controller.audit()["events"]), 1)
        self.evaluate()
        with patch.object(Run, "append", fail), self.assertRaises(sqlite3.OperationalError):
            self.controller.halt(CLOCK)
        self.assertEqual(self.state().reserved, F("6.01"))
        self.assertFalse(self.controller.audit()["halted"])
        self.controller.halt(CLOCK)
        self.assertEqual(self.state().reserved, 0)

    def test_restart_and_permanent_stop(self):
        self.start()
        tokens = {}
        for profile in Portfolio:
            p = replace(REQUEST, scope=Scope("test", profile))
            tokens[p] = self.evaluate(p)["permit"]
        receipt = self.controller.halt(CLOCK)
        self.assertEqual(len(receipt["released"]), 4)
        restarted = RiskController(Ledger(self.path), "test", market())
        self.assertEqual(restarted.audit(), self.controller.audit())
        self.assertEqual(restarted.halt(CLOCK), receipt)
        with self.assertRaises(ValueError):
            restarted.start(CLOCK)
        for p, token in tokens.items():
            self.assertIn("HALTED", restarted.evaluate(another(p), CLOCK)["reasons"])
            self.assertEqual(SyntheticHarness(restarted).consume(token,p,CLOCK)["reason"], "HALTED")
            self.assertEqual(self.state(p.scope).available, 100)

    def race(self, *tasks):
        gate = Barrier(len(tasks))
        def execute(task):
            gate.wait(timeout=5)
            return task()
        with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
            return list(pool.map(execute, tasks))

    def test_concurrent_proposals_and_double_consumption(self):
        self.start()
        a, b = self.race(self.evaluate, lambda: self.evaluate(another()))
        self.assertCountEqual([a["status"], b["status"]], ["authorized", "vetoed"])
        self.assertEqual(self.state().reserved, F("6.01"))
        token, p = (a["permit"], REQUEST) if "permit" in a else (b["permit"], another())
        def consume():
            return self.harness.consume(token, p, CLOCK)
        self.assertCountEqual([r["status"] for r in self.race(consume,consume)], ["consumed","rejected"])

    def test_stop_races_approval(self):
        self.start()
        self.race(self.evaluate, lambda: self.controller.halt(CLOCK))
        self.assertEqual(self.state().available, 100)
        events = self.controller.audit()["events"]
        stop = next(e["sequence"] for e in events if e["status"] == "halted")
        self.assertFalse(any(e["status"] == "authorized" and e["sequence"] > stop for e in events))

    def test_stop_races_consumption(self):
        self.start()
        token = self.evaluate()["permit"]
        attempt, halt = self.race(lambda: self.harness.consume(token, REQUEST, CLOCK),
                                  lambda: self.controller.halt(CLOCK))
        if attempt["status"] == "consumed":
            self.assertLess(attempt["sequence"], halt["sequence"])
        else:
            self.assertEqual(attempt["reason"], "HALTED")
        self.assertEqual(self.state().available, 100)


class RiskDemoTests(unittest.TestCase):
    def test_identical_without_network(self):
        code = """
import runpy, sys
def deny(name, args):
    if name.startswith('socket.'):
        raise SystemExit(88)
sys.addaudithook(deny)
sys.argv = ['mad_trader','risk']
runpy.run_module('mad_trader', run_name='__main__')
"""
        root = Path(__file__).resolve().parents[1]
        args = [sys.executable, "-B", "-c", code]
        result = subprocess.check_output(args, cwd=root)
        self.assertEqual(result, subprocess.check_output(args, cwd=root))
        data = json.loads(result)
        self.assertEqual(data["sha256"], sha(encode(data["report"])))
        self.assertTrue(data["report"]["halted"])
        self.assertEqual(data["report"]["orders"], 0)
        self.assertEqual(data["report"]["fills"], 0)
