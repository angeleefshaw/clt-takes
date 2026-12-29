from pathlib import Path

import pytest

from clt_takes.examples import Decision, load_examples

EVALS = Path(__file__).parent.parent / "evals"
POSTS = EVALS / "posts.jsonl"
DRAFTS = EVALS / "drafts.jsonl"


def test_labeled_posts_are_valid():
    # Check both files together, so a draft can't repeat a checked post.
    examples = load_examples(POSTS) + load_examples(DRAFTS)

    # A set drops duplicates, so equal lengths mean every item is unique.
    assert len({example.id for example in examples}) == len(examples)
    assert len({example.text for example in examples}) == len(examples)
    assert all(example.reason for example in examples)


def test_every_decision_has_an_example():
    decisions = {example.decision for example in load_examples(POSTS)}

    assert decisions == set(Decision)


def test_rejects_unknown_decision(tmp_path):
    bad_file = tmp_path / "bad.jsonl"
    bad_file.write_text('{"id": 1, "text": "x", "decision": "maybe", "reason": "y"}')

    with pytest.raises(ValueError):
        load_examples(bad_file)
