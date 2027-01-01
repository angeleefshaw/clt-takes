"""The web app: `python -m clt_takes.web`, then open http://127.0.0.1:5000."""

import secrets
from pathlib import Path

from flask import Flask, abort, redirect, render_template, request, session, url_for

from clt_takes.examples import Decision
from clt_takes.fake_scanner import FakeScanner
from clt_takes.messages import message_for
from clt_takes.spots import SPOTS, Spot
from clt_takes.store import Store

DATABASE = Path(__file__).parents[2] / "data" / "takes.sqlite"
MAX_LENGTH = 500


def find_spot(slug: str) -> Spot:
    return SPOTS.get(slug) or abort(404)


def problem_with(text: str) -> str | None:
    if not text:
        return "Write something first."
    if len(text) > MAX_LENGTH:
        return f"Keep it to {MAX_LENGTH} characters. Yours has {len(text)}."
    return None


def create_app(scanner, store: Store) -> Flask:
    app = Flask(__name__)
    # Signs the cookie that carries a result to the next page. A new key each time
    # the app starts is fine, because nothing in the cookie needs to last.
    app.secret_key = secrets.token_bytes(32)
    app.config.update(
        MAX_CONTENT_LENGTH=16 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    @app.context_processor
    def shared_values():
        return {
            "max_length": MAX_LENGTH,
            "fake_keywords": getattr(scanner, "keywords", None),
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
        takes = store.visible_takes(spot.slug)
        return render_template(
            "spot.html", spot=spot, takes=takes, text=text, error=error
        )

    @app.get("/")
    def home():
        return render_template("home.html", spots=SPOTS.values())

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

    return app


if __name__ == "__main__":
    # 127.0.0.1 means only this computer can open the app.
    create_app(FakeScanner(), Store(DATABASE)).run(host="127.0.0.1", port=5000)
