"""Read immutable, checksummed JSON Lines releases from local storage."""

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..domain import AssetClass, Contract, Currency, Instrument, require
from ..replay import _decimal, _unique, read_bars, timestamp
from .contracts import ActionType, CorporateAction, Issue, Listing, Observation, Origin, Quality


@dataclass(frozen=True)
class Manifest(Contract):
    source: str
    release: int
    sealed_through: datetime
    sha256: str
    previous: str

    def __post_init__(self):
        super().__post_init__()
        require(self.release > 0, "invalid release")
        for checksum in (self.sha256, self.previous):
            require(bool(re.fullmatch("[0-9a-f]{64}", checksum)), "invalid checksum")


@dataclass(frozen=True)
class RejectedSlot:
    instrument_id: str
    start: datetime
    interval: int
    origin: Origin


@dataclass(frozen=True)
class Dataset:
    manifests: tuple[Manifest, ...]
    listings: tuple[Listing, ...]
    observations: tuple[Observation, ...]
    actions: tuple[CorporateAction, ...]
    rejected: tuple[Issue, ...]
    blocked: tuple[RejectedSlot, ...] = ()


def _listing(row: dict, origin: Origin) -> Listing:
    instrument = Instrument(row["symbol"], AssetClass(row["asset"]), Currency(row["currency"]),
                            row["leveraged"])
    return Listing(row["id"], instrument, row["exchange"], timestamp(row["effective_at"]),
                   row["member"], origin)


def _action(row: dict, origin: Origin) -> CorporateAction:
    return CorporateAction(row["id"], row["action_id"], ActionType(row["action"]),
                           timestamp(row["effective_at"]), origin, _decimal(row["value"]),
                           Currency(row["currency"]))


def _observation(row: dict, origin: Origin) -> Observation:
    require(type(row["bar"]) is dict, "bar must be an object")
    payload = dict(row["bar"])
    require("available_at" not in payload, "ambiguous availability")
    payload["available_at"] = row["available_at"]
    bar = next(read_bars([json.dumps(payload)]))
    return Observation(row["id"], bar, origin)


class DatasetRepository:
    """A release includes its entire verified prefix. No mutable latest alias."""

    def __init__(self, directory: Path = Path(__file__).parent.parent / "data"):
        self.directory = directory

    def load(self, release: int) -> Dataset:
        require(type(release) is int and release >= 1, "invalid release")
        manifests, listings, observations, actions, rejected = [], [], [], [], []
        blocked = []
        previous = "0" * 64
        for number in range(1, release + 1):
            path = self.directory / f"market-{number}.jsonl"
            with path.open("rb") as stream:
                header, body = stream.readline(), stream.read()
            fields = json.loads(header, object_pairs_hook=_unique)
            require(type(fields) is dict and fields.keys() == {
                "version", "source", "release", "sha256", "previous", "sealed_through"
            }, "invalid manifest fields")
            fields["sealed_through"] = timestamp(fields["sealed_through"])
            manifest = Manifest(**fields)
            require(manifest.release == number and manifest.previous == previous,
                    "release chain mismatch")
            require(not manifests or manifest.source == manifests[0].source, "source changed")
            lower = manifests[-1].sealed_through if manifests else None
            require(lower is None or manifest.sealed_through > lower, "non-increasing release time")
            require(hashlib.sha256(body).hexdigest() == manifest.sha256, "content checksum mismatch")
            previous = hashlib.sha256(header + body).hexdigest()
            manifests.append(manifest)
            for index, line in enumerate(body.splitlines(), 2):
                row = json.loads(line, object_pairs_hook=_unique)
                # Unknown availability cannot safely enter any historical report.
                require(type(row) is dict and {"id", "kind", "revision", "available_at"} <= row.keys(),
                        f"incomplete record at {number}/{index}")
                origin = Origin(manifest.source, f"{number}/{index}", row["revision"],
                                timestamp(row["available_at"]))
                require(origin.available_at <= manifest.sealed_through and
                        (lower is None or origin.available_at > lower),
                        f"availability outside release window at {origin.record_id}")
                if row["kind"] == "listing":
                    listings.append(_listing(row, origin))
                elif row["kind"] == "action":
                    actions.append(_action(row, origin))
                elif row["kind"] == "bar":
                    try:
                        observations.append(_observation(row, origin))
                    except (KeyError, ValueError, TypeError) as error:
                        rejected.append(Issue(Quality.INVALID, row["id"], origin.available_at,
                                              f"{origin.record_id}: {error}"))
                        # Even a malformed price payload can supersede an older slot.
                        try:
                            start = timestamp(row["bar"]["start"])
                            interval = row["bar"]["interval_seconds"]
                        except (KeyError, TypeError, ValueError):
                            continue
                        if type(interval) is int and interval > 0:
                            blocked.append(RejectedSlot(row["id"], start, interval, origin))
                else:
                    raise ValueError(f"unknown record type at {origin.record_id}")
        return Dataset(tuple(manifests), tuple(listings), tuple(observations),
                       tuple(actions), tuple(rejected), tuple(blocked))
