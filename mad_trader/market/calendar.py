"""Bounded synthetic XNYS calendar. Unlisted dates have unknown coverage."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from enum import Enum
from typing import Protocol
from zoneinfo import ZoneInfo

from ..domain import utc

NEW_YORK = ZoneInfo("America/New_York")


class Day(Enum):
    REGULAR = "regular"
    EARLY = "early_close"
    HOLIDAY = "holiday"
    WEEKEND = "weekend"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Session:
    day: date
    kind: Day

    @property
    def bounds(self) -> tuple[datetime, datetime]:
        if self.kind not in (Day.REGULAR, Day.EARLY):
            raise ValueError(f"{self.day}: {self.kind.value}")
        close = time(13) if self.kind is Day.EARLY else time(16)
        start = datetime.combine(self.day, time(9, 30), NEW_YORK)
        end = datetime.combine(self.day, close, NEW_YORK)
        return start.astimezone(UTC), end.astimezone(UTC)


class Calendar(Protocol):
    def session(self, day: date) -> Session: ...
    def status(self, now: datetime) -> str: ...


# Explicit fixtures on either side of both DST changes, plus a short week.
_REGULAR = frozenset(date.fromisoformat(d) for d in (
    "2026-03-06", "2026-03-09", "2026-03-10", "2026-03-11", "2026-03-12",
    "2026-10-30", "2026-11-02", "2026-11-25",
))


class SyntheticCalendar:
    def session(self, day: date) -> Session:
        if day in _REGULAR:
            kind = Day.REGULAR
        elif day == date(2026, 11, 26):
            kind = Day.HOLIDAY
        elif day == date(2026, 11, 27):
            kind = Day.EARLY
        elif date(2026, 3, 6) <= day <= date(2026, 11, 29) and day.weekday() >= 5:
            kind = Day.WEEKEND
        else:
            kind = Day.UNKNOWN
        return Session(day, kind)

    def status(self, now: datetime) -> str:
        session = self.session(utc(now).astimezone(NEW_YORK).date())
        if session.kind not in (Day.REGULAR, Day.EARLY):
            return session.kind.value
        start, end = session.bounds
        return "open" if start <= now < end else "closed"
