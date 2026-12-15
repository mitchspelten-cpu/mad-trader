"""Run the bundled synthetic experiment without any network or storage service."""

import argparse
import sys
from pathlib import Path

from .domain import ExperimentManifest
from .replay import SimulationClock, canonical, digest, read_bars, replay, timestamp, visible_bars


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("demo", nargs="?", choices=["market-data", "portfolio", "risk", "simulate", "agents", "learn"])
    parser.add_argument("--as-of", type=timestamp)
    args = parser.parse_args()
    if args.demo and args.as_of is not None:
        parser.error("named demos use fixed historical checkpoints")
    if args.demo == "learn":
        from .learning.lab import demonstrate
        demonstrate()
        return
    if args.demo == "agents":
        from .intelligence.runner import demonstrate
        demonstrate()
        return
    if args.demo == "simulate":
        from .execution.runner import demonstrate
        demonstrate()
        return
    if args.demo == "risk":
        from .risk.demo import demonstrate
        demonstrate()
        return
    if args.demo == "portfolio":
        from .accounting.demo import demonstrate
        demonstrate()
        return
    if args.demo == "market-data":
        from .market.demo import demonstrate
        demonstrate()
        return
    cutoff = args.as_of or timestamp("2026-01-05T14:41:00Z")
    data = Path(__file__).with_name("data") / "synthetic.jsonl"
    with data.open(encoding="utf-8") as source:
        bars = visible_bars(read_bars(source), cutoff)
    manifest = ExperimentManifest("synthetic-v1", timestamp("2026-01-05T14:30:00Z"),
                                  cutoff, digest(bars))
    events = list(replay(bars, manifest, SimulationClock(manifest.start)))
    for event in events:
        sys.stdout.buffer.write(canonical(event))
    print(f"input_sha256={manifest.input_sha256}")
    print(f"events_sha256={digest(events)}")


if __name__ == "__main__":
    main()
