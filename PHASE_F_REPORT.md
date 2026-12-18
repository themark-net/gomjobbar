# Phase F — Map quality (implementation report)

> Historical closeout. Product of record: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/TODO.md](docs/TODO.md).

**Branch:** `feat/phase-f-map-quality`  
**HEAD (implementation):** `88170e1a24a347d5d688c0889418b289c12d2f7a`  
**Base:** `main` @ `023502a` (Phase E landed)  
**Design cited:** `jobbar-master/design/23`–`27` + **rev b** `27b-PHASE-F-REV-B-LOCK.md`  
**Decision:** 0018 (near stickies are Pick candidates; Jaccard never auto-binds)  
**Task:** T-0045 · **Issue:** [#7](https://github.com/themark-net/gomjobbar/issues/7)

## PR

`gh pr create` was **not** run: GitHub CLI is not authenticated (`gh auth status` → not logged in). Branch is pushed to origin when this report’s HEAD is on `origin/feat/phase-f-map-quality`.

Open a PR from:

https://github.com/themark-net/gomjobbar/compare/main...feat/phase-f-map-quality?expand=1

After `gh auth login`, from this repo:

```bash
gh pr create --base main --head feat/phase-f-map-quality \
  --title "feat(asks): Phase F map quality — near Pick, no silent auto-bind (Decision 0018)" \
  --body "$(cat PHASE_F_REPORT.md)"
```

Cite issue **#7**.

## DoD (handoff 27) — all PASS

| # | Check | Result |
|---|--------|--------|
| 1 | Stop silent near auto-bind — exact fp 1-hit may auto-reuse; Jaccard/near must **not** | PASS — `map_ask` splits exact vs near |
| 2 | Near candidates on exact miss → `map_candidates`; UI near strip; Pick binds `sticky:{id}` | PASS — Fit+Tailor `_near_row_ctas` |
| 3 | No empty cliff when near exists | PASS — miss + candidates, not bare MISS |
| 4 | Pick binds by id (same path as `asks fill --sticky-id`) | PASS |
| 5 | fill without sticky-id when only near → FAIL+next | PASS — `FAIL_NEAR_FILL_COPY` |
| 6 | Preserve Phase E miss CTAs + filed/drafted `sticky:{id}` | PASS — regressions kept |
| 7 | Fact path (skill/experience) may remain; not sticky fuzzy Expansion | PASS |
| 8 | User-space home FAIL + Next | PASS — `journal_home_health` |
| 9 | Store writes FAIL copy; ask not marked filed | PASS |
| 10 | Compute tier FAIL/REVIEW + offline stub honesty caption | PASS |
| 11 | HITL / never submit (Decision 0006) | PASS |
| 12 | Sacred career-ops RO (Decision 0005) | PASS |
| 13 | Operate-or-FAIL | PASS |
| 14 | CLI parity; Advanced expander note | PASS |
| 15 | Non-goals (design 26) | PASS — no fuzzy Expansion, no scrapers, no new sidebar |
| 16 | Tests + `./scripts/ci-local.sh` green | PASS — ruff, pyright, **136** pytest, trufflehog verified_secrets=0 |

## Rev b acceptance (required)

Identify ask `Work authorization / visa?` with only paraphrase sticky `Are you authorized to work remotely in the United States?`:

- `map_status=miss`, `map_candidates` include that sticky id, **draft empty**, **no silent auto-fill**
- `asks fill` without `--sticky-id` FAILs
- explicit Pick / `--sticky-id` binds `sticky:{id}` → drafted + reuse
- Fit+Tailor near strip reads the same `map_candidates` the library emits (`test_ui_near_strip_reads_library_map_candidates`)
- Fuzzy Expansion stays PARK

Covered by `test_work_auth_paraphrase_cliff_issue_7` and UI source contract tests. GUI-only closed-loop dogfood remains Tester after tip (design 27b).

Near inclusion band (documented in tests): stemmed-content **Jaccard ≥ 0.35** or **ask-coverage ≥ 0.5**. Ranking only — never `map=reuse`.

## What landed

- `gomjobbar/asks.py` — exact vs near `map_ask`; `fill_from_store` refuses near-promotion; store-write FAIL copy
- `gomjobbar/ui/asks_panel.py` — near strip (Pick selected / full list / Create / Dismiss); Pick dialog near-first
- `gomjobbar/cli.py` — identify prints `MISS near:`; fill near-only FAIL
- `gomjobbar/ui/loop.py` / `app.py` / `chrome.py` — home / compute-tier bolts; Advanced expander note
- Decision 0018; module docs; T-0045

## Verify

```bash
./scripts/ci-local.sh
# last run: 136 passed, ruff/pyright clean, trufflehog verified_secrets=0
```
