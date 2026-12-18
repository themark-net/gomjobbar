# Module: gomjobbar.field_fills

**Architecture layer:** Browser application-field memory  
**Code:** `gomjobbar/field_fills.py`, `gomjobbar/browser/`, routes on `gomjobbar/land_api.py`  
**Related ADR / Decisions:** 0002 (raw journal key), 0006 (never submit), 0018 (Asks/packs still do not Jaccard-bind), 0021 (same land token and `capture serve`), 0022 (library on Admin, not Home), 0023 (this module)

## Operator

### What it does

Stores one latest answer per application-field identity. The browser extension pre-fills those answers on a company site and records edits. It never clicks submit.

### How to run

```bash
# terminal 1 — token required
uv run gomjobbar capture serve <user>

# see what is saved
uv run gomjobbar fills list <user>
```

Load unpacked `gomjobbar/browser` in Chrome. Put the same origin and `GOMJOBBAR_LAND_TOKEN` in the extension options. On the application page, click the toolbar icon.

Admin lists the latest eight fields for the current user.

### Rules

| Situation | Result |
|-----------|--------|
| Same identity (autocomplete token, or kind + normalized label) | Pre-fill. An edit updates the latest value and keeps the previous one (cap 8). |
| One close label, same kind, not ambiguous | Dashed assumption. No write unless you edit. An edit saves **this** field and leaves the source alone. |
| Password, hidden, file, or a secret-like label | Ignored |
| Two close candidates | No assumption |

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| Toast: set the land token | Extension options empty | Paste `GOMJOBBAR_LAND_TOKEN` |
| Toast: not reachable | `capture serve` is not running, or the origin port differs | Start serve; match the origin |
| Field stayed empty | No exact or unambiguous close entry yet | Type it once and leave the field. The next identical field pre-fills. |
| Wrong answer stuck | Latest value was updated | Edit the field again on a page; latest updates |

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| `GOMJOBBAR_LAND_TOKEN` | `.env` / environment | Bearer token for `/fills/match` and `/fills/commit` |
| `GOMJOBBAR_LAND_HOST` | environment | Bind host (keep `127.0.0.1`) |
| `GOMJOBBAR_LAND_PORT` | environment | Default `8765` |
| `JOURNAL_DB_PATH` | environment | Journal that holds `field_fills` |
| Extension origin + token | Chrome extension options | Must match the server |

## Agent

### Entry points

| Symbol | Role |
|--------|------|
| `field_identity` | `ac:{token}` or `q:{kind}:{normalized label}` |
| `match_fields` | Exact, else one assumed candidate, else none |
| `commit_fields` | Create or update latest. Does not write unchanged assumptions. |
| `list_fills` | Newest first |
| `POST /fills/match`, `POST /fills/commit` | Authenticated routes on `capture serve` |

### Invariants

- Journal key `field_fills` only. Do not mirror these into sticky asks automatically.
- Do not Jaccard-bind inside `asks.py` or `packs.py` (Decision 0018).
- Do not add a submit click, a fetch of the employer, or a board scraper here.
- One entry per fingerprint.

### Do not

- Store passwords, card numbers, or SSN-like labels
- Overwrite the source entry when the operator edits an assumption
- Bind the server on a public interface
