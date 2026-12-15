"""Numerical, isolation, replay and safety regressions for offline strategies."""

import json
import subprocess
import sys
import unittest
from dataclasses import FrozenInstanceError, asdict, replace
from decimal import Decimal as D
from fractions import Fraction as F
from pathlib import Path
from threading import Event
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mad_trader.accounting.journal import Ledger
from mad_trader.accounting.model import Scope, encode, sha
from mad_trader.domain import Portfolio
from mad_trader.execution.engine import Execution
from mad_trader.execution.model import Model
from mad_trader.execution.report import reconcile
from mad_trader.intelligence.coordinator import Coordinator, Settings
from mad_trader.intelligence.debate import coordinate, review
from mad_trader.intelligence.features import Candle, calculate, observe
from mad_trader.intelligence.providers import Deterministic, Recorded, Reply, decode
from mad_trader.intelligence.runner import experiment
from mad_trader.intelligence.scenario import OPEN, clock, tape
from mad_trader.intelligence.strategy import (AGENTS, Account, Request, analyze, decide,
                                              proposal, validate)
from mad_trader.risk.controller import RiskController
from mad_trader.risk.store import Run


def bars(values):
    return [Candle(D(n), D(n), D(n), D(10)) for n in values]


def inputs(index=12, shares="0", cash="100"):
    evidence = observe(tape(), "S1", clock(index).now)
    return {p.value: Request("test", p.value, evidence, Account(cash, shares)) for p in Portfolio}


class FeatureTests(unittest.TestCase):
    def test_linear_indicators(self):
        values, regime = calculate(bars(range(1, 10)))
        f = {k: D(v) for k, v in values.items()}
        # Linear increments of 1. EMA3 trails by 1, EMA7 by 3. Five-close variance is 2.
        for key, expected in dict(close=9, change=1, sma=7, ema=7, rsi=100, atr=1,
                                  support=4, resistance=8, breakout=1, relative_volume=1,
                                  momentum=5, direction=1, macd=2, macd_signal=2,
                                  acceleration=0, fast_momentum=2).items():
            self.assertEqual(f[key], expected, key)
        self.assertEqual(f["return"], D("0.125"))
        self.assertEqual(f["strength"], D("1.25"))
        self.assertEqual(f["upper"], D("9.82842712"))
        self.assertEqual(f["lower"], D("4.17157288"))
        self.assertEqual(regime, "high_volatility")

    def test_wilder_seed_and_smoothing(self):
        # +2,-1,+2,-1,+2 => avg gain 1.2, loss 0.4. Then -2 => 0.96, 0.72.
        f, _ = calculate(bars([10, 12, 11, 13, 12, 14, 12]))
        self.assertEqual(D(f["rsi"]), D("57.14285714"))
        self.assertEqual(D(f["atr"]), D("1.68"))

    def test_insufficient_and_flat(self):
        self.assertEqual(calculate([]), ({}, "insufficient"))
        for count, field in [(1, "return"), (4, "ema"), (5, "atr"), (5, "rsi"),
                             (6, "macd"), (8, "macd_signal")]:
            f, regime = calculate(bars(range(1, count + 1)))
            self.assertNotIn(field, f)
            self.assertEqual(regime, "insufficient")
        flat = bars([10] * 10)
        self.assertNotIn("rsi", calculate(flat)[0])
        self.assertNotIn("relative_volume", calculate([replace(b, volume=D(0)) for b in flat])[0])

    def test_regimes(self):
        for name, i, expected in [("rising", 12, "bullish"), ("falling", 12, "bearish"),
                                  ("range", 12, "range"), ("quiet", 12, "low_volatility"),
                                  ("matched", 16, "high_volatility"), ("missing", 28, "insufficient")]:
            self.assertEqual(observe(tape(name), "S1", clock(i).now).regime, expected)

    def test_future_and_window_isolation(self):
        source = tape()
        first = observe(source, "S1", clock(12).now)
        self.assertEqual(first, observe(tape("rising"), "S1", clock(12).now))
        source.data = replace(source.data, observations=source.data.observations[:12])
        self.assertEqual(observe(source, "S1", clock(12).now), first)
        self.assertEqual(len(observe(tape(), "S1", clock(26).now).references), 20)
        self.assertIsNone(observe(tape(), "S1", clock(12, -2).now).raw)
        self.assertIsNone(observe(tape(), "S1", clock(29).now).raw)

    def test_raw_and_adjusted_distinct(self):
        from mad_trader.accounting.evidence import market
        data = tape()
        split = replace(market().data.actions[0], effective_at=clock(10, -2).now)
        data.data = replace(data.data, actions=(split,))
        earlier = observe(data, "S1", clock(9).now)
        self.assertEqual(earlier, observe(tape(), "S1", clock(9).now))
        current = observe(data, "S1", clock(12).now)
        self.assertEqual(current.raw, "9.98")
        self.assertEqual(D(dict(current.features)["sma"]), D("6.942"))


class VoteTests(unittest.TestCase):
    def setUp(self):
        self.requests = inputs()
        self.now = clock(12, 1).now
        self.votes = {k: analyze(self.requests[k]) for k in AGENTS}

    def result(self):
        return coordinate(self.requests["consensus"], self.requests, self.votes, self.now)[0]

    def test_distinct_behavior(self):
        self.assertEqual([v.action for v in self.votes.values()], ["BUY", "BUY", "ABSTAIN"])
        self.assertEqual(analyze(inputs(14)["aggressive"]).reasons, ("breakout",))
        self.assertEqual(analyze(inputs(16, shares="1")["conservative"]).action, "REDUCE_ONLY")

    def test_debate_revision(self):
        requests = inputs(24)
        first = {a: analyze(requests[a]) for a in AGENTS}
        final, transcript = review(requests, first)
        consensus, _ = coordinate(requests["consensus"], requests, final, clock(24, 1).now)
        self.assertEqual(consensus.reasons, ("conflict",))
        self.assertEqual(first["balanced"].action, "BUY")
        self.assertEqual(final["balanced"].action, "ABSTAIN")
        self.assertEqual([r["changed"] for r in transcript], [False, True, False])
        self.assertEqual(review(requests, first), (final, transcript))

    def test_majority_conservative_bounds(self):
        self.votes["balanced"] = replace(self.votes["balanced"], limit="10", stop="9.93", fee="0.005")
        row = self.result()
        self.assertEqual(row.action, "BUY")
        self.assertEqual(tuple(map(F, (row.quantity, row.limit, row.stop, row.fee))),
                         (F("0.4"), 10, F("9.93"), F("0.005")))
        self.requests["consensus"] = replace(self.requests["consensus"], account=Account("2.06", "0"))
        self.assertEqual(F(self.result().quantity), F("0.20"))

    def test_missing_and_conflicting_evidence(self):
        self.votes["aggressive"] = decide(self.requests["aggressive"], "ABSTAIN", "missing")
        self.assertEqual(self.result().action, "ABSTAIN")
        self.votes["aggressive"] = analyze(inputs(14)["aggressive"])
        self.assertEqual(self.result().action, "ABSTAIN")

    def test_weak_participation_blocks_even_unanimity(self):
        self.requests = inputs(24)
        self.votes = {k: decide(self.requests[k], "BUY", "trend", 80, "1", "11", "10", "0.01")
                      for k in AGENTS}
        self.now = clock(24, 1).now
        self.assertEqual(self.result().reasons, ("weak_volume",))

    def test_incompatible_stops(self):
        self.votes["balanced"] = replace(self.votes["balanced"], limit="9.75", stop="9.70")
        self.assertEqual(self.result().reasons, ("protection",))

    def test_consensus_cannot_sell_other_books(self):
        self.requests = inputs(12, shares="1")
        self.requests["consensus"] = inputs()["consensus"]
        self.votes = {k: decide(self.requests[k], "REDUCE_ONLY", "reversal", 90, "1", "9", "", "0.01")
                      for k in AGENTS}
        self.assertEqual(self.result().reasons, ("ownership",))
        self.requests["consensus"] = inputs(12, shares="0.32")["consensus"]
        self.assertEqual(self.result().quantity, "0.32")

    def test_no_majority(self):
        self.requests["balanced"] = inputs(shares="1")["balanced"]
        self.votes["balanced"] = decide(self.requests["balanced"], "HOLD", "wait")
        self.assertEqual(self.result().action, "ABSTAIN")

    def test_malformed_contradictory_and_stale(self):
        req = self.requests["balanced"]
        row = self.votes["balanced"]
        for change in [dict(agent="consensus"), dict(direction="down"), dict(reasons=("missing",)),
                       dict(quantity="NaN"), dict(stop="20"), dict(score=True), dict(action="SHORT"),
                       dict(instrument="S2"), dict(evidence="fake"), dict(limit=""), dict(fee="-1")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                proposal(req, replace(row, **change), self.now)
        with self.assertRaises(ValueError):
            validate(req, row, clock(12, 10).now)
        with self.assertRaises(ValueError):
            decode(req, Reply(encode(dict(asdict(row), override=True))), self.now)


class AgentTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "agents"

    def start(self, settings=Settings()):
        data = tape()
        self.book = Ledger(self.path)
        self.book.initialize("test", OPEN, {"S1": data.discover(OPEN, OPEN)[0].instrument},
                             {Portfolio.BALANCED: "70"})
        self.risk = RiskController(self.book, "test", data)
        self.risk.start(clock(11), execution=Model())
        self.engine = Execution(self.risk)
        self.engine.tick(clock(12))
        self.system = Coordinator(self.engine, settings)
        self.batch = self.system.capture("S1", clock(12))

    def run_round(self, provider, offset=1):
        replies = self.system.respond(self.batch, provider)
        now = clock(12, offset)
        self.engine.tick(now)
        return self.system.settle(self.batch, replies, now)

    def test_request_isolation(self):
        self.start()
        requests = self.batch[1]
        self.assertEqual(len({r.evidence for r in requests.values()}), 1)
        self.assertEqual(requests["balanced"].account.available, "70")
        self.assertEqual(requests["aggressive"].account.available, "100")
        for r in requests.values():
            self.assertEqual(set(vars(r)), {"experiment", "agent", "evidence", "account"})
            self.assertFalse({"data", "provider", "clock", "db", "ledger", "orders"} & vars(r.evidence).keys())
            with self.assertRaises(FrozenInstanceError):
                r.evidence.raw = "999"

    def test_first_commit_precedes_review_and_duplicate_is_ignored(self):
        self.start()
        def verify(requests, votes):
            last = self.risk.audit()["events"][-1]
            self.assertEqual(last["status"], "first_round")
            self.assertEqual(set(last["initial"]), set(AGENTS))
            return review(requests, votes)
        with patch("mad_trader.intelligence.coordinator.review", side_effect=verify):
            self.run_round(Deterministic())
        self.assertIsNone(self.system.capture("S1", clock(12, 1)))
        self.assertIsNone(self.system.respond(self.batch, Deterministic()))
        rows = self.risk.audit()["events"]
        self.assertEqual(sum(r["status"] == "debate" for r in rows), 1)
        self.assertEqual(sum(r["status"] == "authorized" for r in rows), 3)

    def test_timeout_and_failure_isolation(self):
        self.start()
        req = self.batch[1]
        valid = Deterministic().respond(req["conservative"])
        result = self.run_round(Recorded({req["conservative"].key: valid,
                                         req["balanced"].key: replace(valid, seconds=4)}))
        self.assertEqual(result["final"]["balanced"]["reasons"], ["timeout"])
        self.assertEqual(result["final"]["aggressive"]["reasons"], ["failure"])
        self.assertEqual(result["final"]["conservative"]["action"], "BUY")
        self.assertEqual(result["final"]["consensus"]["action"], "ABSTAIN")

    def test_malformed_payload_not_logged(self):
        self.start()
        result = self.run_round(Recorded({r.key: Reply('{"override":"UNTRUSTED_DATA"}')
                                          for r in self.batch[1].values()}))
        self.assertTrue(all(v["action"] == "ABSTAIN" for v in result["final"].values()))
        self.assertNotIn("UNTRUSTED_DATA", encode(self.risk.audit()))

    def test_late_no_backdating(self):
        self.start()
        result = self.run_round(Deterministic(), 3)
        self.assertTrue(all(v["action"] == "ABSTAIN" for v in result["final"].values()))
        self.assertFalse(any(r["status"] == "proposed" for r in self.risk.audit()["events"]))

    def test_budget_before_dispatch(self):
        self.start(Settings(calls=1))
        with patch.object(Deterministic, "respond", return_value=None) as calls:
            self.run_round(Deterministic())
            self.assertEqual(calls.call_count, 1)

    def test_token_exhaustion(self):
        self.start(Settings(tokens=0))
        result = self.run_round(Deterministic())
        self.assertEqual(result["final"]["conservative"]["reasons"], ["budget"])

    def test_slow_provider_cannot_hold_writer_or_delay_stop(self):
        self.start()
        blocked, release, ready = Event(), Event(), Event()
        original = Deterministic.respond

        def slow(provider, request):
            if request.agent == "conservative":
                blocked.set()
                release.wait(timeout=5)
            if request.agent == "aggressive":
                ready.set()
            return original(provider, request)

        try:
            with patch.object(Deterministic, "respond", slow):
                replies = self.system.respond(self.batch, Deterministic(), background=True)
                self.assertTrue(blocked.wait(timeout=2) and ready.wait(timeout=2))
                self.engine.tick(clock(12, 1))
                record = self.system.settle(self.batch, replies, clock(12, 1))
                self.assertEqual(record["final"]["conservative"]["reasons"], ["timeout"])
                self.assertEqual(self.engine.halt(clock(12, 1))["status"], "halted")
        finally:
            release.set()

    def test_stop_between_analysis_and_dispatch(self):
        self.start()
        replies = self.system.respond(self.batch, Deterministic())
        self.engine.halt(clock(12))
        self.assertIsNone(self.system.settle(self.batch, replies, clock(12, 1)))
        self.assertFalse(any(r["status"] == "order" for r in self.risk.audit()["events"]))

    def test_unanimous_mock_fails_risk(self):
        result = experiment(self.path, unsafe=True, end=12)
        self.assertEqual(result["rounds"][0]["poll"]["majority"], "BUY")
        for book in result["execution"].values():
            self.assertEqual(book["risk"][0]["status"], "vetoed")
            self.assertIn("POSITION", book["risk"][0]["reasons"])
            self.assertEqual(book["fills"], [])

    def test_exit_cost_changes_authorization(self):
        self.start()
        req = self.batch[1]["conservative"]
        row = replace(analyze(req), quantity="0.7", limit="10", stop="9.42")
        result = self.risk.evaluate(proposal(req, row, clock(12).now), clock(12))
        # Entry-only risk 0.7 * (0.58 + 0.10) + 0.01 = 0.486.
        self.assertEqual(F(result["metrics"]["exit_cost"]), F("0.023188"))
        self.assertEqual(F(result["metrics"]["planned_risk"]), F("0.509188"))
        self.assertIn("TRADE_RISK", result["reasons"])

    def test_no_automatic_process_admission(self):
        self.start()
        with patch("mad_trader.risk.controller._ADMITTED", {}):
            with self.assertRaisesRegex(ValueError, "OPERATOR_RECONCILIATION_REQUIRED"):
                Execution(RiskController(Ledger(self.path), "test", tape()))
            self.assertEqual(self.engine.halt(clock(12))["status"], "halted")

    def test_mismatched_execution_data_before_next_tick(self):
        self.start()
        self.run_round(Deterministic())
        self.engine.tick(clock(13))
        with self.book._transaction() as db:
            scope = Scope("test", Portfolio.CONSERVATIVE)
            for status, field in [("fill", "fee"), ("fill", "reservation"),
                                  ("protective_grant", "quantity")]:
                run = Run(db, "test")
                row = next(r for r in run.rows if r["status"] == status and r["portfolio"] == "conservative")
                row[field] = "99"
                with self.assertRaises(ValueError):
                    reconcile(self.risk, run, scope.portfolio)
            for protective, key in [(False, "fees"), (True, "stop")]:
                run = Run(db, "test")
                next(o for o in run.orders.values() if o["portfolio"] == "conservative"
                     and o["protective"] == protective)[key] = "99"
                with self.assertRaises(ValueError):
                    reconcile(self.risk, run, scope.portfolio)

    def test_offline_cli_and_replay(self):
        code = ("import sys,runpy; sys.addaudithook(lambda e,a: sys.exit(99) if "
                "e.startswith('socket.') else None); sys.argv=['mad_trader','agents']; "
                "runpy.run_module('mad_trader',run_name='__main__')")
        def output():
            return subprocess.check_output([sys.executable, "-B", "-c", code])
        first = output()
        self.assertEqual(first, output())
        payload = json.loads(first)
        result = payload["report"]
        self.assertEqual(payload["sha256"], sha(encode(result)))
        self.assertTrue(result["replay"]["verified"])
        a, b = result["individual"], result["matched_policy"]
        self.assertEqual(a["binding"], b["binding"])
        self.assertEqual(len({b["comparison"][p.value]["policy"] for p in Portfolio}), 1)
        self.assertEqual(a["comparison"]["cash_only"]["ending"], 100)
        self.assertEqual(a["status"], "incomplete")
        self.assertEqual(F(a["comparison"]["balanced"]["ending"]),
                         100 + F("0.75") * (F("9.42112") - F("10.04004")) - F("0.02"))
        self.assertTrue(all(row["reconciled"] for row in a["comparison"].values()))
        self.assertTrue(any(t["changed"] for r in a["rounds"] for t in r["reviews"]))
