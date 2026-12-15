"""Tamper-evident lifecycle and run latch in the ledger's transaction."""

import json
from dataclasses import asdict

from ..accounting.model import encode, sha
from ..domain import Portfolio, require
from ..replay import timestamp
from .policy import Policy


def install(db):
    # executescript would implicitly commit an existing transaction.
    db.execute("""CREATE TABLE IF NOT EXISTS risk_runs(
        run TEXT PRIMARY KEY, seq INTEGER NOT NULL, tip TEXT NOT NULL,
        generation INTEGER NOT NULL, halted INTEGER NOT NULL, profiles TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS risk_log(
        run TEXT NOT NULL, seq INTEGER NOT NULL, body TEXT NOT NULL,
        chain TEXT NOT NULL, PRIMARY KEY(run,seq))""")
    for operation in ("UPDATE", "DELETE"):
        db.execute(f"""CREATE TRIGGER IF NOT EXISTS immutable_risk_{operation}
            BEFORE {operation} ON risk_log
            BEGIN SELECT RAISE(ABORT,'immutable risk log'); END""")


class Run:
    """Reconstruct permissions from the journal, never from a caller's permit."""

    def __init__(self, db, run, profiles=None, now=None, binding=None):
        self.db = db
        self.run = run
        self.rows = []
        self.tip = "0" * 64
        self.generation = 0
        self.active = {}
        self.orders = {}
        self.last_tick = None
        if profiles is not None:
            install(db)
            require(set(profiles) == set(Portfolio) and
                    all(type(p) is Policy for p in profiles.values()), "four policies required")
            config = {k.value: asdict(v) for k, v in profiles.items()}
            require(not db.execute("SELECT 1 FROM risk_log WHERE run=?", (run,)).fetchone(),
                    "run already sealed")
            db.execute("INSERT INTO risk_runs VALUES(?,0,?,0,0,?)", (run, self.tip, encode(config)))
            self.append(now, "started", profiles=config, binding=binding)
        else:
            head = db.execute("SELECT seq,tip,generation,halted,profiles FROM risk_runs WHERE run=?",
                              (run,)).fetchone()
            require(head is not None, "missing safety state")
            for seq, body, chain in db.execute(
                    "SELECT seq,body,chain FROM risk_log WHERE run=? ORDER BY seq", (run,)):
                require(seq == len(self.rows) + 1 and chain == self._chain(body), "risk chain mismatch")
                self._accept(json.loads(body), chain)
            require(self.rows and self.rows[0]["status"] == "started", "missing run registration")
            config = self.rows[0]["profiles"]
            require(head == (len(self.rows), self.tip, self.generation, self.generation, encode(config)),
                    "inconsistent safety state")
        self.profiles = {Portfolio(k): Policy(**{**p, "blocked": tuple(p["blocked"])})
                         for k, p in config.items()}
        require(set(self.profiles) == set(Portfolio), "missing profile")

    def working(self, portfolio):
        return [o for o in self.orders.values() if o["portfolio"] == portfolio.value
                and o["state"] in ("pending", "partial", "triggered")]

    def transition(self, at, order, state, reason="", **changes):
        snapshot = dict(order, state=state, **changes)
        return self.append(at, "order", portfolio=order["portfolio"], order=snapshot, reason=reason)

    def _order(self, row):
        order = row["order"]
        key = order["id"]
        prior = self.orders.get(key)
        allowed = {
            None: {"authorized"},
            "authorized": {"submitted", "rejected"},
            "submitted": {"pending"},
            "pending": {"partial", "filled", "canceled", "expired", "rejected", "triggered", "pending"},
            "partial": {"partial", "filled", "canceled", "expired", "rejected", "triggered"},
            "triggered": {"partial", "filled", "canceled", "triggered"},
        }
        require(not self.generation and order["portfolio"] == row["portfolio"]
                and order["state"] in allowed.get(prior and prior["state"], set()),
                "invalid order transition")
        if prior is None and not order["protective"]:
            transfer = self.rows[-1]
            require(transfer["status"] == "consumed" and transfer["reason"] == "ORDER"
                    and transfer["order_id"] == key and transfer["permit"] == order["permit"]
                    and transfer["reservation"] == order["reservation"], "missing transfer")
        if prior is not None:
            for field in ("portfolio", "generation", "instrument", "protective", "policy_hash",
                          "permit", "proposal", "reservation", "market_hash"):
                require(prior.get(field) == order.get(field), "order identity changed")
        self.orders[key] = order

    def _chain(self, body):
        return sha(encode([self.run, self.tip, len(self.rows) + 1, body]))

    def _accept(self, row, chain):
        require(row["run"] == self.run and row["sequence"] == len(self.rows) + 1,
                "risk row identity mismatch")
        if self.rows:
            require(timestamp(row["at"]) >= timestamp(self.rows[-1]["at"]), "risk clock reversal")
        status = row["status"]
        if status == "order":
            self._order(row)
        if status == "tick":
            self.last_tick = timestamp(row["at"])
        if status == "halted":
            require(not any(self.working(p) for p in Portfolio), "working orders on halt")
            require(not self.active and not self.generation, "invalid stop transition")
            self.generation = 1
        require(row["generation"] == self.generation, "invalid stop generation")
        if status == "authorized":
            require(not self.generation and row["permit"] not in self.active, "invalid authorization")
            self.active[row["permit"]] = row
        if status in ("expired", "invalidated", "canceled", "consumed"):
            require(row["permit"] in self.active, "invalid terminal transition")
            del self.active[row["permit"]]
        self.rows.append(row)
        self.tip = chain

    def append(self, at, status, **fields):
        seq = len(self.rows) + 1
        body = encode(dict(run=self.run, sequence=seq, version=1, at=at, status=status,
                           generation=self.generation + int(status == "halted"), **fields))
        row = json.loads(body)
        chain = self._chain(body)
        self.db.execute("INSERT INTO risk_log VALUES(?,?,?,?)", (self.run, seq, body, chain))
        self._accept(row, chain)
        self.db.execute("UPDATE risk_runs SET seq=?,tip=?,generation=?,halted=? WHERE run=?",
                        (seq, chain, self.generation, self.generation, self.run))
        return row
