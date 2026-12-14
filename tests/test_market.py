"""Offline calendar, point-in-time selection and dataset integrity tests."""

import hashlib
import json
import subprocess
import sys
import unittest
from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from mad_trader.domain import AssetClass
from mad_trader.market.calendar import Day, NEW_YORK, SyntheticCalendar
from mad_trader.market.contracts import ActionType, Quality
from mad_trader.market.provider import SyntheticProvider
from mad_trader.market.repository import DatasetRepository
from mad_trader.replay import canonical, digest, timestamp


START = timestamp("2026-03-06T14:30:00Z")
END = timestamp("2026-03-06T15:00:00Z")
CORRECTED = timestamp("2026-03-06T15:01:00Z")
LATE = timestamp("2026-03-06T15:02:00Z")
TICK = timedelta(microseconds=1)


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.calendar = SyntheticCalendar()

    def test_clock_changes_both_directions(self):
        for day, hour in (("03-06", 14), ("03-09", 13), ("10-30", 13), ("11-02", 14)):
            session = self.calendar.session(date.fromisoformat("2026-" + day))
            opening, closing = session.bounds
            self.assertEqual(opening.hour, hour)
            self.assertEqual(opening.astimezone(NEW_YORK).strftime("%H:%M"), "09:30")
            self.assertEqual(closing.astimezone(NEW_YORK).hour, 16)
            self.assertEqual(self.calendar.status(opening - TICK), "closed")
            self.assertEqual(self.calendar.status(opening), "open")
            self.assertEqual(self.calendar.status(closing), "closed")

    def test_sparse_coverage(self):
        for day, kind in [(26, Day.HOLIDAY), (28, Day.WEEKEND), (29, Day.WEEKEND),
                          (24, Day.UNKNOWN)]:
            session = self.calendar.session(date(2026, 11, day))
            self.assertEqual(session.kind, kind)
            with self.assertRaises(ValueError):
                _ = session.bounds
        self.assertEqual(self.calendar.status(timestamp("2030-01-01T15:00:00Z")), "unknown")
        with self.assertRaises(ValueError):
            self.calendar.status(datetime(2026, 11, 25))

    def test_early_close(self):
        session = self.calendar.session(date(2026, 11, 27))
        self.assertEqual(session.kind, Day.EARLY)
        self.assertEqual(session.bounds[1], timestamp("2026-11-27T18:00:00Z"))
        self.assertEqual(self.calendar.status(session.bounds[1] - TICK), "open")
        self.assertEqual(self.calendar.status(session.bounds[1]), "closed")


class MarketTests(unittest.TestCase):
    def setUp(self):
        self.data = DatasetRepository().load(2)
        self.provider = SyntheticProvider(self.data)

    def stock(self, when):
        return self.provider.snapshot("S1", START, END, when)

    def test_historical_membership_and_late_rename(self):
        def members(effective, cutoff):
            return {l.instrument_id: l.instrument.symbol
                    for l in self.provider.discover(effective, cutoff)}
        change = timestamp("2026-03-09T13:30:00Z")
        received = timestamp("2026-03-09T14:00:00Z")
        removed = timestamp("2026-03-10T13:30:00Z")
        self.assertEqual(members(START - TICK, START), {})
        self.assertEqual(members(change, received - TICK)["S1"], "PINE")
        self.assertEqual(members(change, received)["S1"], "FIR")
        self.assertEqual(members(START, removed), {"S1": "PINE", "S2": "BASK"})
        self.assertEqual(members(removed, removed), {"S1": "FIR"})
        with self.assertRaisesRegex(ValueError, "future membership"):
            members(removed, START)

    def test_invalid_metadata(self):
        listing = self.data.listings[0]
        for field in ({"symbol": ""}, {"leveraged": True}, {"asset": "option"},
                      {"currency": "EUR"}):
            with self.assertRaises(ValueError):
                replace(listing.instrument, **field)
        for field in ({"instrument_id": " "}, {"member": 1}, {"exchange": "UNKNOWN"}):
            with self.assertRaises(ValueError):
                replace(listing, **field)
        with self.assertRaises(ValueError):
            replace(listing.origin, revision=0)

    def test_future_release_does_not_change_prefix(self):
        first = SyntheticProvider(DatasetRepository().load(1))
        for when in (START, END, CORRECTED - TICK):
            self.assertEqual(first.quality(when), self.provider.quality(when))
            self.assertEqual(first.history("S1", when), self.provider.history("S1", when))
            self.assertEqual(canonical(first.snapshot("S1", START, END, when)),
                             canonical(self.stock(when)))
        self.assertEqual(digest([self.stock(END)]),
                         "a4ef8a99fe1930bf58999e0d013b8b7a09aac19e91af9e1e912ac1e2d045da64")

    def test_revision_and_original_immutability(self):
        old = self.stock(CORRECTED - TICK).samples[0].raw
        new = self.stock(CORRECTED).samples[0].raw
        self.assertEqual((old.bar.close.amount, new.bar.close.amount), (100, 104))
        self.assertEqual((old.origin.revision, new.origin.revision), (1, 2))
        self.assertIn(old, self.provider.history("S1", CORRECTED))
        with self.assertRaises(FrozenInstanceError):
            old.bar.close.amount = Decimal(1)
        self.assertEqual(self.stock(END).samples[0].raw, old)

    def test_late_bar_and_incomplete_slot(self):
        self.assertFalse(self.stock(START + timedelta(minutes=4)).samples)
        self.assertFalse(self.stock(START + timedelta(minutes=4)).issues)
        self.assertEqual(len(self.stock(LATE - TICK).samples), 2)
        result = self.stock(LATE)
        self.assertEqual([s.raw.bar.start.minute for s in result.samples], [30, 35, 40])
        self.assertIn(Quality.OUT_OF_ORDER, {i.state for i in result.issues})

    def test_quality_and_quarantine(self):
        issues = self.provider.quality(END)
        states = {i.state for i in issues}
        self.assertTrue({Quality.DUPLICATE, Quality.CONFLICT, Quality.BOUNDARY} <= states)
        self.assertEqual(sum(i.state is Quality.INVALID for i in issues), 2)
        self.assertTrue(any("OHLC" in i.detail for i in issues))
        self.assertTrue(any("timestamp" in i.detail for i in issues))
        self.assertNotIn(Quality.INVALID, {i.state for i in self.provider.quality(END - timedelta(minutes=10))})
        etf = self.provider.snapshot("S2", START, END, END)
        self.assertEqual(len(etf.samples), 1)
        self.assertEqual(etf.samples[0].raw.bar.instrument.asset, AssetClass.ETF)
        self.assertIn(Quality.CONFLICT, {i.state for i in etf.issues})
        self.assertEqual(sum(i.state is Quality.MISSING for i in etf.issues), 5)
        self.assertIn(Quality.STALE, {i.state for i in etf.issues})

    def test_conflicting_latest_revision_never_falls_back(self):
        original = self.stock(CORRECTED).samples[0].raw
        conflicting = replace(original, bar=replace(original.bar, close=original.bar.open),
                              origin=replace(original.origin, record_id="conflict"))
        for order in [(original, conflicting), (conflicting, original)]:
            rows = (self.stock(END).samples[0].raw,) + order
            provider = SyntheticProvider(replace(self.data, observations=rows))
            result = provider.snapshot("S1", START, END, CORRECTED)
            self.assertFalse(result.samples)
            self.assertIn(Quality.CONFLICT, {i.state for i in result.issues})

    def test_calendar_and_interval_validation(self):
        unknown = timestamp("2026-03-13T14:00:00Z")
        result = self.provider.snapshot("S1", unknown, unknown + timedelta(hours=1),
                                        unknown + timedelta(hours=1))
        self.assertEqual([i.state for i in result.issues], [Quality.UNKNOWN])
        for interval in (0, True, 86401):
            with self.assertRaises(ValueError):
                self.provider.snapshot("S1", START, END, END, interval)
        missing = self.provider.snapshot("S1", START, END, END, 600)
        self.assertEqual(sum(i.state is Quality.MISSING for i in missing.issues), 3)
        self.assertFalse(missing.samples)
        inactive = self.provider.snapshot("BAD", START, END, END)
        self.assertEqual({i.state for i in inactive.issues}, {Quality.UNSUPPORTED})

    def test_early_close_bounds_missing_slots(self):
        start = timestamp("2026-11-27T17:55:00Z")
        end = timestamp("2026-11-27T18:30:00Z")
        result = self.provider.snapshot("S1", start, end, end)
        self.assertEqual([i.at for i in result.issues if i.state is Quality.MISSING], [start])

    def test_one_minute_and_misaligned_observation(self):
        source = self.stock(END).samples[0].raw
        one = replace(source, bar=replace(source.bar, interval_seconds=60))
        off_grid = replace(one, bar=replace(one.bar, start=START + timedelta(seconds=1)),
                           origin=replace(one.origin, record_id="off-grid"))
        provider = SyntheticProvider(replace(self.data, observations=(one, off_grid)))
        result = provider.snapshot("S1", START, START + timedelta(minutes=1), END, 60)
        self.assertEqual([s.raw for s in result.samples], [one])
        self.assertEqual([i.state for i in result.issues], [Quality.BOUNDARY])

    def test_stale_threshold_uses_bar_end_and_not_correction_time(self):
        cutoff = START + timedelta(minutes=20)
        before = self.provider.snapshot("S1", START, cutoff, CORRECTED)
        after = self.provider.snapshot("S1", START, cutoff + TICK, CORRECTED)
        self.assertNotIn(Quality.STALE, {i.state for i in before.issues})
        self.assertIn(Quality.STALE, {i.state for i in after.issues})

    def test_actions_effective_and_available(self):
        split = timestamp("2026-03-09T13:30:00Z")
        dividend = timestamp("2026-03-10T13:30:00Z")
        reverse = timestamp("2026-03-11T14:00:00Z")
        self.assertEqual(self.stock(split - TICK).actions, ())
        for when, price in [(split - TICK, 104), (split, 52), (dividend, 52),
                            (reverse - TICK, 52), (reverse, 208)]:
            sample = self.stock(when).samples[0]
            self.assertEqual(sample.adjusted_close.amount, price)
            self.assertEqual(sample.raw.bar.close.amount, 104)
        action = self.stock(dividend).actions[-1]
        self.assertEqual(action.kind, ActionType.DIVIDEND)
        self.assertEqual(action.value, Decimal("0.25"))
        self.assertFalse(self.provider.snapshot("S2", START, END, reverse).actions)


class RepositoryTests(unittest.TestCase):
    def test_backdated_append_with_valid_checksum_is_rejected(self):
        source = DatasetRepository().directory
        with TemporaryDirectory() as temp:
            target = Path(temp)
            first = (source / "market-1.jsonl").read_bytes()
            (target / "market-1.jsonl").write_bytes(first)
            header = json.loads((source / "market-2.jsonl").read_bytes().splitlines()[0])
            body = first.splitlines(keepends=True)[1]
            header["sha256"] = hashlib.sha256(body).hexdigest()
            (target / "market-2.jsonl").write_bytes(json.dumps(header).encode() + b"\n" + body)
            with self.assertRaisesRegex(ValueError, "outside release window"):
                DatasetRepository(target).load(2)

    def test_retrieval_and_tamper_detection(self):
        repo = DatasetRepository()
        self.assertEqual(repo.load(2), repo.load(2))
        with TemporaryDirectory() as temp:
            path = Path(temp) / "market-1.jsonl"
            path.write_bytes((repo.directory / path.name).read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "checksum"):
                DatasetRepository(Path(temp)).load(1)

    def test_release_history_binding(self):
        repo = DatasetRepository()
        with TemporaryDirectory() as temp:
            for n in (1, 2):
                path = Path(temp) / f"market-{n}.jsonl"
                data = (repo.directory / path.name).read_bytes()
                if n == 2:
                    header, body = data.split(b"\n", 1)
                    data = json.dumps({**json.loads(header), "previous": "0"*64}).encode() + b"\n" + body
                path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "chain"):
                DatasetRepository(Path(temp)).load(2)

    def test_cli_twice_without_sockets(self):
        script = """
import sys, runpy
def block(event, args):
    if event.startswith("socket."):
        raise SystemExit(88)
sys.addaudithook(block)
sys.argv = ["mad_trader", "market-data"]
runpy.run_module("mad_trader", run_name="__main__")
"""
        command = [sys.executable, "-B", "-c", script]
        root = Path(__file__).resolve().parents[1]
        output = subprocess.check_output(command, cwd=root)
        self.assertEqual(output, subprocess.check_output(command, cwd=root))
        self.assertIn(b"snapshots_sha256=5500fbb432a03654b3e02f78292c7061897a8d31f76a30848bdc04148b0efe9d", output)
