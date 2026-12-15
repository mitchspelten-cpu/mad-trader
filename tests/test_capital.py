import unittest
from dataclasses import replace
from fractions import Fraction as F
from mad_trader.app.capital import Account, Flow, returns
from mad_trader.execution.scenario import OPEN


class Capital(unittest.TestCase):
    def setUp(self):
        self.account = Account()
        self.event = Flow("id","deposit","20",OPEN,OPEN,"fixture","ref")

    def test_pending(self):
        a = self.account
        a.post(replace(self.event,id="pending",kind="pending",settled=None),OPEN)
        self.assertEqual((a.available,a.pending),(0,20))
        a.post(self.event,OPEN,"owner")
        self.assertFalse(a.post(self.event,OPEN))
        self.assertEqual((a.available,a.pending,a.cash),(0,0,20))
        with self.assertRaises(ValueError):
            a.post(replace(self.event,amount="21"),OPEN)
        self.assertTrue(a.blocked)

    def test_policy(self):
        a = self.account
        a.post(self.event,OPEN)
        a.sealed=True
        terms = ("balanced","S1","0.5","10","0.01")
        self.assertTrue(a.allocate("one",*terms))
        self.assertFalse(a.allocate("two",*terms))
        with self.assertRaises(ValueError):
            a.allocate("one",*terms)
        with self.assertRaises(ValueError):
            a.allocate("other",*terms,horizon="Long-term")
        a.finish("one",F(5))
        self.assertEqual(a.available,15)

    def test_currency(self):
        with self.assertRaises(ValueError):
            self.account.post(replace(self.event,currency="EUR"),OPEN)

    def test_performance(self):
        self.assertEqual(returns(100,120,[20],[100]),(0,None))
        self.assertEqual(returns(100,120,[20],[]),(None,None))
        self.assertEqual(returns(100,110,[],[]),(F(1,10),F(1,10)))

    def test_equal_period_irr(self):
        from mad_trader.app.capital import period_irr
        self.assertEqual(period_irr(100,132,[(1,10)],2),F(1,10))
        self.assertIsNone(period_irr(100,132,[(1,None)],2))

    def test_future_and_unsettled(self):
        from datetime import timedelta
        with self.assertRaises(ValueError):
            self.account.post(replace(self.event,settled=OPEN+timedelta(days=1)),OPEN)
        self.assertEqual(self.account.cash,0)

    def test_withdrawal(self):
        a=self.account
        a.post(self.event,OPEN)
        withdrawal=replace(self.event,id="withdrawal",kind="withdrawal",reference="withdrawal")
        with self.assertRaises(ValueError):
            a.post(replace(withdrawal,amount="21"),OPEN)
        a.post(withdrawal,OPEN)
        self.assertEqual(a.available,0)
