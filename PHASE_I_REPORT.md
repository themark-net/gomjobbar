# Phase I — Mobile-first capture (implementation report)

> Historical closeout. Product of record: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/TODO.md](docs/TODO.md).

**Branch:** `feat/phase-i-mobile-capture`  
**HEAD (implementation):** `90fa0e2ba9d235ca5fb1cd98f78a61b8ba501119`  
**Base:** `main` @ `ba5dd5c` (Phase H SHIP — Decision 0020)  
**Design cited:** `jobbar-master/design/38`–`42`  
**Decision:** 0021 (phone is a capture-thin PWA land modality into the Phase G store)  
**Task:** T-0048 · **Issue:** [#13](https://github.com/themark-net/gomjobbar/issues/13)

## Client choice

**PWA (design 39 option A)** — default. One static origin (`gomjobbar/mobile/`) served by `gomjobbar capture serve` next to `POST /land`. No app-store framing. JSON land payload is fixture-testable without a physical phone.

Thin native companion (B) is allowed later only if PWA mic/camera/share-sheet blocks dogfood; it must post the **same** land contract. Full Flutter career-system (C) is rejected.

TLS on LAN is an operator reverse-proxy concern; stdlib HTTP is enough for localhost / tailnet dogfood.

## PR

`gh pr create` was **not** run: GitHub CLI is not authenticated (`gh auth status` → not logged in). Branch is pushed to origin.

Open a PR from:

https://github.com/themark-net/gomjobbar/compare/main...feat/phase-i-mobile-capture?expand=1

After `gh auth login`, from this repo:

```bash
gh pr create --base main --head feat/phase-i-mobile-capture \
  --title "feat(capture): Phase I mobile-first capture (Decision 0021)" \
  --body "$(cat PHASE_I_REPORT.md)"
```

Cite issue **#13**. Design **38–42**.

**Implementation commit:** `90fa0e2ba9d235ca5fb1cd98f78a61b8ba501119`

## DoD (handoff 42) — all PASS

| # | Check | Result |
|---|--------|--------|
| 1 | Phone land → CaptureItem (voice/photo/PDF/file; kind; status=landed; provenance `mobile_*`; optional dedupe_key) | PASS — `capture.land` + `land_api.handle_land` |
| 2 | Same Phase G store — Streamlit Capture/Home lists mobile-landed beside upload/email; no parallel mobile journal | PASS — one `capture_items` key; provenance chip `mobile` |
| 3 | Land API or companion write — testable without physical phone (fixture POST / CLI) | PASS — `POST /land` JSON + `capture land --source mobile-fixture` |
| 4 | Auth gate — unauth → FAIL auth; land refused | PASS — no CaptureItem created |
| 5 | Home/store FAIL — unwritable → FAIL; not marked landed | PASS |
| 6 | Retry/dedupe — same dedupe_key no silent double-insert | PASS — existing id + REVIEW |
| 7 | Offline honesty — queued locally ≠ landed until ACK | PASS — PWA copy + tests |
| 8 | Phone UI capture-thin — land + optional peek; no Jobs/Fit/Tailor/Handoff/Packs/Asks primary nav | PASS — `PHONE_PRIMARY_NAV == ()` + HTML grep |
| 9 | Catch→Jobs unchanged in lab | PASS — Process → Apply → Continue to Jobs |
| 10 | Streamlit Capture still works | PASS — drop zone + Poll email + inbox |
| 11 | Land PASS caption points to lab Process→Apply→Jobs | PASS — `LAND_PASS_CAPTION` |
| 12 | Capture/Home + compute tier (G) | PASS — process mobile-landed → stored / honest FAIL |
| 13 | Fill packs (H) still assemble/write; not on phone | PASS — regression + HTML grep |
| 14 | Asks Fit+Tailor; near→Pick; miss CTAs | PASS |
| 15 | Jobs mailbox leads primary | PASS — apply path still writes `job_leads` |
| 16 | HITL / never submit (0006) | PASS |
| 17 | Sacred career-ops RO (0005) | PASS — packs write refuse still in suite |
| 18 | CLI land/list/process/apply parity + `--source mobile-fixture` + `capture serve` | PASS |
| 19 | Non-goals (design 41) | PASS — no second nav, scrapers, fuzzy, auto-submit, Flutter product |
| 20 | Client choice documented | PASS — this report + Decision 0021 |
| 21 | Tests per handoff + `./scripts/ci-local.sh` green | PASS — ruff, pyright, **186** pytest, trufflehog verified_secrets=0 |

## What landed

- `gomjobbar/land_api.py` — token-gated `POST /land`, `GET /peek`, `GET /status`; same `capture.land` persistence
- `gomjobbar/mobile/` — capture-thin PWA (voice/photo/PDF/file, land, peek, pair, honest offline queue)
- `gomjobbar/capture.py` — `dedupe_key`, mobile provenance, land PASS / queued copy
- `gomjobbar/cli.py` — `--source mobile-fixture --dedupe-key`; `capture serve`
- Streamlit Capture provenance chip `mobile`; empty copy “or land from your phone”; Setup land-endpoint chip
- Decision 0021; module docs; T-0048

## Out of Phase I

Second nav world; mobile Jobs/Fit; Flutter career-system product; scrapers/JobSpy/ATS-gap; fuzzy Expansion; auto-submit; packs/Asks on phone; deleting G store or H packs.

## Verify

```bash
./scripts/ci-local.sh
# last run: 186 passed, ruff/pyright clean, trufflehog verified_secrets=0
```
