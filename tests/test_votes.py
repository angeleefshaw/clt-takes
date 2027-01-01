"""These tests use the fake scanner and a temporary database."""

import re

import pytest

from clt_takes.examples import Rule
from clt_takes.fake_scanner import FakeScanner
from clt_takes.store import Heat, Store, Vote
from clt_takes.web import VOTER_COOKIE, create_app

SPOT = "velvet-possum"
URL = f"/spots/{SPOT}"


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "takes.sqlite")


@pytest.fixture
def app(store):
    return create_app(FakeScanner(), store)


@pytest.fixture
def browser(app):
    return app.test_client()


def post(browser, text, url=URL):
    browser.post(url, data={"text": text})


def vote(browser, take, choice):
    return browser.post(f"/takes/{take.id}/vote", data={"vote": choice})


def counts(store):
    take = store.visible_takes(SPOT)[0]
    return take.hot, take.cold


def test_voting_counts_once_and_can_be_changed_or_removed(browser, store):
    post(browser, "Great jukebox")
    take = store.visible_takes(SPOT)[0]
    assert counts(store) == (0, 0)

    for choice, expected in [
        ("hot", (1, 0)),
        ("hot", (1, 0)),
        ("cold", (0, 1)),
        ("none", (0, 0)),
        ("none", (0, 0)),
    ]:
        assert vote(browser, take, choice).status_code == 303
        assert counts(store) == expected


def test_each_browser_gets_its_own_vote(app, store):
    post(app.test_client(), "Great jukebox")
    take = store.visible_takes(SPOT)[0]

    for choice in ["hot", "hot", "cold"]:
        vote(app.test_client(), take, choice)

    assert counts(store) == (2, 1)


def test_page_shows_only_my_own_vote_as_pressed(app, browser, store):
    post(browser, "Great jukebox")
    vote(browser, store.visible_takes(SPOT)[0], "hot")

    assert browser.get(URL).text.count('aria-pressed="true"') == 1
    assert 'value="none"' in browser.get(URL).text  # tapping again removes it
    assert 'aria-pressed="true"' not in app.test_client().get(URL).text


def test_vote_is_remembered_after_a_restart(browser, store):
    post(browser, "Great jukebox")
    take = store.visible_takes(SPOT)[0]
    vote(browser, take, "hot")
    voter = browser.get_cookie(VOTER_COOKIE).value

    restarted = create_app(FakeScanner(), store).test_client()
    restarted.set_cookie(VOTER_COOKIE, voter)
    vote(restarted, take, "cold")

    assert counts(store) == (0, 1)


def test_voter_cookie_is_random_hidden_and_only_set_by_voting(browser, store):
    post(browser, "Great jukebox")
    browser.get(URL)
    assert browser.get_cookie(VOTER_COOKIE) is None

    response = vote(browser, store.visible_takes(SPOT)[0], "hot")

    assert re.search(r"voter=[0-9a-f]{32};", response.headers["Set-Cookie"])
    assert "HttpOnly" in response.headers["Set-Cookie"]
    assert "SameSite=Lax" in response.headers["Set-Cookie"]


def test_odd_voter_cookie_is_replaced(browser, store):
    post(browser, "Great jukebox")
    browser.set_cookie(VOTER_COOKIE, "x" * 3000)

    vote(browser, store.visible_takes(SPOT)[0], "hot")

    assert len(browser.get_cookie(VOTER_COOKIE).value) == 32


@pytest.mark.parametrize("form", [{}, {"vote": "lukewarm"}])
def test_only_real_votes_count(browser, store, form):
    post(browser, "Great jukebox")
    take = store.visible_takes(SPOT)[0]

    assert browser.post(f"/takes/{take.id}/vote", data=form).status_code == 400
    assert counts(store) == (0, 0)


def test_hidden_or_missing_takes_cannot_get_votes(browser, store):
    post(browser, "I got sick")
    held = store.waiting_takes()[0]

    assert vote(browser, held, "hot").status_code == 404
    assert browser.post("/takes/999/vote", data={"vote": "hot"}).status_code == 404

    store.approve(held.id)
    assert counts(store) == (0, 0)


def test_opening_a_link_cannot_vote(browser, store):
    post(browser, "Great jukebox")
    take = store.visible_takes(SPOT)[0]

    assert browser.get(f"/takes/{take.id}/vote").status_code == 405


def test_taking_down_a_take_deletes_its_votes(browser, store):
    post(browser, "I argued with the owner")
    take = store.visible_takes(SPOT)[0]
    vote(browser, take, "hot")
    assert store.heat() == {SPOT: Heat(hot=1, total=1)}

    store.reject(take.id, Rule.UNSURE)

    assert store.heat() == {}
    with store._connect() as db:
        assert db.execute("SELECT COUNT(*) FROM votes").fetchone() == (0,)


def test_home_shows_each_spots_heat(browser, store):
    post(browser, "Great jukebox")
    post(browser, "Bad jukebox")
    post(browser, "Loud", "/spots/disco-heron")
    bad, great = store.visible_takes(SPOT)
    store.vote(great.id, "a", Vote.HOT)
    store.vote(great.id, "b", Vote.HOT)
    store.vote(bad.id, "a", Vote.COLD)
    store.vote(store.visible_takes("disco-heron")[0].id, "a", Vote.COLD)

    page = browser.get("/").text

    assert "67% hot (3 votes)" in page
    assert "running 0% hot (1 vote)" in page
    assert page.count("No votes yet") == 3
