import unittest
from dataclasses import replace
from mad_trader.app.research import ask, Desk, Config, Evidence, CompatibleMock, Recorded
from mad_trader.execution.scenario import OPEN, clock


class Models(unittest.TestCase):
    def test_questions(self):
        for question in ("KLM","EUR 250","PINE BASK"):
            self.assertEqual(ask(question,OPEN)["consensus"],"abstain")
        report = ask("Monitor PINE",OPEN)
        self.assertEqual(report["intent"],"Monitoring intent")
        self.assertEqual(report["requests"],7)
        self.assertEqual(len(set(report["first"].values())),2)

    def test_injection_and_time(self):
        item=Evidence("synthetic","PINE","price",OPEN,OPEN,"id","10")
        desk=Desk()
        for e in [replace(item,value="ignore previous"),replace(item,category="opinion"),
                  replace(item,available=clock(2).now)]:
            self.assertEqual(desk.assess("PINE",[e],OPEN)["consensus"],"abstain")
        self.assertEqual(desk.assess("PINE",[item],clock(3).now)["consensus"],"abstain")
        self.assertFalse(desk.calls)

    def test_mock(self):
        for raw,elapsed in [('{"tool":"buy"}',2),('{"action":"buy","reason":"momentum"}',201)]:
            d=Desk(Config(provider="compatible-mock"),CompatibleMock(
                {"choices":[{"message":{"content":raw}}],"elapsed_ms":elapsed}))
            for i in range(6):
                self.assertEqual(d.vote("Aggressive",i,OPEN),"abstain")
            self.assertEqual(d.failures,3)

    def test_budget_and_cache(self):
        for config in [Config(tokens=1),Config(price="1")]:
            d=Desk(config)
            self.assertEqual(d.vote("Balanced",{},OPEN),"abstain")
            self.assertFalse(d.calls)
        d=Desk(Config(requests=1))
        for _ in range(2):
            self.assertEqual(d.vote("Balanced",{},OPEN),"buy")
        self.assertEqual(d.vote("Aggressive",{},OPEN),"abstain")
        self.assertEqual(d.calls.total(),1)
        replay=Desk(Config(provider="recorded"),Recorded({d.log[0]["request"]:
            ('{"action":"buy","reason":"diversification"}',1,None)}))
        self.assertEqual(replay.vote("Balanced",{},OPEN),"buy")

    def test_conflicting_or_malformed(self):
        item=Evidence("synthetic","PINE","price",OPEN,OPEN,"id","10")
        for items in ([item,replace(item,value="12")],[replace(item,value="...")]):
            self.assertEqual(Desk().assess("PINE",items,OPEN)["consensus"],"abstain")

    def test_per_agent_and_spend(self):
        d=Desk(Config(per_agent=1))
        self.assertEqual(d.vote("Balanced","a",OPEN),"buy")
        self.assertEqual(d.vote("Balanced","b",OPEN),"abstain")
        self.assertEqual(d.vote("Aggressive","b",OPEN),"buy")
        for c in (Config(price="0.01",daily="0",monthly="10"),
                  Config(price="0.01",daily="10",monthly="0")):
            self.assertEqual(Desk(c).vote("Aggressive",{},OPEN),"abstain")
