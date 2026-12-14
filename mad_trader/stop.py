"""One-way local emergency latch for a single offline run."""

from contextlib import closing
from pathlib import Path
from sqlite3 import Error, connect


class EmergencyStop:
    """A fresh instance is always disarmed. A stopped run cannot be resumed."""

    def __init__(self, path: Path):
        self._path = path.resolve()
        self._armed = False

    def start_new_run(self) -> None:
        # Exclusive creation prevents a restart from overwriting a stopped run.
        self._path.touch(mode=0o600, exist_ok=False)
        with closing(self._connect()) as db, db:
            db.execute("CREATE TABLE latch (stopped INTEGER NOT NULL CHECK(stopped IN (0,1)))")
            db.execute("INSERT INTO latch VALUES (0)")
        self._armed = True

    def _connect(self):
        return connect(self._path.as_uri() + "?mode=rw", uri=True, timeout=0)

    @property
    def stopped(self) -> bool:
        if not self._armed:
            return True
        try:
            with closing(self._connect()) as db:
                if db.execute("SELECT stopped FROM latch").fetchall() == [(0,)]:
                    return False
        except Error:
            pass
        self._armed = False
        return True

    def halt(self) -> None:
        self._armed = False
        # Propagate persistence failures to the operator while staying disarmed.
        with closing(self._connect()) as db, db:
            db.execute("UPDATE latch SET stopped = 1")
