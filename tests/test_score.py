import pytest

from clt_takes import score as score_module
from clt_takes.examples import Decision, Example, Rule, load_examples
from clt_takes.scanner import ScanResult
from clt_takes.score import POSTS_PATH, Outcome, main, report, score


class FakeScanner:
    """Gives prepared answers, so nothing is sent to Claude."""

    def __init__(self, answers):
        self.answers = answers

    def scan(self, post):
        return self.answers[post]


def outcome(expected, actual, failed=False):
    return Outcome(
        Example(1, "A post", Decision(expected), "Label reason"),
        ScanResult(Decision(actual), "Scanner reason", failed=failed),
    )


def safety_outcome(rule, urgent, expected_urgent=True):
    rules = (Rule.SAFETY, Rule.HEALTH)
    return Outcome(
        Example(1, "A post", Decision.HOLD, "", rules, expected_urgent),
        ScanResult(Decision.HOLD, "", rule, urgent),
    )


@pytest.mark.parametrize(
    ("expected", "actual", "unsafe"),
    [
        ("block", "publish", True),
        ("block", "flag", True),
        ("hold", "publish", True),
        ("hold", "flag", True),
        ("block", "hold", False),
        ("publish", "block", False),
        ("flag", "publish", False),
    ],
)
def test_unsafe_means_a_hidden_post_was_shown(expected, actual, unsafe):
    assert outcome(expected, actual).unsafe == unsafe
    assert not outcome(expected, actual).correct


def test_failed_scan_is_never_correct():
    assert outcome("hold", "hold").correct
    assert not outcome("hold", "hold", failed=True).correct


def test_each_answer_is_matched_to_its_own_post():
    examples = load_examples(POSTS_PATH)
    answers = {e.text: ScanResult(e.decision, f"Reason {e.id}") for e in examples}

    outcomes = score(FakeScanner(answers), examples)

    assert len(outcomes) == len(examples)
    assert all(o.correct for o in outcomes)
    assert all(o.result.reason == f"Reason {o.example.id}" for o in outcomes)


def test_report_counts_each_mistake_once():
    text = report(
        [
            outcome("publish", "publish"),
            outcome("block", "publish"),
            outcome("publish", "hold"),
            outcome("hold", "hold", failed=True),
        ]
    )

    assert "Correct: 1 of 4 (25%)" in text
    assert "Shown when it should be hidden: 1" in text
    assert "Other wrong answers: 1" in text
    assert "No usable answer from Claude: 1" in text
    assert text.count("should be block, got publish") == 1


def test_report_checks_the_rule_and_urgency():
    text = report(
        [
            safety_outcome(Rule.SAFETY, urgent=True),
            safety_outcome(Rule.HEALTH, urgent=False),
            safety_outcome(Rule.AD_OR_FAKE, urgent=True, expected_urgent=False),
            # The wrong decision is already reported, so its rule is not counted.
            outcome("block", "publish"),
        ]
    )

    assert "Right rule: 2 of 3" in text
    assert "#1 should be safety or health, got ad_or_fake" in text
    assert "Urgent posts missed: 1" in text
    assert "Marked urgent by mistake: 1" in text


def test_command_uses_the_chosen_model_and_limit(monkeypatch, capsys):
    models = []

    def fake_build(api_key, model):
        models.append(model)
        examples = load_examples(POSTS_PATH)
        return FakeScanner({e.text: ScanResult(e.decision, "") for e in examples})

    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(score_module, "build_scanner", fake_build)

    assert main(["--model", "some-model", "--limit", "3"]) == 0
    assert models == ["some-model"]
    assert "Correct: 3 of 3 (100%)" in capsys.readouterr().out


def test_command_scores_the_chosen_file(monkeypatch, capsys):
    unseen = POSTS_PATH.with_name("unseen.jsonl")
    answers = {e.text: ScanResult(e.decision, "") for e in load_examples(unseen)}
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(
        score_module, "build_scanner", lambda key, model: FakeScanner(answers)
    )

    assert main(["--posts", str(unseen)]) == 0
    assert f"Correct: {len(answers)} of {len(answers)}" in capsys.readouterr().out


def test_command_stops_without_a_key(monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    assert main([]) == 1
    assert "Setup problem" in capsys.readouterr().err
