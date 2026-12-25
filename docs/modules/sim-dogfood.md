# Module: gomjobbar.sim_dogfood

**Architecture layer:** Ops / fixtures (not a pipeline stage)  
**Code:** `gomjobbar/sim_dogfood.py`, `scripts/seed-sim-dogfood.sh`, `tests/fixtures/sim_dogfood_*.json`  
**Related ADR / Decisions:** 0002 (raw journal JSON), 0005 (career-ops RO), 0006 (never submit), 0015 (stickies on journal keys), 0016 (mailbox `job_leads`)  
**Operator walk:** [ops/sim-dogfood-checklist.md](../ops/sim-dogfood-checklist.md)

## Operator

### What it does

Loads dummy Alex Example fixtures into a **sim** journal DB so Poll → Distill → Jobs → Fit → Tailor → Handoff can be walked **without live IMAP**. Job-forward catches and `job_leads` are pre-applied; sticky why-us / work-auth / compensation / behavioral answers seed Phase C Asks.

### How to run

```bash
./scripts/seed-sim-dogfood.sh
./scripts/seed-sim-dogfood.sh --force
uv run python -m gomjobbar.sim_dogfood --print-role 0
export JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db
uv run gomjobbar leads list sim
JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db ./run.sh   # UI user key: sim
```

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| refused operator DB / user `default` | safety guard | default path + `sim`, or `--force` |
| already seeded | idempotent skip | `--force` to replace |
| Jobs empty in UI | wrong DB or user key | `JOURNAL_DB_PATH` + Setup user `sim` |
| job load uses stored fields | sim leads already have a Fit-ready description | expected; `--no-fetch` skips HTTP |

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| `--db` / `DEFAULT_DB_PATH` | CLI / `sim_dogfood.py` | SQLite file; default `artifacts/sim-dogfood/journal.db` |
| `--user` / `DEFAULT_USER_KEY` | CLI | journal row key; default `sim` |
| `--force` | CLI | replace existing row; also overrides production-path guard |
| `JOURNAL_DB_PATH` | `.env` → CONFIG | must point at the sim DB when using CLI/UI after seed |
| fixtures | `tests/fixtures/sim_dogfood_journal.json`, `sim_dogfood_roles.json` | dummy journal + Fit/Tailor postings |

## Agent

### Entry points

- `load_journal_fixture() -> dict`
- `load_roles() -> list[dict]`
- `seed_sim_dogfood(db_path, user_key, *, force) -> dict`
- `main(argv=None) -> int` — `python -m gomjobbar.sim_dogfood`

### Data shapes

- Journal: experiences, skills, education, raw_catches, job_leads, sticky_answers, sticky_categories (Decision 0002 raw JSON; 0015 extra keys).
- Roles: `{id, title, company, url, description, requirements}` matching lead `source_url`s.

### Callers / callees

`scripts/seed-sim-dogfood.sh` → `python -m gomjobbar.sim_dogfood` → `ExperienceJournalDB.insert_or_update`. The dogfood test file lives in gomjobbar-ops. General tests here may still call `seed_sim_dogfood`. Does not call IMAP, `load_job_from_url`, or career-ops.

### Invariants

- Dummy names only (`Alex Example`, `@example.com`).
- Default path is not `gomjobbar_journal.db`; default user is not `default`.
- Idempotent without `--force`; `--force` replaces.
- No sacred career-ops writes; Handoff still never submits (0005/0006).
- Scrapers / JobSpy / ATS-gap stay frozen.

### Extension points

- More dummy roles in `sim_dogfood_roles.json` (keep lead URLs in sync).
- Extra stickies/categories on the journal fixture.

### Do not

- Seed the operator `default` journal by default
- Require live IMAP for the pack to work
- Mutate career-ops user-layer files
- Add auto-submit or scraper calls
- Redesign Phase B/C/D UI shell
