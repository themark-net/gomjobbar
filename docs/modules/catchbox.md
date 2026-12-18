# Module: gomjobbar.catchbox

**Architecture layer:** Integrations (raw capture)  
**Code:** `gomjobbar/catchbox.py` (parse/test); poll orchestration in `gomjobbar/intelligence.py` (`catchbox_poll`)  
**Related ADR / Decisions:** 0002 (raw-first), 0009 (importers parallel path), 0010 (package), 0019 (Poll email lives on Capture/Home; Catchbox is not a peer product tab)

## Operator

### What it does

Catchbox is the **IMAP poll backend**, not a separate product tab. Product home is Capture / Home (Decision 0019). You send short notes (or forward job leads) to a GMX address; gom-jobbar polls IMAP and appends messages as `raw_catches` **and** email `CaptureItem`s, with Message-ID dedup, threading headers, and full raw email.

### How to run

```bash
# Safe credential check (no journal writes, no deletes)
uv run gomjobbar catch --test

# Inspect stored catches for a user
uv run gomjobbar catch <user> --view

# Poll inbox → append raw_catches (messages left on server by default)
uv run gomjobbar catch <user> --poll
uv run gomjobbar catch <user> --poll --dry-run
uv run gomjobbar catch <user> --poll --limit 20
uv run gomjobbar catch <user> --poll --force   # ignore Message-ID dedup (debug)

# Optional: delete after successful ingest (usually leave off)
uv run gomjobbar catch <user> --poll --delete
```

UI: Streamlit **Capture / Home** — Poll email on the same page as the drop zone (Phase G). Email land also writes a `CaptureItem` (`kind=email`) so the unified inbox lists it with PDF/file/voice/photo.

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| `--test` ok: false, missing user/password | GMX env not set | Set `GMX_IMAP_USER` + `GMX_IMAP_PASSWORD` in `.env` |
| IMAP auth error | Wrong app password / IMAP disabled | GMX account security settings; regenerate app password |
| Poll reports 0 new | Already ingested (dedup) or empty inbox | `--view`; `--force` only for debug |
| Body empty / HTML garbage | MIME edge case | Raw still in `raw_source`; fix later via distill |

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| `GMX_IMAP_USER` | `.env` → `config.py` `gmx_imap_user` | Full email address for IMAP login |
| `GMX_IMAP_PASSWORD` | `.env` → `gmx_imap_password` | App password (never commit) |
| `GMX_IMAP_HOST` | `.env` (default `imap.gmx.com`) | IMAP host |
| `GMX_IMAP_PORT` | `.env` (default `993`) | IMAP SSL port |
| `JOURNAL_DB_PATH` | `.env` → `db_path` | Where raw_catches are persisted with the journal |

## Agent

### Entry points

- `test_catchbox_retrieval()` — readonly IMAP probe; redacts credentials in return dict
- `_extract_catch_from_message(msg_bytes)` — RFC822 → catch record
- `GomJobbar.catchbox_poll(...)` — poll + journal merge + Message-ID dedup (`intelligence.py`)

### Data shapes

Catch record (typical keys): `ts`, `message_id`, `from`, `to`, `subject`, `body`, `raw_source`, `headers`, `in_reply_to`, `references`, `has_attachments`, `size`, `fetched_at`.

Stored under journal dict key **`raw_catches`**: list of catch records.

### Callers / callees

- CLI `catch` → `GomJobbar.catchbox_poll` / `test_catchbox_retrieval`
- Streamlit catch UI → same
- `distill_catches` reads `raw_catches` later

### Invariants

- Prefer leave-on-server; Message-ID dedup is the safety net (Decision raw-first capture).
- Always preserve `raw_source` when parse succeeds.
- Never log raw passwords; test path redacts.

### Extension points

- Folder selection beyond INBOX
- Scheduled poll (cron / external)
- Richer HTML→text

### Do not

- Default to `--delete` in scripts or docs examples
- Store IMAP password outside `.env` / secrets manager
- Drop `raw_source` to “save space” without an ADR
