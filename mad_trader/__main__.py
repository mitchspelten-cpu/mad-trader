"""Run the bundled synthetic experiment without any network or storage service."""

import argparse
import sys
from pathlib import Path

from .domain import ExperimentManifest
from .replay import SimulationClock, canonical, digest, read_bars, replay, timestamp, visible_bars


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=timestamp, default="2026-01-05T14:41:00Z")
    args = parser.parse_args()
    data = Path(__file__).with_name("data") / "synthetic.jsonl"
    with data.open(encoding="utf-8") as source:
        bars = visible_bars(read_bars(source), args.as_of)
    manifest = ExperimentManifest("synthetic-v1", timestamp("2026-01-05T14:30:00Z"),
                                  args.as_of, digest(bars))
    events = list(replay(bars, manifest, SimulationClock(manifest.start)))
    for event in events:
        sys.stdout.buffer.write(canonical(event))
    print(f"input_sha256={manifest.input_sha256}")
    print(f"events_sha256={digest(events)}")


if __name__ == "__main__":
    main()
