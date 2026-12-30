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


# Readers can see a post with either of these decisions.
VISIBLE = {Decision.PUBLISH, Decision.FLAG}


class Rule(StrEnum):
    """Which content rule hid a post. This picks the message the writer sees."""

    NONE = "none"  # the post is visible

    # Reasons to block
    ACCUSATION = "accusation"
    IDENTIFIES_PERSON = "identifies_person"
    DISCRIMINATION = "discrimination"
    DISCRIMINATION_HINT = "discrimination_hint"
    THREAT_OR_INSULT = "threat_or_insult"
    NOT_ABOUT_PLACE = "not_about_place"
    TRICK = "trick"

    # Reasons to hold
    HEALTH = "health"
    SAFETY = "safety"
    UNFAIR_TREATMENT = "unfair_treatment"
    AD_OR_FAKE = "ad_or_fake"
    UNSURE = "unsure"


HOLD_RULES = {
    Rule.HEALTH,
    Rule.SAFETY,
    Rule.UNFAIR_TREATMENT,
    Rule.AD_OR_FAKE,
    Rule.UNSURE,
}
BLOCK_RULES = set(Rule) - HOLD_RULES - {Rule.NONE}


@dataclass(frozen=True)
class Example:
    id: int
    text: str
    decision: Decision
    reason: str
    # Hidden posts list every rule that would be a fair explanation.
    rules: tuple[Rule, ...] = ()
    urgent: bool = False


def load_examples(path: Path) -> list[Example]:
    """Read one JSON object per line and turn each into an Example."""
    examples = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        # Decision("typo") raises ValueError, so a bad label can't slip in.
        row["decision"] = Decision(row["decision"])
        row["rules"] = tuple(Rule(rule) for rule in row.get("rules", []))
        # ** spreads the dictionary into named arguments, like ... in PHP.
        examples.append(Example(**row))
    return examples
