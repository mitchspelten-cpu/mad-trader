"""Offline transactional execution against completed, released observations."""

from datetime import timedelta
from fractions import Fraction as F

from ..accounting.model import Scope, encode, sha
from ..domain import Portfolio, require
from ..market.calendar import NEW_YORK
from ..market.contracts import Quality
from ..replay import timestamp
from ..risk.controller import _time
from ..risk.policy import Proposal
from ..risk.store import Run
from .book import Book
from .model import Model
from .report import reconcile


class Execution:
    def __init__(self, controller):
        self.risk = controller
        self.ledger = controller._ledger
        with self.ledger._transaction() as db:
            _, self.model = self._load(db)

    def _load(self, db):
        run = Run(db, self.risk.experiment)
        settings = self.risk._bound(run)
        require(settings is not None, "dry experiment")
        model = Model(**settings)
        require(model == getattr(self, "model", model), "execution assumptions changed")
        for portfolio in Portfolio:
            reconcile(self.risk, run, portfolio)
        return run, model

    def submit(self, token, proposal, clock):
        at = _time(clock)
        with self.ledger._transaction(True) as db:
            run, model = self._load(db)
            row = run.active.get(token) if type(token) is str else None
            if run.generation or not row or type(proposal) is not Proposal or proposal.wire() != row["proposal"]:
                return run.append(at, "rejected", operation="submit",
                                  reason="HALTED" if run.generation else "INVALID_PERMIT")
            scope = proposal.scope
            book = Book(self.risk, run, scope, model, at)
            changed = self.risk._refresh(run, at, scope, book.state)
            if changed:
                return changed
            require(all(o["protective"] for o in run.working(scope.portfolio)), "order conflict")
            close = book.provider.calendar.session(at.astimezone(NEW_YORK).date()).bounds[1]
            expires = min(close - timedelta(seconds=book.policy.close_buffer),
                          at + timedelta(seconds=model.lifetime_seconds))
            key = sha(encode([run.run, token, "discretionary"]))
            order = {k: row[k] for k in ("permit", "proposal", "portfolio", "generation",
                                         "policy_version", "policy_hash", "market_hash",
                                         "reservation", "metrics", "bound_state")}
            order.update(id=key, protective=False, instrument=proposal.instrument,
                         remaining=proposal.quantity, fees="0", submitted=at, expires=expires,
                         eligible=at + timedelta(seconds=model.submit_seconds))
            run.append(at, "consumed", reason="ORDER", portfolio=scope.portfolio.value,
                       permit=token, order_id=key, reservation=row["reservation"])
            run.transition(at, order, "authorized")
            if F(proposal.quantity) % F(model.step) or F(proposal.quantity) * F(proposal.limit) < F(model.minimum):
                result = book.close(order, "rejected", "SIZE")
            else:
                run.transition(at, order, "submitted")
                result = run.transition(at, order, "pending")
            book.sample("submission")
            return result

    def cancel(self, order_id, clock):
        at = _time(clock)
        with self.ledger._transaction(True) as db:
            run, model = self._load(db)
            order = run.orders.get(order_id)
            if run.generation or not order or order["protective"] or order["state"] not in ("pending", "partial"):
                return run.append(at, "rejected", operation="cancel", reason="NOT_CANCELABLE")
            book = Book(self.risk, run, Scope(run.run, Portfolio(order["portfolio"])), model, at)
            result = book.close(order, "expired" if at >= timestamp(order["expires"]) else "canceled",
                                "OPERATOR")
            book.sample("cancel")
            return result

    def halt(self, clock):
        try:
            return self.risk.halt(clock)
        except Exception as error:
            return {"status": "STOP_UNCONFIRMED", "error": type(error).__name__}

    def tick(self, clock):
        at = _time(clock)
        with self.ledger._transaction(True) as db:
            run, model = self._load(db)
            if run.generation:
                return {"status": "halted"}
            if run.last_tick == at:
                return next(r for r in reversed(run.rows) if r["status"] == "tick")
            previous = run.last_tick or timestamp(run.rows[0]["at"])
            require(at >= previous, "clock reversal")
            delay = timedelta(seconds=model.report_seconds)
            slots = set()
            for portfolio in Portfolio:
                scope = Scope(run.run, portfolio)
                book = Book(self.risk, run, scope, model, at)
                provider = book.provider
                symbols = sorted(book.state.instruments)
                self.risk._refresh(run, at, scope, book.state)
                for order in run.working(portfolio):
                    if not order["protective"] and at >= timestamp(order["expires"]):
                        book.close(order, "expired", "TIME")
                for symbol in symbols:
                    require(not any(previous < obs.origin.available_at + delay < at
                                    for obs in provider.history(symbol, at)
                                    if obs.bar.interval_seconds == 300), "skipped observation")
                    book.actions(symbol)
                check = book.sample("market")
                priority = {o["instrument"] for o in run.working(portfolio) if o["protective"]}
                for symbol in sorted(symbols, key=lambda s: (s not in priority, s)):
                    mark = provider.mark(symbol, at)
                    raw = mark.raw
                    if (not raw or mark.quality is not Quality.VALID or mark.coverage.beyond_seal
                            or raw.origin.available_at + delay != at
                            or at - raw.bar.end > timedelta(seconds=book.policy.age_seconds)
                            or provider.calendar.status(at) != "open"
                            or raw.bar.instrument.asset.value != book.state.instruments[symbol]
                            or any(a.kind.value != "cash_dividend" and raw.bar.start < a.effective_at
                                   for a in mark.actions)
                            or symbol in check["problems"]):
                        continue
                    slot = sha(encode([symbol, raw.bar.end]))
                    if any(slot in r.get("slots", ()) for r in run.rows):
                        continue
                    slots.add(slot)
                    book.match(raw, check["breaches"])
                book.sample("settled")
            return run.append(at, "tick", slots=sorted(slots))
