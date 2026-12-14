"""Distinguish observation integrity, window completeness, and decision freshness."""

import hashlib
import json
import unittest
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from mad_trader.market.contracts import Quality
from mad_trader.market.provider import SyntheticProvider
from mad_trader.market.repository import DatasetRepository
from mad_trader.replay import canonical, timestamp


START = timestamp("2026-03-06T14:30:00Z")
END = timestamp("2026-03-06T14:35:01Z")
BAD_AT = timestamp("2026-03-06T14:35:02Z")


class HardeningTests(unittest.TestCase):
    def setUp(self):
        self.repo = DatasetRepository()
        self.provider = SyntheticProvider(self.repo.load(2))

    def test_bad_revision_blocks_fallback_until_superseded(self):
        with TemporaryDirectory() as folder:
            original = (self.repo.directory / "market-1.jsonl").read_bytes()
            header, *rows = original.splitlines()
            good = next(json.loads(r) for r in rows if b'"kind":"bar"' in r
                        and b'14:30:00Z' in r and b'"S1"' in r)
            bad = {**good, "revision": 2, "available_at": "2026-03-06T14:35:02Z",
                   "bar": {**good["bar"], "close": "1000"}}
            restore = {**good, "revision": 3, "available_at": "2026-03-06T14:35:03Z"}
            rows += [json.dumps(r).encode() for r in (bad, restore)]
            body = b"\n".join(rows) + b"\n"
            metadata = {**json.loads(header), "sha256": hashlib.sha256(body).hexdigest()}
            (Path(folder) / "market-1.jsonl").write_bytes(json.dumps(metadata).encode()+b"\n"+body)
            provider = SyntheticProvider(DatasetRepository(Path(folder)).load(1))
            self.assertEqual(canonical(provider.snapshot("S1", START, END, END)),
                             canonical(self.provider.snapshot("S1", START, END, END)))
            denied = provider.snapshot("S1", START, END, BAD_AT)
            self.assertFalse(denied.samples)
            self.assertFalse(denied.complete)
            self.assertIn(Quality.INVALID, {i.state for i in denied.issues})
            self.assertIsNone(provider.mark("S1", BAD_AT).raw)
            self.assertEqual(provider.mark("S1", BAD_AT + timedelta(seconds=1)).raw.origin.revision, 3)

    def test_invalid_listing_revision_also_blocks(self):
        data = self.provider.data
        row = self.provider.mark("S1", END).raw
        bad = replace(row, origin=replace(row.origin, revision=3),
                      bar=replace(row.bar, instrument=replace(row.bar.instrument, symbol="BAD")))
        provider = SyntheticProvider(replace(data, observations=data.observations + (bad,)))
        self.assertIsNone(provider.mark("S1", END).raw)
        self.assertIn(Quality.UNSUPPORTED, {i.state for i in provider.quality(END)})

    def test_window_completeness_does_not_imply_decision_freshness(self):
        later = END + timedelta(minutes=25)
        window = self.provider.snapshot("S1", START, END, later)
        self.assertTrue(window.complete)
        self.assertEqual(self.provider.mark("S1", END).quality, Quality.VALID)
        self.assertEqual(self.provider.mark("S1", later).quality, Quality.STALE)
        self.assertIsNone(self.provider.mark("S1", later).raw)

    def test_gap_in_history_does_not_disqualify_new_valid_mark(self):
        at = timestamp("2026-03-06T14:45:01Z")
        self.assertFalse(self.provider.snapshot("S1", START, at, at).complete)
        self.assertEqual(self.provider.mark("S1", at).quality, Quality.VALID)

    def test_coverage_is_pinned_and_horizon_is_inclusive(self):
        first = SyntheticProvider(self.repo.load(1))
        seal = first.coverage(END).sealed_through
        self.assertEqual(first.coverage(seal), self.provider.coverage(seal))
        self.assertFalse(first.coverage(seal).beyond_seal)
        late = seal + timedelta(microseconds=1)
        self.assertTrue(first.coverage(late).beyond_seal)
        self.assertEqual(first.mark("S1", late).quality, Quality.UNSEALED)
        self.assertEqual(self.provider.coverage(late).release, 2)
        self.assertFalse(self.provider.coverage(late).beyond_seal)

    def test_unfinished_window_is_not_complete(self):
        self.assertFalse(self.provider.snapshot("S1", START, END, START).complete)
        self.assertEqual(self.provider.sealed_through, timestamp("2026-03-11T14:00:00Z"))
