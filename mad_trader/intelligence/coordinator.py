"""Operator-side event coordination. No model invocation holds the ledger lock."""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from threading import Thread

from ..accounting.model import Scope, encode, sha
from ..domain import Portfolio, require
from ..market.calendar import NEW_YORK
from .debate import coordinate, review
from .features import observe
from .providers import Deterministic, Recorded, Reply, decode
from .strategy import AGENTS, INSTRUCTIONS, Account, Request, decide, proposal


@dataclass(frozen=True)
class Settings:
    cadence: int = 2
    deadline: int = 1
    calls: int = 90
    tokens: int = 500000

    def __post_init__(self):
        require(all(type(v) is int and v >= 0 for v in vars(self).values())
                and self.cadence and 0 < self.deadline < 10, "invalid decision budget")


class Coordinator:
    def __init__(self, engine, settings=Settings()):
        self.engine, self.settings = engine, settings
        self.config = sha(encode([asdict(settings), INSTRUCTIONS, "debate.1", "strategy.1", "features.1"]))

    def capture(self, symbol, clock):
        at = clock.now
        provider = self.engine.risk._provider
        with self.engine.ledger._transaction(True) as db:
            run, _ = self.engine._load(db)
            if run.generation or run.last_tick != at:
                return None
            session = provider.calendar.session(at.astimezone(NEW_YORK).date())
            index = (at - session.bounds[0]) // timedelta(minutes=5)
            if index % self.settings.cadence:
                return None
            evidence = observe(provider, symbol, at)
            slot = sha(encode([run.run, symbol, session.bounds[0], index]))
            if any(r.get("slot") == slot for r in run.rows):
                return None
            requests = {}
            for p in Portfolio:
                state, _ = self.engine.ledger._verified(db, Scope(run.run, p))
                account = Account(str(state.available), str(state.quantity(symbol) - state.sell_reserved(symbol)))
                requests[p.value] = Request(run.run, p.value, evidence, account)
            previous = [r for r in run.rows if r["status"] == "dispatch"]
            require(all(r["config"] == self.config for r in previous), "settings changed")
            calls = self.settings.calls - sum(r["calls"] for r in previous)
            tokens = self.settings.tokens - sum(r["tokens"] for r in previous)
            allowed, reserved = [], 0
            for name in AGENTS:
                bound = len(encode(asdict(requests[name])).encode()) + 4096
                if len(allowed) < calls and reserved + bound <= tokens:
                    allowed.append(name)
                    reserved += bound
            run.append(at, "dispatch", slot=slot, config=self.config, allowed=allowed,
                       keys={k: r.key for k, r in requests.items()}, calls=len(allowed), tokens=reserved)
            return slot, requests

    def respond(self, batch, provider, *, background=False):
        """Offline dispatch outside the writer. Results carry simulated arrival offsets."""
        require(type(provider) in (Deterministic, Recorded), "only bounded offline providers")
        slot, requests = batch
        with self.engine.ledger._transaction(True) as db:
            run, _ = self.engine._load(db)
            ticket = next(r for r in run.rows if r.get("slot") == slot and r["status"] == "dispatch")
            if run.generation or any(r["status"] == "requested" and r["slot"] == slot for r in run.rows):
                return None
            require(ticket["keys"] == {k: v.key for k, v in requests.items()}, "changed request")
            run.append(datetime.fromisoformat(requests["consensus"].evidence.cutoff),
                       "requested", slot=slot, provider=provider.identity)
        replies = {}
        def deliver(agent):
            try:
                replies[agent] = provider.respond(requests[agent])
            except Exception:
                replies[agent] = None

        for agent in ticket["allowed"]:
            if background:
                Thread(target=deliver, args=(agent,), daemon=True).start()
            else:
                # Replay only the two closed, finite adapters in simulated time.
                deliver(agent)
        return provider.identity, replies

    def settle(self, batch, responses, clock):
        slot, requests = batch
        if responses is None:
            return None
        identity, mailbox = responses
        replies = mailbox.copy()
        now = clock.now
        evidence = requests["consensus"].evidence
        origin = datetime.fromisoformat(evidence.cutoff)
        due = origin + timedelta(seconds=self.settings.deadline)
        require(now >= due, "decision round not ready")
        initial = {}
        with self.engine.ledger._transaction(True) as db:
            run, _ = self.engine._load(db)
            related = [r for r in run.rows if r.get("slot") == slot]
            if run.generation or run.last_tick != now or len(related) != 2:
                return None
            ticket, requested = related
            require(ticket["config"] == self.config and requested["provider"] == identity
                    and ticket["keys"] == {k: r.key for k, r in requests.items()}, "changed request")
            used = cost = 0
            latency = {}
            current = observe(self.engine.risk._provider, evidence.instrument, now)
            fresh = (current.references, current.raw, current.features) == (
                evidence.references, evidence.raw, evidence.features)
            for agent in AGENTS:
                request, reply = requests[agent], replies.get(agent)
                reason = "failure"
                latency[agent] = None
                if now > due:
                    reason = "late"
                elif not fresh:
                    reason = "conflict"
                elif agent not in ticket["allowed"]:
                    reason = "budget"
                elif agent not in replies:
                    reason = "timeout"
                else:
                    used += 1
                    if reply is not None:
                        try:
                            require(type(reply) is Reply and type(reply.seconds) is int and 0 <= reply.seconds <= 86400
                                    and type(reply.body) is str and len(reply.body) <= 4096,
                                    "invalid envelope")
                            latency[agent] = reply.seconds
                            charge = len(encode(asdict(request))) + len(reply.body.encode())
                            if len(reply.body.encode()) > 4096 or cost + charge > ticket["tokens"]:
                                reason = "budget"
                            else:
                                cost += charge
                                if reply.seconds > self.settings.deadline:
                                    reason = "timeout"
                                else:
                                    initial[agent] = decode(request, reply, now)
                                    continue
                        except Exception:
                            reason = "invalid"
                initial[agent] = decide(request, "ABSTAIN", reason)
            run.append(now, "first_round", slot=slot, evidence=asdict(evidence), provider=identity,
                       config=self.config, calls=used, tokens=cost, latency=latency,
                       accounts={k: asdict(r.account) for k, r in requests.items()},
                       initial={k: asdict(d) for k, d in initial.items()})
        # The independent opinions have committed before any peer is consulted.
        final, debate = review(requests, initial)
        if now >= origin + timedelta(seconds=10):
            consensus, poll = decide(requests["consensus"], "ABSTAIN", "late"), None
        else:
            consensus, poll = coordinate(requests["consensus"], requests, final, now)
        final["consensus"] = consensus
        with self.engine.ledger._transaction(True) as db:
            run, _ = self.engine._load(db)
            if run.generation or run.last_tick != now:
                return None
            record = run.append(now, "debate", slot=slot, reviews=debate, poll=poll,
                                final={k: asdict(d) for k, d in final.items()})
        for agent, vote in final.items():
            if vote.action not in ("BUY", "REDUCE_ONLY"):
                continue
            intent = proposal(requests[agent], vote, now)
            decision = self.engine.risk.evaluate(intent, clock)
            if decision["status"] == "authorized":
                self.engine.submit(decision["permit"], intent, clock)
        return record
