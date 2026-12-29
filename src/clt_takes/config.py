"""Load settings from environment variables, so no secret lives in the code."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

PLACEHOLDER = "replace-me"


class ConfigError(Exception):
    """A required setting is missing or still has its example value."""


# A dataclass writes the constructor for you, much like constructor property
# promotion in PHP. frozen=True makes it read-only after creation.
@dataclass(frozen=True)
class Settings:
    # repr=False keeps the key out of print() output, logs and error messages.
    anthropic_api_key: str = field(repr=False)
    log_level: str = "INFO"


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build Settings from `env`, or from the real environment if not given.

    Passing `env` in lets tests use a plain dictionary (Python's name for an
    associative array) instead of changing real environment variables.
    """
    if env is None:
        env = os.environ

    api_key = env.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key or api_key == PLACEHOLDER:
        raise ConfigError("Set ANTHROPIC_API_KEY in your .env file.")

    return Settings(
        anthropic_api_key=api_key,
        log_level=env.get("LOG_LEVEL", "INFO").upper(),
    )
