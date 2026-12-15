"""Exact, read-only rule evaluation over a verified ledger projection."""

from datetime import timedelta
from fractions import Fraction as F
from math import ceil

from ..accounting.journal import _reduce
from ..accounting.model import display, encode, number, sha
from ..accounting.valuation import mark_state
from ..market.calendar import Day, NEW_YORK
from ..market.contracts import Quality
from ..replay import digest


def portion(base, bps):
    return base * F(bps, 10000)


def _baseline(scope, events, opening, provider, authorized=()):
    """Opening equity excludes same-session trades. Never infer an overnight mark."""
    projection = None
    starting = realized = None
    losses = F()
    entries = set()
    for event in events:
        if event.kind == "open" and event.at > opening:
            return None, None, F(), 0
        if event.kind != "open" and event.at >= opening and realized is None:
            starting = mark_state(projection, provider, opening).equity
            realized = projection.realized
        prior = projection.realized if projection else F()
        projection = _reduce(projection, scope, event)
        if event.at >= opening:
            losses += max(F(), prior - projection.realized)
            if event.kind == "buy" and event.payload["reservation"] not in authorized:
                entries.add(event.payload["reservation"])
    if realized is None:
        starting = mark_state(projection, provider, opening).equity
        realized = projection.realized
    return starting, realized, losses, len(entries)


def evidence(provider, state, symbol, at, policy):
    """Identity excludes observation query time so a fresh unchanged mark can be reused."""
    valuation = mark_state(state, provider, at)
    marks = dict(valuation.marks)
    marks[symbol] = provider.mark(symbol, at)
    identity = {}
    stale = False
    for name, mark in sorted(marks.items()):
        raw = mark.raw
        if raw and (name == symbol or state.quantity(name)):
            stale |= at - raw.bar.end > timedelta(seconds=policy.age_seconds)
        coverage = mark.coverage
        identity[name] = {
            "source": coverage.source, "release": coverage.release,
            "checksum": coverage.checksum, "sealed_through": coverage.sealed_through,
            "quality": mark.quality.value,
            "observation": raw.origin.record_id if raw else None,
            "revision": raw.origin.revision if raw else None,
            "observation_hash": digest([raw]) if raw else None,
            "actions": digest(mark.actions),
        }
    return valuation, marks[symbol], identity, stale


def downside(state, valuation, guards, policy):
    if valuation.invested is None:
        return None
    risk = valuation.invested
    for guard in guards:
        symbol = guard["instrument"]
        qty = F(guard["remaining"])
        mark = F(valuation.marks[symbol].raw.bar.close.amount)
        if qty > state.quantity(symbol):
            raise ValueError("unbacked protection")
        # A triggered order waiting for liquidity no longer has a reliable floor.
        if not guard["triggered"]:
            floor = min(mark, F(guard["stop"]))
            risk -= max(F(), qty * floor - portion(qty * mark, policy.gap_bps)
                        - F(guard["exit_cost"]))
    return risk


def session_metrics(scope, state, events, provider, opening, daily, valuation, guards, policy,
                    pending_risk):
    baseline = realized_start = None
    losses, entries = F(), 0
    authorized = {r["reservation"] for r in daily if r["status"] == "authorized"
                  and r["proposal"]["action"] == "buy"}
    if opening and valuation.at >= opening:
        baseline, realized_start, losses, entries = _baseline(
            scope, events, opening, provider, authorized)
    used = max((F(r["metrics"]["loss_used"]) for r in daily if "loss_used" in r["metrics"]),
               default=F())
    equity = valuation.equity
    risk = downside(state, valuation, guards, policy)
    metrics = dict(start_equity=baseline, equity=equity, entries=entries + len(authorized),
                   realized_loss=losses,
                   realized_change=state.realized - realized_start if realized_start is not None else None,
                   unrealized=valuation.unrealized, open_risk=risk, pending_risk=pending_risk)
    if equity is not None and baseline is not None:
        unrealized_loss = sum(max(F(), state.basis(s) - state.quantity(s) *
                                  F(valuation.marks[s].raw.bar.close.amount))
                              for s in state.instruments if state.quantity(s))
        used = max(used, baseline - equity, losses + unrealized_loss)
        capacity = max(F(), portion(baseline, policy.daily_bps) - used - risk - pending_risk)
        metrics.update(unrealized_loss=unrealized_loss, remaining_daily=capacity,
                       daily_limit=portion(baseline, policy.daily_bps))
    metrics["loss_used"] = used
    return metrics


def assess(proposal, policy, state, events, provider, at, history, pending, halted, guards=(), execution=None):
    symbol = proposal.instrument
    buying = proposal.action == "buy"
    reasons = {}
    unavailable = set()

    def fail(code, message, missing=False):
        reasons[code] = message
        if missing:
            unavailable.add(code)

    def parse(name, allow_zero=False):
        try:
            result = number(getattr(proposal, name))
            if result > 0 or allow_zero:
                return result
        except ValueError:
            pass
        fail("INVALID_" + name.upper(), f"Missing or invalid {name}.")
        return F()

    qty, price, fee = parse("quantity"), parse("limit"), parse("fee", True)
    stop = parse("stop") if buying else F()
    if halted:
        fail("HALTED", "The experiment is permanently stopped.")
    if proposal.action not in ("buy", "reduce_only") or (not buying and proposal.stop):
        fail("UNSUPPORTED_ACTION", "Only bounded entry and reduce-only intents are supported.")
    if proposal.currency != "USD":
        fail("CURRENCY", "USD is required.")
    if symbol not in state.instruments or symbol in policy.blocked:
        fail("INSTRUMENT", "Instrument is unknown or restricted.")
    if any(row.get("proposal", {}).get("intent_id") == proposal.intent_id or
           row.get("proposal", {}).get("proposal_id") == proposal.proposal_id for row in history):
        fail("REUSED_ID", "Proposal and intent IDs must both be unused in this portfolio.")

    local_day = at.astimezone(NEW_YORK).date()
    session = provider.calendar.session(local_day)
    opening = closing = None
    if session.kind in (Day.REGULAR, Day.EARLY):
        opening, closing = session.bounds
        if not (opening + timedelta(seconds=policy.open_delay) <= at
                < closing - timedelta(seconds=policy.close_buffer)):
            fail("SESSION", "Outside the permitted exchange window.")
    else:
        fail("SESSION", "No verified trading session.", session.kind is Day.UNKNOWN)

    valuation, mark, sources, stale = evidence(provider, state, symbol, at, policy)
    if valuation.coverage.beyond_seal or mark.coverage.beyond_seal:
        fail("UNSEALED", "The cutoff exceeds sealed market data.", True)
    if stale or mark.quality is Quality.STALE or "stale" in valuation.problems.values():
        fail("STALE_DATA", "A required price exceeds the freshness limit.", True)
    if not mark.raw or mark.quality is not Quality.VALID:
        fail("NO_MARK", "No usable current price for this instrument.", True)
    elif (mark.raw.bar.instrument.asset.value != state.instruments.get(symbol)
          or mark.raw.bar.instrument.currency.value != "USD"):
        fail("INSTRUMENT", "Instrument metadata does not match the book.")
    if valuation.problems:
        fail("INCOMPLETE", "Missing valuation or unreconciled corporate action.", True)
    if any(a.kind.value != "cash_dividend" and mark.raw and mark.raw.bar.start < a.effective_at
           for a in mark.actions):
        fail("SPLIT_BASIS", "The quoted shares predate the effective split.", True)

    pending_risk = pending_notional = pending_symbol = F()
    tracked = set()
    for row in pending:
        tracked.add(row["reservation"])
        if row["proposal"]["action"] == "buy":
            pending_risk += F(row["metrics"]["planned_risk"])
            amount = F(row["metrics"]["entry_exposure"])
            pending_notional += amount
            if row["proposal"]["instrument"] == symbol:
                pending_symbol += amount
    if pending:
        fail("PENDING", "A state-bound permit is already outstanding for this portfolio.")
    if any(h.remaining and k not in tracked for k, h in state.holds.items()):
        fail("UNTRACKED_HOLD", "A reservation lacks trusted risk evidence.", True)

    daily = [r for r in history if r["day"] == str(local_day)]
    metrics = session_metrics(proposal.scope, state, events, provider, opening, daily, valuation,
                              guards, policy, pending_risk)
    baseline, entries, equity = metrics["start_equity"], metrics["entries"], valuation.equity
    current = F(mark.raw.bar.close.amount) if mark.raw else None
    notional = price * qty
    reserve = F(ceil((notional + fee) * 100), 100)
    if fee > portion(notional, policy.fee_bps):
        fail("FEE_CAP", "Bounded transaction fee exceeds policy.")
    metrics.update(available=state.available, reserved=state.reserved,
                   pending_exposure=pending_notional,
                   available_shares=state.quantity(symbol) - state.sell_reserved(symbol),
                   mark=current, notional=notional, fee_cap=portion(notional, policy.fee_bps))
    if buying:
        if baseline is None or baseline <= 0:
            fail("NO_BASELINE", "No positive verified opening equity.", True)
        if not stop or stop >= price or (current is not None and stop >= current):
            fail("PROTECTION", "Entry needs a positive stop below the mark and price bound.")
        if reserve > state.available:
            fail("CASH", "Insufficient unreserved cash for the rounded hold.")
        if entries >= policy.entries:
            fail("FREQUENCY", "Session entry authorization limit reached.")
        gap = portion(notional, policy.gap_bps)
        risk = qty * max(F(), price - stop) + gap + fee
        if execution and qty and stop:
            from ..execution.model import Model
            exit_price, exit_fee, spread, slip = Model(**execution).quote(stop, qty, False, True)
            exit_cost = qty * (stop - exit_price) + exit_fee
            metrics.update(exit_fee=exit_fee, exit_spread=spread, exit_slippage=slip,
                           exit_cost=exit_cost)
            risk += exit_cost
        added = qty * max(price, current or F())
        metrics.update(gap=gap, planned_risk=risk, entry_exposure=added, cash_hold=reserve)
        if equity is not None and baseline is not None:
            base = max(F(), min(equity, baseline))
            post_base = max(F(), base - fee - qty * max(F(), price - (current or price)))
            position = state.quantity(symbol) * (current or F()) + pending_symbol + added
            exposure = valuation.invested + pending_notional + added
            metrics.update(base=base, post_base=post_base, post_position=position,
                           post_exposure=exposure, cash_buffer=portion(base, policy.buffer_bps))
            for code, amount, bps, text in (
                ("POSITION", position, policy.position_bps, "Post-entry instrument concentration"),
                ("EXPOSURE", exposure, policy.exposure_bps, "Post-entry portfolio exposure"),
                ("TRADE_RISK", risk, policy.trade_bps, "Planned trade loss"),
            ):
                cap = portion(base if code == "TRADE_RISK" else post_base, bps)
                metrics[code.lower() + "_limit"] = cap
                if amount > cap:
                    fail(code, text + " exceeds the cap.")
            if risk > metrics["remaining_daily"]:
                fail("DAILY_LOSS", "Insufficient remaining session loss capacity.")
            if policy.buffer_bps and state.available - reserve < metrics["cash_buffer"]:
                fail("BUFFER", "Post-entry cash buffer is insufficient.")
    else:
        if qty > metrics["available_shares"]:
            fail("HOLDINGS", "Insufficient unreserved holdings.")
        if fee > notional:
            fail("EXIT_COST", "Minimum proceeds do not cover the fee.")

    result = dict(day=str(local_day), reasons=reasons, metrics=metrics, evidence=sources,
                  market_hash=sha(encode(sources)), valuation_problems=valuation.problems,
                  status="blocked" if unavailable else "vetoed" if reasons else "authorized")
    if not reasons:
        result["expires"] = min(at + timedelta(seconds=policy.lifetime_seconds),
                                closing - timedelta(seconds=policy.close_buffer))
        result["hold"] = display(reserve) if buying else proposal.quantity
    return result
