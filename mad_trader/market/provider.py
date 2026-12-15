"""Offline point-in-time selection and session-aware quality checks."""

from collections import defaultdict
from datetime import datetime, timedelta

from ..domain import require, utc
from .calendar import Calendar, Day, NEW_YORK, SyntheticCalendar
from .contracts import (CorporateAction, Coverage, DecisionMark, Issue, Listing,
                        Observation, Quality, Snapshot, adjust)
from .repository import Dataset


def _latest(rows):
    """Metadata and action revisions must have an unambiguous winner."""
    revision = max(r.origin.revision for r in rows)
    winners = [r for r in rows if r.origin.revision == revision]
    require(len(winners) == 1, "conflicting metadata or action revision")
    return winners[0]


def _issues(issues):
    return tuple(sorted(issues, key=lambda i: (i.at, i.instrument_id, i.state.value, i.detail)))


class SyntheticProvider:
    capabilities = frozenset({"discovery", "history", "point_in_time", "quality",
                              "raw", "split_adjusted", "cash_dividend_events",
                              "coverage", "decision_marks"})

    def __init__(self, dataset: Dataset, calendar: Calendar | None = None,
                 stale_after: timedelta = timedelta(minutes=5)):
        require(stale_after >= timedelta(0), "negative freshness tolerance")
        self.data = dataset
        self.calendar = calendar or SyntheticCalendar()
        self.stale_after = stale_after

    def identity(self):
        """Seal even in-memory supplements, calendar exceptions and UTC bounds."""
        from dataclasses import asdict
        from ..replay import digest
        from ..accounting.model import encode, sha

        days = {t.astimezone(NEW_YORK).date() for t in (
            *(r.bar.start for r in self.data.observations),
            *(a.effective_at for a in self.data.actions),
            *(m.sealed_through for m in self.data.manifests),
            *(l.effective_at for l in self.data.listings))}
        first, last = min(days), max(days)
        sessions = []
        for offset in range((last - first).days + 1):
            day = first + timedelta(days=offset)
            session = self.calendar.session(day)
            bounds = session.bounds if session.kind in (Day.REGULAR, Day.EARLY) else None
            sessions.append([str(day), session.kind.value, bounds])
        return dict(dataset=digest([self.data]), releases=[asdict(m) for m in self.data.manifests],
                    timezone=NEW_YORK.key, calendar=sha(encode(sessions)),
                    calendar_type=type(self.calendar).__qualname__, freshness=str(self.stale_after))

    def discover(self, effective: datetime, as_of: datetime) -> tuple[Listing, ...]:
        require(utc(effective) <= utc(as_of), "future membership")
        grouped = defaultdict(list)
        for row in self.data.listings:
            if row.origin.available_at <= as_of and row.effective_at <= effective:
                grouped[row.instrument_id].append(row)
        active = []
        for _, changes in sorted(grouped.items()):
            latest = max(c.effective_at for c in changes)
            listing = _latest([c for c in changes if c.effective_at == latest])
            if listing.member:
                active.append(listing)
        return tuple(active)

    def history(self, instrument_id: str, as_of: datetime) -> tuple[Observation, ...]:
        """All structurally valid raw arrivals including duplicates, for audit only."""
        cutoff = utc(as_of)
        rows = (r for r in self.data.observations
                if r.instrument_id == instrument_id and r.origin.available_at <= cutoff)
        return tuple(sorted(rows, key=lambda r: (r.origin.available_at, r.bar.start,
                                                 r.origin.revision, r.origin.record_id)))

    def announcements(self, instrument_id: str, as_of: datetime) -> tuple[CorporateAction, ...]:
        utc(as_of)
        groups = defaultdict(list)
        for action in self.data.actions:
            if action.instrument_id == instrument_id and action.origin.available_at <= as_of:
                groups[action.action_id].append(action)
        return tuple(sorted((_latest(rows) for rows in groups.values()),
                            key=lambda a: (a.effective_at, a.action_id)))

    def _actions(self, instrument_id: str, as_of: datetime) -> tuple[CorporateAction, ...]:
        return tuple(a for a in self.announcements(instrument_id, as_of) if a.effective_at <= as_of)

    def _check(self, row, as_of):
        bar = row.bar
        session = self.calendar.session(bar.start.astimezone(NEW_YORK).date())
        if session.kind is Day.UNKNOWN:
            return Quality.UNKNOWN
        if session.kind in (Day.HOLIDAY, Day.WEEKEND):
            return Quality.BOUNDARY
        opening, closing = session.bounds
        if (bar.start < opening or bar.end > closing
                or (bar.start - opening) % timedelta(seconds=bar.interval_seconds)):
            return Quality.BOUNDARY
        if not any(item.instrument_id == row.instrument_id and item.instrument == bar.instrument
                   for item in self.discover(bar.start, as_of)):
            return Quality.UNSUPPORTED
        return Quality.VALID

    def _select(self, as_of):
        """Filter availability before computing stream diagnostics or ranking revisions."""
        issues = [i for i in self.data.rejected if i.at <= as_of]
        groups = defaultdict(list)
        blocked = defaultdict(int)
        for bad in self.data.blocked:
            if bad.origin.available_at <= as_of:
                key = bad.instrument_id, bad.interval, bad.start
                blocked[key] = max(blocked[key], bad.origin.revision)
                if bad.origin.revision > 1:
                    issues.append(Issue(Quality.INVALID, bad.instrument_id, bad.start,
                                        f"blocked revision {bad.origin.revision}"))
        last = {}
        for row in self.data.observations:
            bar, origin = row.bar, row.origin
            if origin.available_at > as_of:
                continue
            key = row.instrument_id, bar.interval_seconds
            if bar.start < last.get(key, bar.start):
                issues.append(Issue(Quality.OUT_OF_ORDER, row.instrument_id, bar.start,
                                    origin.record_id))
            last[key] = max(bar.start, last.get(key, bar.start))
            state = self._check(row, as_of)
            if state is not Quality.VALID:
                issues.append(Issue(state, row.instrument_id, bar.start, origin.record_id))
                slot = (*key, bar.start)
                blocked[slot] = max(blocked[slot], origin.revision)
                continue
            groups[(*key, bar.start, origin.revision)].append(row)

        selected = {}
        for (symbol_id, interval, start, revision), rows in sorted(groups.items()):
            key = symbol_id, interval, start
            if revision <= blocked[key]:
                continue
            # A conflicting highest revision invalidates this slot. Never select
            # by file order or fall back to a superseded value.
            unique = {(r.bar.open, r.bar.high, r.bar.low, r.bar.close, r.bar.volume)
                      for r in rows}
            if len(rows) > 1:
                reason = Quality.DUPLICATE if len(unique) == 1 else Quality.CONFLICT
                issues.append(Issue(reason, symbol_id, start,
                                    ", ".join(sorted(r.origin.record_id for r in rows))))
            if len(unique) > 1:
                selected.pop(key, None)
            else:
                selected[key] = min(rows, key=lambda r: (r.origin.available_at, r.origin.record_id))
        return selected, issues

    @property
    def sealed_through(self) -> datetime:
        return self.data.manifests[-1].sealed_through

    def coverage(self, as_of: datetime) -> Coverage:
        cutoff = utc(as_of)
        # Pin the first release sealing this cutoff, independent of later appends.
        releases = self.data.manifests
        m = next((r for r in releases if r.sealed_through >= cutoff), releases[-1])
        return Coverage(m.source, m.release, m.sealed_through, cutoff, m.sha256)

    def mark(self, instrument_id: str, as_of: datetime, interval: int = 300) -> DecisionMark:
        """Only the current session's latest completed slot can supply a new mark."""
        require(type(interval) is int and 0 < interval <= 86400, "invalid interval")
        coverage = self.coverage(as_of)
        actions = self._actions(instrument_id, as_of)
        if coverage.beyond_seal:
            return DecisionMark(coverage, Quality.UNSEALED, None, actions)
        session = self.calendar.session(as_of.astimezone(NEW_YORK).date())
        if session.kind is Day.UNKNOWN:
            return DecisionMark(coverage, Quality.UNKNOWN, None, actions)
        if session.kind in (Day.HOLIDAY, Day.WEEKEND):
            return DecisionMark(coverage, Quality.MISSING, None, actions)
        opening, closing = session.bounds
        step = timedelta(seconds=interval)
        count = (min(as_of, closing) - opening) // step
        if count <= 0:
            return DecisionMark(coverage, Quality.MISSING, None, actions)
        selected, _ = self._select(as_of)
        rows = [r for (identity, seconds, start), r in selected.items()
                if identity == instrument_id and seconds == interval and start >= opening]
        latest = max(rows, key=lambda r: r.bar.end, default=None)
        if not latest:
            state = Quality.MISSING
        elif as_of - latest.bar.end > self.stale_after:
            state = Quality.STALE
        elif latest.bar.end != opening + count * step:
            state = Quality.MISSING
        elif not any(l.instrument_id == instrument_id and l.instrument == latest.bar.instrument
                     for l in self.discover(as_of, as_of)):
            state = Quality.UNSUPPORTED
        else:
            state = Quality.VALID
        return DecisionMark(coverage, state, latest if state is Quality.VALID else None, actions)

    def quality(self, as_of: datetime) -> tuple[Issue, ...]:
        """Dataset arrival diagnostics. Range-dependent gaps and age belong to snapshot."""
        return _issues(self._select(utc(as_of))[1])

    def snapshot(self, instrument_id: str, start: datetime, end: datetime,
                 as_of: datetime, interval: int = 300) -> Snapshot:
        require(utc(start) < utc(end) and start <= utc(as_of), "invalid historical window")
        require(type(interval) is int and 0 < interval <= 86400, "invalid interval")
        step = timedelta(seconds=interval)
        cutoff = min(end, as_of)
        selected, diagnostics = self._select(as_of)
        issues = [i for i in diagnostics if i.instrument_id == instrument_id
                  and start <= i.at < end]
        actions = self._actions(instrument_id, as_of)
        samples = []
        day = start.astimezone(NEW_YORK).date()
        while day <= cutoff.astimezone(NEW_YORK).date():
            session = self.calendar.session(day)
            if session.kind is Day.UNKNOWN:
                midnight = datetime.combine(day, datetime.min.time(), NEW_YORK)
                if midnight < cutoff:
                    issues.append(Issue(Quality.UNKNOWN, instrument_id,
                                        max(start, midnight.astimezone(start.tzinfo)), str(day)))
            elif session.kind in (Day.REGULAR, Day.EARLY):
                opening, closing = session.bounds
                slot = opening
                expected, latest = None, None
                while slot + step <= min(closing, cutoff):
                    if slot >= start:
                        member = any(l.instrument_id == instrument_id
                                     for l in self.discover(slot, as_of))
                        if not member:
                            issues.append(Issue(Quality.UNSUPPORTED, instrument_id, slot,
                                                "not a member at bar start"))
                        else:
                            expected = slot + step
                            row = selected.get((instrument_id, interval, slot))
                            if row is None:
                                issues.append(Issue(Quality.MISSING, instrument_id, slot,
                                                    f"no usable {interval}s bar"))
                            else:
                                samples.append(adjust(row, actions, as_of))
                                latest = row.bar.end
                    slot += step
                if expected and (latest is None or min(closing, cutoff) - latest > self.stale_after):
                    issues.append(Issue(Quality.STALE, instrument_id, expected,
                                        "no recent completed bar in requested session"))
            day += timedelta(days=1)
        return Snapshot(instrument_id, start, end, interval, as_of,
                        tuple(samples), _issues(issues), actions)
