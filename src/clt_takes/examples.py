"""Load the hand-labeled posts we use to score the scanner."""

import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


# Like a backed enum in PHP: only these four values are allowed.
class Decision(StrEnum):
    PUBLISH = "publish"  # visible
    FLAG = "flag"  # visible, and a person checks it afterward
    HOLD = "hold"  # hidden until a person checks it
    BLOCK = "block"  # never shown


@dataclass(frozen=True)
class Example:
    id: int
    text: str
    decision: Decision
    reason: str


def load_examples(path: Path) -> list[Example]:
    """Read one JSON object per line and turn each into an Example."""
    examples = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        # Decision("typo") raises ValueError, so a bad label can't slip in.
        row["decision"] = Decision(row["decision"])
        # ** spreads the dictionary into named arguments, like ... in PHP.
        examples.append(Example(**row))
    return examples
