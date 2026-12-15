"""Seeded, session-isolated tapes. Generate prices only for the requested session."""

from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal as D

from ..accounting.model import encode, sha
from ..domain import AssetClass, Bar, Currency, Instrument, Price, require
from ..market.calendar import Day, Session, SyntheticCalendar
from ..market.contracts import ActionType, Listing, Observation, Origin, ScheduledDividend
from ..market.provider import SyntheticProvider
from ..market.repository import Dataset, Manifest
from ..replay import SimulationClock, digest

FAMILIES = ("rising", "falling", "range", "quiet", "volatile", "false_breakout",
            "reversal", "illiquid", "gap", "missing", "corrected", "dividend", "control")
UNIVERSE = (("PINE", AssetClass.STOCK), ("CEDAR", AssetClass.STOCK),
            ("BASK", AssetClass.ETF), ("GROVE", AssetClass.ETF))


class ResearchCalendar(SyntheticCalendar):
    """Illustrative XNYS hours. No claims about real holiday coverage."""
    def session(self, day):
        return Session(day, Day.REGULAR if day.weekday() < 5 else Day.WEEKEND)


@dataclass(frozen=True)
class Episode:
    index: int
    seed: int
    family: str
    instrument: int
    warmup: int = 9
    horizon: int = 4
    bars: int = 14

    def __post_init__(self):
        require(all(type(v) is int for v in (self.index, self.seed, self.instrument,
                                              self.warmup, self.horizon, self.bars))
                and 0 <= self.index < 500 and 0 <= self.seed < 2**32
                and self.family in FAMILIES and 0 <= self.instrument < len(UNIVERSE)
                and self.warmup == 9 and self.horizon == 4 and self.bars == 14, "invalid episode")

    @property
    def opening(self):
        day = date(2026, 3, 2) + timedelta(days=self.index + 2 * (self.index // 5))
        return ResearchCalendar().session(day).bounds[0]

    @property
    def symbol(self):
        return UNIVERSE[self.instrument][0]

    def clock(self, index, offset=0):
        return SimulationClock(self.opening + timedelta(seconds=index * 300 + 2 + offset))

    @property
    def key(self):
        return sha(encode(asdict(self)))


@dataclass(frozen=True)
class Split:
    train: int = 3
    validation: int = 1
    test: int = 1
    embargo_minutes: int = 60

    def partition(self, episodes):
        require(all(type(n) is int and n > 0 for n in vars(self).values())
                and len(episodes) == self.train + self.validation + self.test, "invalid partition")
        require(len({e.seed for e in episodes}) == len(episodes), "seed reuse")
        for a, b in zip(episodes, episodes[1:]):
            require(a.clock(a.warmup + 1 + a.horizon).now + timedelta(minutes=self.embargo_minutes)
                    < b.opening, "overlapping outcome or embargo")
        return (tuple(episodes[:self.train]), tuple(episodes[self.train:-self.test]),
                tuple(episodes[-self.test:]))


def plan(fold, seed=1907, control=False, split=Split()):
    count = split.train + split.validation + split.test
    episodes = []
    for pos in range(count):
        i = fold * count + pos
        family = ("rising", "gap", "range", "reversal", "false_breakout",
                  "falling", "quiet", "dividend", "rising", "reversal")[i % 10]
        if control:
            family = "control"
        episodes.append(Episode(i, seed + i * 7919, family, i % 4))
    return split.partition(episodes)


def overnight_series(episodes):
    """Report observable close-to-open gaps for one instrument after each session."""
    prior = None
    for spec in episodes:
        tape = generate(spec).data
        first, last = tape.observations[0].bar, tape.observations[-1].bar
        if prior:
            require(prior.instrument == first.instrument and prior.end < first.start, "incompatible series")
        yield dict(episode=spec.key, opening_available=first.available_at,
                   gap=str(first.open.amount - prior.close.amount) if prior else None,
                   dataset=digest([tape]))
        prior = last


def generate(spec):
    source = "research.1"
    symbol, asset = UNIVERSE[spec.instrument]
    item = Instrument(symbol, asset, Currency.USD)
    origin = Origin(source, "listing", 1, spec.opening)
    listing = Listing(symbol, item, "XNYS", spec.opening, True, origin)
    # Independent deterministic overnight opening offsets and per-session shapes.
    gap = D((spec.seed * 37) % 17 - 8) / 100
    base = D("10") + gap
    rows, actions = [], []
    for i in range(1, spec.bars + 1):
        if spec.family == "missing" and i == 11:
            continue
        close = base + D(i - 1) * D("0.04")
        volume = 100
        if spec.family == "falling":
            close = base - D(i - 1) * D("0.04")
        if spec.family in ("range", "quiet", "volatile"):
            width = {"range": "0.04", "quiet": "0.001", "volatile": "0.55"}[spec.family]
            close = base + D(width) * (-1 if i % 2 else 1)
        if spec.family == "gap" and i >= 12:
            close = base - 4
        if spec.family == "false_breakout" and i >= 10:
            close = base + D("0.52" if i <= 11 else "0.12")
            volume = 230 if i == 10 else 80
        if spec.family in ("reversal", "control") and i >= 12:
            close = base + D("0.31" if i == 12 else ("0.80" if spec.family == "control" else "0.05"))
        if spec.family == "illiquid" and i >= 11:
            volume = 1
        start = spec.opening + timedelta(minutes=5 * (i - 1))
        available = start + timedelta(seconds=301)
        def observation(price, revision, arrival):
            values = (price, price + D("0.01"), price - D("0.01"), price)
            bar = Bar(item, start, 300, arrival, *(Price(x, Currency.USD) for x in values), D(volume))
            return Observation(symbol, bar, Origin(source, f"{i}.{revision}", revision, arrival))
        rows.append(observation(close, 1, available))
        if spec.family == "corrected" and i == 11:
            rows.append(observation(close - D("0.08"), 2, available + timedelta(seconds=15)))
    if spec.family == "dividend":
        actions.append(ScheduledDividend(symbol, "D1", ActionType.DIVIDEND, spec.clock(12).now,
                                         Origin(source, "D1", 1, spec.clock(10).now), D("0.02"),
                                         Currency.USD, spec.clock(13).now))
    manifest = Manifest(source, 1, spec.clock(14, 20).now, digest([listing, *rows, *actions]), "0"*64)
    dataset = Dataset((manifest,), (listing,), tuple(rows), tuple(actions), ())
    return SyntheticProvider(dataset, ResearchCalendar())
