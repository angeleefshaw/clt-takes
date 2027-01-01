"""These tests use the fake scanner and a temporary database."""

import pytest

from clt_takes.examples import Rule
from clt_takes.fake_scanner import FakeScanner
from clt_takes.review import REJECT_REASONS, RULE_LABELS
from clt_takes.store import Store
from clt_takes.web import create_app

URL = "/spots/velvet-possum"
HELD = "I got sick after the zebra nachos"
FLAGGED = "I argued with the owner about a zebra"
URGENT = "There is a loose railing by the zebra"


@pytest.fixture
def database(tmp_path):
    return tmp_path / "takes.sqlite"


@pytest.fixture
def store(database):
    return Store(database)


@pytest.fixture
def browser(store):
    return create_app(FakeScanner(), store).test_client()


def post(browser, text):
    browser.post(URL, data={"text": text})


def decide(browser, take, action, **form):
    url = f"/review/{take.id}/{action}"
    return browser.post(url, data=form, follow_redirects=True)


def test_urgent_comes_first_then_held_then_flagged(browser, store):
    for text in [FLAGGED, HELD, "I got sick again", URGENT, "Great jukebox"]:
        post(browser, text)

    texts = [take.text for take in store.waiting_takes()]
    assert texts == [URGENT, HELD, "I got sick again", FLAGGED]

    page = browser.get("/review").text
    assert page.index(URGENT) < page.index(HELD) < page.index(FLAGGED)
    assert "Great jukebox" not in page


def test_page_shows_what_the_reviewer_needs(browser):
    post(browser, HELD)

    page = browser.get("/review").text
    assert "The Velvet Possum" in page
    assert "Health claim" in page
    assert "Fake scanner found: got sick" in page


def test_approving_a_held_take_makes_it_live(browser, store):
    post(browser, HELD)
    assert HELD not in browser.get(URL).text

    page = decide(browser, store.waiting_takes()[0], "approve").text

    assert "The take is live" in page
    assert "All caught up" in page
    assert HELD in browser.get(URL).text


def test_keeping_a_flagged_take_leaves_it_live(browser, store):
    post(browser, FLAGGED)

    decide(browser, store.waiting_takes()[0], "approve")

    assert store.waiting_takes() == []
    assert FLAGGED in browser.get(URL).text


@pytest.mark.parametrize("text", [HELD, FLAGGED, URGENT])
def test_rejecting_deletes_the_text_and_keeps_a_count(browser, store, database, text):
    post(browser, text)
    assert b"zebra" in database.read_bytes()

    page = decide(browser, store.waiting_takes()[0], "reject", reason="unsure").text

    assert "The text is deleted" in page
    assert text not in browser.get(URL).text
    assert b"zebra" not in database.read_bytes()
    assert store.rejected_counts() == {Rule.UNSURE: 1}


@pytest.mark.parametrize("form", [{}, {"reason": ""}, {"reason": "health"}])
def test_rejecting_needs_a_reason_from_the_list(browser, store, form):
    post(browser, HELD)

    assert (
        decide(browser, store.waiting_takes()[0], "reject", **form).status_code == 400
    )
    assert len(store.waiting_takes()) == 1


def test_a_take_can_only_be_decided_once(browser, store):
    post(browser, HELD)
    take = store.waiting_takes()[0]
    decide(browser, take, "approve")

    page = decide(browser, take, "reject", reason="unsure").text

    assert "already handled" in page
    assert HELD in browser.get(URL).text
    assert store.rejected_counts() == {}


def test_an_old_tab_cannot_decide_a_newer_take(browser, store):
    post(browser, HELD)
    old = store.waiting_takes()[0]
    store.reject(old.id, Rule.UNSURE)
    post(browser, URGENT)

    assert "already handled" in decide(browser, old, "approve").text
    assert [take.text for take in store.waiting_takes()] == [URGENT]


def test_opening_a_link_cannot_decide_anything(browser, store):
    post(browser, HELD)
    take = store.waiting_takes()[0]

    assert browser.get(f"/review/{take.id}/approve").status_code == 405


@pytest.mark.parametrize("origin", ["cross-site", "same-site"])
def test_other_websites_cannot_decide_or_post(browser, store, origin):
    post(browser, HELD)
    take = store.waiting_takes()[0]
    headers = {"Sec-Fetch-Site": origin}

    for url in [f"/review/{take.id}/approve", f"/takes/{take.id}/vote", URL]:
        response = browser.post(url, data={"text": "Hi"}, headers=headers)
        assert response.status_code == 403
    assert store.waiting_takes() == [take]
    assert store.visible_takes("velvet-possum") == []


def test_only_this_computers_addresses_are_answered(browser):
    assert browser.get("/review", headers={"Host": "127.0.0.1:5000"}).status_code == 200
    assert browser.get("/review", headers={"Host": "evil.example"}).status_code == 400


def test_code_in_a_take_is_shown_as_text(browser):
    post(browser, "<script>alert(1)</script> got sick")

    page = browser.get("/review").text
    assert "<script>" not in page
    assert "&lt;script&gt;" in page


def test_every_rule_has_plain_words():
    assert set(RULE_LABELS) == set(Rule)
    assert Rule.NONE not in REJECT_REASONS
