"""Default trusted offline source for scheduled accounting fixtures."""

from dataclasses import replace
from pathlib import Path

from ..market.contracts import ScheduledDividend
from ..market.provider import SyntheticProvider
from ..market.repository import DatasetRepository
from ..replay import timestamp


def market():
    directory = Path(__file__).parent.parent / "data" / "portfolio"
    data = DatasetRepository(directory).load(1)
    # Supplement the sealed v1 fixture without rewriting it. The operator's
    # payment calendar is independent of the dates in the ledger scenario.
    actions = tuple(ScheduledDividend(**vars(a), payable_at=timestamp("2026-03-10T13:36:00Z"))
                    if a.action_id == "A2" else a for a in data.actions)
    return SyntheticProvider(replace(data, actions=actions))
