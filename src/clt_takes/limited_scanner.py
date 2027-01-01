"""Use the real scanner in the app without running up a bill."""

import sys
from threading import Lock

import anthropic

from clt_takes.scanner import Scanner, ScanResult, hold_for_person

MAX_CHECKS = 25


def report(line: str) -> None:
    """Print to the terminal running the app. Never pass a take's text here."""
    print(line, file=sys.stderr, flush=True)


class LimitedScanner:
    """Ask Claude about the first `limit` takes, then hold the rest for a person.

    The count starts again each time the app starts.
    """

    def __init__(self, scanner: Scanner, limit: int = MAX_CHECKS):
        self._scanner = scanner
        self._limit = limit
        self._used = 0
        self._lock = Lock()  # two takes can arrive at the same moment

    def scan(self, post: str) -> ScanResult:
        with self._lock:
            if self._used >= self._limit:
                report(f"Limit of {self._limit} Claude checks reached. Take held.")
                return hold_for_person("The limit on Claude checks was reached")
            self._used += 1
            report(f"Claude check {self._used} of {self._limit}")

        try:
            return self._scanner.scan(post)
        except anthropic.APIStatusError as error:
            # Usually a setup problem, such as a wrong key or no credit.
            report(f"Claude rejected the request: {error.message}")
            return hold_for_person("Claude rejected the request. Check the terminal.")
