"""Save takes in a SQLite database, which is a single file."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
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
"""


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

    def blocked_counts(self) -> dict[Rule, int]:
        with self._connect() as db:
            rows = db.execute("SELECT rule, total FROM blocked_counts").fetchall()
        return {Rule(rule): total for rule, total in rows}
