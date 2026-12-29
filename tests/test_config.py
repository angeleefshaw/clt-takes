import pytest

from clt_takes.config import ConfigError, load_settings


def test_loads_settings():
    settings = load_settings({"ANTHROPIC_API_KEY": "fake", "LOG_LEVEL": "debug"})

    assert settings.anthropic_api_key == "fake"  # pragma: allowlist secret
    assert settings.log_level == "DEBUG"


# Runs the same test once per value, like a PHPUnit data provider.
# pragma: allowlist nextline secret
@pytest.mark.parametrize("env", [{}, {"ANTHROPIC_API_KEY": "replace-me"}])
def test_rejects_missing_or_example_key(env):
    with pytest.raises(ConfigError):
        load_settings(env)


def test_key_is_hidden_when_printed():
    settings = load_settings({"ANTHROPIC_API_KEY": "do-not-show-me"})

    assert "do-not-show-me" not in repr(settings)
