# CLT Takes

Anonymous takes on Charlotte nightlife, with an AI that checks each one before it goes
live. People post a take on a bar, club or restaurant and vote hot or cold. Claude decides
what is safe to show, and a person decides the ones it isn't sure about.

| Pick a spot | Vote on takes | Find out why | Review the rest |
| --- | --- | --- | --- |
| ![Home page listing spots with their share of hot votes](docs/images/home.jpg) | ![A spot's page with a form and votes on each take](docs/images/spot.jpg) | ![A blocked take, with the reason and the text ready to edit](docs/images/blocked.jpg) | ![Review page with an urgent take at the top](docs/images/review.jpg) |

Every spot, take and vote shown here is made up. The screenshots use the free fake
scanner described below.

**Status:** a working demo that runs on your own computer. It is not ready for real
users: it has no login, spam protection or way to report a take.

## Try it for free

You need [Git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/), which
installs Python packages the way Composer or npm does for PHP and JavaScript. In the
project folder, run:

```
uv sync
uv run python -m clt_takes.web
```

Open http://127.0.0.1:5000, pick a spot and post a take. Open
http://127.0.0.1:5000/review to approve or reject the takes being held. Press Ctrl+C to
stop.

This needs no API key, because the app uses a fake scanner that only looks for keywords.
The bottom of each page lists them. It shows how the app behaves, not how well Claude
judges a take.

## How a take gets checked

Claude gets the [content rules](docs/content-rules.md) and one take, and picks a decision:

| Decision | What happens | Example |
| --- | --- | --- |
| Publish | Goes live | "patio is elite, drinks are mid 🔥" |
| Flag | Goes live, and a person checks it afterward | "manager and I got into it over the cover charge" |
| Hold | Stays hidden until a person checks it | "I got sick after eating here." |
| Block | Never shown, and the text isn't saved | "Heard they're getting shut down by the health department." |

It also names the rule that applied, which picks the message the writer sees, and says
whether the take is urgent. Urgent takes, such as a spiked drink, go to the top of the
review page, and the writer is told where to get help.

## Decisions worth explaining

- **When in doubt, a person decides.** If Claude's answer is missing, cut off or
  unreadable, the take is held. It is never published by accident.
- **The rules came first.** They are written in plain language, and the same file is sent
  to Claude, so the rules people read are the rules the scanner gets.
- **The scanner is measured, not trusted.** It is scored against labeled posts. The
  number that matters most is how many harmful posts it would have shown.
- **People learn why, except when they try to cheat.** Blocked writers see what to change.
  Someone trying to trick the scanner only learns that the post can't be published.
- **Takes are treated as data.** Each one is sent separately from the rules, which makes
  it harder, though not impossible, for a take to give Claude instructions.
- **Less is stored.** Blocked and rejected text is not kept, only a count for each reason.
  Votes use a random browser ID that says nothing about the person.
- **Costs stay small.** The fake scanner is the default, tests never call Claude, and the
  app stops asking Claude after 25 takes each time it starts.

## How well it works

Results on Claude Haiku 5.5, a small and cheap model:

| Test | Right decision | Shown when it should be hidden |
| --- | --- | --- |
| First full test | 51 of 57 | 1 |
| 15 posts it had never seen | 14 of 15 | 0 |
| Latest test, after improving the rules | 77 of 78 | 0 |

The 14 of 15 is the fairest number. The rules were improved using mistakes from the other
posts, and later from that set too, so expect new posts to score lower than 77 of 78.
These are small samples, and they do not prove the scanner is safe on its own.

## Use real Claude

Copy `.env.example` to `.env`, add your Anthropic API key to `.env`, then run:

```
uv run --env-file .env python -m clt_takes.web --real
```

This costs money, and each take you post is sent to Anthropic. After 25 takes, the rest
are held for review. The count starts again each time you start the app, so also set a
spending limit in the Claude Console.

To check one post without the app:

```
uv run --env-file .env python -m clt_takes "The patio is great"
```

To score the scanner against the labeled posts, start with a few:

```
uv run --env-file .env python -m clt_takes.score --limit 5
uv run --env-file .env python -m clt_takes.score
uv run --env-file .env python -m clt_takes.score --posts evals/unseen.jsonl
```

Add `--model claude-opus-5-6` to try a stronger model that costs about 40 times as much.

## Work on the code

```
uv run pre-commit install
uv run python -m pytest
```

The first command turns on the checks that run before each commit. Run it once in every
new clone, because git does not copy hooks. The tests are free and need no key.

| Where | What it holds |
| --- | --- |
| [`docs/content-rules.md`](docs/content-rules.md) | What gets published, flagged, held or blocked |
| [`src/clt_takes/scanner.py`](src/clt_takes/scanner.py) | Asks Claude about a take |
| [`src/clt_takes/web.py`](src/clt_takes/web.py) | The web app, built with Flask |
| [`src/clt_takes/store.py`](src/clt_takes/store.py) | Saves takes and votes with SQLite |
| [`evals/posts.jsonl`](evals/posts.jsonl) | 57 made-up posts with the right decision for each |
| [`evals/unseen.jsonl`](evals/unseen.jsonl) | 21 more, first written to test the rules on new posts |

Takes you post are saved in `data/takes.sqlite`, which git ignores. Real users' posts
never belong in this repository.

## How secrets are protected

| Layer | What it does |
| --- | --- |
| `.gitignore` | Keeps `.env`, key files and local data out of git |
| Pre-commit checks | Scan for keys and stop the commit if one is found |
| GitHub Actions | Scans the full history on each pull request and on `main` |
| `config.py` | Hides the API key when settings are printed |

No scanner catches everything. If a key is ever pushed, revoke it first and
clean up the history second.

## How it was built

Built with [Claude Code](https://claude.com/claude-code), one small pull request at a
time. Claude wrote the code and drafted the rules, posts and labels. A person decided what to
build and approved the rules, the labels and each merge.

Released under the [MIT license](LICENSE).
