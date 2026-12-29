"""Runs when you type `python -m clt_takes`."""

import sys

from clt_takes.config import ConfigError, load_settings


def main() -> int:
    try:
        settings = load_settings()
    except ConfigError as error:
        print(f"Setup problem: {error}", file=sys.stderr)
        return 1

    print(f"Ready: {settings}")  # the API key is hidden, see config.py
    return 0


if __name__ == "__main__":
    sys.exit(main())
