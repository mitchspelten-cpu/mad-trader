"""Trusted offline admission, immutable experiment binding and stop coordination."""

import os
from dataclasses import asdict
from fractions import Fraction as F

from ..accounting.journal import Ledger
from ..accounting.model import Event, Scope, encode, identifier, sha
from ..domain import Portfolio, require
from ..market.contracts import MarketDataProvider
from ..replay import SimulationClock, timestamp
from .evaluation import assess, evidence
from .policy import Proposal, defaults
from .store import Run


# Shared by all handles to this local experiment, including reopened connections.
_UNCONFIRMED = set()
# Process admission is volatile by design. A crash loses admission, never the stop.
_ADMITTED = {}


def _time(clock):
    require(type(clock) is SimulationClock, "operator simulation clock required")
    return clock.now


class RiskController:
    """The operator binds the experiment and data provider, never the proposer."""

    def __init__(self, ledger: Ledger, experiment: str, provider: MarketDataProvider):
        self._ledger = ledger
        self.experiment = identifier(experiment)
        self._provider = provider
        self._key = (ledger.path, self.experiment)

    @property
    def unconfirmed(self):
        return self._key in _UNCONFIRMED

    def _bound(self, run):
        require(not self.unconfirmed, "STOP_UNCONFIRMED")
        binding = run.rows[0]["binding"]
        require(encode(binding["market"]) == encode(self._provider.identity()),
                "market dataset or calendar changed")
        if binding["execution"] and not run.generation:
            require(_ADMITTED.get(self._key) == (os.getpid(), run.rows[0]["at"]),
                    "OPERATOR_RECONCILIATION_REQUIRED")
        return binding["execution"]

    def start(self, clock, profiles=None, *, execution=None, research_version=None):
        from ..execution.model import Model
        require(execution is None or type(execution) is Model, "invalid execution model")
        require(not self.unconfirmed, "STOP_UNCONFIRMED")
        at = _time(clock)
        with self._ledger._transaction(True) as db:
            opening_books = {}
            for portfolio in Portfolio:
                state, events = self._ledger._verified(db, Scope(self.experiment, portfolio))
                require(events[-1].at <= at, "ledger ahead of clock")
                opening_books[portfolio.value] = dict(sequence=state.sequence, digest=state.state_digest)
            binding = dict(market=self._provider.identity(), books=opening_books,
                           execution=asdict(execution) if execution else None)
            if research_version is not None:
                require(execution and identifier(research_version).startswith("strategy.2."),
                        "invalid research version")
                binding["research_version"] = research_version
            run = Run(db, self.experiment, defaults() if profiles is None else profiles, at, binding)
        if execution:
            _ADMITTED[self._key] = (os.getpid(), run.rows[0]["at"])
        return run.rows[0]

    def audit(self):
        with self._ledger._transaction() as db:
            run = Run(db, self.experiment)
            return {"generation": run.generation, "halted": bool(run.generation),
                    "digest": run.tip, "events": run.rows}

    def _release(self, run, scope, state, reservation, at):
        hold = state.holds.get(reservation)
        if hold and hold.remaining:
            key = "release." + sha(encode([scope.key, reservation, state.sequence]))
            self._ledger._append(run.db, scope, state,
                                 Event(key, key, at, "release", {"reservation": reservation}))

    def _finish(self, run, scope, state, row, at, status, reason):
        self._release(run, scope, state, row["reservation"], at)
        return run.append(at, status, permit=row["permit"], reason=reason,
                          reservation=row["reservation"], portfolio=scope.portfolio.value,
                          ledger_sequence=state.sequence, state_hash=state.state_digest)

    def _refresh(self, run, at, scope, state):
        """One transaction validates all bindings before admitting any lifecycle transition."""
        for row in list(run.active.values()):
            if row["portfolio"] != scope.portfolio.value:
                continue
            policy = run.profiles[scope.portfolio]
            reason = None
            if at >= timestamp(row["expires"]):
                reason = "EXPIRED"
            elif run.generation != row["generation"] or run.generation:
                reason = "STOP_GENERATION"
            elif row["policy_hash"] != policy.digest:
                reason = "POLICY_CHANGED"
            elif (state.sequence != row["bound_sequence"] or state.state_digest != row["bound_state"]
                  or row["reservation"] not in state.holds):
                reason = "STATE_CHANGED"
            else:
                try:
                    valuation, mark, sources, stale = evidence(
                        self._provider, state, row["proposal"]["instrument"], at, policy)
                    if (stale or valuation.problems or not mark.raw
                            or row["market_hash"] != sha(encode(sources))
                            or self._provider.calendar.status(at) != "open"):
                        reason = "MARKET_CHANGED"
                except (ValueError, KeyError, OverflowError):
                    reason = "MARKET_UNAVAILABLE"
            if reason:
                return self._finish(run, scope, state, row, at,
                                    "expired" if reason == "EXPIRED" else "invalidated", reason)
        return None

    def evaluate(self, proposal: Proposal, clock: SimulationClock):
        require(type(proposal) is Proposal, "typed proposal required")
        at = _time(clock)
        scope = proposal.scope
        with self._ledger._transaction(True) as db:
            run = Run(db, self.experiment)
            execution = self._bound(run)
            if execution and not run.generation:
                from ..execution.report import reconcile
                reconcile(self, run, scope.portfolio)
            policy = run.profiles[scope.portfolio]
            common = dict(portfolio=scope.portfolio.value, proposal=proposal.wire(),
                          policy_id=policy.policy_id, policy_version=policy.version,
                          policy_hash=policy.digest, limits=asdict(policy))
            run.append(at, "proposed", **common)
            if execution and not run.generation and run.last_tick != at:
                return run.append(at, "blocked", **common,
                                  reasons={"MARKET_TICK_REQUIRED": "Process market events first."})
            details = dict(ledger_sequence=None, state_hash=None, evidence={}, metrics={})
            if scope.experiment != self.experiment:
                return run.append(at, "vetoed", **common, **details,
                                  reasons={"SCOPE": "Proposal targets another experiment."})
            try:
                state, events = self._ledger._verified(db, scope)
                require(events[-1].at <= at, "future ledger")
            except (ValueError, KeyError, TypeError):
                return run.append(at, "blocked", **common, **details,
                                  reasons={"LEDGER_UNAVAILABLE": "Unverified ledger state."})
            self._refresh(run, at, scope, state)
            details.update(ledger_sequence=state.sequence, state_hash=state.state_digest)
            history = [r for r in run.rows if r["status"] in ("authorized", "blocked", "vetoed", "sample")
                       and r["portfolio"] == scope.portfolio.value and "day" in r]
            pending = [r for r in run.active.values() if r["portfolio"] == scope.portfolio.value]
            orders = run.working(scope.portfolio)
            guards = [o for o in orders if o["protective"]]
            pending.extend(o for o in orders if not o["protective"])
            try:
                result = assess(proposal, policy, state, events, self._provider, at,
                                history, pending, bool(run.generation), guards, execution)
            except (ValueError, KeyError, OverflowError):
                return run.append(at, "blocked", **common, **details,
                                  reasons={"EVIDENCE_UNAVAILABLE": "Evidence validation failed."})
            if execution and proposal.action == "buy" and any(o["triggered"] for o in guards):
                result["reasons"]["STOP_PENDING"] = "Protection is awaiting liquidity."
                if result["status"] == "authorized":
                    result["status"] = "vetoed"
            details.update(result)
            if result["status"] == "authorized":
                token = sha(encode([run.tip, common, details, run.generation]))
                reservation = "risk." + token
                buy = proposal.action == "buy"
                payload = {"instrument": proposal.instrument, "reservation": reservation,
                           "amount" if buy else "quantity": result["hold"]}
                event = Event(reservation, reservation, at,
                              "reserve_cash" if buy else "reserve_sell", payload)
                self._ledger._append(db, scope, state, event)
                details.update(permit=token, reservation=reservation,
                               bound_state=state.state_digest, bound_sequence=state.sequence)
                details["explanation"] = ("Reserved for simulated submission." if execution else
                                          "All applicable checks passed. Reserved for dry consumption only.")
            decision = run.append(at, **common, **details)
            if execution and decision["status"] == "authorized":
                from ..execution.monitor import sample
                sample(run, self._ledger, scope, self._provider, at, "reservation")
            return decision

    def sweep(self, clock):
        """Explicit simulated-clock tick. No background timer or automatic restart."""
        at = _time(clock)
        with self._ledger._transaction(True) as db:
            run = Run(db, self.experiment)
            self._bound(run)
            changed = []
            for portfolio in Portfolio:
                scope = Scope(self.experiment, portfolio)
                state, events = self._ledger._verified(db, scope)
                require(events[-1].at <= at, "future ledger")
                row = self._refresh(run, at, scope, state)
                if row:
                    changed.append(row)
            run.append(at, "checked")
            return changed

    def cancel(self, token: str, proposal: Proposal, clock: SimulationClock):
        return self._terminal(token, proposal, clock, "canceled")

    def _terminal(self, token, proposal, clock, operation):
        require(operation in ("consumed", "canceled"), "unknown transition")
        at = _time(clock)
        with self._ledger._transaction(True) as db:
            run = Run(db, self.experiment)
            require(not self.unconfirmed, "STOP_UNCONFIRMED")
            row = run.active.get(token) if type(token) is str else None
            if run.generation or not row:
                return run.append(at, "rejected", reason="HALTED" if run.generation else "NOT_ACTIVE",
                                  operation=operation)
            if type(proposal) is not Proposal or proposal.wire() != row["proposal"]:
                return run.append(at, "rejected", reason="INTENT_MISMATCH", operation=operation,
                                  permit=token)
            scope = proposal.scope
            state, events = self._ledger._verified(db, scope)
            require(events[-1].at <= at, "future ledger")
            changed = self._refresh(run, at, scope, state)
            if changed:
                return changed
            self._bound(run)
            return self._finish(run, scope, state, row, at, operation,
                                "HARNESS_ONLY" if operation == "consumed" else "CANCELED")

    def _protective_authority(self, run, scope, state, order, qty, stop, at):
        """Controller-owned conditional sale grant, never a strategy-facing permit."""
        symbol = order["instrument"]
        require(not self.unconfirmed and not run.generation and order["protective"]
                and order["generation"] == 0 and order["portfolio"] == scope.portfolio.value
                and order["policy_hash"] == run.profiles[scope.portfolio].digest
                and order["sources"] and all(key in state.fees for key in order["sources"])
                and state.scope == scope.key and 0 < qty <= state.quantity(symbol) and stop > 0,
                "invalid protective authority")
        terms = dict(portfolio=scope.portfolio.value, order_id=order["id"], instrument=symbol,
                     quantity=qty, stop=stop, sources=order["sources"], state_hash=state.state_digest,
                     policy_hash=order["policy_hash"])
        grant = sha(encode([run.run, run.tip, terms]))
        run.append(at, "protective_grant", grant=grant, **terms)
        return grant

    def _check_exit(self, run, scope, state, order, quantity):
        grant = next((r for r in reversed(run.rows) if r["status"] == "protective_grant"
                      and r["order_id"] == order["id"]), None)
        require(not self.unconfirmed and not run.generation and grant
                and run.orders[order["id"]] == order and order["triggered"]
                and grant["grant"] == order["authority"] and grant["generation"] == 0
                and grant["portfolio"] == scope.portfolio.value and grant["stop"] == order["stop"]
                and grant["instrument"] == order["instrument"] and grant["sources"] == order["sources"]
                and 0 < quantity <= F(order["remaining"]) <= F(grant["quantity"])
                and F(order["remaining"]) <= state.quantity(order["instrument"]),
                "unbacked protective exit")

    def interrupt(self):
        """Voluntarily surrender process admission. Only a terminal halt remains available."""
        _ADMITTED.pop(self._key, None)

    def halt(self, clock):
        try:
            return self._halt(clock)
        except BaseException:
            _ADMITTED.pop(self._key, None)
            _UNCONFIRMED.add(self._key)
            raise

    def _halt(self, clock):
        at = _time(clock)
        with self._ledger._transaction(True) as db:
            run = Run(db, self.experiment)
            if run.generation:
                return next(r for r in run.rows if r["status"] == "halted")
            released = []
            for portfolio in Portfolio:
                scope = Scope(self.experiment, portfolio)
                state, events = self._ledger._verified(db, scope)
                require(events[-1].at <= at, "future ledger")
                released.extend([portfolio.value, ref] for ref, h in state.holds.items() if h.remaining)
                for row in list(run.active.values()):
                    if row["portfolio"] == portfolio.value:
                        self._finish(run, scope, state, row, at, "invalidated", "HALTED")
                for order in run.working(portfolio):
                    run.transition(at, order, "canceled", "HALTED")
                for ref in list(state.holds):
                    self._release(run, scope, state, ref, at)
            return run.append(at, "halted", released=released,
                              receipt=sha(encode([run.run, run.tip, at, "halted"])))


class SyntheticHarness:
    """Only simulates consuming authority. Releases the hold and creates no order."""

    def __init__(self, controller):
        self._controller = controller

    def consume(self, token: str, proposal: Proposal, clock: SimulationClock):
        return self._controller._terminal(token, proposal, clock, "consumed")
