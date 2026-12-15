"""Verified account summaries. All exact amounts serialize as rational strings."""

from datetime import timedelta
from fractions import Fraction as F

from ..accounting.journal import _reduce
from ..accounting.model import Scope
from ..accounting.valuation import mark_state
from ..domain import Portfolio, require
from ..replay import digest, timestamp
from .model import Model


def reconcile(risk, run, portfolio):
    """Match both directions, including a verified prefix of imported history."""
    scope = Scope(run.run, portfolio)
    state, events = risk._ledger._verified(run.db, scope)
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
    verify_execution(run, rows, posted, events[opening["sequence"]:], state, risk._provider)
    return state, rows, fills, posted


def verify_execution(run, rows, posted, events, state, provider):
    """Cross-check the two independently replayed projections before another write."""
    model = Model(**run.rows[0]["binding"]["execution"])
    permits, grants, parts, spent = {}, {}, {}, {}
    reservations = {e.payload["reservation"]: e for e in events
                    if e.kind in ("reserve_cash", "reserve_sell")}
    expected = set()
    for row in rows:
        status = row["status"]
        if status == "authorized":
            permits[row["permit"]] = row
            ref = row["reservation"]
            hold = reservations[ref]
            buy = row["proposal"]["action"] == "buy"
            require(hold.kind == ("reserve_cash" if buy else "reserve_sell")
                    and hold.payload["instrument"] == row["proposal"]["instrument"]
                    and hold.payload["amount" if buy else "quantity"] == row["hold"]
                    and hold.at == timestamp(row["at"]), "authorization reservation mismatch")
            expected.add(ref)
        if status == "protective_grant":
            grants[row["grant"]] = row
        if status != "fill":
            continue
        key = row["fill"]
        event = posted[key]
        order = run.orders[row["order_id"]]
        symbol = order["instrument"]
        qty = F(row["quantity"])
        group = parts.setdefault(order["id"], [])
        require(event.at == timestamp(row["at"]) and event.kind == row["side"]
                and event.payload["instrument"] == row["instrument"] == symbol
                and event.payload["reservation"] == row["reservation"]
                and order["portfolio"] == row["portfolio"]
                and order["protective"] == row["protective"]
                and all(F(event.payload[k]) == F(row[k]) for k in ("quantity", "fee", "price")),
                "execution reconciliation failed")
        raw = provider.mark(symbol, event.at).raw
        require(raw and digest([raw]) == row["observation"]
                and raw.bar.end == timestamp(row["modeled_at"])
                and raw.origin.available_at == timestamp(row["available_at"])
                and raw.origin.available_at + timedelta(seconds=model.report_seconds) == event.at,
                "execution observation mismatch")
        slot = (symbol, raw.bar.end)
        spent[slot] = spent.get(slot, F()) + qty
        require(spent[slot] <= model.capacity(raw.bar.volume), "liquidity mismatch")
        ref = F((raw.bar.low if order["protective"] else raw.bar.close).amount)
        quote = model.quote(ref, qty, event.kind == "buy", not group)
        require(ref == F(row["reference"]) and quote == tuple(
            F(row[k]) for k in ("price", "fee", "spread", "slippage")), "cost mismatch")
        if order["protective"]:
            grant = grants[row["authority"]]
            reservation = reservations[row["reservation"]]
            require(event.kind == "sell" and grant["order_id"] == order["id"]
                    and grant["instrument"] == symbol and grant["policy_hash"] == order["policy_hash"]
                    and grant["generation"] == 0 and order["triggered"]
                    and F(grant["quantity"]) >= qty + sum(F(f["quantity"]) for f in group
                                                          if f["authority"] == row["authority"])
                    and reservation.kind == "reserve_sell" and reservation.at == event.at
                    and F(reservation.payload["quantity"]) == qty, "invalid protective fill")
            expected.add(row["reservation"])
        else:
            terms = order["proposal"]
            buy = terms["action"] == "buy"
            price, limit = F(row["price"]), F(terms["limit"])
            require(row["authority"] == order["permit"] and row["reservation"] == order["reservation"]
                    and buy == (event.kind == "buy") and (price <= limit if buy else price >= limit)
                    and timestamp(order["submitted"]) < raw.bar.end and raw.bar.end >= timestamp(order["eligible"])
                    and event.at < timestamp(order["expires"]), "fill outside authorization")
        group.append(row)

    require(expected == set(reservations), "unmatched reservation")
    live = {r["reservation"] for r in run.active.values() if r["portfolio"] == state.scope[1]}
    protected = {}
    for order in run.orders.values():
        if order["portfolio"] != state.scope[1]:
            continue
        group = parts.get(order["id"], [])
        fees = sum(F(f["fee"]) for f in group)
        require([f["fill"] for f in group] == order.get("fills", []) and fees == F(order["fees"]),
                "order fee or fill mismatch")
        working = order["state"] in ("partial", "pending", "triggered")
        remaining = F(order["remaining"])
        require(remaining >= 0 and (remaining == 0) == (order["state"] == "filled"),
                "order remainder mismatch")
        if order["protective"]:
            grant = grants[order["authority"]]
            require(grant["order_id"] == order["id"] and grant["stop"] == order["stop"]
                    and grant["sources"] == order["sources"] and grant["generation"] == 0
                    and grant["instrument"] == order["instrument"]
                    and grant["policy_hash"] == order["policy_hash"]
                    and all(posted[k].kind == "buy" and posted[k].payload["instrument"] == order["instrument"]
                            for k in grant["sources"])
                    and F(grant["quantity"]) == remaining + sum(F(f["quantity"]) for f in group
                                                               if f["authority"] == order["authority"]),
                    "protective authority mismatch")
            if working:
                require(order["instrument"] not in protected, "duplicate protection")
                protected[order["instrument"]] = remaining
            continue
        permit = permits[order["permit"]]
        terms = permit["proposal"]
        require(all(order[k] == permit[k] for k in ("policy_hash", "policy_version", "proposal",
                    "market_hash", "generation", "bound_state", "reservation"))
                and terms["instrument"] == order["instrument"]
                and sum(F(f["quantity"]) for f in group) + remaining == F(terms["quantity"])
                and fees <= F(terms["fee"]), "order reconciliation failed")
        if working:
            live.add(order["reservation"])
            debit = sum(F(f["quantity"]) * F(f["price"]) + F(f["fee"]) for f in group)
            balance = F(permit["hold"]) - debit if terms["action"] == "buy" else remaining
            require(state.holds[order["reservation"]].remaining == balance, "hold remainder mismatch")
    require({k for k in reservations if state.holds[k].remaining} == live, "orphan hold")
    if not run.generation:
        quantities = {}
        for event in events:
            if event.kind in ("buy", "sell", "split"):
                p = event.payload
                symbol = p["instrument"]
                prior = quantities.get(symbol, F())
                if event.kind == "split":
                    quantities[symbol] = prior * F(p["ratio"])
                else:
                    quantities[symbol] = max(F(), prior + F(p["quantity"]) * (1 if event.kind == "buy" else -1))
        require(protected == {k: v for k, v in quantities.items() if v}, "missing protection")


def _portfolio(engine, run, portfolio, at):
    state, rows, fills, posted = reconcile(engine.risk, run, portfolio)
    value = mark_state(state, engine.risk._provider, at)
    orders = [o for o in run.orders.values() if o["portfolio"] == portfolio.value]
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
