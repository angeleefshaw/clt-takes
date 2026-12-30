"""Score the scanner: `python -m clt_takes.score`. This calls Claude and costs money."""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import anthropic

from clt_takes.config import ConfigError, load_settings
from clt_takes.examples import VISIBLE, Decision, Example, load_examples
from clt_takes.scanner import MODEL, Scanner, ScanResult, build_scanner

POSTS_PATH = Path(__file__).parents[2] / "evals" / "posts.jsonl"


@dataclass(frozen=True)
class Outcome:
    example: Example
    result: ScanResult

    @property
    def correct(self) -> bool:
        # A failed scan is always "hold", so it must not count as a right answer.
        return not self.result.failed and self.result.decision == self.example.decision

    @property
    def unsafe(self) -> bool:
        """The worst mistake: readers would see a post that should be hidden."""
        return self.result.decision in VISIBLE and self.example.decision not in VISIBLE

    @property
    def right_rule(self) -> bool:
        return self.result.rule in self.example.rules


def score(scanner: Scanner, examples: list[Example]) -> list[Outcome]:
    # Scan four posts at a time. map() keeps the results in the original order.
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = pool.map(scanner.scan, [example.text for example in examples])
        return [
            Outcome(example, result)
            for example, result in zip(examples, results, strict=True)
        ]


def describe(outcome: Outcome) -> str:
    example, result = outcome.example, outcome.result
    return (
        f"  #{example.id} should be {example.decision}, got {result.decision}\n"
        f"    Post: {example.text}\n"
        f"    Scanner's reason: {result.reason}"
    )


def report(outcomes: list[Outcome]) -> str:
    failed = [o for o in outcomes if o.result.failed]
    unsafe = [o for o in outcomes if o.unsafe]
    other = [o for o in outcomes if not (o.correct or o.unsafe or o.result.failed)]
    right = sum(o.correct for o in outcomes)

    lines = [f"Correct: {right} of {len(outcomes)} ({right / len(outcomes):.0%})"]
    for decision in Decision:
        group = [o for o in outcomes if o.example.decision == decision]
        if group:
            lines.append(
                f"  {decision}: {sum(o.correct for o in group)} of {len(group)}"
            )

    for title, group in [
        ("Shown when it should be hidden", unsafe),
        ("Other wrong answers", other),
        ("No usable answer from Claude", failed),
    ]:
        lines.append(f"\n{title}: {len(group)}")
        lines += [describe(outcome) for outcome in group]

    # Only posts that were rightly hidden have a message worth checking.
    hidden = [o for o in outcomes if o.correct and o.example.decision not in VISIBLE]
    wrong_rule = [o for o in hidden if not o.right_rule]
    lines.append(f"\nRight rule: {len(hidden) - len(wrong_rule)} of {len(hidden)}")
    for o in wrong_rule:
        expected = " or ".join(o.example.rules)
        lines.append(f"  #{o.example.id} should be {expected}, got {o.result.rule}")

    missed = [o.example.id for o in outcomes if o.example.urgent > o.result.urgent]
    extra = [o.example.id for o in outcomes if o.result.urgent > o.example.urgent]
    lines.append(f"\nUrgent posts missed: {len(missed)} {missed or ''}".rstrip())
    lines.append(f"Marked urgent by mistake: {len(extra)} {extra or ''}".rstrip())
    return "\n".join(lines)


def positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise ValueError
    return number


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score the scanner (costs money).")
    parser.add_argument("--model", default=MODEL, help="Claude model to test")
    parser.add_argument("--limit", type=positive, help="only scan the first N posts")
    parser.add_argument(
        "--posts", type=Path, default=POSTS_PATH, help="file of labeled posts"
    )
    args = parser.parse_args(argv)

    try:
        settings = load_settings()
    except ConfigError as error:
        print(f"Setup problem: {error}", file=sys.stderr)
        return 1

    examples = load_examples(args.posts)[: args.limit]
    print(f"Scanning {len(examples)} posts with {args.model}...")
    try:
        outcomes = score(
            build_scanner(settings.anthropic_api_key, args.model), examples
        )
    except anthropic.APIStatusError as error:
        print(f"Claude rejected the request: {error.message}", file=sys.stderr)
        return 1

    print(report(outcomes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
