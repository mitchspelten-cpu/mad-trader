"""One simultaneous review round followed by portfolio-local coordination."""

from fractions import Fraction as F

from ..accounting.model import display
from ..domain import require
from .strategy import AGENTS, decide, validate


def review(requests, initial):
    final, transcript = {}, []
    for agent in AGENTS:
        own = initial[agent]
        peers = [initial[k] for k in AGENTS if k != agent]
        volume = dict(requests[agent].evidence.features).get("relative_volume")
        objections = []
        if volume and F(volume) < F("0.6"):
            objections.append("weak_volume")
        if {own.action, *(p.action for p in peers)} >= {"BUY", "REDUCE_ONLY"}:
            objections.append("opposite_actions")
        if any("missing" in p.reasons for p in peers):
            objections.append("missing")
        revised = own
        if own.action == "BUY" and objections and any(p.action != "BUY" for p in peers):
            revised = decide(requests[agent], "ABSTAIN", "conflict")
        final[agent] = revised
        transcript.append(dict(agent=agent, evidence=own.evidence, arguments=own.reasons,
                               peers={p.agent: p.action for p in peers},
                               support=[p.agent for p in peers if p.action == own.action],
                               objections=objections, changed=own != revised, vote=revised.action))
    return final, transcript


def coordinate(req, requests, votes, at):
    require(req.agent == "consensus" and set(votes) == set(AGENTS), "three votes required")
    groups = {action: [a for a in AGENTS if votes[a].action == action]
              for action in ("BUY", "REDUCE_ONLY", "HOLD", "ABSTAIN")}
    majority = next((k for k, v in groups.items() if len(v) >= 2), None)
    poll = dict(groups=groups, majority=majority, minority=[a for a in AGENTS
                if votes[a].action != majority], abstentions=groups["ABSTAIN"])
    for name in AGENTS:
        if requests[name].agent != name or requests[name].experiment != req.experiment or (
                requests[name].evidence != req.evidence):
            return decide(req, "ABSTAIN", "conflict"), poll
        try:
            validate(requests[name], votes[name], at)
        except (ValueError, TypeError):
            return decide(req, "ABSTAIN", "invalid"), poll
    if req.evidence.regime == "insufficient" or any("missing" in v.reasons for v in votes.values()):
        return decide(req, "ABSTAIN", "missing"), poll
    if any("conflict" in v.reasons for v in votes.values()):
        return decide(req, "ABSTAIN", "conflict"), poll
    if majority == "BUY" and F(dict(req.evidence.features)["relative_volume"]) < F("0.6"):
        return decide(req, "ABSTAIN", "weak_volume"), poll
    if groups["BUY"] and groups["REDUCE_ONLY"]:
        return decide(req, "ABSTAIN", "conflict"), poll
    if majority not in ("BUY", "REDUCE_ONLY"):
        if majority == "HOLD" and F(req.account.shares):
            return decide(req, "HOLD", "agreement"), poll
        return decide(req, "ABSTAIN", "no_majority"), poll
    supporters = [votes[a] for a in groups[majority]]
    qty = min(F(v.quantity) for v in supporters)
    fee = min(F(v.fee) for v in supporters)
    limit = (min if majority == "BUY" else max)(F(v.limit) for v in supporters)
    stop = ""
    if majority == "BUY":
        protection = max(F(v.stop) for v in supporters)
        if protection >= limit:
            return decide(req, "ABSTAIN", "protection"), poll
        stop = display(protection, 8)
        qty = min(qty, (F(req.account.available) - fee) / limit)
    else:
        qty = min(qty, F(req.account.shares))
    qty = F(qty * 100 // 1, 100)
    if qty <= 0:
        return decide(req, "ABSTAIN", "ownership" if majority == "REDUCE_ONLY" else "cash"), poll
    row = decide(req, majority, "agreement", min(v.score for v in supporters),
                 display(qty), display(limit, 8), stop, display(fee, 8))
    return validate(req, row, at), poll
