"""Portfolio operations within a single caller-owned SQLite transaction."""

from fractions import Fraction as F

from ..accounting.model import Event, display, encode, sha
from ..domain import require
from ..market.contracts import ActionType, ScheduledDividend
from ..replay import digest, timestamp
from ..risk.evaluation import portion
from .monitor import sample


def decimal(value):
    text = display(value, 8)
    require(F(text) == value, "unsupported precision")
    return text


def instant(at):
    return at.isoformat().replace("+00:00", "Z")


class Book:
    def __init__(self, risk, run, scope, model, at):
        self.risk, self.run, self.scope = risk, run, scope
        self.model, self.at = model, at
        self.ledger, self.provider = risk._ledger, risk._provider
        self.policy = run.profiles[scope.portfolio]
        self.state, events = self.ledger._verified(run.db, scope)
        require(events[-1].at <= at, "ledger ahead of clock")

    def sample(self, cause):
        return sample(self.run, self.ledger, self.scope, self.provider, self.at, cause)

    def post(self, kind, **payload):
        key = sha(encode([self.scope.key, self.state.sequence, self.at, kind, payload]))
        self.ledger._append(self.run.db, self.scope, self.state, Event(key, key, self.at, kind, payload))

    def orders(self, symbol):
        return [o for o in self.run.working(self.scope.portfolio) if o["instrument"] == symbol]

    def close(self, order, state, reason):
        if not order["protective"]:
            self.risk._release(self.run, self.scope, self.state, order["reservation"], self.at)
        return self.run.transition(self.at, order, state, reason)

    def actions(self, symbol):
        for action in self.provider.announcements(symbol, self.at):
            if action.effective_at > self.at:
                continue
            key, effective = action.action_id, action.effective_at
            value = F(action.value)
            require(not self.provider.coverage(self.at).beyond_seal, "unsealed action")
            if action.kind is ActionType.DIVIDEND:
                require(isinstance(action, ScheduledDividend), "unsupported dividend")
                if key not in self.state.dividends:
                    self.post("declare", instrument=symbol, action=key, effective=instant(effective),
                              rate=decimal(value), payable=instant(action.payable_at))
                income = self.state.dividends[key]
                require((income.instrument, income.rate, income.effective, income.payable) ==
                        (symbol, value, effective, action.payable_at), "dividend correction required")
                if income.eligible is None:
                    self.post("entitle", action=key)
                if self.at >= income.payable and not income.paid:
                    self.post("pay", action=key)
                continue
            require(action.kind in (ActionType.SPLIT, ActionType.REVERSE), "unsupported action")
            if key in self.state.splits:
                require(self.state.splits[key] == (symbol, effective, value), "split correction required")
                continue
            require(effective == self.at, "missed split boundary")
            for row in list(self.run.active.values()):
                if row["portfolio"] == self.scope.portfolio.value:
                    self.risk._finish(self.run, self.scope, self.state, row, self.at,
                                      "invalidated", "SPLIT")
            for order in self.orders(symbol):
                if not order["protective"]:
                    self.close(order, "canceled", "SPLIT")
            self.post("split", instrument=symbol, action=key, effective=instant(effective),
                      ratio=decimal(value))
            for order in self.orders(symbol):
                qty = F(order["remaining"]) * value
                require(not qty % F(self.model.step), "untradable split residual")
                self.guard(order, qty, F(order["stop"]) / value, "SPLIT")

    def guard(self, order, qty, stop, reason, **changes):
        stop_price, fee, _, _ = self.model.quote(stop, qty, False, not order.get("fills"))
        fee += qty * (stop - stop_price)
        changes["authority"] = self.risk._protective_authority(
            self.run, self.scope, self.state, dict(order, **changes), qty, stop, self.at)
        return self.run.transition(self.at, order, "triggered" if order["triggered"] else "pending",
                                   reason, remaining=qty, stop=stop, exit_cost=fee, **changes)

    def protect(self, order, qty, fill, end):
        symbol = order["instrument"]
        guards = [g for g in self.orders(symbol) if g["protective"]]
        if order["proposal"]["action"] == "buy":
            stop = F(order["proposal"]["stop"])
            if guards:
                guard = guards[0]
                stop = max(stop, F(guard["stop"]))
                qty += F(guard["remaining"])
            else:
                guard = dict(id=sha(encode(["protection", fill])), instrument=symbol,
                             portfolio=self.scope.portfolio.value, protective=True, triggered=False,
                             generation=self.run.generation, policy_hash=self.policy.digest,
                             active_from=end, sources=[], fees="0")
                self.run.transition(self.at, guard, "authorized", "FILLED_SHARES")
                self.run.transition(self.at, guard, "submitted")
            self.guard(guard, qty, stop, "ENTRY", sources=guard["sources"] + [fill])
        elif guards:
            guard = guards[0]
            remaining = max(F(), F(guard["remaining"]) - qty)
            if remaining:
                self.guard(guard, remaining, F(guard["stop"]), "RESIZED")
            else:
                self.close(guard, "canceled", "OBSOLETE")

    def execute(self, order, raw, capacity):
        bar, symbol = raw.bar, raw.instrument_id
        protective = order["protective"]
        buy = not protective and order["proposal"]["action"] == "buy"
        require(order["generation"] == self.run.generation == 0
                and order["policy_hash"] == self.policy.digest, "authority changed")
        remaining, fees = F(order["remaining"]), F(order["fees"])
        qty = min(remaining, capacity)
        if not qty:
            return
        reference = F((bar.low if protective else bar.close).amount)
        price, fee, spread, slip = self.model.quote(reference, qty, buy, not order.get("fills"))
        if not price or (not buy and fee > price * qty):
            if not protective:
                self.close(order, "rejected", "UNECONOMIC_EXIT")
            return
        if not protective:
            p = order["proposal"]
            if (buy and price > F(p["limit"])) or (not buy and price < F(p["limit"])):
                self.run.append(self.at, "deferred", order_id=order["id"], reason="PRICE",
                                evidence=digest([raw]))
                return
            if fees + fee > F(p["fee"]):
                self.close(order, "rejected", "FEE")
                return
            if buy:
                floor = max([F(p["stop"])] + [F(g["stop"]) for g in self.orders(symbol)
                                               if g["protective"]])
                stop_price, stop_fee, _, _ = self.model.quote(floor, qty, False, True)
                if reference <= floor or not stop_price or stop_price * qty <= stop_fee:
                    self.close(order, "rejected", "INVALID_PROTECTION")
                    return
            reservation = order["reservation"]
        else:
            self.risk._check_exit(self.run, self.scope, self.state, order, qty)
            reservation = sha(encode([order["id"], self.state.sequence]))
            self.post("reserve_sell", instrument=symbol, reservation=reservation, quantity=decimal(qty))

        key = sha(encode([order["id"], symbol, bar.end]))
        prior = self.state.realized
        self.post("buy" if buy else "sell", instrument=symbol, reservation=reservation,
                  fill=key, quantity=decimal(qty), price=decimal(price), fee=decimal(fee))
        rest = remaining - qty
        changes = dict(remaining=rest, fees=fees + fee, fills=order.get("fills", []) + [key])
        if not protective:
            if buy:
                bound = F(p["limit"])
                planned = rest * (bound - F(p["stop"])) + portion(rest * bound, self.policy.gap_bps)
                stop = F(p["stop"])
                price_out, fee_out, _, _ = self.model.quote(stop, rest, False, False)
                extra = rest * (stop - price_out) + fee_out
                changes["metrics"] = dict(planned_risk=planned + F(p["fee"]) - fees - fee + extra,
                                          pending_exit_cost=extra, entry_exposure=rest * bound)
            if not rest:
                self.risk._release(self.run, self.scope, self.state, reservation, self.at)
            self.protect(order, qty, key, bar.end)
        self.run.transition(self.at, order, "partial" if rest else "filled", **changes)
        self.run.append(self.at, "fill", portfolio=self.scope.portfolio.value, fill=key,
                        order_id=order["id"], instrument=symbol, side="buy" if buy else "sell",
                        authority=order["authority"] if protective else order["permit"],
                        protective=protective, quantity=qty, price=price, fee=fee, reference=reference,
                        spread=spread, slippage=slip, realized=self.state.realized - prior,
                        position=self.state.quantity(symbol), observation=digest([raw]),
                        modeled_at=bar.end, available_at=raw.origin.available_at,
                        reservation=reservation, state_hash=self.state.state_digest)
        self.sample("fill")

    def match(self, raw, breaches):
        symbol, bar = raw.instrument_id, raw.bar
        capacity = self.model.capacity(bar.volume)
        orders = self.orders(symbol)
        # One aggregate stop per instrument preempts and cancels conflicting discretion.
        for guard in orders:
            if not guard["protective"] or timestamp(guard["active_from"]) >= bar.end:
                continue
            if guard["triggered"] or F(bar.low.amount) <= F(guard["stop"]):
                for row in list(self.run.active.values()):
                    if row["portfolio"] == self.scope.portfolio.value:
                        self.risk._finish(self.run, self.scope, self.state, row, self.at,
                                          "invalidated", "PROTECTION_PRIORITY")
                for order in orders:
                    if not order["protective"]:
                        self.close(order, "canceled", "PROTECTION_PRIORITY")
                if not guard["triggered"]:
                    guard = self.run.transition(self.at, guard, "triggered", "STOP",
                                                triggered=True, trigger_bar=digest([raw]))["order"]
                self.execute(guard, raw, capacity)
                return
        for order in orders:
            if order["protective"] or bar.end < timestamp(order["eligible"]):
                continue
            if bar.end <= timestamp(order["submitted"]):
                continue
            if order["proposal"]["action"] == "buy" and (breaches or self.sample("pre_entry")["breaches"]):
                self.close(order, "canceled", "RISK_BREACH")
                return
            self.execute(order, raw, capacity)
