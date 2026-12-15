"""Scripted matched synthetic tape. Each tick is a five-minute completed-bar report."""

from datetime import timedelta
from decimal import Decimal

from ..accounting.demo import OPEN
from ..domain import AssetClass, Bar, Currency, Instrument, Price
from ..market.contracts import Listing, Observation, Origin
from ..market.provider import SyntheticProvider
from ..market.repository import Dataset, Manifest
from ..replay import SimulationClock, digest


def clock(index):
    return SimulationClock(OPEN + timedelta(seconds=index * 300 + 2))


def market():
    source = "synthetic-execution"
    listings, observations = [], []
    for symbol, name, asset in (("S1", "PINE", AssetClass.STOCK), ("S2", "BASK", AssetClass.ETF)):
        instrument = Instrument(name, asset, Currency.USD)
        listings.append(Listing(symbol, instrument, "XNYS", OPEN, True, Origin(source, symbol, 1, OPEN)))
        for index in range(1, 11):
            if index == 9:
                continue
            start = OPEN + timedelta(minutes=5 * (index - 1))
            arrival = start + timedelta(seconds=301)
            price = 10 if symbol == "S1" else 8
            if index == 4 and symbol == "S1":
                price = 11
            gap = symbol == "S2" and index == 6
            prices = (5, 7, 5, 6) if gap else (price,) * 4
            volume = "2.5" if symbol == "S1" and index in (2, 3) else "10"
            bar = Bar(instrument, start, 300, arrival,
                      *(Price(Decimal(p), Currency.USD) for p in prices), Decimal(volume))
            observations.append(Observation(symbol, bar, Origin(source, f"{symbol}.{index}", 1, arrival)))
    manifest = Manifest(source, 1, clock(10).now, digest(listings + observations), "0" * 64)
    return SyntheticProvider(Dataset((manifest,), tuple(listings), tuple(observations), (), ()))


# ID, instrument, side, quantity, limit, fee allowance, stop.
SCRIPT = {
    1: [("oversize", "S1", "buy", "20", "10.1", "0.01", "9.5"),
        ("stock", "S1", "buy", "0.5", "10.1", "0.01", "9.5")],
    3: [("profit", "S1", "reduce_only", "0.5", "10.8", "0.01", "")],
    4: [("fund", "S2", "buy", "0.5", "8.1", "0.01", "7.5")],
    5: [("low_bid", "S1", "buy", "0.5", "9.9", "0.01", "9.4")],
    8: [("tiny", "S1", "buy", "0.05", "10.1", "0", "9.5"),
        ("last", "S1", "buy", "0.5", "10.1", "0.01", "9.5")],
    9: [("missing", "S1", "buy", "0.5", "10.1", "0.01", "9.5")],
}
