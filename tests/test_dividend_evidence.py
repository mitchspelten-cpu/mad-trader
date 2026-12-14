"""Settlement and bidirectional evidence checks, including empty books."""

import unittest
from dataclasses import replace
from datetime import timedelta
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from mad_trader.accounting.demo import OPEN, CHECKPOINTS, market, scenario
from mad_trader.accounting.journal import Ledger
from mad_trader.accounting.model import Event, Scope
from mad_trader.accounting.valuation import value
from mad_trader.domain import Portfolio
from mad_trader.replay import SimulationClock
from mad_trader.risk.controller import RiskController
from mad_trader.risk.policy import Proposal


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "fixture.sqlite"
        self.data = market()
        self.db = Ledger(self.path, evidence=self.data)
        self.scope = Scope("fixture", Portfolio.BALANCED)
        self.db.initialize("fixture", OPEN,
                           {i.instrument_id:i.instrument for i in self.data.discover(OPEN, OPEN)})
        self.records = scenario("0.5")

    def test_payable_is_separate_and_inclusive(self):
        before = self.db.post(self.scope, *self.records[:-1])
        self.assertEqual(before.receivable, Fraction("0.10"))
        receipt = self.records[-1]
        with self.assertRaisesRegex(ValueError, "premature"):
            self.db.post(self.scope, replace(receipt, at=receipt.at-timedelta(microseconds=1)))
        self.assertEqual(before, self.db.reconstruct(self.scope))
        paid = self.db.post(self.scope, receipt)
        self.assertEqual(paid.cash, Fraction("88.83"))
        self.assertEqual(paid.receivable, 0)
        self.assertEqual(value(self.db,self.scope,self.data,receipt.at).equity, Fraction("103.33"))

    def test_unknown_wrong_rate_and_wrong_date_roll_back(self):
        declaration = self.records[10]
        for changes in ({"action":"fake"}, {"instrument":"S2"}, {"rate":"5"},
                        {"payable":"2026-03-10T13:31:00Z"},
                        {"payable":"2026-03-09T14:00:00Z"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.db.post(self.scope, replace(declaration,payload={**declaration.payload,**changes}))
        self.assertEqual(self.db.reconstruct(self.scope).sequence, 1)
        with self.assertRaises(ValueError):
            self.db.post(self.scope, replace(declaration, at=OPEN))

    def test_reject_unsubstantiated_correction(self):
        final = self.db.post(self.scope, *self.records)
        with self.assertRaisesRegex(ValueError, "evidence mismatch"):
            self.db.post(self.scope, Event("correct","correct",CHECKPOINTS[3],"correct_dividend",
                                          {"action":"A2","rate":"100","reason":"unsupported"}))
        self.assertEqual(self.db.reconstruct(self.scope), final)

    def test_missing_action_evidence_invalidates_paid_income_and_risk(self):
        self.db.post(self.scope, *self.records)
        self.data.data = replace(self.data.data, actions=self.data.data.actions[:1])
        valuation = value(self.db, self.scope, self.data, CHECKPOINTS[-1])
        self.assertIsNone(valuation.equity)
        self.assertEqual(valuation.problems["S1"], "dividend_reconciliation")
        risk = RiskController(self.db, "fixture", self.data)
        clock = SimulationClock(CHECKPOINTS[-1])
        risk.start(clock)
        row = risk.evaluate(Proposal(self.scope,"p","i","S1","reduce_only","0.1","7","0"),clock)
        self.assertIn("INCOMPLETE",row["reasons"])
        self.assertNotIn("permit",row)

    def test_missing_ledger_entitlement_and_mismatched_schedule(self):
        self.db.post(self.scope, *self.records[:12])
        self.assertIsNone(value(self.db, self.scope, self.data, CHECKPOINTS[-1]).equity)
        self.db.post(self.scope, *self.records[12:])
        a, b = self.data.data.actions
        self.data.data = replace(self.data.data, actions=(a, replace(b, payable_at=b.payable_at+
                                                                     timedelta(days=1))))
        self.assertIsNone(value(self.db, self.scope, self.data, CHECKPOINTS[-1]).equity)

    def test_unmatched_record_without_holdings_is_not_ignored(self):
        raw = Ledger(self.path)
        notice = self.records[10]
        with self.assertRaisesRegex(ValueError, "unsupported dividend evidence"):
            raw.post(self.scope, replace(notice, payload={**notice.payload, "action":"unknown"}))
        # A legacy late report without payment evidence cannot support valuation.
        raw.post(self.scope, Event("old","old",CHECKPOINTS[-1],"announce",
                 {"instrument":"S1","action":"unknown","effective":"2026-03-06T14:35:00Z","rate":"1"}))
        self.assertIsNone(value(raw,self.scope,self.data,CHECKPOINTS[-1]).equity)

    def test_cash_only_cutoff(self):
        seal = self.data.sealed_through
        current = value(self.db, self.scope, self.data, seal)
        self.assertEqual(current.equity, 100)
        self.assertEqual(current.coverage.sealed_through, seal)
        future = value(self.db, self.scope, self.data, seal + timedelta(microseconds=1))
        self.assertIsNone(future.equity)
        self.assertTrue(future.coverage.beyond_seal)
        self.assertEqual(future.problems, {"coverage":"unsealed"})
