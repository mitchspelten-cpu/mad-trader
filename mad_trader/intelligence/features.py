"""A causal, session-local feature snapshot. No provider escapes this module."""

from dataclasses import asdict, dataclass
from datetime import timedelta
from decimal import Decimal as D, ROUND_HALF_EVEN, localcontext

from ..accounting.model import encode, sha
from ..domain import require
from ..market.calendar import NEW_YORK
from ..market.contracts import Quality
from ..replay import digest


VERSION = "features.1"
WINDOW = 20


@dataclass(frozen=True)
class Candle:
    high: D
    low: D
    close: D
    volume: D


@dataclass(frozen=True)
class Evidence:
    instrument: str
    cutoff: str
    raw: str | None
    references: tuple[str, ...]
    features: tuple[tuple[str, str], ...]
    regime: str
    version: str = VERSION

    @property
    def key(self):
        return sha(encode(asdict(self)))


def mean(values):
    return sum(values) / len(values)


def deviation(values):
    center = mean(values)
    return mean([(x - center) ** 2 for x in values]).sqrt()


def ema(values, n, wilder=False):
    if len(values) < n:
        return []
    out = [mean(values[:n])]
    weight = D(1) / n if wilder else D(2) / (n + 1)
    for x in values[n:]:
        out.append(out[-1] + weight * (x - out[-1]))
    return out


def classify(f):
    if not {"atr", "strength", "macd_signal", "volatility", "relative_volume"} <= f.keys():
        return "insufficient"
    if f["volatility"] >= D("0.025") or f["atr"] / f["close"] >= D("0.045"):
        return "high_volatility"
    if f["strength"] >= D("0.008"):
        return "bullish"
    if f["strength"] <= D("-0.008"):
        return "bearish"
    return "low_volatility" if f["volatility"] <= D("0.001") else "range"


def calculate(bars):
    with localcontext() as ctx:
        ctx.prec, ctx.rounding = 34, ROUND_HALF_EVEN
        return _calculate(bars[-WINDOW:])


def _calculate(bars):
    if not bars:
        return {}, "insufficient"
    c = [b.close for b in bars]
    p = c[-1]
    result = dict(close=p)
    moves = [b - a for a, b in zip(c, c[1:])]
    returns = [m / start for start, m in zip(c, moves)]
    if moves:
        result.update(change=moves[-1], **{"return": returns[-1]})
    if len(moves) >= 2:
        result.update(acceleration=moves[-1] - moves[-2], fast_momentum=p - c[-3])
    if len(c) >= 5:
        center = mean(c[-5:])
        sigma = deviation(c[-5:])
        result.update(sma=center, ema=ema(c, 5)[-1], lower=center - 2*sigma, upper=center + 2*sigma)
    if len(c) >= 6:
        prior = bars[-6:-1]
        resistance = max(b.high for b in prior)
        support = min(b.low for b in prior)
        strength = p / c[-6] - 1
        result.update(momentum=p - c[-6], strength=strength, direction=(strength > 0) - (strength < 0),
                      support=support, resistance=resistance, breakout=int(p > resistance),
                      volatility=deviation(returns[-5:]))
        volume = mean([b.volume for b in prior])
        if volume:
            result["relative_volume"] = bars[-1].volume / volume
        gain = ema([max(D(0), x) for x in moves], 5, True)[-1]
        loss = ema([max(D(0), -x) for x in moves], 5, True)[-1]
        if gain + loss:
            result["rsi"] = 100 * gain / (gain + loss)
        tr = [max(b.high - b.low, abs(b.high - prev), abs(b.low - prev))
              for b, prev in zip(bars[1:], c)]
        result["atr"] = ema(tr, 5, True)[-1]
    if len(c) >= 7:
        macd = [a-b for a, b in zip(ema(c, 3)[4:], ema(c, 7))]
        result["macd"] = macd[-1]
        if len(macd) >= 3:
            result["macd_signal"] = ema(macd, 3)[-1]
    regime = classify(result)
    return {k: format(round(D(x), 8), "f") for k, x in result.items()}, regime


def observe(provider, symbol, at):
    mark = provider.mark(symbol, at)
    cutoff = at.isoformat()
    missing = Evidence(symbol, cutoff, None, (), (), "insufficient")
    if (not mark.raw or mark.quality is not Quality.VALID or mark.coverage.beyond_seal
            or mark.coverage.cutoff != at or provider.calendar.status(at) != "open"
            or at - mark.raw.bar.end > timedelta(seconds=60)):
        return missing
    opening = provider.calendar.session(at.astimezone(NEW_YORK).date()).bounds[0]
    end = mark.raw.bar.end
    start = max(opening, end - timedelta(minutes=5 * WINDOW))
    snapshot = provider.snapshot(symbol, start, end, at)
    if not snapshot.complete or not snapshot.samples or snapshot.samples[-1].raw != mark.raw:
        return missing
    candles, refs = [], []
    for item in snapshot.samples:
        raw = item.raw
        require(raw.instrument_id == symbol and raw.bar.start == start and raw.bar.interval_seconds == 300
                and raw.bar.end <= raw.origin.available_at <= at
                and all(a.origin.available_at <= at and a.effective_at <= at for a in item.applied),
                "invalid evidence boundary")
        start = raw.bar.end
        volume = raw.bar.volume
        for action in item.applied:
            volume *= action.value
        candles.append(Candle(item.adjusted_high.amount, item.adjusted_low.amount,
                              item.adjusted_close.amount, volume))
        refs.append(digest([item]))
    values, regime = calculate(candles)
    return Evidence(symbol, cutoff, str(mark.raw.bar.close.amount), tuple(refs),
                    tuple(sorted(values.items())), regime)
