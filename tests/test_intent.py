import unittest
from dataclasses import replace
from mad_trader.app.instructions import Terms, Intent, Dividend
from mad_trader.app.capital import Flow, Account
from mad_trader.execution.scenario import OPEN, clock


class Workflow(unittest.TestCase):
    def setUp(self):
        self.t = Terms("order","PINE","XNYS","USD","0.2","10.1","0.01","9.5","20","future",clock(5).now)
        self.e = Flow("id","deposit","20",OPEN,OPEN,"fixture","future")
        self.a = Account()
        self.i = Intent(self.t)
        self.i.confirm("owner",self.t.fingerprint,OPEN)

    def test_partial_ambiguous_currency(self):
        for events in [[replace(self.e,amount="10")],[self.e,replace(self.e,id="two")],
                       [replace(self.e,currency="EUR")]]:
            self.setUp()
            self.assertFalse(self.i.match(self.a,events,OPEN))
            self.assertTrue(self.a.blocked)
            self.assertEqual(self.a.cash,0)

    def test_missing_and_duplicate(self):
        self.assertFalse(self.i.match(self.a,[],OPEN))
        self.assertTrue(self.i.match(self.a,[self.e,self.e],OPEN))
        self.assertEqual(self.a.available,0)
        self.a.sealed=True
        self.assertTrue(self.i.reserve(self.a,OPEN))

    def test_changes(self):
        self.i.terms=replace(self.t,quantity="0.3")
        with self.assertRaises(ValueError):
            self.i.match(self.a,[self.e],OPEN)
        self.i.cancel()
        with self.assertRaises(ValueError):
            self.i.match(self.a,[self.e],OPEN)

    def test_expired(self):
        self.assertFalse(self.i.match(self.a,[self.e],clock(5).now))
        self.assertEqual(self.i.state,"Expired")

    def test_income(self):
        d = Dividend("future","PINE",OPEN,OPEN,"6","1")
        self.assertEqual(d.income(self.a,OPEN)["receivable"],6)
        event = replace(self.e,kind="dividend",amount="5")
        self.assertTrue(d.receipt(self.a,event,OPEN))
        self.assertFalse(d.receipt(self.a,event,OPEN))
        self.assertEqual(d.income(self.a,OPEN)["paid"],5)
        self.a.sealed=True
        self.assertFalse(d.reinvest(self.a,"original","PINE","0.01","10"))

    def test_original_and_alternatives(self):
        for dest,symbol in (("original","PINE"),("existing","BASK"),("new","BASK"),("strategy","PINE")):
            a=Account()
            a.post(replace(self.e,reference="opening"),OPEN)
            d=Dividend("future","PINE",OPEN,OPEN,"6","1")
            d.receipt(a,replace(self.e,kind="dividend",id="new",amount="5"),OPEN)
            a.sealed=True
            self.assertTrue(d.reinvest(a,dest,symbol,"0.2","10",held={"BASK"},approved={"PINE","BASK"}))
            self.assertEqual(str(d.income(a,OPEN)["reserved"]),"201/100")
