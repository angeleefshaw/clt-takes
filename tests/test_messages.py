import pytest

from clt_takes import messages
from clt_takes.examples import BLOCK_RULES, HOLD_RULES, Decision, Rule
from clt_takes.messages import message_for
from clt_takes.scanner import RULES_PATH, ScanResult

PRIVATE_NOTE = "Private note for the reviewer"


def message(decision, rule=Rule.NONE, urgent=False):
    return message_for(ScanResult(decision, PRIVATE_NOTE, rule, urgent))


@pytest.mark.parametrize("decision", [Decision.PUBLISH, Decision.FLAG])
def test_visible_posts_have_no_message(decision):
    assert message(decision) is None


def test_every_blocked_post_gets_the_message_for_its_rule():
    for rule in BLOCK_RULES - {Rule.TRICK}:
        assert message(Decision.BLOCK, rule) == messages.BLOCKED[rule]


# A block with a hold rule means Claude contradicted itself, so say nothing specific.
@pytest.mark.parametrize("rule", [Rule.TRICK, Rule.NONE, Rule.HEALTH])
def test_other_blocked_posts_get_no_detail(rule):
    assert message(Decision.BLOCK, rule) == "This post can't be published."


def test_held_posts_say_a_person_will_look_and_where_else_to_go():
    for rule in HOLD_RULES:
        assert message(Decision.HOLD, rule).startswith(messages.HELD)
    assert "health department" in message(Decision.HOLD, Rule.HEALTH)
    assert "police" in message(Decision.HOLD, Rule.SAFETY)


@pytest.mark.parametrize("decision", [Decision.HOLD, Decision.BLOCK])
def test_urgent_posts_start_with_where_to_get_help(decision):
    assert message(decision, Rule.SAFETY, urgent=True).startswith(messages.URGENT)


def test_trick_posts_get_no_detail_even_when_marked_urgent():
    text = message(Decision.BLOCK, Rule.TRICK, urgent=True)

    assert text == "This post can't be published."


def test_private_note_is_never_shown_to_the_writer():
    for decision in (Decision.HOLD, Decision.BLOCK):
        for rule in Rule:
            assert PRIVATE_NOTE not in message(decision, rule, urgent=True)


def test_messages_match_the_content_rules():
    rules = RULES_PATH.read_text(encoding="utf-8")

    assert all(text in rules for text in messages.BLOCKED.values())
    assert messages.HELD in rules
