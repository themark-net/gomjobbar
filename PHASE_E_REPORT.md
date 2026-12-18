# Phase E — Asks miss-path UX (implementation report)

> Historical closeout. Product of record: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/TODO.md](docs/TODO.md).

**Branch:** `feat/phase-e-asks-miss-path`  
**HEAD (implementation):** `65addeef8e6a97319781546254a253823e569e34`  
**Base:** `main` @ `fb58857` (dogfood #5)  
**Design cited:** `jobbar-master/design/18`–`22` (`18-PHASE-E-ASKS-MISS-JOURNEY.md` … `22-PHASE-E-DEVBOT-HANDOFF.md`)  
**Decision:** 0017 (ask↔sticky is a state/id map; miss-path is Pick / Create / Continue-warn)  
**Task:** T-0044

## PR

`gh pr create` was **not** run: GitHub CLI is not authenticated (`GH_TOKEN` unset; `gh auth status` → not logged in). Branch **is** on origin.

Open a PR from:

https://github.com/themark-net/gomjobbar/compare/main...feat/phase-e-asks-miss-path?expand=1

or:

https://github.com/themark-net/gomjobbar/pull/new/feat/phase-e-asks-miss-path

After `gh auth login`, from this repo:

```bash
gh pr create --base main --head feat/phase-e-asks-miss-path \
  --title "feat(asks): Phase E miss-path UX (Decision 0017)"
```

## DoD (handoff 22) — all PASS

| # | Check | Result |
|---|--------|--------|
| 1 | Miss row CTAs: stickies exist → primary **Pick sticky**; else primary **Create once**; one primary style; secondary Create/Dismiss | PASS — `miss_primary_cta`; Fit+Tailor miss rows |
| 2 | Pick sticky → `asks fill --sticky-id` (bind id, drafted, map=reuse). No fuzzy | PASS |
| 3 | Create once (+categorize) durable + link by sticky id | PASS (Phase C path, miss entry) |
| 4 | Continue with warn on Fit when open asks remain; clean Approve when `can_approve_clean`. Never auto-submit | PASS |
| 5 | empty / loading / error / needs-judgment | PASS |
| 6 | Empty no job: **Go to Jobs** primary, **Go to Catch** secondary | PASS |
| 7 | Re-identify preserve filed/drafted `sticky:{id}` (keep reuse). NOT fuzzy | PASS |
| 8 | Offline tailor stub: non-empty `tailored_resume.md` from journal experiences when no LLM | PASS |
| 9 | CLI parity; HITL never submit; sacred RO; tests per handoff | PASS |
| 10 | `./scripts/ci-local.sh` green | PASS — ruff, pyright, **127** pytest, trufflehog 0 secrets |

Non-goals respected: no fuzzy expansion, no scrapers, no new sidebar, no career-ops PDF clone, no shell redesign.

## What landed

- `gomjobbar/asks.py` — `should_preserve_sticky_map` / `preserve_sticky_map` on `identify`; `miss_primary_cta`; `fit_approve_primary`; picker helper.
- `gomjobbar/ui/asks_panel.py` — miss CTAs, Pick sticky dialog, empty-no-job, loading captions.
- `gomjobbar/ui/app.py` — Fit continue-with-warn vs clean Approve; no-job Asks routing.
- `gomjobbar/intelligence.py` — `offline_resume_from_experiences`; tailor fallback uses it.
- CLI Advanced expander + `asks fill --sticky-id` help; identify-without-job next = load lead.

## Verify

```bash
./scripts/ci-local.sh
# last run: 127 passed, ruff/pyright clean, trufflehog verified_secrets=0
```
