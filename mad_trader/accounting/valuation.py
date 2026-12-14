"""Read-only, point-in-time synthetic valuation and sampled performance."""

from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction

from ..domain import Currency, Portfolio, require
from ..market.contracts import (ActionType, Coverage, DecisionMark, MarketDataProvider,
                                Quality, ScheduledDividend)
from .journal import Ledger
from .model import ScheduledIncome, Scope, State


@dataclass(frozen=True)
class Valuation:
    at: datetime
    coverage: Coverage
    state: State
    marks: dict[str, DecisionMark]
    problems: dict[str, str]
    invested: Fraction | None

    @property
    def equity(self):
        if self.invested is not None:
            return self.state.cash + self.state.receivable + self.invested

    @property
    def unrealized(self):
        if self.invested is not None:
            return self.invested - sum(self.state.basis(s) for s in self.state.instruments)

    @property
    def net(self):
        if self.equity is not None:
            return self.equity - self.state.initial

    @property
    def total_return(self):
        if self.net is not None:
            return self.net / self.state.initial

    @property
    def gross_exposure(self):
        if self.equity:
            return self.invested / self.equity


def _income_problem(state, symbol, mark, at):
    """A closed position may still carry an unpaid dividend."""
    matched = set()
    for action in mark.actions:
        if action.kind is not ActionType.DIVIDEND:
            continue
        history = state.ownership.get(symbol, [])
        eligible = next((qty for t, qty in reversed(history) if t < action.effective_at), 0)
        dividend = state.dividends.get(action.action_id)
        if not eligible and not dividend:
            continue
        if (not isinstance(dividend, ScheduledIncome) or not isinstance(action, ScheduledDividend)
                or action.action_id in matched or action.currency is not Currency.USD
                or action.instrument_id != symbol or action.origin.available_at > at
                or dividend.announced < action.origin.available_at
                or dividend.payable != action.payable_at
                or dividend.paid != (dividend.paid_at is not None)
                or (dividend.paid and not dividend.payable <= dividend.paid_at <= at)
                or dividend.instrument != symbol or dividend.eligible != eligible
                or dividend.rate != Fraction(action.value)
                or dividend.effective != action.effective_at):
            return "dividend_reconciliation"
        matched.add(action.action_id)
    if any(d.instrument == symbol and d.effective <= at and key not in matched
           for key, d in state.dividends.items()):
        return "dividend_reconciliation"
    if any(d.instrument == symbol and d.effective <= at and d.eligible is None
           for d in state.dividends.values()):
        return "pending_entitlement"
    return None


def _basis_problem(state, symbol, mark):
    """Require the same effective split history in both systems."""
    expected = {}
    for action in mark.actions:
        require(action.currency is Currency.USD, "currency mismatch")
        if action.kind is not ActionType.DIVIDEND:
            expected[action.action_id] = (symbol, action.effective_at, Fraction(action.value))
            if mark.raw and mark.raw.bar.start < action.effective_at:
                return "pre_split_price"
    applied = {k: v for k, v in state.splits.items() if v[0] == symbol}
    if expected != applied:
        return "split_reconciliation"
    return None


def value(ledger: Ledger, scope: Scope, provider: MarketDataProvider,
          at: datetime, *, through: int | None = None, interval: int = 300) -> Valuation:
    state = ledger.reconstruct(scope, at, through)
    return mark_state(state, provider, at, interval)


def mark_state(state: State, provider: MarketDataProvider, at: datetime,
               interval: int = 300) -> Valuation:
    """Value a verified projection, including one held under a writer lock."""
    coverage = provider.coverage(at)
    marks, problems = {}, {}
    if coverage.beyond_seal or coverage.cutoff != at:
        problems["coverage"] = "unsealed"
    total = Fraction()
    for symbol, asset in sorted(state.instruments.items()):
        quantity = state.quantity(symbol)
        if (not quantity and not state.ownership.get(symbol)
                and not any(d.instrument == symbol for d in state.dividends.values())):
            continue
        mark = marks[symbol] = provider.mark(symbol, at, interval)
        if mark.coverage.beyond_seal or mark.coverage.cutoff != at:
            problems[symbol] = "unsealed"
        elif problem := _income_problem(state, symbol, mark, at):
            problems[symbol] = problem
        elif not quantity:
            continue
        elif mark.quality is not Quality.VALID or not mark.raw:
            problems[symbol] = mark.quality.value if mark.quality is not Quality.VALID else "missing"
        else:
            raw = mark.raw
            require(raw.instrument_id == symbol and raw.bar.instrument.asset.value == asset,
                    "instrument mismatch")
            require(raw.bar.close.currency is Currency.USD, "currency mismatch")
            require(raw.origin.available_at <= at and raw.bar.end <= at, "future observation")
            problem = _basis_problem(state, symbol, mark)
            if problem:
                problems[symbol] = problem
            else:
                total += quantity * Fraction(raw.bar.close.amount)
    result = Valuation(at, coverage, state, marks, problems, None if problems else total)
    if result.net is not None:
        require(result.net == state.realized + result.unrealized + state.income(True)
                + state.receivable, "P&L mismatch")
    return result


def combined(values: list[Valuation]) -> Fraction | None:
    require(len(values) == 4 and len({(v.at, v.state.scope[0]) for v in values}) == 1
            and {v.state.scope[1] for v in values} == {p.value for p in Portfolio},
            "four distinct matching simulation snapshots required")
    if all(v.equity is not None for v in values):
        return sum(v.equity for v in values)


def maximum_drawdown(series: list[Valuation]) -> Fraction | None:
    """Positive peak-to-trough loss fraction, including the opening balance."""
    require(bool(series), "empty series")
    peak = series[0].state.initial
    worst = Fraction()
    previous = None
    for v in series:
        require(v.state.scope == series[0].state.scope and (previous is None or previous < v.at),
                "incompatible or unordered snapshots")
        if v.equity is None:
            return None
        peak = max(peak, v.equity)
        worst = max(worst, (peak - v.equity) / peak)
        previous = v.at
    return worst
