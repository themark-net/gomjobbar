# Module: gomjobbar.ui

**Architecture layer:** UI (default operator surface)  
**Code:** `gomjobbar/ui/simple.py` · `gomjobbar/ui/autorun.py` · entry `streamlit_app.py`  
**Related ADR / Decisions:** 0022 (Home + Admin; classify inbound; ask only on retrieve failure), 0013 (pipeline is the product; CLI first-class), 0016 (mailbox `job_leads` primary), 0019 (unified capture inbox), 0020 (fill packs), 0021 (phone land), 0005 (sacred career-ops read-only), 0006 (never auto-submit), 0010 (same backend as CLI)

## Operator

### What it does

One column. Two rooms.

**Home** takes a file drop or Check mail, classifies inbound as a job or as experience, and runs the latest job through tailor + local file write. You do not pick a job, pick bullets, or click Approve at each stage. The only extra question is “paste this posting” when the URL failed **and** stored text is too thin.

**Admin** holds knobs: user key, LM/IMAP retest, CLI snippets, last synthesis JSON.

Unused Phase B–I page functions may still exist in `app.py` for leftover tests; `run()` opens Home.

### How to run

```bash
./run.sh
# equivalent:
uv run --with-editable '.[ui]' streamlit run streamlit_app.py
```

Offline sim: `JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db ./run.sh` — Home picks `sim` if that is the seeded journal. Never auto-submit. File sticky / pack write are journal or local files, not an employer.

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| Paste prompt | URL fetch failed and body &lt; 40 chars | Paste the posting once |
| Mail failed | Bad IMAP | Admin → Retest IMAP; or drop a file |
| Empty Home | No journal / no inbound | Drop a file or seed sim pack |
| Could not prepare materials | LM down | Admin → Retest LM; fallback still writes a stub package |
| Handoff write refused | Dest under `CAREER_OPS_PATH` | Files stay under `artifacts/ui-handoff/` |

## Configuration / variables

Same as CLI / `gomjobbar.config.CONFIG`. Session flags: `gj_admin`, `gj_autoran`, `gj_need_paste` (not persisted).

| Name | Where | Purpose |
|------|-------|---------|
| `GROK_API_KEY` / `USE_OLLAMA` | `.env` | LM |
| `CAREER_OPS_PATH` | `.env` | Discover + read-only cv.md import |
| `GMX_IMAP_*` | `.env` | Catchbox |
| `JOURNAL_DB_PATH` | `.env` | SQLite journal |
| `GOMJOBBAR_USER` | env | Preferred journal key when that row is seeded |
| `GOMJOBBAR_LAND_TOKEN` | `.env` | Phone land; Admin, not Home |

## Agent

### Entry points

- `streamlit_app.py` → `gomjobbar.ui.app.run` → `gomjobbar.ui.simple.run`
- `gomjobbar.ui.autorun.pick_operator_user` / `ingest_inbound` / `load_latest_job` / `write_home_artifacts` (Streamlit-free)
- `gomjobbar.ui.loop.write_consumables` / `derive_loop` (CLI + leftover tests)
- Library panels (`asks_panel`, `packs_panel`) remain for CLI/tests; Home does not render them

### Data shapes

- Home session: `gj_job`, `gj_package`, `gj_written`, `gj_ingest`, `gj_loaded`
- Handoff files: `tracker_addition.tsv`, `report_seed.md`, `tailored_resume.md`, `synthesis.json`, plus `fill_pack.json` / `fill_pack.md` when a pack assembles

### Callers / callees

Operator browser → Streamlit Home → `ingest_inbound` → `capture_process` / `capture_apply` / `distill_catches` → `resolve_job_from_lead` → `generate_tailored_application` → `write_consumables`.

### Invariants

- Never auto-submit (0006).
- Never write career-ops sacred user files (0005); `write_consumables` refuses dest inside `CAREER_OPS_PATH`.
- Do not ask the operator to pick a job or approve each pipeline stage (0022).
- CLI verbs stay; do not rip `gomjobbar/cli.py`.

### Extension points

- Admin knobs only — not Home
- `CLI_BY_PLACE` remains for power-user snippets in Admin

### Do not

- Bring back the eight-place sidebar as the product
- Add a Submit-application control
- Put user-key / retest / smoke flags on Home
- Implement niche scrapers, JobSpy, or ATS-gap expansion in this UI module
- Normalize journal on DB write (Decision 0002)
