"""Controlled synthetic postings. No market orders or external connections."""

from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from ..domain import Portfolio
from ..market.provider import SyntheticProvider
from ..market.repository import DatasetRepository
from ..replay import timestamp
from .journal import Ledger
from .model import Event, Scope, display, encode, sha
from .valuation import combined, maximum_drawdown, value

OPEN = timestamp("2026-03-06T14:30:00Z")
CHECKPOINTS = tuple(map(timestamp, (
    "2026-03-06T14:35:01Z", "2026-03-09T13:35:01Z",
    "2026-03-10T13:35:01Z", "2026-03-10T13:36:00Z",
)))


def market():
    directory = Path(__file__).parent.parent / "data" / "portfolio"
    return SyntheticProvider(DatasetRepository(directory).load(1))


def scenario(etf_shares: str) -> list[Event]:
    def record(ref, at, kind, **p):
        return Event(ref, ref, timestamp("2026-03-" + at + "Z"), kind, p)

    return [
        record("hold", "06T14:30:01", "reserve_cash", instrument="S1",
               reservation="cash1", amount="10.00"),
        record("buy1", "06T14:31:00", "buy", instrument="S1", reservation="cash1",
               fill="f1", quantity="0.40", price="10", fee="0.01"),
        record("buy2", "06T14:31:01", "buy", instrument="S1", reservation="cash1",
               fill="f2", quantity="0.35", price="12", fee="0.02"),
        record("unused", "06T14:31:02", "release", reservation="cash1"),
        record("hold2", "06T14:32:00", "reserve_cash", instrument="S2",
               reservation="cash2", amount="25"),
        record("buy3", "06T14:32:01", "buy", instrument="S2", reservation="cash2",
               fill="f3", quantity=etf_shares, price="20", fee="0.01"),
        record("unused2", "06T14:32:02", "release", reservation="cash2"),
        record("hold3", "06T14:33:00", "reserve_sell", instrument="S1",
               reservation="shares", quantity="0.60"),
        record("sale", "06T14:33:01", "sell", instrument="S1", reservation="shares",
               fill="f4", quantity="0.50", price="14", fee="0.03"),
        record("unused3", "06T14:33:02", "release", reservation="shares"),
        record("notice", "06T14:34:00", "announce", instrument="S1", action="A2",
               effective="2026-03-10T13:30:00Z", rate="0.20"),
        record("split", "09T13:30:00", "split", instrument="S1", action="A1",
               effective="2026-03-09T13:30:00Z", ratio="2"),
        record("earned", "10T13:30:00", "entitle", action="A2"),
        record("receipt", "10T13:36:00", "pay", action="A2"),
    ]


def _summary(ledger, scope, provider, shares):
    events = scenario(shares)
    reserved = ledger.post(scope, events[0])
    final = ledger.post(scope, *events[1:])
    series = [value(ledger, scope, provider, t) for t in CHECKPOINTS]
    last = series[-1]
    final.reconcile()
    return last, {
        "portfolio": scope.portfolio.value,
        "initial": display(final.initial),
        "first_reservation": display(reserved.reserved),
        "available_after_reservation": display(reserved.available),
        "settled": display(final.settled), "available": display(final.available),
        "residual_exact": str(final.residual), "fees": display(final.transaction_costs),
        "dividends_paid": display(final.income(True)),
        "positions": {s: {"quantity": display(final.quantity(s), 8),
                          "remaining_basis_exact": str(final.basis(s)),
                          "average_cost": display(final.average_cost(s), 8)}
                      for s in sorted(final.instruments)},
        "realized": display(final.realized), "unrealized": display(last.unrealized),
        "net": display(last.net), "return_pct": display(100 * last.total_return),
        "gross_exposure_pct": display(100 * last.gross_exposure),
        "max_drawdown_pct": display(100 * maximum_drawdown(series)),
        "history": [{"at": v.at, "equity": display(v.equity), "invested": display(v.invested),
                     "receivable": display(v.state.receivable), "cash": display(v.state.cash),
                     "sequence": v.state.sequence,
                     "marks": {s: asdict(m.raw.origin) for s, m in v.marks.items()}}
                    for v in series],
        "event_digest": final.event_digest, "state_digest": final.state_digest,
        "reconciled": final == last.state,
    }


def demonstrate():
    with TemporaryDirectory() as folder:
        ledger = Ledger(Path(folder) / "synthetic.sqlite")
        provider = market()
        instruments = {l.instrument_id: l.instrument for l in provider.discover(OPEN, OPEN)}
        ledger.initialize("synthetic", OPEN, instruments)
        results = [_summary(ledger, Scope("synthetic", p), provider, q)
                   for p, q in zip(Portfolio, ("0.25", "0.5", "0.75", "1"), strict=True)]
        report = {"mode": "synthetic offline accounting only", "currency": "USD",
                  "coverage": asdict(provider.coverage(CHECKPOINTS[-1])),
                  "portfolios": [summary for _, summary in results],
                  "combined_equity_independent_simulations": display(combined([v for v, _ in results]))}
        print(encode({"report": report, "sha256": sha(encode(report))}))
