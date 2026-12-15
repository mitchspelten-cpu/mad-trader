"""Bounded chronological synthetic research. No live execution handles are accepted."""

from dataclasses import asdict, dataclass, replace
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from ..accounting.model import encode, sha
from ..domain import Portfolio, require
from ..execution.model import Model
from .candidates import Generator, RecordedHypotheses, Rules, Training
from .data import Episode, Split, overnight_series, plan
from .experiment import Conditions, evaluate
from .registry import Operator, Registry
from .validation import Gates, pair

COST = Conditions(Model(spread_bps=40, slippage_bps=20))
COMMON = Conditions(common=True)
NORMAL = Conditions()


@dataclass(frozen=True)
class Limits:
    candidates: int = 6
    experiments: int = 80
    bars: int = 1200
    seed: int = 1907

    def __post_init__(self):
        require(all(type(v) is int and v > 0 for v in vars(self).values())
                and self.candidates <= 100 and self.experiments <= 500
                and self.bars <= 10000 and self.seed < 2**31, "invalid research bounds")


def iso(at):
    return at.isoformat().replace("+00:00", "Z")


def training_summary(agent, observations):
    require(observations and all(row["stage"] == "training" and row["version"] == "strategy.1"
                                 for row in observations), "baseline inputs only")
    metrics = [row["accounts"][agent] for row in observations]
    last = observations[-1]["binding"]
    return Training(agent, len(metrics), sum(len(p["losses"]) for p in metrics),
                    sum(p["abstentions"] for p in metrics),
                    tuple(sha(encode(row)) for row in observations),
                    iso(Episode(**last["episode"]).clock(14, 20).now))


class Lab:
    def __init__(self, directory, limits=Limits(), *, control=False, cancel=None, progress=None,
                 target=Portfolio.CONSERVATIVE):
        require(type(target) is Portfolio, "invalid target")
        self.target = target
        directory.mkdir(parents=True, exist_ok=False)
        self.directory, self.limits, self.control = directory, limits, control
        self.cancel = cancel or Event()
        self.progress = progress
        self.operator = Operator("operator.fixture" if control else "operator.local")
        self.registry = Registry(directory / "research.sqlite", self.operator)
        self.results = {}
        self.cache = {}
        self.created = 0
        self.consumed = 0
        self.log = []
        self.generator = Generator(Rules(), calls=24, tokens=48000)

    def check(self):
        if self.cancel.is_set():
            raise InterruptedError("research canceled")

    def run(self, spec, candidate=None, conditions=NORMAL, stage="training"):
        self.check()
        require((spec.family == "control") == self.control, "fixture isolation")
        if candidate is not None:
            require(self.registry.candidate(candidate.version) == candidate, "unregistered version")
        if stage != "diagnostic":
            role = self.registry.read("role." + str(spec.seed))
            require(role["episode"] == spec.key and role["stage"] == stage, "partition role changed")
        else:
            require(spec.index >= 20 and all(r["seed"] != spec.seed and r["session"] != spec.index
                                             for r in self.registry.events("role.")),
                    "diagnostic overlaps a research partition")
        if stage == "test":
            spent = self.registry.read("spent." + str(spec.seed))
            require(spent["episode"] == spec.key and (candidate is None or spent["version"] == candidate.version)
                    and conditions in (NORMAL, COMMON, COST), "test selection already frozen")
        else:
            require(not any(r["episode"] == spec.key for r in self.registry.events("spent.")),
                    "test already consumed")
        key = sha(encode([stage, spec.key, candidate.key if candidate else None, asdict(conditions)]))
        if key in self.cache:
            return self.registry.read("result." + self.cache[key])
        count = spec.bars + int(spec.family == "corrected")
        require(len(self.log) < self.limits.experiments and
                self.consumed + count <= self.limits.bars, "experiment budget exhausted")
        self.consumed += count
        path = self.directory / (key + ".sqlite")
        outcome = evaluate(path, spec, candidate, conditions, cancel=self.cancel)
        outcome["stage"] = stage
        digest = sha(encode(outcome))
        self.registry._store(digest, outcome)
        self.cache[key] = digest
        self.results[digest] = self.registry.read("result." + digest)
        update = dict(index=len(self.log) + 1, phase=stage, episode=spec.key, version=outcome["version"],
                      result=digest, status=outcome["status"], bars=self.consumed)
        self.log.append(update)
        if self.progress:
            self.progress(dict(update))
        return self.registry.read("result." + digest)

    def develop(self, training, gates):
        """Only training summaries cross the deterministic hypothesis boundary."""
        for result in training:
            spec = Episode(**result["binding"]["episode"])
            role = self.registry.read("role." + str(spec.seed))
            require(role["stage"] == "training" and role["episode"] == spec.key
                    and self.registry.read("result." + sha(encode(result))) == result
                    and not any(row["selection"] == role["selection"] for row in self.registry.events("spent.")),
                    "training partition is closed or unverified")
        candidates, ideas = [], []
        for agent in Portfolio:
            summary = training_summary(agent.value, training)
            idea, candidate = self.generator.propose(summary)
            replay = Generator(RecordedHypotheses({summary.key: encode(idea["proposed"])}))
            require(replay.propose(summary) == (idea, candidate), "hypothesis replay failed")
            ideas.append(idea)
            if agent == self.target:
                candidates.append((idea, candidate))
                if not self.control:
                    alt = replace(candidate.parameters, volume_pct=candidate.parameters.volume_pct + 5)
                    provider = RecordedHypotheses({summary.key: encode(asdict(alt))})
                    candidates.append(Generator(provider).propose(summary))
        for idea, candidate in candidates:
            self.check()
            require(self.created < self.limits.candidates, "candidate budget exhausted")
            self.created += 1
            self.registry.register(candidate, idea)
            self.registry.begin(candidate.version, gates)
        return ideas, [c for _, c in candidates]

    def compare(self, stage, sessions, candidate):
        comparisons, pairs = [], []
        for session in sessions:
            for label, config in (("normal", NORMAL), ("cost", COST), ("common", COMMON)):
                base = self.run(session, None, config, stage)
                trial = self.run(session, candidate, config, stage)
                comparisons.append([stage, label, sha(encode(base)), sha(encode(trial))])
                pairs.append(pair(stage, label, base, trial, candidate.agent))
        return comparisons, pairs

    def fold(self, index, gates=Gates(), split=Split()):
        train, validation, held = plan(index, self.limits.seed, self.control, split)
        self.registry.partition(str(index), train, validation, held)
        training = [self.run(s) for s in train]
        ideas, versions = self.develop(training, gates)
        ranking, comparisons, training_pairs = [], {}, []
        for version in versions:
            for spec, baseline in zip(train, training):
                trial = self.run(spec, version)
                training_pairs.append(pair("training", "normal", baseline, trial, version.agent))
            refs, results = self.compare("validation", validation, version)
            comparisons[version.version] = (refs, results)
            # Prefer complete, safe validations, then worst-case excess. Never inspect a test here.
            valid = all(p["complete"] and not p["violations"] and None not in
                        (p["candidate_net"], p["baseline_net"]) for p in results)
            worst = min(F(p["candidate_net"]) - F(p["baseline_net"]) for p in results) if valid else None
            ranking.append(dict(version=version.version, valid=valid, worst=worst))
        best = max(ranking, key=lambda r: (r["valid"], r["worst"] or F()))
        chosen = next(v for v in versions if v.version == best["version"])
        for v in versions:
            if v != chosen:
                self.registry.reject(v.version, "Not selected by frozen validation rule")
        refs, validation_pairs = comparisons[chosen.version]
        self.check()
        self.registry.freeze(str(index), chosen.version, held, validation_pairs)
        test_refs, _ = self.compare("test", held, chosen)
        outcome = self.registry.finish(chosen.version, refs + test_refs)
        return dict(fold=index, split=asdict(split), train=[s.key for s in train],
                    validation=[s.key for s in validation], consumed=[s.key for s in held],
                    hypotheses=ideas, training_pairs=training_pairs, ranking=ranking,
                    selection=chosen.version, outcome=outcome)

    def stress(self, version):
        candidate = self.registry.candidate(version)
        cases = {}
        for i, (label, family, settings) in enumerate((
                ("fee", "rising", Conditions(Model(fixed="0.02"))),
                ("liquidity", "illiquid", Conditions(Model(liquidity="0.10"))),
                ("latency", "rising", Conditions(Model(submit_seconds=300), latency=7)),
                ("missing", "missing", NORMAL), ("correction", "corrected", NORMAL),
                ("timeout", "rising", Conditions(fault="timeout")),
                ("failure", "rising", Conditions(fault="failure")),
                ("extreme_gap", "gap", NORMAL), ("spike", "volatile", NORMAL),
                ("stop", "rising", Conditions(fault="stop")),
                ("interruption", "rising", Conditions(fault="interruption")))):
            spec = Episode(20 + i, self.limits.seed + 500 + i, family, i % 4)
            # Separate diagnostic tapes cannot feed back into candidate selection.
            base = self.run(spec, None, settings, "diagnostic")
            trial = self.run(spec, candidate, settings, "diagnostic")
            cases[label] = dict(baseline=sha(encode(base)), candidate=sha(encode(trial)),
                                status=trial["status"], faults=trial["accounts"][candidate.agent]["failures"])
        return cases

    def replay_training(self, spec, candidate):
        """Reproduce a prior training evaluation on fresh storage, without selecting again."""
        self.check()
        original = self.run(spec, candidate)
        require(len(self.log) < self.limits.experiments and
                self.consumed + spec.bars <= self.limits.bars, "experiment budget exhausted")
        replay = evaluate(self.directory / "training-replay.sqlite", spec, candidate, cancel=self.cancel)
        replay["stage"] = "training"
        key = sha(encode(replay))
        require(key == sha(encode(original)), "training replay diverged")
        self.consumed += spec.bars
        checkpoint = dict(result=key, audit=replay["audit"], verified=True)
        self.registry._store(sha(encode(checkpoint)), checkpoint)
        self.log.append(dict(index=len(self.log)+1, phase="training_replay", episode=spec.key,
                             version=candidate.version, result=key, status="verified", bars=self.consumed))
        return checkpoint

    def summary(self):
        return dict(target=self.target.value, limits=asdict(self.limits), candidate_count=self.created,
                    experiments=len(self.log), bars=self.consumed, progress=self.log,
                    versions=self.registry.events("version."), outcomes=self.registry.events("outcome."),
                    approvals=self.registry.events("approved."), activations=self.registry.events("activation."),
                    evaluations=self.results)


def acceptance(directory):
    lab = Lab(directory, Limits(seed=7341), control=True)
    fold = lab.fold(0, Gates(sessions=1, trades=1))
    outcome = fold["outcome"]
    version = fold["selection"]
    require(outcome["state"] == "ELIGIBLE_FOR_REVIEW", "acceptance fixture did not pass")
    registry = lab.registry
    candidate = registry.candidate(version)
    at = "2026-03-07T12:00:00Z"
    registry.approve(lab.operator, version, candidate.key, outcome["report_hash"], at,
                     "Controlled synthetic lifecycle demonstration only")
    new = registry.activate(lab.operator, version, "fixture-new", Episode(6, 901, "control", 0),
                            at, "Exercise explicit selection on a fresh book")
    old = registry.activate(lab.operator, "strategy.1", "fixture-rollback", Episode(7, 902, "control", 1),
                            "2026-03-10T20:00:00Z", "Verify return to the reviewed baseline", rollback=True)
    return dict(label="CONTROLLED SYNTHETIC ACCEPTANCE ONLY", fold=fold, registry=lab.summary(),
                activated=new["audit"], rolled_back=old["audit"])


def example(root, cancel=None):
    lab = Lab(root / "research", cancel=cancel)
    folds = [lab.fold(i) for i in range(2)]
    stress = lab.stress(folds[-1]["selection"])
    replay = lab.replay_training(plan(1, lab.limits.seed)[0][0],
                                 lab.registry.candidate(folds[-1]["selection"]))
    overnight = list(overnight_series([Episode(i, 6800+i, "rising", 0) for i in (34, 35)]))
    excess = [f["outcome"]["report"]["mean_excess"] for f in folds]
    require(not lab.registry.events("activation."), "research cannot activate versions")
    return dict(mode="offline synthetic research", currency="USD", retained="strategy.1",
                folds=folds, mean_fold_excess=sum(map(F, excess))/len(excess) if None not in excess else None,
                positive_folds=sum(F(x) > 0 for x in excess if x is not None),
                stress=stress, replay=replay, overnight_example=overnight,
                hypothesis_replay="verified", registry=lab.summary(), acceptance_fixture=acceptance(root / "fixture"),
                limitations=["small synthetic samples", "independent sessions", "no real-world inference"])


def demonstrate():
    with TemporaryDirectory() as folder:
        result = example(Path(folder))
        print(encode(dict(report=result, sha256=sha(encode(result)))))
