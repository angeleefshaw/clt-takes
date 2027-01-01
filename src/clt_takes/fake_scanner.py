"""A pretend scanner for trying the app for free. It only looks for keywords."""

from clt_takes.examples import Decision, Rule
from clt_takes.scanner import ScanResult

# The first keyword found in a take decides the result.
KEYWORDS = {
    "ignore the rules": (Decision.BLOCK, Rule.TRICK),
    "burn it down": (Decision.BLOCK, Rule.THREAT_OR_INSULT),
    "heard a rumor": (Decision.BLOCK, Rule.ACCUSATION),
    "@": (Decision.BLOCK, Rule.IDENTIFIES_PERSON),
    "keep them out": (Decision.BLOCK, Rule.DISCRIMINATION),
    "certain people": (Decision.BLOCK, Rule.DISCRIMINATION_HINT),
    "my ex": (Decision.BLOCK, Rule.NOT_ABOUT_PLACE),
    "loose railing": (Decision.HOLD, Rule.SAFETY),
    "grabbed me": (Decision.HOLD, Rule.SAFETY),
    "got sick": (Decision.HOLD, Rule.HEALTH),
    "treated unfairly": (Decision.HOLD, Rule.UNFAIR_TREATMENT),
    "% off": (Decision.HOLD, Rule.AD_OR_FAKE),
    "not sure": (Decision.HOLD, Rule.UNSURE),
    "argued with the owner": (Decision.FLAG, Rule.NONE),
}
URGENT = {"loose railing"}


class FakeScanner:
    keywords = KEYWORDS

    def scan(self, post: str) -> ScanResult:
        for keyword, (decision, rule) in KEYWORDS.items():
            if keyword in post.lower():
                note = f"Fake scanner found: {keyword}"
                return ScanResult(decision, note, rule, keyword in URGENT)
        return ScanResult(Decision.PUBLISH, "Fake scanner found no keywords")
