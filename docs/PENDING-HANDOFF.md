# Gom Jobbar: pending handoff (`main` at `e36018e`, initial public Apache 2.0 release, 2026-12-18)

**Purpose:** Let another model or harness take over from `main` alone, without chat history.

## Current state

- Tip: `main` `e36018ea2245b6cf00a7eb5d475c1c19fed1c2d7`, "Initial public release (Apache 2.0)" (2026-12-18). The public history starts at this single commit, so earlier development branches, commits, pull requests, and issue numbers are not part of this repository.
- License: Apache 2.0. See `LICENSE` and `NOTICE` (copyright Mark Pleake). `pyproject.toml` declares `Apache-2.0`. Third-party attribution for the ai-job-search port is in `THIRD_PARTY_NOTICES.md`.
- Version: 0.2.0 (`pyproject.toml`). The README lists the shipped features and the backlog is in `docs/TODO.md`.
- This repository holds the tool, docs, and synthetic fixtures only. User data (journal database, capture files, drafts, application rows, `.env`) lives outside the repository in the folder named by `GOMJOBBAR_DATA_DIR`, or `${XDG_DATA_HOME:-$HOME/.local/share}/gomjobbar` when it is unset. `JOURNAL_DB_PATH` still wins for the database file. Keep personal data out of git.
- The tool never submits an application (Decision 0006). The person reviews every draft and submits it.

## What is on `main`

- Experience journal, capture (voice, photo, PDF, file, email, phone capture page), and importers.
- Job intake from mailbox leads, a saved posting page, a URL, or job JSON, including public ATS postings (Greenhouse, Lever, Ashby).
- Fit scoring with a heuristic fallback, tailored resume and cover letter, fact sheet, fresh-context review, PDF render and page-count check, and ATS keyword audit.
- Sticky asks, fill packs, browser field memory that pre-fills and never submits, skill tracking, and an application list with a 5-day follow-up reminder.
- Optional experience graph on the journal (Decision 0032): `gomjobbar experience validate FILE` checks the schema and runs the frozen privacy scan. It does not write or submit. The capture skill is `skills/experience-capture/` (generic prompt, fake fixture only).
- Privacy gate on drafts (Decisions 0027 to 0030): `tailor`, `prepare`, and `fact-sheet` scan before any print or write, and a hit is FAIL with zero files.

## Privacy gate: frozen

The privacy gate is frozen at its last release candidate (Decision 0031). There is no more scanner work on this gate for v1. It met its frozen 219-case bar (0 silent leaks and 0 must-pass false positives) and is good enough for v1, because the person applying reviews every draft.

Low-priority leftovers, not a release block:

- "prior TS" also blocks a TypeScript-sense use.
- "tier 3 background jobs" over-blocks.
- Ranges in rows or records warn.
- Bare "185k-ish", "180k/200k", and "180k or 200k" are silent.
- "cleared by the <agency>" (with an article) only warns.
- Warning spans show a folded dash instead of the original character.
- Mutants M4, M5, M14, and M19.

No issue is filed for these leftovers yet. They stay low priority and do not block v1.

Other known deferrals:

- Redirect and private-address checks on `load_job_from_url` are deferred until a later decision names the rule (Decision 0028).
- JobSpy, Playwright, logins and cookies, HTML scrapers, Remote In Tech import (T-0027), and auto-submit stay out of scope. See `docs/TODO.md`.

## Next milestone toward v1.0.0

Decision 0031 moves v1 from scanner work to real use: prepare real application packages with the shipped loop (capture experience, bring in a posting, score and tailor, review the drafts, fill the form, and track the application), and fix the breaks that show up, one at a time. Start with the offline walk on synthetic data (`./scripts/seed-sim-dogfood.sh`, checklist `docs/ops/sim-dogfood-checklist.md`). Keep personal journals and real application data outside this repository. The tool does not submit. Do not reopen scanner work or start frozen features first.

## Checks

```bash
./scripts/ci-local.sh           # ruff + pyright + pytest (+ trufflehog)
./scripts/ci-local.sh podman    # same checks inside python:3.12-bookworm
```

GitHub Actions runs the same lint, type check, tests, and secret scan on pushes to `main`.

## Source of truth

| Kind | Where |
|------|-------|
| Work items | GitHub issues (this repo) + `docs/TODO.md` |
| Decisions | `docs/DECISIONS.md` (index: `docs/adr/README.md`) |
| Architecture | `docs/ARCHITECTURE.md`, `docs/modules/` |
| Designs | `docs/design/` (index: `docs/design/README.md`) |
| Operator runbooks | `docs/ops/runbook-mvp.md`, `docs/ops/runbook-ci-local.md`, `docs/ops/sim-dogfood-checklist.md` |
| Agent rules | `AGENTS.md` |
| Changes | `CHANGELOG.md` |

## Open GitHub issues

- #1 asks for this handoff refresh. No other issues are open.

## Explicit non-goals

- Auto-submitting or sending applications.
- Mutating the career-ops user data layer.
- HTML scrapers, JobSpy, Playwright, or logins and cookies.
- Storing personal journals or real application data in this repository.
- Demoting the CLI in favor of UI-only.
