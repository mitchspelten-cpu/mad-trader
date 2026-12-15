"""Offline structured messages only. The coordinator owns all timing and budgets."""

import json
from dataclasses import asdict, dataclass, fields
from typing import Protocol

from ..accounting.model import encode
from ..domain import require
from .strategy import Decision, analyze, validate


@dataclass(frozen=True)
class Reply:
    body: str
    seconds: int = 1


class Provider(Protocol):
    identity: str

    def respond(self, request) -> Reply: ...


class Deterministic:
    identity = "deterministic.1"

    def respond(self, request):
        return Reply(encode(asdict(analyze(request))))


class Recorded:
    identity = "recorded.1"

    def __init__(self, records):
        self._records = dict(records)

    def respond(self, request):
        return self._records[request.key]


def decode(request, reply, at):
    require(type(reply) is Reply and type(reply.body) is str and len(reply.body) <= 4096,
            "bounded response required")
    data = json.loads(reply.body)
    require(type(data) is dict and data.keys() == {f.name for f in fields(Decision)}
            and encode(data) == reply.body, "noncanonical response")
    for key in ("risks", "invalidation", "reasons"):
        require(type(data[key]) is list and all(type(item) is str for item in data[key]), "bad reasons")
        data[key] = tuple(data[key])
    return validate(request, Decision(**data), at)
