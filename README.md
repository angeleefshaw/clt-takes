# CLT Takes

An AI scanner that decides whether an anonymous take on a local bar, club or
restaurant is safe to publish. It is the first piece of a planned voting app for
Charlotte, NC.

**Status:** early. The rules, labeled posts, first scanner and a local web app are here.
In the scanner's latest test, on Claude Haiku 5.5, it matched 77 of 78 labels and showed no post that
should have been hidden. The rules were tuned on most of those posts, so expect lower
scores on new ones: it matched 14 of 15 when it first saw a fresh set.

- [Content rules](docs/content-rules.md): what gets published, flagged, held or blocked
- [Labeled posts](evals/posts.jsonl): made-up posts with the correct decision,
  used to score the scanner
- [Unseen posts](evals/unseen.jsonl): labeled posts kept apart and not used to tune the
  rules, for a fairer score. Add `--posts evals/unseen.jsonl` to score them
- [Draft posts](evals/drafts.jsonl): written and labeled by AI, waiting for a
  person to check them before they count

All posts in this repository are invented. Real users' posts never belong here.

## Set up

You need [Git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/), which
installs Python packages the way Composer or npm does for PHP and JavaScript.

```
uv sync
uv run pre-commit install
```

The second command turns on the checks that run before each commit. Run it once
in every new clone, because git does not copy hooks.

Copy `.env.example` to `.env`, add your real key to `.env`, then run:

```
uv run --env-file .env python -m clt_takes "The patio is great"
uv run python -m pytest
```

The first command sends the post to Claude and costs a small amount. The tests use
fake answers, so they are free and need no key.

## Try the app

```
uv run python -m clt_takes.web
```

Open http://127.0.0.1:5000, pick a spot and post a take. Press Ctrl+C to stop.

This is free and needs no key, because the app uses a fake scanner that only looks for
keywords. The bottom of each page lists them. It shows how the app behaves, not how well
Claude judges a take.

The app runs only on your computer. Takes are saved in `data/takes.sqlite`, which git
ignores. For a blocked take, the app keeps only a count of the rule it broke, not the
text. The spots are made up.

### Use real Claude

```
uv run --env-file .env python -m clt_takes.web --real
```

This needs your key in `.env` and costs money. Each take you post is sent to Anthropic.
The bottom of each page says which scanner is checking takes.

The app asks Claude about 25 takes at most, then holds the rest for review. The count
starts again each time you start the app, so also set a spending limit in the Claude
Console. If Claude can't be reached or rejects the request, the take is held.

### Vote on takes

Tap 🔥 if you agree with a take or 🧊 if you don't. Tap again to undo. The home page shows
the share of 🔥 votes across each spot's takes.

Each browser gets one vote per take. The app remembers it with a random ID in a cookie,
which is set on the first vote and says nothing about the person. Clearing cookies allows
another vote, so this needs stronger protection before going online.

### Review takes

Open http://127.0.0.1:5000/review to check takes the scanner was not sure about. Urgent
ones come first.

- **Held takes** are hidden. Approve one to make it live, or reject it.
- **Flagged takes** are already live. Keep them up or take them down.

Rejecting a take deletes its text and keeps only a count of the reason. There is no login
yet, so the app must not go online as it is.

## How the scanner works

1. It sends Claude the content rules and one post.
2. Claude answers with a decision, a private note for the reviewer, the rule that
   applied and whether the post is urgent. The rule picks the message the writer sees.
3. If the answer is missing, broken or unfinished, the post is held for a person.

The post is sent as data, separate from the rules, to make it harder for a post to
give the scanner instructions. That lowers the risk but does not remove it.

## Score the scanner

This compares the scanner's decisions with the labeled posts. Every run calls Claude
and costs money, so start with a few posts:

```
uv run --env-file .env python -m clt_takes.score --limit 5
uv run --env-file .env python -m clt_takes.score
uv run --env-file .env python -m clt_takes.score --model claude-opus-5-6
```

The number to watch is "Shown when it should be hidden". Those are the mistakes that
could hurt someone. The last command tries a stronger model that costs about 40 times
as much.

## How secrets are protected

| Layer | What it does |
| --- | --- |
| `.gitignore` | Keeps `.env`, key files and local data out of git |
| Pre-commit checks | Scan for keys and stop the commit if one is found |
| GitHub Actions | Scans again after a push |
| `config.py` | Hides the API key when settings are printed |

No scanner catches everything. If a key is ever pushed, revoke it first and
clean up the history second.

## Before making a project public

- [ ] No employer code, data, names or internal links
- [ ] No personal details in code, sample data, screenshots or notebooks
- [ ] Commits use your GitHub `noreply` address, not your personal email
- [ ] Sample posts are invented and name no real business or person
- [ ] The secret scan passes on the full history
- [ ] The README says what the project does and how to run it
