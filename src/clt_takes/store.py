"""Save takes in a SQLite database, which is a single file."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from clt_takes.examples import VISIBLE, Decision, Rule
from clt_takes.scanner import ScanResult

# AUTOINCREMENT stops SQLite from giving a deleted take's id to a new take. Otherwise
# an old tab could approve or vote on a take its user never saw.
TABLES = """
CREATE TABLE IF NOT EXISTS takes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spot TEXT NOT NULL,
    text TEXT NOT NULL,
    decision TEXT NOT NULL,
    rule TEXT NOT NULL,
    reason TEXT NOT NULL,
    urgent INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS votes (
    take_id INTEGER NOT NULL,
    voter TEXT NOT NULL,
    vote TEXT NOT NULL,
    PRIMARY KEY (take_id, voter)
);
CREATE TABLE IF NOT EXISTS blocked_counts (
    rule TEXT PRIMARY KEY,
    total INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS rejected_counts (
    rule TEXT PRIMARY KEY,
    total INTEGER NOT NULL
);
"""


class Vote(StrEnum):
    HOT = "hot"  # agree
    COLD = "cold"  # disagree


@dataclass(frozen=True)
class LiveTake:
    """A take readers can see, with its votes."""

    id: int
    text: str
    hot: int
    cold: int
    my_vote: Vote | None


@dataclass(frozen=True)
class Heat:
    """The votes on all of a spot's live takes."""

    hot: int
    total: int

    @property
    def percent(self) -> int:
        return round(100 * self.hot / self.total)


@dataclass(frozen=True)
class WaitingTake:
    """A held or flagged take that a person still has to check."""

    id: int
    spot: str
    text: str
    decision: Decision
    rule: Rule
    reason: str
    urgent: bool
    created_at: str


class Store:
    def __init__(self, path: Path):
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(TABLES)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self._path)
        try:
            # Overwrite deleted text. Otherwise it can linger inside the file.
            db.execute("PRAGMA secure_delete = ON")
            with db:  # saves the changes, or undoes them if something fails
                yield db
        finally:
            db.close()

    def save(self, spot: str, text: str, result: ScanResult) -> None:
        """Save a take. For a blocked take, only count the rule and drop the text."""
        with self._connect() as db:
            if result.decision == Decision.BLOCK:
                db.execute(
                    "INSERT INTO blocked_counts (rule, total) VALUES (?, 1) "
                    "ON CONFLICT (rule) DO UPDATE SET total = total + 1",
                    (result.rule,),
                )
                return
            # The ? marks keep the take as data, like PDO placeholders in PHP.
            db.execute(
                "INSERT INTO takes (spot, text, decision, rule, reason, urgent) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    spot,
                    text,
                    result.decision,
                    result.rule,
                    result.reason,
                    result.urgent,
                ),
            )

    def visible_takes(self, spot: str, voter: str | None = None) -> list[LiveTake]:
        """Return the takes readers can see, newest first."""
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, text, decision, "
                "COUNT(CASE vote WHEN 'hot' THEN 1 END), "
                "COUNT(CASE vote WHEN 'cold' THEN 1 END), "
                "MAX(CASE voter WHEN ? THEN vote END) "
                "FROM takes LEFT JOIN votes ON take_id = id "
                "WHERE spot = ? GROUP BY id ORDER BY id DESC",
                (voter, spot),
            ).fetchall()
        return [
            LiveTake(id, text, hot, cold, Vote(mine) if mine else None)
            for id, text, decision, hot, cold, mine in rows
            if decision in VISIBLE
        ]

    def vote(self, take_id: int, voter: str, vote: Vote | None) -> str | None:
        """Set or remove one vote. Return the take's spot, or None if it isn't live."""
        with self._connect() as db:
            # Take the write lock first, so the take can't be deleted halfway through.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT spot, decision FROM takes WHERE id = ?", (take_id,)
            ).fetchone()
            if row is None or row[1] not in VISIBLE:
                return None
            if vote is None:
                db.execute(
                    "DELETE FROM votes WHERE take_id = ? AND voter = ?",
                    (take_id, voter),
                )
            else:
                db.execute(
                    "INSERT INTO votes (take_id, voter, vote) VALUES (?, ?, ?) "
                    "ON CONFLICT (take_id, voter) DO UPDATE SET vote = excluded.vote",
                    (take_id, voter, vote),
                )
            return row[0]

    def heat(self) -> dict[str, Heat]:
        """Return the votes for each spot that has any."""
        with self._connect() as db:
            # Only live takes can have votes, so hidden ones never count here.
            rows = db.execute(
                "SELECT spot, COUNT(CASE vote WHEN 'hot' THEN 1 END), COUNT(*) "
                "FROM votes JOIN takes ON take_id = id GROUP BY spot"
            ).fetchall()
        return {spot: Heat(hot, total) for spot, hot, total in rows}

    def waiting_takes(self) -> list[WaitingTake]:
        """Return takes to check: urgent first, then held, then flagged."""
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, spot, text, decision, rule, reason, urgent, created_at "
                "FROM takes WHERE decision IN (?, ?) "
                "ORDER BY urgent DESC, decision = ? DESC, id",
                (Decision.HOLD, Decision.FLAG, Decision.HOLD),
            ).fetchall()
        return [
            WaitingTake(
                id, spot, text, Decision(decision), Rule(rule), reason, bool(urgent), at
            )
            for id, spot, text, decision, rule, reason, urgent, at in rows
        ]

    def approve(self, take_id: int) -> bool:
        """Make a take live. Return False if it was not waiting for a check."""
        with self._connect() as db:
            changed = db.execute(
                "UPDATE takes SET decision = ? WHERE id = ? AND decision IN (?, ?)",
                (Decision.PUBLISH, take_id, Decision.HOLD, Decision.FLAG),
            )
            return changed.rowcount == 1

    def reject(self, take_id: int, rule: Rule) -> bool:
        """Delete a take and its votes, and count why. False if it was not waiting."""
        with self._connect() as db:
            deleted = db.execute(
                "DELETE FROM takes WHERE id = ? AND decision IN (?, ?)",
                (take_id, Decision.HOLD, Decision.FLAG),
            )
            if deleted.rowcount == 0:
                return False
            db.execute("DELETE FROM votes WHERE take_id = ?", (take_id,))
            db.execute(
                "INSERT INTO rejected_counts (rule, total) VALUES (?, 1) "
                "ON CONFLICT (rule) DO UPDATE SET total = total + 1",
                (rule,),
            )
            return True

    def rejected_counts(self) -> dict[Rule, int]:
        with self._connect() as db:
            rows = db.execute("SELECT rule, total FROM rejected_counts").fetchall()
        return {Rule(rule): total for rule, total in rows}

    def blocked_counts(self) -> dict[Rule, int]:
        with self._connect() as db:
            rows = db.execute("SELECT rule, total FROM blocked_counts").fetchall()
        return {Rule(rule): total for rule, total in rows}
