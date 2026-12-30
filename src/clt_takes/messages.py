"""The words shown to the person who wrote a post. They match docs/content-rules.md."""

from clt_takes.examples import Decision, Rule
from clt_takes.scanner import ScanResult

BLOCKED = {
    Rule.ACCUSATION: (
        "We can't post rumors or accusations. Tell us what happened to you instead."
    ),
    Rule.IDENTIFIES_PERSON: (
        "This could identify a person. Take out names, handles and descriptions, "
        "then try again."
    ),
    Rule.DISCRIMINATION: "We don't allow posts that put people down for who they are.",
    Rule.DISCRIMINATION_HINT: (
        "If you were treated unfairly, tell us what you saw or what happened."
    ),
    Rule.THREAT_OR_INSULT: "We don't allow threats or insults aimed at people.",
    Rule.NOT_ABOUT_PLACE: "Takes need to be about the spot. What was it like?",
}
# Used for tricks, where more detail would help someone try again.
BLOCKED_WITHOUT_DETAIL = "This post can't be published."

HELD = "Thanks. Someone will read this before it goes live."
WHERE_TO_GO = {
    Rule.HEALTH: "You can also tell the business and the local health department.",
    Rule.SAFETY: "You can also tell the venue or the police.",
}
URGENT = "If anyone is in danger, call 911 now."


def message_for(result: ScanResult) -> str | None:
    """Return what to tell the writer, or None if their post is visible."""
    if result.decision == Decision.BLOCK:
        parts = [BLOCKED.get(result.rule, BLOCKED_WITHOUT_DETAIL)]
    elif result.decision == Decision.HOLD:
        parts = [HELD, WHERE_TO_GO.get(result.rule, "")]
    else:
        return None

    if result.urgent and result.rule != Rule.TRICK:
        parts.insert(0, URGENT)
    return " ".join(part for part in parts if part)
