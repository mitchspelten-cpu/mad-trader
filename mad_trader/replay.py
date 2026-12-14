"""Offline v1 bar ingestion, canonical encoding and point-in-time replay."""

import hashlib
import json
import re
from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Iterable, Iterator

from .domain import (
    AssetClass, Bar, Contract, Currency, ExperimentManifest, Instrument, Price, require, utc,
)
from .stop import EmergencyStop


def _encode(value):
    if isinstance(value, Decimal):
        if value.is_zero():
            return "0"
        whole, _, fraction = format(value, "f").partition(".")
        return (whole + "." + fraction.rstrip("0")).rstrip(".")
    if isinstance(value, datetime):
        return utc(value).isoformat(timespec="microseconds").replace("+00:00", "Z")
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {f.name: getattr(value, f.name) for f in fields(value)}
    raise TypeError(f"unsupported value {type(value)}")


def canonical(record: Contract) -> bytes:
    return json.dumps(record, default=_encode, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n"


def digest(records: Iterable[Contract]) -> str:
    result = hashlib.sha256()
    for record in records:
        result.update(canonical(record))
    return result.hexdigest()


def timestamp(value: str) -> datetime:
    require(type(value) is str and
            re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", value),
            "expected UTC timestamp ending in Z")
    return datetime.fromisoformat(value)


def _decimal(value: str) -> Decimal:
    require(type(value) is str and re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,8})?", value),
            "expected unsigned decimal string")
    return Decimal(value)


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


_COLUMNS = set("version symbol asset currency leveraged start interval_seconds available_at "
               "open high low close volume".split())


def read_bars(lines: Iterable[str]) -> Iterator[Bar]:
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line, object_pairs_hook=_unique)
            require(type(row) is dict and row.keys() == _COLUMNS, "missing or unexpected fields")
            currency = Currency(row["currency"])
            instrument = Instrument(row["symbol"], AssetClass(row["asset"]), currency,
                                    row["leveraged"])
            prices = [Price(_decimal(row[k]), currency) for k in ("open", "high", "low", "close")]
            yield Bar(instrument, timestamp(row["start"]), row["interval_seconds"],
                      timestamp(row["available_at"]), *prices, _decimal(row["volume"]),
                      version=row["version"])
        except (ValueError, OverflowError) as error:
            raise ValueError(f"input line {number}: {error}") from error


@dataclass(frozen=True)
class SimulationClock(Contract):
    now: datetime

    def advance(self, instant: datetime) -> "SimulationClock":
        require(utc(instant) >= self.now, "clock cannot move backwards")
        return SimulationClock(instant)

    def observe(self, bar: Bar) -> Bar:
        require(bar.available_at <= self.now, "future information")
        return bar


@dataclass(frozen=True)
class MarketEvent(Contract):
    sequence: int
    observed_at: datetime
    bar: Bar

    def __post_init__(self):
        super().__post_init__()
        require(self.sequence > 0, "invalid sequence")
        require(self.observed_at == self.bar.available_at, "invalid release time")


def visible_bars(bars: Iterable[Bar], as_of: datetime) -> list[Bar]:
    limit = utc(as_of)
    visible = [b for b in bars if b.available_at <= limit]
    return sorted(visible, key=lambda b: (b.available_at, b.start, b.instrument.symbol))


def replay(bars: Iterable[Bar], manifest: ExperimentManifest,
           clock: SimulationClock, *, stop: EmergencyStop | None = None) -> Iterator[MarketEvent]:
    """Validate the entire visible slice before emitting any events."""
    require(clock.now == manifest.start, "clock must start at experiment start")
    visible = visible_bars(bars, manifest.as_of)
    require(digest(visible) == manifest.input_sha256, "input digest mismatch")
    seen = set()
    instruments = {}
    for bar in visible:
        require(bar.start >= manifest.start, "bar predates experiment")
        require(bar.interval_seconds == manifest.interval_seconds, "interval mismatch")
        require(bar.instrument.currency == manifest.starting_capital.currency, "currency mismatch")
        symbol = bar.instrument.symbol
        require(instruments.setdefault(symbol, bar.instrument) == bar.instrument,
                "instrument changed during replay")
        key = (symbol, bar.start)
        require(key not in seen, "duplicate bar")
        seen.add(key)

    for index, bar in enumerate(visible, 1):
        if stop is not None and stop.stopped:
            raise RuntimeError("replay halted by emergency stop")
        clock = clock.advance(bar.available_at)
        yield MarketEvent(index, clock.now, clock.observe(bar))
