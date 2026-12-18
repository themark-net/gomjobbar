# Module: gomjobbar.db

**Architecture layer:** Persistence  
**Code:** `gomjobbar/db.py`  
**Related ADR / Decisions:** 0002 (raw JSON round-trip), 0007 (Pydantic not on write path)

## Operator

### What it does

SQLite key-value store for Experience Journals. One row per `user_key`; payload is a JSON text blob.

### How to run

No direct CLI. Used under every journal/intelligence command. Default file: `gomjobbar_journal.db` under the data folder (gitignored via `*.db`). Set `GOMJOBBAR_DATA_DIR` to choose that folder. When it is unset, the folder is `${XDG_DATA_HOME:-$HOME/.local/share}/gomjobbar`. `JOURNAL_DB_PATH`, when set, is the database file and wins over the data folder. Capture blobs stay in `capture_blobs/` next to the database file.

```bash
uv run gomjobbar journal <user> --get
uv run gomjobbar journal <user> --set '{"skills":["Python"],"experiences":[]}'
```

Tests use `ExperienceJournalDB(":memory:")`. Simulation dogfood (dummy user `sim`, no IMAP): `./scripts/seed-sim-dogfood.sh` writes `artifacts/sim-dogfood/journal.db` — see [sim-dogfood.md](sim-dogfood.md) and [ops/sim-dogfood-checklist.md](../ops/sim-dogfood-checklist.md).

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| Empty get | wrong user_key or different db_path | Align `GOMJOBBAR_DATA_DIR` or `JOURNAL_DB_PATH` with the file you mean |
| Cannot open or create the journal | data folder missing permissions | Point `GOMJOBBAR_DATA_DIR` or `JOURNAL_DB_PATH` at a writable directory |
| Corrupt JSON | manual DB edit | restore backup; re-import |

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| `GOMJOBBAR_DATA_DIR` | process env, then `<data-dir>/.env` | Data folder. Default `${XDG_DATA_HOME:-$HOME/.local/share}/gomjobbar` |
| `JOURNAL_DB_PATH` | process env, else `.env` → CONFIG `db_path` | SQLite file. Wins over the data folder. Default `<data-dir>/gomjobbar_journal.db` |
| constructor `db_path` | `ExperienceJournalDB(db_path)` | Override (tests use `:memory:`) |

## Agent

### Entry points

- `ExperienceJournalDB.insert_or_update(user_key, data)`
- `get`, `delete`, `session` (batch CM, lightly used)

### Data shapes

Table `journals(user_key PRIMARY KEY, data TEXT, updated_at TEXT)`.  
`data` = `json.dumps` of caller dict **without** Pydantic normalization (0002).  
Phase C extra keys (Decision 0015): `asks`, `sticky_answers`, `sticky_categories` — still raw JSON, not new tables.  
Phase G extra key (Decision 0019): `capture_items` — unified inbox; blobs in `capture_blobs/` next to the DB file. Phase I phone land writes the **same** key with provenance `mobile_*` (Decision 0021) — no second DB.

### Callers / callees

`GomJobbar` only consumer in normal paths. Public re-export from `gomjobbar` package.

### Invariants

- Exact round-trip of caller-supplied JSON for tests and raw fidelity.
- Do not run JournalData validation on insert.

### Extension points

- Migrations / secondary indexes only with care (still KV-first)
- `session()` for multi-statement batches

### Do not

- Normalize skills/experiences on write
- Commit real journal DBs or `capture_blobs/` with secrets to git
