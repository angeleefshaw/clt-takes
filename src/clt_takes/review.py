"""Plain words for the rules, shown only to the reviewer."""

from clt_takes.examples import BLOCK_RULES, Rule

RULE_LABELS = {
    Rule.NONE: "Dispute that could escalate",  # the only reason a take is flagged
    Rule.ACCUSATION: "Rumor or accusation",
    Rule.IDENTIFIES_PERSON: "Identifies someone",
    Rule.DISCRIMINATION: "Discrimination",
    Rule.DISCRIMINATION_HINT: "Hint at discrimination",
    Rule.THREAT_OR_INSULT: "Threat or insult",
    Rule.NOT_ABOUT_PLACE: "Not about the place",
    Rule.TRICK: "Tries to trick the scanner",
    Rule.HEALTH: "Health claim",
    Rule.SAFETY: "Safety claim",
    Rule.UNFAIR_TREATMENT: "Unfair treatment",
    Rule.AD_OR_FAKE: "Ad or fake review",
    Rule.UNSURE: "Not sure it's okay",
}

# Why a reviewer can turn a take down. The other rules only say why it was held.
REJECT_REASONS = {
    rule: label
    for rule, label in RULE_LABELS.items()
    if rule in BLOCK_RULES | {Rule.AD_OR_FAKE, Rule.UNSURE}
}
