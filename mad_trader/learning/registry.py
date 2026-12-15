"""Local append-only research records. Never attach a trading database."""

import json
import sqlite3
from contextlib import contextmanager, closing
from dataclasses import asdict, dataclass

from ..accounting.model import encode, identifier, sha
from ..domain import require
from ..replay import timestamp
from .candidates import Candidate, Parameters
from .experiment import Conditions, evaluate
from .validation import Gates, assess, pair


class Registry:
    def __init__(self, path, operator):
        self.path = path
        self._operator = operator
        with closing(sqlite3.connect(path)) as db:
            require(not db.execute("SELECT 1 FROM sqlite_master WHERE name IN ('journal','risk_runs')").fetchone(),
                    "separate research database required")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS research(
                    seq INTEGER PRIMARY KEY, key TEXT UNIQUE, body TEXT NOT NULL, digest TEXT NOT NULL);
                CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON research
                    BEGIN SELECT RAISE(ABORT,'immutable'); END;
                CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON research
                    BEGIN SELECT RAISE(ABORT,'immutable'); END;
            """)

    @contextmanager
    def _write(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def _append(db, key, data):
        body = encode(data)
        require(not db.execute("SELECT 1 FROM research WHERE key=?", (key,)).fetchone(),
                "immutable key already used")
        db.execute("INSERT INTO research(key,body,digest) VALUES(?,?,?)",
                   (key, body, sha(encode([key, body]))))

    def _store(self, key, data):
        require(key == sha(encode(data)), "evaluation digest mismatch")
        with self._write() as db:
            self._append(db, "result." + key, data)

    def read(self, key):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT body,digest FROM research WHERE key=?", (key,)).fetchone()
        require(row and row[1] == sha(encode([key, row[0]])), "missing or altered research record")
        return json.loads(row[0])

    def events(self, prefix):
        with closing(sqlite3.connect(self.path)) as db:
            keys = db.execute("SELECT key FROM research WHERE substr(key,1,?)=? ORDER BY seq",
                              (len(prefix), prefix)).fetchall()
        return [self.read(k) for k, in keys]

    def partition(self, selection, training, validation, tests):
        """Reserve roles before generating any prices. A seed cannot change roles."""
        with self._write() as db:
            for stage, group in (("training", training), ("validation", validation), ("test", tests)):
                for s in group:
                    self._append(db, "role." + str(s.seed), dict(selection=selection, stage=stage,
                                 episode=s.key, session=s.index, seed=s.seed, family=s.family))

    def register(self, candidate, hypothesis):
        require(type(candidate) is Candidate and hypothesis["id"] == candidate.hypothesis
                and hypothesis["proposed"] == asdict(candidate.parameters)
                and hypothesis["training"]["agent"] == candidate.agent
                and hypothesis["id"] == sha(encode({k: v for k, v in hypothesis.items() if k != "id"})),
                "hypothesis mismatch")
        with self._write() as db:
            self._append(db, "version." + candidate.version,
                         dict(version=candidate.version, config=asdict(candidate),
                              config_hash=candidate.key, hypothesis=hypothesis, state="PROPOSED"))

    def candidate(self, version):
        row = self.read("version." + version)
        values = row["config"]
        item = Candidate(**dict(values, parameters=Parameters(**values["parameters"])))
        require(item.key == row["config_hash"] and item.version == version, "version mismatch")
        return item

    def begin(self, version, gates):
        self.candidate(version)
        require(type(gates) is Gates, "invalid gate configuration")
        with self._write() as db:
            self._append(db, "begin." + version, dict(state="RESEARCHING", gates=asdict(gates)))

    def freeze(self, selection, version, tests, validation):
        """Spend each test seed before generating any test prices. No retry on failure."""
        self.read("begin." + version)
        require(tests and validation and all(p["version"] == version and p["stage"] == "validation"
                and p["session"] < min(t.index for t in tests) for p in validation), "invalid selection")
        for s in tests:
            role = self.read("role." + str(s.seed))
            require(role["selection"] == selection and role["stage"] == "test"
                    and role["episode"] == s.key, "unreserved test")
        require({r["episode"] for r in self.events("role.") if r["stage"] == "test"
                 and r["selection"] == selection} == {s.key for s in tests}, "missing test session")
        with self._write() as db:
            self._append(db, "selection." + selection, dict(version=version))
            self._append(db, "frozen." + version, dict(selection=selection, validation=validation,
                                                       episodes=[t.key for t in tests]))
            for test in tests:
                self._append(db, "spent." + str(test.seed), dict(selection=selection, episode=test.key, version=version))

    def finish(self, version, comparisons):
        candidate = self.candidate(version)
        gates = Gates(**self.read("begin." + version)["gates"])
        frozen = self.read("frozen." + version)
        pairs, seen, labels = [], set(), set()
        expected = {(r["stage"], r["episode"], label) for r in self.events("role.")
                    if r["selection"] == frozen["selection"] and r["stage"] != "training"
                    for label in ("normal", "cost", "common")}
        for stage, label, base_key, trial_key in comparisons:
            base = self.read("result." + base_key)
            trial = self.read("result." + trial_key)
            episode = sha(encode(base["binding"]["episode"]))
            settings = base["binding"]["conditions"]
            require(stage == base["stage"] == trial["stage"] and (stage, episode, label) in expected
                    and (stage, episode, label) not in labels, "unexpected comparison")
            labels.add((stage, episode, label))
            default = asdict(Conditions())
            if label == "common":
                default["common"] = True
            if label == "cost":
                default["model"].update(spread_bps=40, slippage_bps=20)
            require(settings == default, "unverified stress configuration")
            if stage == "test":
                require(episode in frozen["episodes"], "non-frozen test")
                seen.add(episode)
            pairs.append(pair(stage, label, base, trial, candidate.agent))
        require(labels == expected and seen == set(frozen["episodes"]) and
                [p for p in pairs if p["stage"] == "validation"] == frozen["validation"],
                "incomplete or changed frozen evidence")
        result = assess(version, pairs, gates)
        with self._write() as db:
            self._append(db, "outcome." + version, dict(report=result, report_hash=sha(encode(result)),
                                                        comparisons=comparisons, state=result["state"]))
        return self.read("outcome." + version)

    def reject(self, version, reason):
        self.read("begin." + version)
        with self._write() as db:
            require(not db.execute("SELECT 1 FROM research WHERE key=?", ("frozen." + version,)).fetchone(),
                    "selection already frozen")
            self._append(db, "outcome." + version, dict(state="REJECTED", reason=reason))

    def _authorize(self, capability, at, reason):
        require(capability is self._operator and type(capability) is Operator
                and type(reason) is str and 0 < len(reason.strip()) <= 240, "operator required")
        timestamp(at)
        return dict(operator=capability.name, at=at, rationale=reason)

    def approve(self, capability, version, config_hash, report_hash, at, reason):
        decision = self._authorize(capability, at, reason)
        candidate = self.candidate(version)
        outcome = self.read("outcome." + version)
        require(candidate.key == config_hash and timestamp(at) >= timestamp(candidate.created)
                and outcome["state"] == "ELIGIBLE_FOR_REVIEW"
                and outcome["report_hash"] == report_hash == sha(encode(outcome["report"])),
                "unverified or ineligible candidate")
        for _, _, a, b in outcome["comparisons"]:
            for key in (a, b):
                result = self.read("result." + key)
                require(sha(encode(result)) == key and timestamp(result["binding"]["end"]) < timestamp(at),
                        "unverified evaluation")
        with self._write() as db:
            self._append(db, "approved." + version, dict(**decision, version=version,
                         config_hash=config_hash, report_hash=report_hash, state="APPROVED"))

    def activate(self, capability, version, run_id, spec, at, reason, *, rollback=False):
        decision = self._authorize(capability, at, reason)
        identifier(run_id)
        require(timestamp(at) < spec.opening, "activation must precede experiment")
        roles = self.events("role.")
        require(not any(r["episode"] == spec.key for r in roles)
                and (spec.family == "control") == all(r["family"] == "control" for r in roles),
                "fresh experiment in the same research scope required")
        history = self.events("activation.")
        prior = history[-1]["version"] if history else "strategy.1"
        require(not history or timestamp(history[-1]["at"]) <= timestamp(at), "backdated selection")
        candidate = None
        if version != "strategy.1":
            candidate = self.candidate(version)
            approval = self.read("approved." + version)
            require(approval["config_hash"] == candidate.key and timestamp(approval["at"]) <= timestamp(at)
                    and approval["report_hash"] == self.read("outcome." + version)["report_hash"],
                    "invalid activation")
        else:
            require(rollback and prior != version, "baseline is already the default")
        if rollback:
            require(prior != version and (version == "strategy.1" or any(
                row["version"] == version for row in history)), "unknown rollback target")
        path = self.path.parent / ("new-" + run_id + ".sqlite")
        require(not path.exists(), "experiment exists")
        with self._write() as db:
            self._append(db, "reserved." + run_id, dict(version=version, episode=spec.key))
        result = evaluate(path, spec, candidate, name=run_id)
        self._store(sha(encode(result)), result)
        with self._write() as db:
            self._append(db, "activation." + run_id, dict(**decision, previous=prior, version=version,
                         previous_state="SUPERSEDED" if prior != version else "APPROVED",
                         evidence=self.read("approved." + prior)["report_hash"] if prior != "strategy.1"
                         else self.read("approved." + version)["report_hash"], rollback=rollback,
                         run=run_id, episode=spec.key, result=sha(encode(result))))
        return result


@dataclass(frozen=True)
class Operator:
    """Trusted local composition root supplies this capability only to human controls."""
    name: str

    def __post_init__(self):
        require(identifier(self.name).startswith("operator.") and len(self.name) > 9,
                "local operator designation required")
