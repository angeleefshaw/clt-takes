"""These tests never contact Claude, so they are free and need no API key."""

from concurrent.futures import ThreadPoolExecutor

import anthropic
import httpx2
import pytest

from clt_takes.config import ConfigError
from clt_takes.examples import Decision
from clt_takes.fake_scanner import FakeScanner
from clt_takes.limited_scanner import LimitedScanner
from clt_takes.scanner import MODEL
from clt_takes.store import Store
from clt_takes.web import choose_scanner, create_app


class CountingScanner:
    def __init__(self):
        self.calls = 0

    def scan(self, post):
        self.calls += 1
        return FakeScanner().scan(post)


class RejectedScanner:
    def scan(self, post):
        request = httpx2.Request("POST", "https://example.test")
        response = httpx2.Response(401, request=request)
        raise anthropic.AuthenticationError("bad key", response=response, body=None)


def test_takes_past_the_limit_are_held_without_asking_claude():
    inner = CountingScanner()
    scanner = LimitedScanner(inner, limit=2)

    results = [scanner.scan("Great jukebox") for _ in range(4)]

    assert [result.decision for result in results] == [
        Decision.PUBLISH,
        Decision.PUBLISH,
        Decision.HOLD,
        Decision.HOLD,
    ]
    assert results[2].failed
    assert inner.calls == 2


def test_limit_holds_when_takes_arrive_together():
    inner = CountingScanner()
    scanner = LimitedScanner(inner, limit=5)

    with ThreadPoolExecutor(20) as pool:
        results = list(pool.map(scanner.scan, ["Great jukebox"] * 40))

    assert inner.calls == 5
    assert sum(result.decision == Decision.HOLD for result in results) == 35


def test_rejected_request_holds_the_take_and_tells_the_terminal(capsys):
    result = LimitedScanner(RejectedScanner()).scan("A private zebra take")

    assert result.decision == Decision.HOLD
    assert result.failed
    terminal = capsys.readouterr().err
    assert "bad key" in terminal
    assert "zebra" not in terminal


def test_app_holds_a_take_when_claude_rejects_the_request(tmp_path):
    store = Store(tmp_path / "takes.sqlite")
    browser = create_app(LimitedScanner(RejectedScanner()), store).test_client()

    page = browser.post(
        "/spots/velvet-possum", data={"text": "Hi"}, follow_redirects=True
    ).text

    assert "On hold" in page
    assert "rejected" not in page
    assert store.visible_takes("velvet-possum") == []
    assert len(store.waiting_takes()) == 1


def test_pages_say_which_scanner_is_checking(tmp_path):
    store = Store(tmp_path / "takes.sqlite")
    fake = create_app(FakeScanner(), store).test_client().get("/").text
    real = create_app(LimitedScanner(CountingScanner()), store).test_client()
    real = real.get("/").text

    assert "pretend scanner" in fake
    assert "Real Claude" not in fake
    assert "Real Claude" in real
    assert MODEL in real
    assert "sent to Anthropic" in real
    assert "pretend scanner" not in real
    assert "/review" in real


def test_fake_scanner_is_the_default_even_with_a_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up")

    assert isinstance(choose_scanner([]), FakeScanner)
    assert isinstance(choose_scanner(["--real"]), LimitedScanner)


def test_real_scanner_needs_a_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(ConfigError):
        choose_scanner(["--real"])
