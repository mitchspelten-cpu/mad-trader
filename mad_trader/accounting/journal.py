"""Single-writer SQLite journal. Every read verifies the durable projection."""

import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict
from datetime import datetime
from fractions import Fraction
from pathlib import Path

from ..domain import Instrument, Portfolio, require, utc
from ..market.contracts import MarketDataProvider, ScheduledDividend
from ..replay import timestamp
from .evidence import market
from .model import Event, Scope, State, ScheduledIncome, encode, sha
from .postings import apply


_SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS journal (
  experiment TEXT NOT NULL, portfolio TEXT NOT NULL, seq INTEGER NOT NULL,
  event_id TEXT NOT NULL, token TEXT NOT NULL, body TEXT NOT NULL, chain TEXT NOT NULL,
  PRIMARY KEY(experiment, portfolio, seq),
  UNIQUE(experiment, portfolio, event_id),
  UNIQUE(experiment, portfolio, token)
);
CREATE TABLE IF NOT EXISTS heads (
  experiment TEXT NOT NULL, portfolio TEXT NOT NULL,
  projection TEXT NOT NULL, digest TEXT NOT NULL,
  PRIMARY KEY(experiment, portfolio)
);
CREATE TRIGGER IF NOT EXISTS immutable_update BEFORE UPDATE ON journal
BEGIN SELECT RAISE(ABORT, 'immutable journal'); END;
CREATE TRIGGER IF NOT EXISTS immutable_delete BEFORE DELETE ON journal
BEGIN SELECT RAISE(ABORT, 'immutable journal'); END;
PRAGMA user_version=1;
COMMIT;
"""


def _decode(body):
    fields = json.loads(body)
    fields["at"] = timestamp(fields["at"])
    event = Event(**fields)
    require(event.wire() == body, "noncanonical event")
    return event


def _reduce(state, scope, event):
    result = apply(state, scope.key, event)
    result.sequence += 1
    result.event_digest = sha(encode([scope.key, result.sequence, result.event_digest, event.wire()]))
    result.reconcile()
    return result


class Ledger:
    """Trusted fixture writer. A returned State is detached from durable storage."""

    def __init__(self, path: Path, *, evidence: MarketDataProvider | None = None):
        self._evidence = evidence
        self.path = path.resolve()
        with closing(sqlite3.connect(self.path)) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                require(not db.execute("SELECT 1 FROM sqlite_master").fetchone(), "unknown database")
                db.executescript(_SCHEMA)
            else:
                require(version == 1, "unsupported journal version")

    @contextmanager
    def _transaction(self, write=False):
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True,
                                     timeout=5, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                require(db.execute("PRAGMA user_version").fetchone()[0] == 1, "invalid schema")
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def initialize(self, experiment: str, at: datetime, instruments: dict[str, Instrument],
                   capital: dict[Portfolio, str] | None = None):
        capital = {} if capital is None else capital
        require(set(capital) <= set(Portfolio), "unknown portfolio")
        require(all(type(i) is Instrument for i in instruments.values()), "invalid instrument")
        registry = {k: v.asset.value for k, v in instruments.items()}
        with self._transaction(True) as db:
            for portfolio in Portfolio:
                scope = Scope(experiment, portfolio)
                require(not self._events(db, scope) and not self._head(db, scope),
                        "existing experiment")
                opening = Event("initial", "initial", at, "open",
                                {"capital": capital.get(portfolio, "100.00"), "instruments": registry})
                self._append(db, scope, None, opening)

    @staticmethod
    def _events(db, scope):
        return db.execute("SELECT seq,event_id,token,body,chain FROM journal "
                          "WHERE experiment=? AND portfolio=? ORDER BY seq", scope.key).fetchall()

    @staticmethod
    def _head(db, scope):
        return db.execute("SELECT projection,digest FROM heads WHERE experiment=? AND portfolio=?",
                          scope.key).fetchone()

    def _verified(self, db, scope):
        state = None
        events = []
        for seq, identifier, key, body, chain in self._events(db, scope):
            event = _decode(body)
            require((event.event_id, event.key) == (identifier, key), "event identity mismatch")
            require(not events or event.at >= events[-1].at, "nonmonotonic journal")
            state = _reduce(state, scope, event)
            require((state.sequence, state.event_digest) == (seq, chain), "invalid journal chain")
            events.append(event)
        require(state is not None, "unknown or empty portfolio")
        require(self._head(db, scope) == (encode(asdict(state)), state.state_digest),
                "projection mismatch")
        return state, events

    @staticmethod
    def _append(db, scope, state, event):
        state = _reduce(state, scope, event)
        db.execute("INSERT INTO journal VALUES(?,?,?,?,?,?,?)",
                   (*scope.key, state.sequence, event.event_id, event.key,
                    event.wire(), state.event_digest))
        db.execute("INSERT INTO heads VALUES(?,?,?,?) ON CONFLICT(experiment,portfolio) "
                   "DO UPDATE SET projection=excluded.projection,digest=excluded.digest",
                   (*scope.key, encode(asdict(state)), state.state_digest))
        return state

    def post(self, scope: Scope, *batch: Event) -> State:
        require(bool(batch), "empty batch")
        with self._transaction(True) as db:
            # Fixture imports end permanently when an experiment enters risk control.
            tables = db.execute("SELECT name FROM sqlite_master WHERE type='table' "
                                "AND name IN ('risk_log','risk_runs')").fetchall()
            if tables:
                require(len(tables) == 2, "incomplete risk schema")
                require(not db.execute("SELECT run FROM risk_log WHERE run=? UNION ALL "
                                       "SELECT run FROM risk_runs WHERE run=? LIMIT 1",
                                       (scope.experiment, scope.experiment)).fetchone(),
                        "controlled experiment")
            state, events = self._verified(db, scope)
            keys = {e.key: e for e in events}
            ids = {e.event_id for e in events}
            for supplied in batch:
                event = _decode(supplied.wire())
                if event.key in keys:
                    require(keys[event.key] == event, "conflicting idempotency key")
                    continue
                require(event.event_id not in ids, "duplicate event id")
                require(event.at >= events[-1].at, "backdated posting")
                if event.kind == "announce":
                    require(self._evidence is None and timestamp(event.payload["effective"]) < event.at,
                            "new dividend notices require an explicit payment schedule")
                state = self._append(db, scope, state, event)
                if event.kind in ("declare", "entitle", "pay", "correct_dividend"):
                    income = state.dividends[event.payload["action"]]
                    if self._evidence is not None or isinstance(income, ScheduledIncome):
                        self._check_income(state, event)
                events.append(event)
                keys[event.key] = event
                ids.add(event.event_id)
            return state

    def _check_income(self, state, event):
        action = event.payload["action"]
        income = state.dividends[action]
        source = self._evidence if self._evidence is not None else market()
        matching = [a for a in source.announcements(income.instrument, event.at)
                    if a.action_id == action and isinstance(a, ScheduledDividend)]
        require(not source.coverage(event.at).beyond_seal and len(matching) == 1
                and isinstance(income, ScheduledIncome), "unsupported dividend evidence")
        notice = matching[0]
        require((income.instrument, income.effective, income.payable, income.rate) ==
                (notice.instrument_id, notice.effective_at, notice.payable_at, Fraction(notice.value)),
                "dividend evidence mismatch")

    def history(self, scope: Scope) -> tuple[Event, ...]:
        with self._transaction() as db:
            return tuple(self._verified(db, scope)[1])

    def reconstruct(self, scope: Scope, as_of: datetime | None = None,
                    through: int | None = None) -> State:
        with self._transaction() as db:
            current, events = self._verified(db, scope)
            if through is not None:
                require(type(through) is int and 1 <= through <= current.sequence,
                        "unknown journal sequence")
            if as_of is None and through is None:
                return current
            state = None
            for event in events[:through]:
                if as_of is not None and event.at > utc(as_of):
                    break
                state = _reduce(state, scope, event)
            require(state is not None, "portfolio not open at cutoff")
            return state
