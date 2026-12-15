"""Portfolio-level risk projection sampled inside the writer transaction."""

from datetime import timedelta
from fractions import Fraction as F

from ..accounting.model import encode, sha
from ..accounting.valuation import mark_state
from ..market.calendar import Day, NEW_YORK
from ..replay import digest
from ..risk.evaluation import portion, session_metrics


def prior_close(events, scope, provider, day):
    from ..accounting.journal import _reduce
    for offset in range(1, 8):
        session = provider.calendar.session(day - timedelta(days=offset))
        if session.kind is Day.UNKNOWN:
            break
        if session.kind in (Day.REGULAR, Day.EARLY):
            close = session.bounds[1]
            state = None
            for event in events:
                if event.at > close:
                    break
                state = _reduce(state, scope, event)
            if state:
                return mark_state(state, provider, close).equity
            break
    return None


def sample(run, ledger, scope, provider, at, cause):
    state, events = ledger._verified(run.db, scope)
    portfolio = scope.portfolio
    policy = run.profiles[portfolio]
    valuation = mark_state(state, provider, at)
    orders = run.working(portfolio)
    guards = [o for o in orders if o["protective"]]
    pending = [o for o in orders if not o["protective"]]
    pending.extend(a for a in run.active.values() if a["portfolio"] == portfolio.value)
    buys = [o for o in pending if o["proposal"]["action"] == "buy"]
    risk = sum((F(o["metrics"]["planned_risk"]) for o in buys), F())
    pending_exit = sum((F(o["metrics"].get("pending_exit_cost", o["metrics"].get("exit_cost", 0)))
                        for o in buys), F())
    day = at.astimezone(NEW_YORK).date()
    session = provider.calendar.session(day)
    opening = session.bounds[0] if session.kind in (Day.REGULAR, Day.EARLY) else None
    history = [r for r in run.rows if r.get("portfolio") == portfolio.value and "day" in r]
    daily = [r for r in history if r["day"] == str(day)]
    metrics = session_metrics(scope, state, events, provider, opening, daily, valuation,
                              guards, policy, risk)
    equity = valuation.equity
    previous = [F(r["metrics"]["equity"]) for r in history
                if r["status"] == "sample" and r["metrics"]["equity"] is not None]
    peak = max([state.initial, *previous, equity or F()])
    positions = {}
    evidence = {}
    problems = dict(valuation.problems)
    for symbol in sorted(state.instruments):
        mark = provider.mark(symbol, at)
        raw = mark.raw
        evidence[symbol] = digest([raw]) if raw else mark.quality.value
        if state.quantity(symbol) and raw:
            positions[symbol] = state.quantity(symbol) * F(raw.bar.close.amount)
            if at - raw.bar.end > timedelta(seconds=policy.age_seconds):
                problems[symbol] = "policy_stale"
    pending_value = adjustment = F()
    projected = positions.copy()
    for order in buys:
        symbol = order["proposal"]["instrument"]
        raw = provider.mark(symbol, at).raw
        if not raw:
            problems[symbol] = "pending_mark_unavailable"
        qty = F(order.get("remaining", order["proposal"]["quantity"]))
        amount = qty * max(F(order["proposal"]["limit"]), F(raw.bar.close.amount) if raw else F())
        adjustment += F(order["proposal"]["fee"]) - F(order.get("fees", "0"))
        if raw:
            adjustment += max(F(), amount - qty * F(raw.bar.close.amount))
        pending_value += amount
        projected[symbol] = projected.get(symbol, F()) + amount
    baseline = metrics["start_equity"]
    violations = []
    if problems or equity is None:
        violations.append("INCOMPLETE")
    if baseline is None:
        violations.append("NO_BASELINE")
    elif equity is not None:
        base = max(F(), min(equity, baseline) - adjustment)
        if risk > portion(min(equity, baseline), policy.trade_bps):
            violations.append("TRADE_RISK")
        if valuation.invested + pending_value > portion(base, policy.exposure_bps):
            violations.append("EXPOSURE")
        if any(v > portion(base, policy.position_bps) for v in projected.values()):
            violations.append("POSITION")
        if metrics["loss_used"] + metrics["open_risk"] + risk > metrics["daily_limit"]:
            violations.append("DAILY_LOSS")
        if state.available < portion(base, policy.buffer_bps):
            violations.append("BUFFER")
    # Preserve the entry-only series while enforcing all-in remaining risk.
    metrics.update(pending_risk=risk - pending_exit, pending_exit_cost=pending_exit,
                   pending_total_risk=risk)
    metrics.update(prior_close=prior_close(events, scope, provider, day),
                   baseline_source="opening" if baseline is not None else "unavailable",
                   drawdown=(peak - equity) / peak if equity is not None else None,
                   exposure=valuation.gross_exposure, gross=valuation.invested,
                   concentrations={k: v / equity for k, v in positions.items()} if equity else None,
                   pending_exposure=pending_value, cash=state.cash, reserved=state.reserved)
    return run.append(at, "sample", portfolio=portfolio.value, day=str(day), cause=cause,
                      state_hash=state.state_digest, ledger_sequence=state.sequence,
                      metrics=metrics, evidence=evidence, problems=problems, breaches=violations,
                      policy_hash=policy.digest, dataset=sha(encode(run.rows[0]["binding"])))
