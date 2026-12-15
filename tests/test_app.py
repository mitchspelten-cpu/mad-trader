"""Local-only API tests. TestClient dispatches ASGI directly."""
import tempfile
import unittest
from datetime import datetime, date, UTC, timedelta
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch, Mock

from fastapi.testclient import TestClient
from mad_trader.app import api, store, jobs
from mad_trader.app.views import Filters, bounds, unique, project, productivity
from mad_trader.app.record import capture


class Projection(unittest.TestCase):
    def test_allocation_contract(self):
        with self.assertRaises(ValueError):
            api.PlannedPolicy(sleeve_bps={"core":8000,"growth":3000})
        with self.assertRaises(ValueError):
            api.PlannedPolicy(deploy_settled="yes")

    def test_timezone(self):
        for day,hours in (("2026-03-29",23),("2026-10-25",25)):
            lo,hi = bounds(Filters(period="Today"),None,datetime.fromisoformat(day+"T12:00:00Z"))
            self.assertEqual(hi-lo,timedelta(hours=hours))

    def test_exclusive_custom(self):
        lo,hi = bounds(Filters(period="Custom",start=date(2026,1,1),end=date(2026,1,2)),None)
        self.assertEqual(hi.isoformat(),"2026-01-01T23:00:00+00:00")
        with self.assertRaises(ValueError):
            bounds(Filters(period="Custom"),None)

    def test_year(self):
        lo,hi = bounds(Filters(period="Last 12 months",anchor="Simulation",zone="UTC"),"2024-02-28T15:00:00Z")
        self.assertEqual(lo.date(),date(2023,2,28))
        self.assertEqual(hi.date(),date(2024,2,29))

    def test_dedup(self):
        for k in ("fill","id","decision_id"):
            self.assertEqual(len(unique([{k:"1"}]*3,k)),1)
            with self.assertRaises(ValueError):
                unique([{k:"1"},{k:"1","at":"changed"}],k)

    def test_empty_stop(self):
        self.assertEqual(productivity("simulate",dict(groups={},at="x",history=[]),Filters())["metrics"],[])

    def test_unconfirmed(self):
        engine=Mock()
        engine.halt.return_value={"status":"STOP_UNCONFIRMED"}
        engine.risk.audit.return_value=dict(halted=False,events=[{"status":"tick"}])
        with self.assertRaises(ValueError):
            jobs.verify_stop(engine,None)


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        path=Path(cls.tmp.name)
        cls.stack=[patch.object(mod,"HOME",path) for mod in (store,api,jobs)]
        for p in cls.stack:
            p.start()
        cls.base="http://127.0.0.1:8765"
        cls.client=TestClient(api.app,base_url=cls.base)
        cls.client.__enter__()
        password=__import__("secrets").token_hex(24)
        api.auth.enroll(password)
        cls.csrf=cls.client.post(api.BASE+"/login",json={"password":password},
            headers={"origin":cls.base,"x-mad-local":"draft-or-simulation"}).json()["csrf"]
        for kind in ("simulate","portfolio","agents"):
            data,source=capture(kind)
            store.save(kind,kind,data,source)

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None,None,None)
        for p in cls.stack:
            p.stop()
        cls.tmp.cleanup()

    def post(self,k,body,origin=None):
        return self.client.post(api.BASE+"/"+k,json=body,headers={"origin":origin or self.base,
                                 "x-mad-local":"draft-or-simulation","x-csrf":self.csrf,
                                 "x-command":__import__("uuid").uuid4().hex})

    def test_security(self):
        self.assertEqual(self.post("start",{"kind":"simulate"},"https://invalid.example").status_code,403)
        self.assertEqual(self.client.post(api.BASE+"/start",json={"kind":"simulate"}).status_code,403)
        self.assertEqual(self.client.get(api.BASE+"/health",headers={"host":"invalid.example"}).status_code,403)
        self.assertEqual(self.post("research",{"message":"x"*8400}).status_code,413)
        self.assertEqual(self.post("start",{"kind":"broker"}).status_code,422)

    def test_no_execution_or_approval(self):
        for k in ("execute","activate","approve","payment","reset","resume"):
            self.assertNotEqual(self.post(k,{}).status_code,200)
        for k in ("risk","execution","broker"):
            self.assertEqual(self.post("preferences",{k:True}).status_code,422)

    def test_funding(self):
        payload=dict(amount="100.01",currency="EUR",purpose="Retain cash",expires="2090-01-01T00:00:00Z")
        before=api.snapshot("portfolio")
        for extra in [dict(amount="NaN"),dict(amount="0"),dict(method="SEPA"),dict(url="https://invalid.example"),
                      dict(account="broker"),dict(settlement="settled")]:
            self.assertEqual(self.post("funding",payload|extra).status_code,422)
        receipt=self.post("funding",payload).json()
        self.assertIsNone(receipt["settlement"])
        self.assertEqual(before,api.snapshot("portfolio"))

    def test_instruction(self):
        payload=dict(amount="1.00000001",currency="USD",instrument="S1",target="Quantity",budget="25",
                     expires="2090-01-01T00:00:00Z",funding="Future deposit",reference="",constraints="",
                     horizon="Long-term",management="Monitor only")
        self.assertEqual(self.post("instruction",payload|dict(budget="0")).status_code,422)
        self.assertEqual(self.post("instruction",payload|dict(execution="enabled")).status_code,422)
        result=self.post("instruction",payload).json()
        self.assertEqual(result["execution"],"Disabled")
        self.assertEqual(result["amount"],payload["amount"])

    def test_snapshot(self):
        data=self.client.get(api.BASE+"/snapshot/agents").json()
        self.assertEqual(len(data["groups"]["Debate"]),9)
        self.assertEqual(data["history"][-1]["values"]["Combined"],"397898949/1000000")
        self.assertEqual(data["books"][-1]["exact"]["equity"],"397898949/1000000")
        self.assertEqual(self.client.get(api.BASE+"/events/agents/Fills?limit=101").status_code,422)
        self.assertEqual(self.client.get(api.BASE+"/snapshot/missing").status_code,409)

    def test_productivity(self):
        result=api.analytics("simulate",Filters())
        metrics={m.name:m.value for m in result.metrics}
        self.assertEqual(metrics["Total fills"],"22")
        self.assertEqual(metrics["Closed trades"],"8")
        self.assertEqual(metrics["Partial fills"],"4")
        self.assertEqual(metrics["Orders executed"],"18")
        self.assertIsNone(metrics["Decisions"])
        self.assertEqual(result.digest,api.snapshot("simulate").digest)

    def test_event_attribution(self):
        metrics={m.name:m.value for m in api.analytics("agents",Filters()).metrics}
        self.assertEqual([metrics[k] for k in ("Opportunities analyzed","Individual assessments",
                         "Consensus outcomes","Decisions")],["9","27","9","36"])
        unsupported=api.analytics("agents",Filters(strategy="not-recorded"))
        self.assertTrue(all(m.value is None for m in unsupported.metrics))
        _,data=store.load("portfolio")
        view=project("portfolio",data)
        rows=view["groups"]["Dividends"]
        for row in rows:
            row.update(paid=False,paid_at=None)
        result=productivity("portfolio",view,Filters())
        self.assertEqual(result["metrics"][-1]["value"],"0.00 USD")
        for row in rows:
            row.update(paid=True,paid_at="2026-03-11T00:00:00Z")
        result=productivity("portfolio",view,Filters(period="Custom",zone="UTC",
            start=date(2026,3,10),end=date(2026,3,11)))
        self.assertEqual(result["metrics"][-1]["value"],"0.00 USD")
        self.assertEqual(result["metrics"][-3]["value"],"0.40 USD")

    def test_isolation(self):
        for anchor,expected in [("Simulation","9"),("Calendar","0")]:
            with patch("mad_trader.app.views.bounds",wraps=bounds) as clock:
                if anchor=="Calendar":
                    clock.return_value=bounds(Filters(period="Today"),None,datetime(2040,1,1,tzinfo=UTC))
                metrics=api.analytics("agents",Filters(period="Today",anchor=anchor,portfolio="balanced")).metrics
                self.assertEqual(metrics[1].value,expected)
        summary=api.analytics("portfolio",Filters(instrument="S1"))
        self.assertEqual(len(summary.dividends),4)
        self.assertEqual(summary.metrics[-1].value,"0.40 USD")

    def test_stale(self):
        data=api.snapshot("simulate")
        self.assertTrue(any(x["problems"] for x in data.groups["Samples"]))
        # A missing pending-order mark does not invalidate held cash.
        self.assertTrue(any("pending_mark_unavailable" in x["problems"].values()
                            for x in data.groups["Samples"]))
        # An actually missing equity valuation must leave a gap in both series.
        _,raw=store.load("simulate")
        for sample in raw["portfolios"][0]["history"]:
            sample["metrics"]["equity"]=None
        points=project("simulate",raw)["history"]
        self.assertTrue(all(x["values"]["Combined"] is None and
                            x["returns"]["conservative"] is None for x in points))

    def test_no_restart(self):
        key="a"*32
        with store.db() as c:
            c.execute("INSERT INTO runs(id,state,kind,progress,created) VALUES(?,'running','simulate',0,?)",(key,store.now()))
        jobs.Manager().recover()
        self.assertEqual(self.post("stop",dict(id=key)).json()["state"],"interrupted")

    def test_stop(self):
        key="e"*32
        with store.db() as c:
            c.execute("INSERT INTO runs(id,state,kind,progress,created) VALUES(?,'running','simulate',0,?)",(key,store.now()))
        first=self.post("stop",dict(id=key)).json()
        again=self.post("stop",dict(id=key)).json()
        self.assertEqual(first["requested"],again["requested"])
        self.assertIsNone(first["receipt"])
        jobs.work(key,"simulate")
        result=self.post("stop",dict(id=key)).json()
        self.assertEqual(result["state"],"halted")
        self.assertTrue(result["receipt"])
        self.assertEqual(api.snapshot(key).receipt,result["receipt"])

    def test_learning(self):
        data,source=capture("learn")
        store.save("learn","learn",data,source)
        snapshot=api.snapshot("learn")
        self.assertTrue(snapshot.groups["Fixture"][0]["activated"])
        registry={r["item"]:r["details"] for r in snapshot.groups["Registry"]}
        self.assertEqual(registry["approvals"],[])
        self.assertEqual(registry["activations"],[])
        self.assertEqual(snapshot.baseline,"strategy.1")
