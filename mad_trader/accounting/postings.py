"""Deterministic reducer for validated offline accounting records."""

from fractions import Fraction

from ..domain import require
from ..replay import timestamp
from .model import Dividend, Event, Hold, Lot, ScheduledIncome, State, number


def _reserve(state, event):
    p = event.payload
    symbol, ref = p["instrument"], p["reservation"]
    require(ref not in state.holds, "reservation already used")
    cash = event.kind == "reserve_cash"
    if cash:
        amount = number(p["amount"], 2)
        require(amount <= state.available, "insufficient available cash")
    else:
        amount = number(p["quantity"])
        require(amount <= state.quantity(symbol) - state.sell_reserved(symbol),
                "insufficient unreserved holdings")
    require(amount > 0, "empty reservation")
    state.holds[ref] = Hold(symbol, cash, amount)


def _fill(state, event):
    p = event.payload
    symbol, fill = p["instrument"], p["fill"]
    require(fill not in state.fees, "duplicate fill")
    buy = event.kind == "buy"
    hold = state.holds.get(p["reservation"])
    require(hold and hold.cash == buy and hold.instrument == symbol, "wrong reservation")
    qty, price, fee = number(p["quantity"]), number(p["price"]), number(p["fee"])
    require(qty > 0 and price > 0, "positive quantity and price required")
    gross = qty * price
    debit = gross + fee if buy else qty
    require(debit <= hold.remaining, "insufficient reservation")
    hold.remaining -= debit
    lots = state.lots.setdefault(symbol, [])
    if buy:
        state.cash -= debit
        lots.append(Lot(fill, qty, debit))
    else:
        proceeds = gross - fee
        state.cash += proceeds
        remaining, disposed = qty, Fraction()
        while remaining:
            lot = lots[0]
            take = min(remaining, lot.quantity)
            cost = take * lot.unit_cost
            lot.quantity -= take
            lot.basis -= cost
            disposed += cost
            remaining -= take
            if not lot.quantity:
                lots.pop(0)
        state.realized += proceeds - disposed
    state.fees[fill] = fee
    state.ownership.setdefault(symbol, []).append((event.at, state.quantity(symbol)))


def _split(state, event):
    p = event.payload
    symbol, action = p["instrument"], p["action"]
    effective = timestamp(p["effective"])
    ratio = number(p["ratio"])
    require(ratio > 0 and ratio != 1 and effective <= event.at, "invalid split")
    require(action not in state.dividends, "action already used")
    old = state.splits.get(action)
    if event.kind == "split":
        require(not old and effective == event.at, "duplicate or late split requires reconciliation")
    if old:
        require(old[:2] == (symbol, effective) and old[2] != ratio, "invalid split correction")
    # A late change across trading or another action requires manual lot reconstruction.
    changes = state.ownership.setdefault(symbol, [])
    if old:
        require(changes and changes[-1][0] == effective
                and sum(t == effective for t, _ in changes) == 1, "intervening position changes")
    else:
        require(not changes or changes[-1][0] < effective, "intervening position changes")
    require(not any(d.instrument == symbol and d.eligible is not None and d.effective > effective
                    for d in state.dividends.values()), "intervening dividend entitlement")
    require(not any(h.instrument == symbol and h.remaining for h in state.holds.values()),
            "release reservations before split")
    factor = ratio / (old[2] if old else 1)
    for lot in state.lots.get(symbol, []):
        lot.quantity *= factor
        require((lot.quantity * 100_000_000).denominator == 1,
                "fractional entitlement beyond supported precision")
    state.splits[action] = (symbol, effective, ratio)
    if old:
        # Correct only the derived ownership projection, never the source journal.
        changes.pop()
    changes.append((effective, state.quantity(symbol)))


def _dividend(state, event):
    p = event.payload
    action = p["action"]
    if event.kind in ("announce", "declare"):
        require(action not in state.dividends and action not in state.splits, "duplicate action")
        rate = number(p["rate"])
        require(rate > 0, "invalid dividend")
        effective = timestamp(p["effective"])
        if event.kind == "declare":
            payable = timestamp(p["payable"])
            require(payable >= effective, "payment before entitlement")
            state.dividends[action] = ScheduledIncome(
                p["instrument"], effective, rate, announced=event.at, payable=payable)
        else:
            # Legacy fixture rows carry no authoritative schedule. Never value them.
            state.dividends[action] = Dividend(p["instrument"], effective, rate)
        return
    require(action in state.dividends, "unknown dividend")
    dividend = state.dividends[action]
    if event.kind == "entitle":
        require(event.at >= dividend.effective and dividend.eligible is None, "invalid entitlement")
        history = state.ownership.get(dividend.instrument, [])
        dividend.eligible = next((qty for at, qty in reversed(history)
                                  if at < dividend.effective), Fraction())
    elif event.kind == "pay":
        require(dividend.eligible is not None and not dividend.paid, "invalid dividend payment")
        if isinstance(dividend, ScheduledIncome):
            require(event.at >= dividend.payable, "premature dividend payment")
            dividend.paid_at = event.at
        state.cash += dividend.eligible * dividend.rate
        dividend.paid = True
    else:
        rate = number(p["rate"])
        require(rate != dividend.rate, "unchanged dividend")
        if dividend.paid:
            state.cash += dividend.eligible * (rate - dividend.rate)
        dividend.rate = rate


def apply(state: State | None, scope: tuple[str, str], event: Event) -> State:
    """Mutate only a private transaction projection. Discard it on any error."""
    p = event.payload
    if state is None:
        require(event.kind == "open", "unknown portfolio")
        capital = number(p["capital"], 2)
        require(capital > 0, "positive capital required")
        return State(scope, capital, p["instruments"], capital)
    require(event.kind != "open", "already initialized")
    if "instrument" in p:
        require(p["instrument"] in state.instruments, "unsupported instrument")
    if event.kind in ("reserve_cash", "reserve_sell"):
        _reserve(state, event)
    elif event.kind == "release":
        hold = state.holds.get(p["reservation"])
        require(hold and hold.remaining > 0, "no outstanding reservation")
        hold.remaining = Fraction()
    elif event.kind in ("buy", "sell"):
        _fill(state, event)
    elif event.kind in ("split", "reconcile_split"):
        _split(state, event)
    elif event.kind == "correct_fee":
        fill, fee = p["fill"], number(p["fee"])
        require(fill in state.fees and state.fees[fill] != fee, "invalid fee correction")
        delta = fee - state.fees[fill]
        state.cash -= delta
        state.realized -= delta
        state.fees[fill] = fee
    else:
        _dividend(state, event)
    return state
