# Module: gomjobbar.land_api

**Architecture layer:** Domain helpers (thin land HTTP + capture PWA)  
**Code:** `gomjobbar/land_api.py` · PWA `gomjobbar/mobile/` · CLI `gomjobbar capture serve`  
**Related ADR / Decisions:** 0021 (phone = capture-thin PWA), 0019 (same CaptureItem store), 0005 (sacred RO), 0006 (never auto-submit), 0013 (CLI first-class)

## Operator

### What it does

Token-gated land API. The page at `:8765` takes one file (any type) or a pasted job URL. The inbox lists landed files and job links already in the journal (including mail pulls) with **Open job page**. That opens the posting so the browser extension can pre-fill. It does not submit. Extension folder is shown on the page (`gomjobbar/browser`).

### How to run

```bash
# Pair once
# in .env: GOMJOBBAR_LAND_TOKEN=a-long-random-string
uv run gomjobbar capture serve USER --host 0.0.0.0 --port 8765
# Phone browser: http://<lab-host>:8765  → paste token in Pair settings

# Fixture land without a phone (same store)
uv run gomjobbar capture land USER --file ./note.wav --source mobile-fixture --dedupe-key phone-1
uv run gomjobbar capture list USER
```

JSON land body: `{kind, filename, title, source, device, dedupe_key, bytes_b64}`.

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| FAIL auth | missing/wrong token | paste `GOMJOBBAR_LAND_TOKEN` in PWA pair settings |
| FAIL user-space home | journal parent missing / unwritable | Setup on lab; fix `JOURNAL_DB_PATH` |
| FAIL store write | disk / DB | retry; item not marked landed |
| REVIEW duplicate | same `dedupe_key` | existing id shown; not a second row |
| Queued locally | offline | wait for host ACK — do not treat as landed |
| Peek FAIL | network | land ACK still comes from host; peek is secondary |

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| `GOMJOBBAR_LAND_TOKEN` | `.env` → CONFIG `land_token` | shared secret; empty = unpaired FAIL |
| `GOMJOBBAR_LAND_HOST` | `.env` → `land_host` | bind host (default `127.0.0.1`) |
| `GOMJOBBAR_LAND_PORT` | `.env` → `land_port` | bind port (default `8765`) |
| `GOMJOBBAR_LAND_USER` | `.env` → `land_user` | journal user for `capture serve` |
| journal key `capture_items` | same as Capture (0019) | durable inbox — **no** mobile-only DB |

## Agent

### Entry points

- `dispatch` / `handle_land` / `handle_peek` / `check_auth` / `serve_land`
- `LandContext(db, user_key, token)`
- CLI `_cmd_capture` `serve` · UI Setup “Mobile land endpoint” chip / Retest land endpoint

### Data shapes

POST `/land` → CaptureItem (`status=landed`, provenance.source `mobile_*`, optional dedupe_key). GET `/peek` last N of the **same** list. GET `/status` READY or FAIL + next.

### Callers / callees

PWA / fixture POST / CLI serve → `land_api.dispatch` → `capture.land` → `ExperienceJournalDB`. Streamlit `page_catch` reads the same `capture_list`.

### Invariants

- Unauth land creates zero CaptureItems (0021).
- Home/store FAIL → `landed=False`.
- Same dedupe_key → existing row or REVIEW, never silent double-insert.
- Queued locally ≠ landed (copy lock).
- Phone has no primary Jobs/Fit/Tailor/Handoff/Packs/Asks nav (`PHONE_PRIMARY_NAV == ()`).
- HITL never submit (0006). Sacred career-ops RO (0005).

### Extension points

- Reverse-proxy TLS in front of `capture serve` for phone HTTPS.
- Thin native companion posting the same JSON (only if PWA media blocks dogfood).

### Do not

- Add phone Jobs/Fit/Packs primary routes
- Auto-Process / auto-Apply / auto-submit on land
- Invent a mobile-only journal
- Resurrect Flutter career-system product framing
