---
name: verify
description: Check that the browser game works end to end by starting it locally and playing a full match in a real browser. Use after changing web/, or any rules, scoring, bidding or card-play code the game uses, and before calling that work done.
---

# Verify the game

## 1. Play a full match

```bash
uv pip install playwright && uv run --no-sync playwright install chromium   # first time only
uv run --no-sync python .claude/skills/verify/play_match.py --out /tmp/verify
```

The script starts the server on a free local port with a throwaway database, joins with a
fresh invite code, and plays until the match ends. It exits non-zero if the game gets
stuck, a request returns a server error, the page logs a JavaScript error, or the match
ends without either side reaching 52. Screenshots go to the `--out` folder.

Useful options: `--seed N` for a different deal, `--mobile` for a phone-sized screen,
`--bid` to bid the minimum instead of passing, and `--max-hands N` to stop early.

The page loads two scripts from unpkg.com. Where that is blocked, as in some cloud
sessions, install the same versions from npm (they are named in `web/templates/base.html`)
and point the script at them:

```bash
npm install --prefix /tmp/js htmx.org@1.9.12 idiomorph@0.3.0
uv run --no-sync python .claude/skills/verify/play_match.py --node-modules /tmp/js/node_modules
```

## 2. Look at the screenshots

Open them. The script can't tell whether the layout is broken. Check that cards are
readable, nothing overlaps, and scores and suits match the state of play.

## 3. Try to break what you changed

Exercise the specific behavior you touched, including the awkward cases: a double-click,
a page reload mid-trick, an illegal card, a tie, the last trick of a hand. A passing match
only shows that the ordinary path works.

## 4. Report

Say what you ran, the final score, what you tried to break, and where the screenshots are.
If something failed, say so plainly. Don't report success from unit tests alone.
