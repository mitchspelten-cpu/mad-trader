"""Numerical, chronological and operator-boundary regressions for Task 008."""

import json
import sqlite3
import subprocess
import sys
import unittest
from dataclasses import FrozenInstanceError, asdict, replace
from datetime import timedelta
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from mad_trader.accounting.journal import Ledger
from mad_trader.accounting.model import encode, sha
from mad_trader.domain import Portfolio
from mad_trader.execution.engine import Execution
from mad_trader.execution.model import Model
from mad_trader.intelligence.coordinator import Coordinator, Settings
from mad_trader.intelligence.features import observe
from mad_trader.intelligence.providers import Deterministic, Failure, Recorded, Reply
from mad_trader.intelligence.runner import recordings
from mad_trader.intelligence.scenario import OPEN, clock, tape
from mad_trader.learning.analysis import distribution, passive
from mad_trader.learning.candidates import (Candidate, Generator, Parameters, RecordedHypotheses,
                                             Rules, Training, size)
from mad_trader.learning.data import Episode, Split, generate, overnight_series, plan
from mad_trader.learning.experiment import Conditions, evaluate
from mad_trader.learning.lab import Lab, Limits, training_summary
from mad_trader.learning.registry import Operator, Registry
from mad_trader.learning.validation import Gates, assess, pair
from mad_trader.replay import SimulationClock, timestamp
from mad_trader.risk.controller import RiskController
from mad_trader.risk.policy import defaults

WHEN = "2026-03-07T12:00:00Z"


class Numerical(unittest.TestCase):
    def test_sizing(self):
        params = Parameters(allocation_bps=1000, loss_bps=50)
        def quantity(equity="100", cash="100", limit="10", stop="9", step="0.01"):
            return size(equity, cash, limit, stop, "0.01", step, params)
        self.assertEqual(quantity(), F("0.49"))
        self.assertEqual(quantity(equity="200"), F("0.99"))
        self.assertEqual(quantity(cash="3.21"), F("0.32"))
        self.assertEqual(quantity(step="0.25"), F("0.25"))
        self.assertEqual(quantity(stop="9.90"), 1)
        self.assertEqual(quantity(limit="20", stop="19.90"), F("0.5"))
        self.assertEqual(quantity(equity=None), 0)
        self.assertEqual(quantity(cash="0"), 0)

    def test_allowlist_and_version_hash(self):
        p = Parameters()
        with self.assertRaises(FrozenInstanceError):
            p.votes = 3
        for fields in [dict(loss_bps=True), dict(volume_pct=201), dict(votes=1),
                       dict(allocation_bps=2000), dict(min_score=10), dict(risk_override=True)]:
            with self.assertRaises((ValueError, TypeError)):
                replace(p, **fields)
        item = Candidate("balanced", p, "a"*64, WHEN)
        self.assertNotEqual(item.key, replace(item, parameters=replace(p, votes=3)).key)
        self.assertEqual(item.parent, "strategy.1")

    def test_hypothesis_limits_and_recordings(self):
        summary = Training("balanced", 1, 0, 0, ("b"*64,), WHEN)
        idea, item = Generator(Rules()).propose(summary)
        provider = RecordedHypotheses({summary.key: encode(idea["proposed"])})
        gen = Generator(provider, calls=1)
        self.assertEqual(gen.propose(summary), (idea, item))
        for g in [gen, Generator(provider, tokens=0),
                  Generator(RecordedHypotheses({summary.key: '{"code":"untrusted"}'}))]:
            with self.assertRaises(ValueError):
                g.propose(summary)

    def test_chronological_embargo(self):
        parts = plan(0)
        self.assertEqual(list(map(len, parts)), [3, 1, 1])
        sequence = sum(parts, ())
        for invalid in [sequence[::-1], (*sequence[:4], sequence[1])]:
            with self.assertRaises(ValueError):
                Split().partition(invalid)
        with self.assertRaises(ValueError):
            Split(embargo_minutes=1440).partition(sequence)
        with self.assertRaises(ValueError):
            replace(sequence[0], warmup=5)
        with self.assertRaises(ValueError):
            replace(sequence[0], horizon=6)
        self.assertEqual(list(map(len, plan(0, split=Split(4, 2, 1)))), [4, 2, 1])

    def test_overnight_and_universe(self):
        series = list(overnight_series([Episode(i, i, "rising", 0) for i in range(2)]))
        self.assertIsNone(series[0]["gap"])
        self.assertEqual(F(series[1]["gap"]), F("-0.49"))
        assets = [generate(Episode(i, i, "quiet", i)).data.listings[0].instrument.asset.value
                  for i in range(4)]
        self.assertEqual(assets, ["stock", "stock", "etf", "etf"])

    def test_correction_and_future_price_not_visible_early(self):
        episode = Episode(2, 10, "corrected", 0)
        before = observe(generate(episode), episode.symbol, episode.clock(11).now)
        original = generate(replace(episode, family="rising"))
        self.assertEqual(before, observe(original, episode.symbol, episode.clock(11).now))
        after = observe(generate(episode), episode.symbol, episode.clock(11, 15).now)
        self.assertEqual(F(before.raw) - F(after.raw), F("0.08"))
        self.assertNotEqual(before.references, after.references)

    def test_passive_reference_cash_and_fees(self):
        # Seed 14 yields no opening offset. Four 0.10-share purchases at 10.40 .. 10.52.
        spec = Episode(0, 14, "rising", 0)
        model = Model(spread_bps=0, slippage_bps=0, fixed="0.02", liquidity="0.10")
        result = passive(generate(spec), spec, model, "100", 1)
        self.assertEqual(result["shares"], F("0.40"))
        self.assertEqual(result["cash"], F("95.796"))
        self.assertEqual(result["ending"], F("100.004"))
        self.assertEqual(result["costs"], F("0.02"))
        self.assertEqual(len(result["fills"]), 4)

    def test_passive_latency_lower_capital(self):
        spec = Episode(1, 3, "rising", 0)
        ref = passive(generate(spec), spec, Model(submit_seconds=300), "5", 1)
        self.assertGreaterEqual(ref["cash"], 0)
        self.assertEqual(ref["fills"][0]["at"], spec.clock(12).now)

    def test_distributions_and_nulls(self):
        self.assertIsNone(distribution([])["average"])
        self.assertIsNone(distribution([F(1)])["profit_factor"])
        result = distribution([F(4), F(-2), F(1)])
        self.assertEqual(result["profit_factor"], F("2.5"))
        self.assertEqual(result["average"], 1)


class Local(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def setup_engine(self, name):
        data = tape()
        ledger = Ledger(self.root / name)
        ledger.initialize("test", OPEN, {"S1": data.discover(OPEN, OPEN)[0].instrument})
        risk = RiskController(ledger, "test", data)
        risk.start(clock(11), execution=Model())
        engine = Execution(risk)
        engine.tick(clock(12))
        return engine

    def round(self, name, adapter, settings=Settings()):
        engine = self.setup_engine(name)
        system = Coordinator(engine, settings)
        batch = system.capture("S1", clock(12))
        responses = system.respond(batch, adapter(batch))
        engine.tick(clock(12, 1))
        system.settle(batch, responses, clock(12, 1))
        return next(r for r in engine.risk.audit()["events"] if r["status"] == "first_round")

    def test_replay_failures(self):
        def mixed(batch):
            _, req = batch
            return Recorded({req["conservative"].key: Failure("missing_response"),
                             req["balanced"].key: Reply("bad input"),
                             req["aggressive"].key: Reply("unused", 3)})
        for index, (adapter, settings, expected) in enumerate([
            (mixed, Settings(), ["missing_response", "invalid", "timeout"]),
            (lambda _: Recorded({}), Settings(calls=1), ["failure", "budget", "budget"]),
            (lambda _: Deterministic(), Settings(tokens=0), ["budget"] * 3),
        ]):
            first = self.round(f"a{index}", adapter, settings)
            replay = self.round(f"b{index}", lambda _: Recorded(recordings({"first": [first]})), settings)
            self.assertEqual(first["initial"], replay["initial"])
            self.assertEqual(first["latency"], replay["latency"])
            self.assertEqual([first["initial"][a]["reasons"][0] for a in
                              ("conservative", "balanced", "aggressive")], expected)
            self.assertNotIn("bad input", encode(first))

    def test_no_session_or_unsupported(self):
        engine = self.setup_engine("calendar")
        system = Coordinator(engine)
        self.assertIsNone(system.capture("BAD", clock(12)))
        for when in ["2026-03-06T22:00:00Z", "2026-03-15T12:00:00Z", "2026-04-01T14:00:00Z"]:
            tick = SimulationClock(timestamp(when))
            # Skip all future bars by using the last registered tick on a fresh isolated calendar book.
            data = tape()
            path = self.root / str(tick.now.date())
            ledger = Ledger(path)
            ledger.initialize("test", OPEN, {"S1": data.discover(OPEN, OPEN)[0].instrument})
            risk = RiskController(ledger, "test", data)
            risk.start(tick, execution=Model())
            runner = Execution(risk)
            runner.tick(tick)
            self.assertIsNone(Coordinator(runner).capture("S1", tick))
            self.assertEqual(risk.audit()["events"][-1]["reason"],
                             "unknown" if tick.now.month == 4 else "closed")
        self.assertEqual(engine.risk.audit()["events"][-1]["reason"], "unsupported")

    def test_no_existing_run_mutation(self):
        engine = self.setup_engine("running")
        candidate = Candidate("balanced", Parameters(), "a"*64, WHEN)
        before = engine.risk.audit()["digest"]
        with self.assertRaisesRegex(ValueError, "initialized"):
            Coordinator(engine, candidate=candidate).capture("S1", clock(12))
        self.assertEqual(before, engine.risk.audit()["digest"])
        self.assertEqual(engine.halt(clock(12))["status"], "halted")
        with self.assertRaises(ValueError):
            evaluate(self.root / "running", Episode(1, 1, "range", 1), candidate)
        self.assertEqual(engine.tick(clock(13))["status"], "halted")

    def test_held_out_access_and_reuse(self):
        lab = Lab(self.root / "partition")
        train, validation, held = plan(0)
        lab.registry.partition("0", train, validation, held)
        for stage in ("training", "validation", "test", "diagnostic"):
            with self.assertRaises(ValueError):
                lab.run(held[0], stage=stage)
        with self.assertRaises(ValueError):
            lab.registry.partition("new", train, validation, held)
        with self.assertRaises(ValueError):
            training_summary("balanced", [dict(stage="test", version="strategy.1")])

    def test_cancellation_limits_and_cache(self):
        halt = Event()
        updates = []
        lab = Lab(self.root / "small", Limits(experiments=1), cancel=halt, progress=updates.append)
        training, validation, held = plan(0)
        lab.registry.partition("0", training, validation, held)
        first = lab.run(training[0])
        first["status"] = "tampered"
        self.assertEqual(lab.run(training[0])["status"], "complete")
        self.assertEqual(len(updates), 1)
        with self.assertRaisesRegex(ValueError, "budget"):
            lab.run(training[1])
        halt.set()
        with self.assertRaises(InterruptedError):
            lab.run(training[2])

    def test_data_budget_and_target(self):
        for target in Portfolio:
            lab = Lab(self.root / target.value, Limits(bars=13), target=target)
            training, validation, held = plan(0)
            lab.registry.partition("0", training, validation, held)
            with self.assertRaisesRegex(ValueError, "budget"):
                lab.run(training[0])
            self.assertFalse(lab.log)
        with self.assertRaises(ValueError):
            Limits(candidates=0)

    def test_stress_and_policy_immutability(self):
        spec = Episode(1, 1, "rising", 0)
        normal = evaluate(self.root / "normal", spec)
        fee = evaluate(self.root / "fee", spec, conditions=Conditions(Model(fixed="0.02")))
        late = evaluate(self.root / "late", spec, conditions=Conditions(Model(submit_seconds=300)))
        self.assertEqual(normal["binding"]["policies"], {k.value: p.digest for k,p in defaults().items()})
        self.assertIn("FEE", fee["accounts"]["conservative"]["rejection_reasons"])
        self.assertNotEqual(normal["accounts"]["conservative"]["net"], late["accounts"]["conservative"]["net"])
        with self.assertRaisesRegex(ValueError, "unmatched"):
            pair("validation", "cost", normal, fee, "conservative")

    def test_interruption_and_master_stop(self):
        for fault in ("interruption", "stop"):
            result = evaluate(self.root / fault, Episode(1, 2, "rising", 1), conditions=Conditions(fault=fault))
            self.assertEqual(result["status"], "halted")
            self.assertTrue(all(b["reconciled"] for b in result["accounts"].values()))

    def test_controlled_operator_lifecycle(self):
        lab = Lab(self.root / "control", control=True)
        fold = lab.fold(0, Gates(1, 1))
        version, outcome = fold["selection"], fold["outcome"]
        self.assertEqual(outcome["state"], "ELIGIBLE_FOR_REVIEW")
        reg = lab.registry
        item = reg.candidate(version)
        digest = outcome["report_hash"]
        for operator, config, report_hash in [(Operator("operator.local"), item.key, digest),
                                              ("conservative", item.key, digest),
                                              (lab.operator, "fake", digest), (lab.operator, item.key, "fake")]:
            with self.assertRaises(ValueError):
                reg.approve(operator, version, config, report_hash, WHEN, "test")
        spec = Episode(6, 780, "control", 0)
        with self.assertRaises(ValueError):
            reg.activate(lab.operator, version, "before", spec, WHEN, "unapproved")
        reg.approve(lab.operator, version, item.key, digest, WHEN, "tested")
        self.assertFalse(reg.events("activation."))
        with self.assertRaises(ValueError):
            reg.activate(lab.operator, version, "not_control", replace(spec, family="rising"), WHEN, "scope")
        result = reg.activate(lab.operator, version, "new", spec, WHEN, "reviewed")
        self.assertEqual(result["version"], version)
        with self.assertRaises(ValueError):
            reg.activate(lab.operator, version, "new", spec, WHEN, "repeated")
        rollback = reg.activate(lab.operator, "strategy.1", "old", replace(spec,index=7),
                                WHEN, "previous", rollback=True)
        self.assertEqual(rollback["version"], "strategy.1")
        self.assertEqual(reg.events("activation.")[-1]["previous"], version)
        with sqlite3.connect(reg.path) as db, self.assertRaises(sqlite3.IntegrityError):
            db.execute("UPDATE research SET body='changed'")
        with self.assertRaises(ValueError):
            reg.freeze("another", version, plan(0,control=True)[2], outcome["report"]["pairs"])

    def test_rejected_and_insufficient_cannot_activate(self):
        lab = Lab(self.root / "natural")
        fold = lab.fold(0)
        self.assertEqual({r["state"] for r in lab.registry.events("outcome.")},
                         {"REJECTED", "INSUFFICIENT_EVIDENCE"})
        for row in lab.registry.events("version."):
            with self.assertRaises(ValueError):
                lab.registry.approve(lab.operator, row["version"], row["config_hash"],
                                     fold["outcome"]["report_hash"], WHEN, "attempt")
        with self.assertRaises(ValueError):
            lab.run(plan(0)[2][0], conditions=Conditions(latency=5), stage="test")
        self.assertFalse(lab.registry.events("activation."))
        training = [lab.run(s) for s in plan(0)[0]]
        with self.assertRaisesRegex(ValueError, "closed"):
            lab.develop(training, Gates())
        with self.assertRaises(ValueError):
            lab.registry.freeze("0", fold["selection"], plan(0)[2],
                                fold["outcome"]["report"]["pairs"][:3])


class Validation(unittest.TestCase):
    def test_overfitting_and_sample_gates(self):
        pairs = [dict(stage=stage, version="v", session=i, seed=i, label=label, trades=2,
                      complete=True, violations=[], baseline_net="0", candidate_net="0.01",
                      drawdown="0", prior_drawdown="0", passive="0.02")
                 for i, stage in enumerate(("validation", "test")) for label in ("normal", "cost")]
        self.assertEqual(assess("v", pairs, Gates())["state"], "INSUFFICIENT_EVIDENCE")
        for changed, expected in [(dict(candidate_net="-0.01"), "NO_ROBUST_EXCESS"),
                                  (dict(candidate_net="0.005"), "COST_SENSITIVITY"),
                                  (dict(drawdown="0.05"), "DRAWDOWN"),
                                  (dict(violations=["EXPOSURE"]), "INCOMPLETE_OR_UNSAFE"),
                                  (dict(candidate_net=None), "MISSING_METRIC")]:
            result = assess("v", [*pairs[:-1], dict(pairs[-1], **changed)], Gates(1,1))
            self.assertEqual(result["state"], "VALIDATION_FAILED")
            self.assertIn(expected, result["failed"])

    def test_offline_deterministic_learning(self):
        code = ("import sys,runpy; sys.addaudithook(lambda e,a: sys.exit(99) if "
                "e.startswith('socket.') else None); sys.argv=['mad_trader','learn']; "
                "runpy.run_module('mad_trader',run_name='__main__')")
        def output():
            return subprocess.check_output([sys.executable, "-B", "-c", code])
        first = output()
        self.assertEqual(first, output())
        payload = json.loads(first)
        self.assertEqual(payload["sha256"], sha(encode(payload["report"])))
        result = payload["report"]
        self.assertEqual(len(result["folds"]), 2)
        self.assertEqual(result["retained"], "strategy.1")
        self.assertTrue(result["replay"]["verified"])
        self.assertEqual(result["hypothesis_replay"], "verified")
        self.assertFalse(result["registry"]["approvals"])
        self.assertTrue(all(r["state"] in ("REJECTED", "INSUFFICIENT_EVIDENCE")
                            for r in result["registry"]["outcomes"]))
        self.assertEqual(len(result["acceptance_fixture"]["registry"]["activations"]), 2)
