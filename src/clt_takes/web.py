"""The web app: `python -m clt_takes.web`, then open http://127.0.0.1:5000.

It uses a free fake scanner. Add --real to check takes with Claude, which costs money.
"""

import argparse
import re
import secrets
import sys
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from clt_takes.config import ConfigError, load_settings
from clt_takes.examples import Decision, Rule
from clt_takes.fake_scanner import FakeScanner
from clt_takes.limited_scanner import MAX_CHECKS, LimitedScanner
from clt_takes.messages import message_for
from clt_takes.review import REJECT_REASONS, RULE_LABELS
from clt_takes.scanner import MODEL, build_scanner
from clt_takes.spots import SPOTS, Spot
from clt_takes.store import Store, Vote

DATABASE = Path(__file__).parents[2] / "data" / "takes.sqlite"
MAX_LENGTH = 500
VOTER_COOKIE = "voter"
ONE_YEAR = 365 * 24 * 60 * 60


def find_spot(slug: str) -> Spot:
    return SPOTS.get(slug) or abort(404)


def problem_with(text: str) -> str | None:
    if not text:
        return "Write something first."
    if len(text) > MAX_LENGTH:
        return f"Keep it to {MAX_LENGTH} characters. Yours has {len(text)}."
    return None


def current_voter() -> str | None:
    """Return this browser's random voter ID, or None if it has never voted."""
    voter = request.cookies.get(VOTER_COOKIE, "")
    return voter if re.fullmatch(r"[0-9a-f]{32}", voter) else None


def create_app(scanner, store: Store) -> Flask:
    app = Flask(__name__)
    # Signs the cookie that carries a result to the next page. A new key each time
    # the app starts is fine, because nothing in the cookie needs to last.
    app.secret_key = secrets.token_bytes(32)
    app.config.update(
        MAX_CONTENT_LENGTH=16 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )

    @app.before_request
    def refuse_forms_from_other_sites():
        # Browsers say where a form came from. Without this check, any website open
        # in the reviewer's browser could quietly approve or reject takes.
        origin = request.headers.get("Sec-Fetch-Site", "same-origin")
        if request.method == "POST" and origin != "same-origin":
            abort(403)

    @app.context_processor
    def shared_values():
        return {
            "max_length": MAX_LENGTH,
            "fake_keywords": getattr(scanner, "keywords", None),
            "model": MODEL,
        }

    @app.after_request
    def add_security_headers(response):
        # Only load files from this app, so a take can never run its own script.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def spot_page(spot: Spot, text: str = "", error: str | None = None):
        takes = store.visible_takes(spot.slug, current_voter())
        return render_template(
            "spot.html", spot=spot, takes=takes, text=text, error=error
        )

    @app.get("/")
    def home():
        return render_template("home.html", spots=SPOTS.values(), heat=store.heat())

    @app.get("/spots/<slug>")
    def show_spot(slug):
        return spot_page(find_spot(slug))

    @app.post("/spots/<slug>")
    def post_take(slug):
        spot = find_spot(slug)
        # Browsers send line breaks as two characters, so count each one once.
        text = request.form.get("text", "").replace("\r\n", "\n").strip()
        if error := problem_with(text):
            return spot_page(spot, text, error), 400

        result = scanner.scan(text)
        store.save(spot.slug, text, result)
        message = message_for(result)

        if result.decision == Decision.BLOCK:
            # Hand the words back so they can be fixed, since they were not saved.
            return render_template(
                "result.html", spot=spot, outcome="blocked", message=message, text=text
            )

        outcome = "live" if message is None else "held"
        session["result"] = {"spot": slug, "outcome": outcome, "message": message}
        # Redirecting means a page refresh can't post the same take twice.
        return redirect(url_for("show_result", slug=slug), code=303)

    @app.get("/spots/<slug>/result")
    def show_result(slug):
        spot = find_spot(slug)
        result = session.get("result")
        if not result or result["spot"] != slug:
            return redirect(url_for("show_spot", slug=slug))
        return render_template(
            "result.html",
            spot=spot,
            outcome=result["outcome"],
            message=result["message"],
        )

    @app.post("/takes/<int:take_id>/vote")
    def vote_on_take(take_id):
        choice = request.form.get("vote")
        if choice not in {"none", *Vote}:
            abort(400, "Vote hot, cold or none.")
        voter = current_voter() or secrets.token_hex(16)
        vote = None if choice == "none" else Vote(choice)
        slug = store.vote(take_id, voter, vote)
        if slug is None:
            abort(404)

        url = url_for("show_spot", slug=slug, _anchor=f"take-{take_id}")
        response = redirect(url, code=303)
        # A random ID that says nothing about the person. It is only set on a vote.
        response.set_cookie(
            VOTER_COOKIE, voter, max_age=ONE_YEAR, httponly=True, samesite="Lax"
        )
        return response

    # There is no login yet, so this page must stay on this computer.
    @app.get("/review")
    def review():
        return render_template(
            "review.html",
            takes=store.waiting_takes(),
            rejected=store.rejected_counts(),
            spots=SPOTS,
            labels=RULE_LABELS,
            reject_reasons=REJECT_REASONS,
        )

    def back_to_review(worked: bool, notice: str):
        # Another tab may have handled the take already.
        flash(notice if worked else "That take was already handled.")
        return redirect(url_for("review"), code=303)

    @app.post("/review/<int:take_id>/approve")
    def approve_take(take_id):
        return back_to_review(store.approve(take_id), "Approved. The take is live.")

    @app.post("/review/<int:take_id>/reject")
    def reject_take(take_id):
        reason = request.form.get("reason")
        if reason not in REJECT_REASONS:
            abort(400, "Pick a reason from the list.")
        worked = store.reject(take_id, Rule(reason))
        return back_to_review(worked, "Rejected. The text is deleted.")

    return app


def choose_scanner(arguments: list[str]):
    """Return the free fake scanner, unless --real asks for Claude."""
    parser = argparse.ArgumentParser(prog="python -m clt_takes.web")
    parser.add_argument(
        "--real",
        action="store_true",
        help=f"check takes with Claude, up to {MAX_CHECKS} each run (costs money)",
    )
    if not parser.parse_args(arguments).real:
        return FakeScanner()
    return LimitedScanner(build_scanner(load_settings().anthropic_api_key))


def main() -> int:
    try:
        scanner = choose_scanner(sys.argv[1:])
    except ConfigError as error:
        print(f"Setup problem: {error}", file=sys.stderr)
        return 1
    # 127.0.0.1 means only this computer can open the app.
    create_app(scanner, Store(DATABASE)).run(host="127.0.0.1", port=5000)
    return 0


if __name__ == "__main__":
    sys.exit(main())
