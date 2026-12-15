"""Read-only, exact retrospective statistics and a passive reference portfolio."""

from datetime import timedelta
from fractions import Fraction as F

from ..accounting.model import number
from ..domain import require
from ..replay import timestamp


def passive(data, episode, model, capital, deadline, last=14):
    """Independent buy-and-hold arithmetic. No strategy, order or authority is created."""
    cash, shares, costs, income = number(capital), F(), F(), F()
    start = cash
    step = number(model.step)
    fills = []
    paid = set()
    for i in range(11, last + 1):
        at = episode.clock(i, model.report_seconds - 1).now
        for action in data.announcements(episode.symbol, at):
            if action.effective_at <= at and action.action_id not in paid:
                require(action.kind.value == "cash_dividend", "unsupported passive adjustment")
                income += shares * F(action.value)
                paid.add(action.action_id)
        mark = data.mark(episode.symbol, at)
        if not mark.raw:
            continue
        bar = mark.raw.bar
        elapsed = bar.end - episode.clock(10, model.report_seconds - 1 + deadline).now
        if elapsed < timedelta(seconds=model.submit_seconds) or bar.available_at > at:
            continue
        # Maximal affordable quantity on the step grid under actual rounded fees.
        low, high = 0, model.capacity(bar.volume) // step
        while low < high:
            units = (low + high + 1) // 2
            price, fee, _, _ = model.quote(F(bar.close.amount), step * units, True, not fills)
            if price * step * units + fee <= cash:
                low = units
            else:
                high = units - 1
        qty = step * low
        if not qty:
            continue
        price, fee, spread, slip = model.quote(F(bar.close.amount), qty, True, not fills)
        if not fills and price * qty < number(model.minimum):
            continue
        shares += qty
        cash -= qty * price + fee
        costs += fee + spread + slip
        fills.append(dict(at=at, quantity=qty, price=price, fee=fee, spread=spread, slippage=slip))
    end = cash + shares * F(mark.raw.bar.close.amount) + income if mark.raw else None
    require(cash >= 0 and cash + sum(f["quantity"] * f["price"] + f["fee"] for f in fills) == start,
            "passive accounting mismatch")
    return dict(start=start, ending=end, cash=cash, shares=shares, income=income, costs=costs,
                fills=fills, net=end / start - 1 if end is not None else None)


def distribution(outcomes):
    wins = [x for x in outcomes if x > 0]
    losses = [x for x in outcomes if x < 0]
    return dict(wins=wins, losses=losses, profit_factor=sum(wins) / -sum(losses) if losses else None,
                average=sum(outcomes) / len(outcomes) if outcomes else None)


def analyze(summary, rows, reference):
    results = {}
    initial = [r for r in rows if r["status"] == "first_round"]
    debates = [r for r in rows if r["status"] == "debate"]
    for book in summary["portfolios"]:
        name = book["portfolio"]
        closes, durations, regimes, failures, stops = [], [], {}, [], []
        entry = None
        opinions = [r["final"][name] for r in debates]
        for fill in book["fills"]:
            if fill["side"] == "buy" and entry is None:
                entry = timestamp(fill["at"])
                # Only a recommendation issued before this purchase can label its regime.
                order = next(o for o in book["orders"] if o["id"] == fill["order_id"])
                regime = next(v["regime"] for v in opinions
                              if v["decision_id"] == order["proposal"]["proposal_id"])
            if fill["protective"]:
                stops.append(F(fill["realized"]))
            if not F(fill["position"]):
                pnl = F(book["trades"][len(closes)]["pnl"])
                closes.append(pnl)
                durations.append(int((timestamp(fill["at"]) - entry).total_seconds()))
                regimes.setdefault(regime, []).append(pnl)
                entry = None
        for r in initial:
            relevant = [r["initial"][name]] if name in r["initial"] else list(r["initial"].values())
            failures.extend(v["reasons"][0] for v in relevant if v["reasons"][0] in
                            ("failure", "timeout", "invalid", "budget", "missing_response", "late"))
        count = len(initial) * (3 if name == "consensus" else 1)
        net = book["ending"] / book["starting"] - 1 if book["ending"] is not None else None
        comparison = reference["net"]
        results[name] = dict(
            net=net, excess_cash=net, excess_passive=net - comparison if None not in (net, comparison) else None,
            turnover=sum((F(f["quantity"]) * F(f["price"]) for f in book["fills"]), F()) / book["starting"],
            holding_seconds=durations, regime_pnl=regimes, protective_pnl=stops, failures=failures,
            reliability=1 - F(len(failures), count) if count else None,
            missing=sum(v["regime"] == "insufficient" for v in opinions),
            abstentions=sum(v["action"] == "ABSTAIN" for v in opinions),
            decisions=len(opinions), trades_per_session=len(closes),
            rejection_reasons=[r["reason"] for r in rows if r["status"] == "order"
                               and r["portfolio"] == name and r["order"]["state"] == "rejected"],
            violations=sorted({b for r in book["history"] for b in r["breaches"]}),
            veto_reasons=[list(r["reasons"]) for r in book["decisions"] if r["status"] == "vetoed"],
            **distribution(closes),
            **{k: book[k] for k in ("starting", "ending", "realized", "unrealized", "max_drawdown",
                                   "exposure", "fees", "spread", "slippage", "trade_count", "fill_count",
                                   "win_rate", "vetoes", "reconciled", "policy")})
    agreement = sum(r["poll"]["majority"] in ("BUY", "HOLD", "REDUCE_ONLY") for r in debates)
    return dict(accounts=results, agreement=agreement, disagreement=len(debates)-agreement,
                cash=dict(start=reference["start"], ending=reference["start"], net=0),
                passive=reference)
