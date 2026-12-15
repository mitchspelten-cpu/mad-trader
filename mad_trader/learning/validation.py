"""Frozen, versioned gates for matched runs. All thresholds are illustrative."""

from dataclasses import asdict, dataclass
from fractions import Fraction as F

from ..accounting.model import encode, sha
from ..domain import require


@dataclass(frozen=True)
class Gates:
    sessions: int = 3
    trades: int = 3
    scenarios: int = 2
    drawdown_bps: int = 20
    sensitivity_bps: int = 20
    minimum_test_bps: int = 0
    version: str = "gates.1"

    def __post_init__(self):
        require(self.version == "gates.1" and all(type(v) is int and 0 <= v <= 10000
                for k, v in vars(self).items() if k != "version")
                and min(self.sessions, self.trades) >= 1 and self.scenarios >= 2, "invalid gates")


def pair(stage, label, base, candidate, name):
    require(base["matched"] == candidate["matched"] == sha(encode(base["binding"]))
            and base["binding"] == candidate["binding"] and base["version"] == "strategy.1"
            and candidate["version"] != base["version"], "unmatched test conditions")
    a, b = base["accounts"][name], candidate["accounts"][name]
    complete = all(r["status"] == "complete" and all(
        p["reconciled"] and not p["missing"] and not p["failures"] for p in r["accounts"].values())
        for r in (base, candidate))
    return dict(stage=stage, label=label, session=base["binding"]["episode"]["index"],
                seed=base["binding"]["episode"]["seed"], version=candidate["version"],
                baseline=base["audit"], candidate=candidate["audit"], complete=complete,
                violations=sorted({code for p in candidate["accounts"].values() for code in p["violations"]}),
                baseline_net=a["net"], candidate_net=b["net"], trades=b["trade_count"],
                drawdown=b["max_drawdown"], prior_drawdown=a["max_drawdown"],
                passive=candidate["passive"]["net"], cash=0)


def assess(version, pairs, gates):
    require(all(p["version"] == version and p["stage"] in ("validation", "test")
                for p in pairs), "wrong version or partition")
    reasons, insufficient, deltas, sensitivity = set(), False, [], []
    tests = [p for p in pairs if p["stage"] == "test" and p["label"] == "normal"]
    if len({p["seed"] for p in tests}) < gates.sessions:
        insufficient = True
        reasons.add("SAMPLE")
    if sum(p["trades"] for p in tests) < gates.trades:
        insufficient = True
        reasons.add("TRADES")
    for stage in ("validation", "test"):
        group = [p for p in pairs if p["stage"] == stage]
        if not group:
            reasons.add("MISSING_" + stage.upper())
        for session in {p["session"] for p in group}:
            rows = [p for p in group if p["session"] == session]
            normal = next((p for p in rows if p["label"] == "normal"), None)
            if not normal or "cost" not in {p["label"] for p in rows} or len(
                    {p["label"] for p in rows}) < gates.scenarios:
                reasons.add("ROBUSTNESS")
                continue
            for row in rows:
                if not row["complete"] or row["violations"]:
                    reasons.add("INCOMPLETE_OR_UNSAFE")
                if None in (row["candidate_net"], row["baseline_net"], row["drawdown"],
                            row["prior_drawdown"], normal["candidate_net"], row["passive"]):
                    reasons.add("MISSING_METRIC")
                    continue
                delta = F(row["candidate_net"]) - F(row["baseline_net"])
                if delta <= 0:
                    reasons.add("NO_ROBUST_EXCESS")
                if F(row["drawdown"]) - F(row["prior_drawdown"]) > F(gates.drawdown_bps, 10000):
                    reasons.add("DRAWDOWN")
                if row["label"] == "cost":
                    drag = F(normal["candidate_net"]) - F(row["candidate_net"])
                    sensitivity.append(drag)
                    if drag > F(gates.sensitivity_bps, 10000):
                        reasons.add("COST_SENSITIVITY")
                if stage == "test" and row["label"] == "normal":
                    if F(row["candidate_net"]) < F(gates.minimum_test_bps, 10000):
                        reasons.add("HELD_OUT_RETURN")
                    deltas.append(delta)
    state = "INSUFFICIENT_EVIDENCE" if insufficient else (
        "VALIDATION_FAILED" if reasons else "ELIGIBLE_FOR_REVIEW")
    return dict(version=version, gates=asdict(gates), pairs=pairs, failed=sorted(reasons), state=state,
                sample=len(tests), cost_drag=sensitivity,
                mean_excess=sum(deltas)/len(deltas) if deltas and len(deltas) == len(tests) else None)
