# Bid Euchre

Python framework for deterministic simulation and strategy research on Bid Euchre
(double-deck, 10-A, with bowers), plus a browser game to play against the bots.

## Commands

```bash
make sync            # install dependencies
make check           # everything required before a PR: lint, tests, notebooks, docs
make check-quiet     # same, prints only failures
make browser-smoke   # Playwright suite (needs playwright + chromium)

uv run python -m pytest tests/unit/test_rules.py          # one file
uv run python experiments/run_experiment.py --seed 42 \
  --config experiments/configs/quick_test.yaml --n_per 10  # one experiment
```

Use `uv run` for all Python. While working, run only the tests your change affects;
run `make check` once before opening a PR. After any change under `web/`, or to rules,
scoring or play that the game uses, run the `verify` skill.

## How to work

- Work on a branch and open a PR. The required checks are `tests` and `governance`.
- One concept per PR. Say what you ran and what it showed, including the seed.
- Decide routine details yourself. Ask when a choice changes game rules, scoring,
  a data schema, or a published result.
- Do not build agent tooling here (session managers, review loops, custom hooks).
  Use what Claude Code already provides.

## Constraints that are easy to break

- **Determinism.** Same seed and config must give identical results. Pass `--seed`;
  use a local `random.Random(seed)`, never global `random.*`.
- **Import boundary.** `src/` must not import from `experiments/` or `tests/`.
- **Generated data.** Never commit `data/runs/`, `data/reports/` or `data/models/`.
  Only `data/fixtures/` is tracked.
- **Falsy zeros.** Don't write `x = x or default` for metrics; `0.0` is a valid value.
- **Notebooks** are Jupytext pairs. Edit the `.py` file, not the `.ipynb`.
- **Scripts.** Every script must be listed in `docs/01_core/ARCHITECTURE.md`, or
  `make docs-check` fails.

## Game rules in brief

40 cards, 10 per player, seats (0,2) against (1,3). Contracts are `suit` (trump, with
bowers), `high` (no trump, ace high) and `low` (no trump, ten high). The declaring team
scores tricks won if it makes the bid and `-bid` if set; defenders always score their
tricks. The authority is `docs/01_core/RULES.md`; hosted-game additions are in
`docs/01_core/HOSTED_PLAY_RULES.md`.

## Where things are

- `src/bid_euchre/core/` rules, legality and tricks; `sim/` deals and simulation;
  `strategy/` bots; `arc_d_v2/` model lineage and reports
- `web/` FastAPI + HTMX browser game
- `experiments/` configs, suites and the canonical runner
- `docs/SECURITY.md` what matters for security here, and what doesn't
- `docs/01_core/REPRODUCIBILITY.md`, `docs/01_core/DATA_CONTRACT.md`
- `plans/` is history. It describes an agent platform that has been removed.
