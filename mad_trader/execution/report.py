"""Verified account summaries. All exact amounts serialize as rational strings."""

from fractions import Fraction as F

from ..accounting.journal import _reduce
from ..accounting.model import Scope
from ..accounting.valuation import mark_state
from ..domain import Portfolio, require
from ..replay import timestamp


def reconcile(engine, run, portfolio):
    """Match both directions, including a verified prefix of imported history."""
    scope = Scope(run.run, portfolio)
    state, events = engine.ledger._verified(run.db, scope)
    opening = run.rows[0]["binding"]["books"][portfolio.value]
    prefix = None
    for event in events[:opening["sequence"]]:
        prefix = _reduce(prefix, scope, event)
    require(prefix.state_digest == opening["digest"], "opening ledger mismatch")
    rows = [r for r in run.rows if r.get("portfolio") == portfolio.value]
    fills = [r for r in rows if r["status"] == "fill"]
    posted = {e.payload["fill"]: e for e in events[opening["sequence"]:] if e.kind in ("buy", "sell")}
    require(len(posted) == len(fills) and set(posted) == {f["fill"] for f in fills},
            "unmatched execution")
    authorities = [o for o in run.working(portfolio) if not o["protective"]]
    authorities.extend(r for r in run.active.values() if r["portfolio"] == portfolio.value)
    require(len(authorities) <= 1, "overlapping discretion")
    for row in authorities:
        hold = state.holds[row["reservation"]]
        terms = row["proposal"]
        quantity = F(row.get("remaining", terms["quantity"]))
        cash = terms["action"] == "buy"
        required = (quantity * F(terms["limit"]) + F(terms["fee"]) - F(row.get("fees", "0"))
                    if cash else quantity)
        require(hold.instrument == terms["instrument"] and hold.cash == cash
                and hold.remaining >= required > 0, "unbacked order")
    for order in run.working(portfolio):
        if order["protective"]:
            require(0 < F(order["remaining"]) <= state.quantity(order["instrument"]),
                    "unbacked protection")
    return state, rows, fills, posted


def _portfolio(engine, run, portfolio, at):
    state, rows, fills, posted = reconcile(engine, run, portfolio)
    value = mark_state(state, engine.risk._provider, at)
    for fill in fills:
        event = posted[fill["fill"]]
        require(event.at == timestamp(fill["at"]) and event.kind == fill["side"]
                and event.payload["instrument"] == fill["instrument"]
                and all(F(event.payload[k]) == F(fill[k]) for k in ("quantity", "fee", "price")),
                "execution reconciliation failed")
    orders = [o for o in run.orders.values() if o["portfolio"] == portfolio.value]
    for order in orders:
        if order["protective"]:
            continue
        parts = [r for r in fills if r["order_id"] == order["id"]]
        require(sum(F(f["quantity"]) for f in parts) + F(order["remaining"]) ==
                F(order["proposal"]["quantity"]) and
                sum(F(f["fee"]) for f in parts) == F(order["fees"]) <= F(order["proposal"]["fee"]),
                "order reconciliation failed")
    # A trade closes on a return to flat. Include every partial FIFO disposal once.
    pending, closed = {}, []
    for fill in fills:
        key = fill["instrument"]
        pending[key] = pending.get(key, F()) + F(fill["realized"])
        if not F(fill["position"]):
            closed.append(dict(instrument=key, pnl=pending.pop(key), end=fill["at"]))
    history = [r for r in rows if r["status"] == "sample"]
    draws = [r["metrics"]["drawdown"] for r in history]
    wins = sum(r["pnl"] > 0 for r in closed)
    return dict(portfolio=portfolio.value, starting=state.initial, ending=value.equity,
                cash=state.cash, reserved=state.reserved, realized=state.realized,
                unrealized=value.unrealized, paid=state.income(True), receivable=state.receivable,
                gross=value.invested, exposure=value.gross_exposure,
                positions={s: state.quantity(s) for s in state.instruments}, problems=value.problems,
                fees=state.transaction_costs, spread=sum((F(f["spread"]) for f in fills), F()),
                slippage=sum((F(f["slippage"]) for f in fills), F()), fills=fills, fill_count=len(fills),
                trades=closed, trade_count=len(closed), wins=wins, losses=sum(t["pnl"] < 0 for t in closed),
                win_rate=F(wins, len(closed)) if closed else None, history=history,
                max_drawdown=max(map(F, draws)) if draws and None not in draws else None,
                breaches=[r["sequence"] for r in history if r["breaches"]],
                orders=orders, canceled=sum(o["state"] == "canceled" for o in orders),
                rejected=sum(o["state"] == "rejected" for o in orders),
                expired=sum(o["state"] == "expired" for o in orders),
                protective_exits=sum(f["protective"] for f in fills),
                decisions=[r for r in rows if r["status"] in ("authorized", "vetoed", "blocked")],
                vetoes=sum(r["status"] == "vetoed" for r in rows),
                policy=run.profiles[portfolio].digest, ledger=state.state_digest, reconciled=True)


def report(engine):
    with engine.ledger._transaction() as db:
        run, _ = engine._load(db)
        at = timestamp(run.rows[-1]["at"])
        portfolios = [_portfolio(engine, run, p, at) for p in Portfolio]
        incomplete = (not run.last_tick or run.active or any(p["problems"] for p in portfolios)
                      or any(not o["protective"] for p in Portfolio for o in run.working(p))
                      or any(r["status"] == "blocked" or r.get("problems") for r in run.rows))
        status = "halted" if run.generation else "incomplete" if incomplete else "complete"
        return dict(mode="offline simulation", currency="USD", status=status, at=at,
                    binding=run.rows[0]["binding"], experiment=run.run, portfolios=portfolios,
                    audit_digest=run.tip, generation=run.generation,
                    receipt=next((r["receipt"] for r in run.rows if r["status"] == "halted"), None))
