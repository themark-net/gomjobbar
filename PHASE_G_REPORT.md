# Phase G — Unified capture (implementation report)

> Historical closeout. Product of record: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/TODO.md](docs/TODO.md).

**Branch:** `feat/phase-g-unified-capture`  
**HEAD (implementation):** `6f0f6b7bbd489e92aa773ec5617505e37db0c813`  
**Base:** `main` @ `abf7396` (Phase F landed)  
**Design cited:** `jobbar-master/design/28`–`32`  
**Decision:** 0019 (unified capture inbox; Catch reshapes to Capture/Home)  
**Task:** T-0046 · **Issue:** [#9](https://github.com/themark-net/gomjobbar/issues/9)

## PR

`gh pr create` was **not** run: GitHub CLI is not authenticated (`gh auth status` → not logged in). Branch is pushed to origin.

Open a PR from:

https://github.com/themark-net/gomjobbar/compare/main...feat/phase-g-unified-capture?expand=1

After `gh auth login`, from this repo:

```bash
gh pr create --base main --head feat/phase-g-unified-capture \
  --title "feat(capture): Phase G unified Capture/Home inbox (Decision 0019)" \
  --body "$(cat PHASE_G_REPORT.md)"
```

Cite issue **#9**. Design **28–32**.

## DoD (handoff 32) — all PASS

| # | Check | Result |
|---|--------|--------|
| 1 | One Capture/Home — drop zone + inbox + Poll email; retire Import\|Catchbox\|Distill peer tabs | PASS — `page_catch` title Capture / Home; Distill/Apply expander |
| 2 | Land writes CaptureItem (voice/photo/PDF/file/email) durable inbox | PASS — `capture.land` |
| 3 | No silo dead-ends — one inbox lists all kinds | PASS — land PDF + email fixture share list |
| 4 | User-space home missing/unwritable → FAIL home; land refused; drop zone disabled | PASS — `home_status` + UI early return |
| 5 | Process success → `stored` (or honest offline stub) | PASS |
| 6 | Apply persists experiences / `job_leads`; confirm gate; store-write fail not consumed | PASS |
| 7 | Email path keeps Phase D mailbox leads (raw_catches bridge) | PASS — `bridge_raw_catches` + apply → `list_job_leads` |
| 8–10 | Compute tier capture→store; blocked FAIL stays landed; offline stub honesty | PASS — voice/smoke missing STT; PDF/file `offline_stub` |
| 11 | Jobs mailbox primary; After Apply L>0 → Continue to Jobs | PASS |
| 12 | Asks Fit+Tailor; near→Pick (F); miss CTAs (E); no fuzzy auto | PASS — regressions |
| 13 | Handoff never submit | PASS |
| 14 | Today / empty CTAs point at Capture | PASS |
| 15 | HITL / never submit (Decision 0006) | PASS |
| 16 | Sacred career-ops RO (Decision 0005) | PASS |
| 17 | CLI `capture land\|list\|process\|apply` + Advanced expander | PASS |
| 18 | Non-goals (design 31) | PASS — no ATS atlas, scrapers, fuzzy, auto-submit, new shell |
| 19 | Tests + `./scripts/ci-local.sh` green | PASS — ruff, pyright, **148** pytest, trufflehog verified_secrets=0 |

## What landed

- `gomjobbar/capture.py` — CaptureItem store on journal `capture_items`; land/list/process/apply; home gate
- `gomjobbar/ui/app.py` — Catch reshaped to Capture/Home (url_path `catch`)
- `gomjobbar/cli.py` — `capture` verbs; existing `import`/`catch`/`distill` kept
- `gomjobbar/intelligence.py` — poll bridges email items; GomJobbar capture wrappers
- Decision 0019; module docs; T-0046

## Out of Phase G

ATS atlas (→ H); scrapers/JobSpy/ATS-gap; fuzzy Expansion; auto-submit; new shell.

## Verify

```bash
./scripts/ci-local.sh
# last run: 148 passed, ruff/pyright clean, trufflehog verified_secrets=0
```
