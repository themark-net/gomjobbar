# Module: gomjobbar.capture

**Architecture layer:** Domain helpers (unified inbox / store)  
**Code:** `gomjobbar/capture.py` · UI `gomjobbar/ui/simple.py` (Home drop / Check mail) · CLI `gomjobbar capture …`  
**Related ADR / Decisions:** 0019 (unified capture inbox), 0022 (Home auto process/apply; classify job vs experience), 0021 (phone land modality), 0002 (raw JSON extra key), 0005 (sacred RO), 0006 (never auto-submit), 0009 (importers used from Process), 0013 (CLI first-class), 0016 (mailbox `job_leads` from Apply)

## Operator

### What it does

One inbox for voice, photo, PDF, file, and email. **Land** writes a durable `CaptureItem`. **Process** extracts text. **Apply** writes journal experiences and/or `job_leads`. Home (Decision 0022) runs process + apply without a preview quiz; CLI `capture apply` still requires `--confirm`. Inbound is classified as a job lead or as experience — the operator does not pick the bucket.

### How to run

UI (`./run.sh`): Home drop zone + **Check mail**. No sidebar Capture place.

```bash
uv run gomjobbar capture land USER --file ./note.pdf
uv run gomjobbar capture land USER --file ./note.wav --source mobile-fixture --dedupe-key phone-1
uv run gomjobbar capture land USER --email-fixture "Senior Go https://boards.greenhouse.io/acme/jobs/1"
uv run gomjobbar capture list USER
uv run gomjobbar capture process USER --id cap_01
uv run gomjobbar capture apply USER --ids cap_01 --confirm
uv run gomjobbar capture serve USER   # land API + capture-thin PWA
uv run gomjobbar catch USER --poll   # still lands email items + raw_catches bridge
```

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| FAIL user-space home | `JOURNAL_DB_PATH` parent missing / unwritable | Fix path/permissions; Setup → Retest. Drop zone disabled. |
| FAIL store write | disk / DB write error | Retry; item not marked stored/consumed |
| FAIL compute tier | smoke / budget / timeout / missing STT or OCR | Setup Retest; unset `GOMJOBBAR_SMOKE`; raise limits; retry Process. Item stays landed. |
| REVIEW offline stub | text-layer PDF / local import (no LM) | Honest caption — not full LM quality. Apply still allowed. |
| needs_judgment | thin extract | Edit extract or retry Process |
| Apply without confirm | HITL gate | `--confirm` / review checkbox. Not submit. |
| FAIL auth (phone) | unpaired / wrong token | set `GOMJOBBAR_LAND_TOKEN`; pair PWA |
| REVIEW duplicate | same client `dedupe_key` | existing id; not a second insert |

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| journal key `capture_items` | journal JSON blob (`JOURNAL_DB_PATH`) | Durable inbox (Decision 0019 / 0002) |
| `capture_blobs/` | sibling dir next to journal DB | Raw bytes for file/pdf/voice/photo |
| `JOURNAL_DB_PATH` | `.env` → CONFIG `db_path` | User-space home; land refused if unwritable |
| `GOMJOBBAR_SMOKE` / `LLM_MAX_CALLS` / `LLM_TIMEOUT_SEC` | `.env` / JobControl | Compute-tier block for STT/OCR / full-tier |
| `GMX_IMAP_*` | `.env` | Poll email → kind=`email` + `raw_catches` bridge |
| `GOMJOBBAR_LAND_TOKEN` | `.env` | Phone land API pairing (Decision 0021) |
| provenance.source `mobile_*` | CaptureItem | Phone/fixture land; listed as `mobile` chip |

## Agent

### Entry points

- `land` / `list_items` / `process` / `preview_apply` / `apply` / `bridge_raw_catches` / `home_status` / `find_by_dedupe_key`
- `GomJobbar.capture_land` / `capture_list` / `capture_process` / `capture_apply`
- CLI `_cmd_capture` · UI `page_catch` · land API `handle_land`

### Data shapes

CaptureItem keys: `id`, `kind` (`voice|photo|pdf|file|email`), `status` (`landed|processing|stored|needs_judgment|consumed|failed`), `title`, `snippet`, `blob_ref`, `text_extract`, `provenance` (incl. `source`, optional `dedupe_key` / `device`), `compute_tier` (`full|offline_stub|blocked`), `links`, `error`, `next_hint`.

### Callers / callees

UI/CLI → `GomJobbar.capture_*` → `capture.py` → `ExperienceJournalDB` + `importers.load_journal_from` (Process). Email poll: `catchbox_poll` → `bridge_raw_catches`. Apply writes `experiences` / `job_leads` (Jobs reads via `list_job_leads`).

### Invariants

- Land is durable or FAIL store/home — no session-only captures (design 31).
- Same `dedupe_key` does not silently double-insert (0021).
- Process blocked → status stays `landed`, not `stored`.
- Apply requires confirm; never auto-submit (0006).
- Sacred career-ops files are not written (0005).
- Jaccard/fuzzy sticky Expansion is out of scope (0018). Capture land ≠ sticky bind.
- Phone lands into this store only — no mobile-only journal (0021).

### Extension points

- Optional STT/OCR backends for voice/photo (today: missing tool → FAIL compute).
- Reprocess-with-full-tier when LM is READY.

### Do not

- Restore Import|Catchbox|Distill as three peer product tabs
- Silent full-tier claims for offline stub extract
- Scrape-to-inbox / JobSpy / standalone ATS atlas (Phase H packs consume this inbox; they are not a second drop zone)
- Auto-submit
- Parallel mobile journal or phone Jobs/Fit nav (Decision 0021)
