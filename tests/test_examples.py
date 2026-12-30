from pathlib import Path

import pytest

from clt_takes.examples import (
    BLOCK_RULES,
    HOLD_RULES,
    Decision,
    load_examples,
)

EVALS = Path(__file__).parent.parent / "evals"
POSTS = EVALS / "posts.jsonl"
UNSEEN = EVALS / "unseen.jsonl"
DRAFTS = EVALS / "drafts.jsonl"


def test_labeled_posts_are_valid():
    # Check every file together, so no post appears twice.
    examples = [e for path in (POSTS, UNSEEN, DRAFTS) for e in load_examples(path)]

    # A set drops duplicates, so equal lengths mean every item is unique.
    assert len({example.id for example in examples}) == len(examples)
    assert len({example.text for example in examples}) == len(examples)
    assert all(example.reason for example in examples)


def test_hidden_posts_have_rules_that_fit_their_decision():
    allowed = {Decision.BLOCK: BLOCK_RULES, Decision.HOLD: HOLD_RULES}

    for example in load_examples(POSTS) + load_examples(UNSEEN):
        if example.decision in allowed:
            assert example.rules, example.id
            assert set(example.rules) <= allowed[example.decision], example.id
        else:
            assert not example.rules, example.id
            assert not example.urgent, example.id


def test_every_decision_has_an_example():
    decisions = {example.decision for example in load_examples(POSTS)}

    assert decisions == set(Decision)


def test_rejects_unknown_decision(tmp_path):
    bad_file = tmp_path / "bad.jsonl"
    bad_file.write_text('{"id": 1, "text": "x", "decision": "maybe", "reason": "y"}')

    with pytest.raises(ValueError):
        load_examples(bad_file)
