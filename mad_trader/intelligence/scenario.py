"""Fixed intraday research tapes, one synthetic XNYS stock, five-minute bars."""

from datetime import timedelta
from decimal import Decimal as D

from ..accounting.demo import OPEN
from ..domain import AssetClass, Bar, Currency, Instrument, Price
from ..market.contracts import Listing, Observation, Origin
from ..market.provider import SyntheticProvider
from ..market.repository import Dataset, Manifest
from ..replay import SimulationClock, digest


def clock(index, offset=0):
    return SimulationClock(OPEN + timedelta(seconds=index * 300 + 2 + offset))


def tape(name="matched"):
    source = "synthetic-agents"
    stock = Instrument("PINE", AssetClass.STOCK, Currency.USD)
    listing = Listing("S1", stock, "XNYS", OPEN, True, Origin(source, "listing", 1, OPEN))
    output = []
    for i in range(1, 33):
        if i == 28 and name in ("matched", "missing"):
            continue
        price = D("9.50") + i * D("0.04")
        volume = 100
        if name == "falling":
            price = 12 - i * D("0.04")
        if name == "range":
            price = D("10.03") if i % 2 else D("9.97")
        if name == "quiet":
            price = D("10.001") if i % 2 else D("9.999")
        if name == "matched":
            if i == 14:
                price, volume = D("10.23"), 240
            if i == 15:
                price = D("10.25")
            if i in (16, 17):
                price = D("9.45")
            if i == 24:
                price, volume = D("10.62"), 10
            if i == 26:
                price, volume = D("10.70"), 210
            if i == 27:
                price = D("9.10")
        start = OPEN + timedelta(minutes=(i - 1) * 5)
        available = start + timedelta(seconds=301)
        prices = (price, price + D("0.01"), price - D("0.01"), price)
        bar = Bar(stock, start, 300, available, *(Price(x, Currency.USD) for x in prices), D(volume))
        output.append(Observation("S1", bar, Origin(source, str(i), 1, available)))
    manifest = Manifest(source, 1, clock(32, 10).now, digest([listing, *output]), "0" * 64)
    return SyntheticProvider(Dataset((manifest,), (listing,), tuple(output), (), ()))
