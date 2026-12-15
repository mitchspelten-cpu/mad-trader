"""Explicit, reproducible capture. Never invoked by opening the dashboard."""
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from dataclasses import asdict
from fractions import Fraction as F

from .store import NAMES, initialize, save, encode, sha
from ..accounting import demo
from ..accounting.valuation import value
from ..execution.runner import Execution, RiskController, report, Ledger, Portfolio, Scope
from ..intelligence import runner


def holdings(ledger, key, provider, at):
    result = {}
    for p in Portfolio:
        v = value(ledger, Scope(key, p), provider, at)
        s = v.state
        result[p.value] = [dict(portfolio=p.value, instrument=i, asset=s.instruments[i],
                                quantity=s.quantity(i), basis=s.basis(i), at=at,
                                market_value=None if i in v.problems else
                                s.quantity(i)*F(v.marks[i].raw.bar.close.amount))
                           for i in s.instruments if s.quantity(i)]
    return result


def enrich(kind, data, path):
    if kind == "agents":
        original = data["individual"]
        if runner.experiment(path)["audit"] != original["audit"]:
            raise ValueError("Agent replay mismatch")
        ledger, provider = Ledger(path), runner.tape()
        risk = RiskController(ledger, "matched", provider)
        data["summary"] = report(Execution(risk))
        data["summary"]["holdings"] = holdings(ledger, "matched", provider, data["summary"]["at"])
        data["summary"]["timeline"] = risk.audit()["events"]
        risk.interrupt()
    elif kind == "simulate":
        from .jobs import simulate
        replay = simulate(path, "synthetic-run", False)
        if replay["audit_digest"] != data["audit_digest"]:
            raise ValueError("Execution replay mismatch")
        data.update(holdings=replay["holdings"], timeline=replay["timeline"])
    elif kind == "portfolio":
        provider = demo.market()
        ledger = Ledger(path, evidence=provider)
        ledger.initialize("synthetic", demo.OPEN, {x.instrument_id:x.instrument for x in
                                                  provider.discover(demo.OPEN,demo.OPEN)})
        for p, q, book in zip(Portfolio, ("0.25","0.5","0.75","1"), data["portfolios"], strict=True):
            scope = Scope("synthetic", p)
            v, check = demo._summary(ledger, scope, provider, q)
            if book["state_digest"] != check["state_digest"]:
                raise ValueError("Accounting replay mismatch")
            book.update(income=[asdict(d) for d in v.state.dividends.values()],
                        journal=[json.loads(e.wire()) for e in ledger.history(scope)])
        data["holdings"] = holdings(ledger,"synthetic",provider,demo.CHECKPOINTS[-1])


def capture(kind):
    raw = subprocess.check_output([sys.executable, "-B", "-m", "mad_trader",
                                   *([] if kind == "replay" else [kind])], timeout=180).decode()
    if kind in ("replay", "market-data"):
        data, digest = dict(lines=raw.splitlines()), raw.strip().split("=")[-1]
    else:
        body = json.loads(raw)
        data, digest = body["report"], body["sha256"]
        if sha(encode(data)) != digest:
            raise ValueError("Invalid report")
        with TemporaryDirectory() as folder:
            enrich(kind, data, Path(folder)/"replay.sqlite")
    return data, digest


if __name__ == "__main__":
    initialize()
    for name in NAMES:
        body, digest = capture(name)
        save(name, name, body, digest)
        print(name, digest, flush=True)
