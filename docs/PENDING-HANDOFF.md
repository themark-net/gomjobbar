# Gom Jobbar: pending handoff (`bot/visibility-followups`, based on `6b8eda8`)

**Purpose:** Let another model or harness take over from this branch alone, without chat history.

## Current state

- This follow-up sits on `bot/visibility-followups`, based on `main` `6b8eda80871895b61fcbc7030fcd4dc8ee9d3b10` ("fix: gate restricted projects and hide private records across drafts"). Decision 0034 records that private means private.
- Tip before the B-0001 walk: `main` `d766127aad376580d771de029afb90df0ecc37ff`, "fix(cli): exclude dismissed rows from --closed, normalize --db paths, fix FIFO message".
- Since the initial public Apache 2.0 release (`e36018e`, 2026-12-18), the public history includes the Decision 0033 gates, fresh-user onboarding, application list views, and the B-0016 to B-0019 follow-ups. See "What is on `main`" below and `CHANGELOG.md`.
- The public history starts at `e36018e`, so earlier development branches, commits, pull requests, and issue numbers are not part of this repository.
- License: Apache 2.0. See `LICENSE` and `NOTICE` (copyright Mark Pleake). `pyproject.toml` declares `Apache-2.0`. Third-party attribution for the ai-job-search port is in `THIRD_PARTY_NOTICES.md`.
- Version: 0.2.0 (`pyproject.toml`). The README lists the shipped features and the backlog is in `docs/TODO.md`.
- This repository holds the tool, docs, and synthetic fixtures only. User data (journal database, capture files, drafts, application rows, `.env`) lives outside the repository in the folder named by `GOMJOBBAR_DATA_DIR`, or `${XDG_DATA_HOME:-$HOME/.local/share}/gomjobbar` when it is unset. `JOURNAL_DB_PATH` still wins for the database file, and `--db PATH` overrides both for one run. Keep personal data out of git. The root `experience/` folder is gitignored.
- The tool never submits an application (Decision 0006). The person reviews every draft and submits it.
- Checks on this branch: the full `./scripts/ci-local.sh` run passed for the complete-phone grounding fix on top of `d965b63` (ruff clean, pyright 0 errors, 2,038 pytest passing, secret scan clean). `tests/test_review_grounding_dates.py` passed 270 tests. All 14 mutants in the targeted mutation run were killed. With the same 1,000,036-character mixed input, heuristic review took 5.42 s, compared with 81.13 s previously recorded for `d965b63`. The walk used synthetic data only and did not submit.

## What is on `main`

Carried over from the public release:

- Experience journal, capture (voice, photo, PDF, file, email, phone capture page), and importers.
- Job intake from mailbox leads, a saved posting page, a URL, or job JSON, including public ATS postings (Greenhouse, Lever, Ashby).
- Fit scoring with a heuristic fallback, tailored resume and cover letter, fact sheet, fresh-context review, PDF render and page-count check, and ATS keyword audit.
- Sticky asks, fill packs, browser field memory that pre-fills and never submits, skill tracking, and an application list with a 5-day follow-up reminder.
- Optional experience graph on the journal (Decision 0032): `gomjobbar experience validate FILE` checks the schema and runs the frozen privacy scan. It does not write or submit. The capture skill is `skills/experience-capture/` (generic prompt, fake fixture only).
- Privacy gate on drafts (Decisions 0027 to 0030): `tailor`, `prepare`, and `fact-sheet` scan before any print or write, and a hit is FAIL with zero files.

Added since the public release (10 commits):

- Deterministic eligibility gates (Decision 0033; `e5ac51b`, `2582142`, `2946f8c`, `8f8291e`): `gomjobbar gate` checks location, deadline, pack age, a rendered-PDF deny-list, title/track guards, and a company cap. `job intake --track`, `tailor`, `prepare`, and `packs write` block an ineligible posting unless `--override` is passed. The gates fail closed on missing artifacts or PDFs, treat negative numeric settings as malformed (fall back to the default), read structured locations, and fail remote roles restricted to a non-US country for a US home country while keeping remote roles that name the US together with another country eligible. Hybrid or onsite roles naming a non-US country fail for a US home country. `gate --artifacts` fails closed when `fill_pack.json` is a directory, a dangling symlink, or another non-regular file. CI runs on `bot/**` branches. See `docs/modules/gates.md`.
- Fresh-user onboarding and packaging (`582b87d`, `acbac10`, `dc50619`): `experience init` writes a starter experience document, `experience load` stores one as the journal (keeping stored captures), `experience eligibility` sets eligibility without replacing the journal, `journal --merge` and `@FILE` work, and `applications outcome` records a local outcome. First-run errors say what to do next. `uv sync` installs the `gomjobbar` command (`[build-system]` added). README "Command line from zero" walks a new user from install to outcome, and `tests/test_fresh_user_e2e.py` runs that walk.
- CLI ergonomics and application list views (`ab7bd3b`, `10cb6a4`, `bec373b`): `applications follow-up` skips rejected and withdrawn rows. `--db PATH` selects the journal database for one run; passing it more than once with different paths, or with a parent folder that does not exist, exits non-zero without writing. `applications list` prints each row id, and `applications stage` and `applications outcome` accept `--id` instead of `--url`. Closed rows show no `follow_up_due`. `applications list --closed` shows only closed applications and `--all` adds rows whose stage is rejected or withdrawn; the default list is unchanged. See `docs/modules/applications.md` and `docs/modules/cli.md`.
- B-0001 sim-dogfood walk (this branch): heuristic review keeps journal role dates and stops employer names at the sentence; `applications track` copies company from a matching mailbox lead. Regression tests: `tests/test_b0001_sim_loop.py`.
- Story-shaped cover letters (`bot/story-letters`): offline `cover_letter.md` tells one or two stories (situation, action, outcome) from experiences or projects whose visibility is `resume`, `public`, or unset. A story with no outcome is skipped and the letter asks what the result was. It does not invent an outcome and it does not paste achievement bullets. Review adds suggestions when `cover_letter.md` reads as a fact list. Those suggestions do not change PASS to FAIL. Years, dates, and phone-like groups are not treated as metrics, and a result phrase such as "cleared within a week" counts as an outcome. Optional `situation`, `action`, and `outcome` fields sit on experiences and projects. Experiences also have optional `visibility`. `journal` and `private` experiences and projects stay stored and stay out of the tailored resume, fact sheet, ATS evidence, synthesis roles, review, and model calls. The restricted-input scan still sees them, including matching projects. No new top-level journal key. See `docs/modules/intelligence.md`, `docs/modules/review.md`, and `docs/modules/experience.md`.
- Visibility follow-up (Decision 0034, this branch): hidden roles are dropped before the six-role cap, so they cannot crowd a visible role out of the resume, `matched_roles`, or `draft_roles`. Review does not count a hidden number or employer as evidence. Asks do not draft from a hidden experience. `experience load` folds visibility the same way as `journal --set`. A journal with no visibility fields gets a `## Projects` section in `tailored_resume.md` when a project matches, and project and story text in `fact_sheet.md`. Numeric grounding ignores whole dates, years used as dates, year ranges, and whole phone numbers. The stock-opener warning is the first sentence only. "became routine" counts as an outcome.

- Grounding fix on top of `748b904`: phone matches are limited to one whole number on one line, and neighbouring numbers before or after it stay flagged. Years need date context. Currency scales are compared. The stock-opener check skips common abbreviations. Regression tests: `tests/test_review_grounding_dates.py`.
- Current grounding rule, on top of `d965b63`: only complete, separated ten-digit phone numbers (with an optional `+1`) on one line are exempt. Short phone numbers are no longer exempt, and phone-cue logic has been removed. Unseparated ten-digit quantities are flagged. Numbers that repeat digits from an exempt phone or date are still checked. Currency scale abbreviations allow an optional space. Exempt spans and number occurrences are precomputed once per draft.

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
- The cover-letter skill warning still looks for a comma list or a run of short bullets. A comma-less prose list of tools is not warned. Scanning the whole letter would also flag an ordinary story that names several tools, so that warning stays deferred.
- Heuristic review still flags the posting company's name when the sentence is not explicit target-application phrasing (for example a bare "at Example Corp" that is not "applying for the role at Example Corp"). That base-only case stays deferred. Past-tense and tenure cues still defeat the exemption.

- Review grounding still does not flag a proportional claim written in words, such as "cut costs by half". Grouped international phone formats other than the North American `+1` form may be flagged; this fails closed.
- Next: Tester and Reviewer check the new pinned commit. Do not merge, tag, or release before both pass.

## Next up

1. B-0001 is done on this branch: the offline sim-dogfood walk ran on Alex Example / `alex@example.com` only. Three breaks were fixed with `tests/test_b0001_sim_loop.py`: heuristic review flagged journal role dates; heuristic review treated the next sentence as part of an employer; `applications track` left company empty, so the company cap could not count that row. Checklist `docs/ops/sim-dogfood-checklist.md` now matches stored-lead load and `--no-fetch`. Keep personal journals and real application data outside this repository. The tool does not submit.
2. B-0007: decide whether `synthesize`, `applications track`, and direct Streamlit calls should be gated.
3. B-0013: guided first-run setup in the Streamlit Home.
4. B-0020: decide whether `JOURNAL_DB_PATH` pointing into a missing folder should fail the same way as `--db`.

## Next milestone toward v1.0.0

Decision 0031 moves v1 from scanner work to real use: prepare real application packages with the shipped loop (capture experience, bring in a posting, score and tailor, review the drafts, fill the form, and track the application), and fix the breaks that show up, one at a time. Start with the offline walk on synthetic data (`./scripts/seed-sim-dogfood.sh`, checklist `docs/ops/sim-dogfood-checklist.md`). Keep personal journals and real application data outside this repository. The tool does not submit. Do not reopen scanner work or start frozen features first.

## Checks

```bash
./scripts/ci-local.sh           # ruff + pyright + pytest (+ trufflehog)
./scripts/ci-local.sh podman    # same checks inside python:3.12-bookworm
```

GitHub Actions runs the same lint, type check, tests, and secret scan on pushes to `main` and on `bot/**` branches.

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

- Check the repository's issue list for anything opened after this handoff.

## Explicit non-goals

- Auto-submitting or sending applications.
- Mutating the career-ops user data layer.
- HTML scrapers, JobSpy, Playwright, or logins and cookies.
- Storing personal journals or real application data in this repository.
- Demoting the CLI in favor of UI-only.
