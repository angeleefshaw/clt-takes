"""Runs when you type `python -m clt_takes "a post to check"`."""

import sys

import anthropic

from clt_takes.config import ConfigError, load_settings
from clt_takes.messages import message_for
from clt_takes.scanner import build_scanner


def main() -> int:
    try:
        settings = load_settings()
    except ConfigError as error:
        print(f"Setup problem: {error}", file=sys.stderr)
        return 1

    # sys.argv holds the words typed after the command, like $argv in PHP.
    if len(sys.argv) < 2:
        print(f"Ready: {settings}")  # the API key is hidden, see config.py
        return 0

    try:
        result = build_scanner(settings.anthropic_api_key).scan(" ".join(sys.argv[1:]))
    except anthropic.APIStatusError as error:
        print(f"Claude rejected the request: {error.message}", file=sys.stderr)
        return 1

    urgent = ", urgent" if result.urgent else ""
    print(f"{result.decision} ({result.rule}{urgent}): {result.reason}")
    if message := message_for(result):
        print(f"The writer sees: {message}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
