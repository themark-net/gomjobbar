# Module: gomjobbar.packs

**Architecture layer:** Domain helpers (fill packs / emerging ATS modules)  
**Code:** `gomjobbar/packs.py` · UI `gomjobbar/ui/packs_panel.py` on Handoff · CLI `gomjobbar packs …`  
**Related ADR / Decisions:** 0020 (fill packs + pack modules), 0002 (raw JSON extra keys), 0005 (sacred RO), 0006 (never auto-submit), 0013 (UI default; CLI first-class), 0015 (sticky store), 0018 (near → Pick, no Jaccard auto-bind), 0019 (Capture provenance)

## Operator

### What it does

Assembles a **Fill pack** for this job on this platform from data already in Jobbar: filed stickies, journal facts, Capture evidence ids, and the tailor package. ATS / posting schemas grow as **pack modules** (the atlas emerges). Operator reviews slots, then **writes local files**. Writing is not submitting. `packs write` refuses a pack older than `eligibility.pack_fail_days` (default 14) unless you pass `--override` (Decision 0033).

### How to run

UI (`./run.sh`): Tailor approve → **Handoff** → Fill pack section → Assemble → Pick/Create open slots → Write / refresh consumables.

```bash
uv run gomjobbar packs assemble USER --job-url 'https://boards.greenhouse.io/…' --platform greenhouse
uv run gomjobbar packs assemble USER --job '{"title":"SRE","description":"…"}' --module core_contact --module ats_generic_form
uv run gomjobbar packs list USER
uv run gomjobbar packs show USER
uv run gomjobbar packs write USER --output ./artifacts/ui-handoff/slug/
# open required slots: pass --continue-warn (explicit). Never silent. Never submit.
```

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| No pack yet | Assemble not run | Assemble pack from store |
| FAIL no job | `gj_current_job` unset / no `--job` | Jobs → Use this lead |
| Near stickies (empty value) | Exact fingerprint miss, paraphrase in store | Pick selected — not auto-fill |
| Store: MISS | No sticky and no journal fact | Pick sticky or Create once |
| REVIEW required open | Required slots empty | Pick / Create / Continue with warnings |
| FAIL pack write | Sacred dest or disk | Local `artifacts/` path; nothing was submitted |
| FAIL user-space home | Journal path missing / unwritable | Setup Retest |

Filing or writing a pack does **not** submit an application. Handoff still writes local TSV/seeds **plus** `fill_pack.json` / `fill_pack.md`.

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| journal keys `fill_packs`, `pack_modules` | journal JSON blob (`JOURNAL_DB_PATH`) | Durable packs + grown modules (Decision 0020 / 0002) |
| starter modules in `packs.STARTER_MODULES` | `gomjobbar/packs.py` | `core_contact`, `work_auth`, `ats_generic_form`, `ats_greenhouse_basics`, … |
| `CAREER_OPS_PATH` | `.env` | Write refused inside this tree (0005) |

## Agent

### Entry points

- `assemble`, `set_platform`, `set_modules`, `add_module`, `pick_slot`, `mark_reviewed`, `list_packs`, `show_pack`, `write_pack`
- `GomJobbar.packs_assemble|list|show|write|pick|set_platform|set_modules|add_module`
- CLI: `main_cli` → `packs` subcommands
- UI: `render_fill_pack` on `page_handoff`; optional Tailor CTA “Assemble fill pack on Handoff”

### Data shapes

FillPack: `id`, `job_id`, `platform` (`greenhouse`\|`lever`\|`ashby`\|`workday`\|`generic`\|`unknown`), `module_ids`, `status` (`draft`\|`reviewed`\|`written`\|`failed`), `slots`, `provenance`, `consumable_paths`.

PackSlot: `slot_key`, `prompt_text`, `required`, `value_text`, `source` (`sticky`\|`fact`\|`capture`\|`tailor`\|`operator`\|`empty`), `source_refs` (`sticky:{id}` / `capture:{id}` / fact refs), `map_status` (`reuse`\|`miss`\|`conflict`\|`fact`\|`near_pending`), `map_candidates`.

PackModule: `id`, `name`, `version` (packs pin version at assemble), `platform_affinity`, `slot_defs`, `created_from`.

### Callers / callees

UI Handoff and CLI → `GomJobbar.packs_*` → `packs.py` → `asks.map_ask` / `ExperienceJournalDB.insert_or_update` → `write_consumables` (pack JSON/MD **alongside** TSV/seed/resume).

### Invariants

- Durable write is journal keys, not session (0002 / 0020).
- Never write career-ops sacred files (0005).
- Never auto-submit (0006). Write pack ≠ submit. No Submit control on Handoff.
- No new primary nav place (0013 / design 34).
- Near never writes slot value without Pick / Create (0018).
- Open required slots: Write FAIL unless explicit Continue-warn.
- Existing handoff three (`tracker_addition.tsv`, `report_seed.md`, `tailored_resume.md`) stay; packs extend them.
- Capture/Home, inline Asks, mailbox Jobs remain.

### Extension points

- New starter or operator `add_module` rows — that **is** atlas growth.
- Journal pack-history chrome — not H0 required.

### Do not

- Add sidebar “Packs” / “Atlas” / “Forms”
- Scrape live ATS HTML/API to build modules
- Fuzzy-auto-fill slots from Jaccard
- Auto-submit / Playwright apply / “send to Greenhouse”
- Replace handoff TSV/seed/MD
- Delete Capture or Asks

## Architecture link

Domain helper under Intelligence in `docs/ARCHITECTURE.md`. Consumables still land on Handoff.
