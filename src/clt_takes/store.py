"""Save takes in a SQLite database, which is a single file."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from clt_takes.examples import VISIBLE, Decision, Rule
from clt_takes.scanner import ScanResult

TABLES = """
CREATE TABLE IF NOT EXISTS takes (
    id INTEGER PRIMARY KEY,
    spot TEXT NOT NULL,
    text TEXT NOT NULL,
    decision TEXT NOT NULL,
    rule TEXT NOT NULL,
    reason TEXT NOT NULL,
    urgent INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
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

    def visible_takes(self, spot: str) -> list[str]:
        """Return the takes readers can see, newest first."""
        with self._connect() as db:
            rows = db.execute(
                "SELECT text, decision FROM takes WHERE spot = ? ORDER BY id DESC",
                (spot,),
            ).fetchall()
        return [text for text, decision in rows if decision in VISIBLE]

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
        """Delete a take and count why. Return False if it was not waiting."""
        with self._connect() as db:
            deleted = db.execute(
                "DELETE FROM takes WHERE id = ? AND decision IN (?, ?)",
                (take_id, Decision.HOLD, Decision.FLAG),
            )
            if deleted.rowcount == 0:
                return False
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
