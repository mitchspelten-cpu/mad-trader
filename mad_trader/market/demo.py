"""Fixed synthetic checkpoints for inspecting the market-data engine."""

from ..replay import digest, timestamp
from .provider import SyntheticProvider
from .repository import DatasetRepository


def demonstrate() -> None:
    data = DatasetRepository().load(2)
    provider = SyntheticProvider(data)
    start = timestamp("2026-03-06T14:30:00Z")
    end = timestamp("2026-03-06T15:00:00Z")
    print("Synthetic XNYS | UTC | USD | five-minute bars")
    for manifest in data.manifests:
        print(f"release={manifest.release} source={manifest.source} sha256={manifest.sha256}")
    results = []
    for checkpoint in ("2026-03-06T15:00:00Z", "2026-03-06T15:01:00Z",
                       "2026-03-06T15:02:00Z", "2026-03-09T14:00:00Z",
                       "2026-03-10T14:00:00Z", "2026-03-11T14:00:00Z"):
        cutoff = timestamp(checkpoint)
        print(f"\nAs of {checkpoint} session={provider.calendar.status(cutoff)}")
        for instrument_id in (("S1", "S2") if cutoff == end else ("S1",)):
            snapshot = provider.snapshot(instrument_id, start, end, cutoff)
            results.append(snapshot)
            for sample in snapshot.samples:
                bar = sample.raw.bar
                origin = sample.raw.origin
                print(f"  valid {instrument_id} {bar.instrument.asset.value} {bar.instrument.symbol}"
                      f" {bar.start:%H:%M} rev={origin.revision} available={origin.available_at:%H:%M:%S}"
                      f" raw={bar.close.amount} adjusted={sample.adjusted_close.amount}")
            for action in snapshot.actions:
                print(f"  {action.action_id} {action.kind.value} {action.value}")
            for issue in snapshot.issues:
                print(f"  {issue.state.value} {issue.instrument_id} {issue.at:%H:%M:%S} {issue.detail}")
            print(f"  snapshot_sha256={digest([snapshot])}")
    for issue in provider.quality(end):
        if issue.at < start:
            print(f"Outside query: {issue.state.value} {issue.instrument_id} {issue.at:%H:%M:%S}")
    print(f"snapshots_sha256={digest(results)}")
