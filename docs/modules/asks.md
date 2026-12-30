# Module: gomjobbar.asks

**Architecture layer:** Domain helpers (career-data store)  
**Code:** `gomjobbar/asks.py` · UI `gomjobbar/ui/asks_panel.py` · CLI `gomjobbar asks …`  
**Related ADR / Decisions:** 0015 (journal JSON stickies), 0017 (id/state map + miss-path CTAs), 0018 (near candidates / no Jaccard auto-bind), 0002 (raw round-trip), 0005 (sacred RO), 0006 (never auto-submit), 0007 (Pydantic not on write), 0013 (inline on Fit/Tailor; CLI first-class)

## Operator

### What it does

Identifies application prompts for **this job** from score gaps + posting signals, fills drafts from sticky answers or journal facts, and **files** operator-approved wording into a durable store that grows with new categories. Inline on Fit and Tailor — not a new sidebar place.

Phase E miss-path: Store: MISS rows get **one primary CTA** (Pick sticky when stickies exist, else Create once). Pick binds by sticky id (`asks fill --sticky-id`). Re-identify **preserves** filed/drafted `sticky:{id}` maps (Decision 0017) — not fuzzy text match. Fit with open misses uses explicit **Continue with open asks**. Empty no-job routes Go to Jobs / Go to Capture.

Phase F map quality (Decision 0018): exact fingerprint (1 hit) may auto-reuse. Jaccard/near **never** auto-binds. When exact misses and near stickies exist, `map_candidates` is populated and the Fit+Tailor row shows a **Near stickies** strip — Pick selected binds `sticky:{id}`. Fill without `--sticky-id` on near-only → FAIL + next. Work-auth paraphrase (`Work authorization / visa?` vs `Are you authorized to work remotely…`) is a required near candidate (issue #7 / design 27b). Fuzzy Expansion stays PARK.

Post–Phase I regression (issue #15, design `43`–`45`, Phase E design `18`–`22`): `tests/test_asks_miss_regression.py` locks identify → honest MISS (no fuzzy) → Pick by `sticky:{id}` or Create-once on the exact ask prompt → re-identify preserves filed and drafted ids. CLI uses the same verbs. Miss rows stay **Pick sticky** (when stickies exist) or **Create once** (one primary). Scrapers, fuzzy Expansion, sim-dogfood pack, offline tailor, and Phase J stay out.

### How to run

UI (`./run.sh`): Fit → Asks panel (gap-driven) → Tailor → File sticky beside artifacts.

```bash
uv run gomjobbar asks identify USER --job '{"title":"SRE","description":"..."}'
uv run gomjobbar asks fill USER --from-store --ask-id ASK --sticky-id STY
uv run gomjobbar asks create USER --category why-us --text "…" --prompt "Why this company?"
uv run gomjobbar asks file USER --ask-id ASK
uv run gomjobbar asks list USER
```

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| Empty panel | No gaps/signals for this job | Re-scan / Identify asks |
| Store: MISS (no near) | No sticky and no journal fact | Pick sticky (if store has any) or Create once + category |
| Near stickies strip | Exact miss, paraphrase/near hits | Pick selected (binds id) — not auto-fill; or full Pick / Create |
| FAIL fill without `--sticky-id` | Only near candidates | Pass `--sticky-id` / Pick / Create |
| REVIEW two stickies | Near-duplicate answers | Pick A/B or edit |
| FAIL file | Empty draft or no category | Create once; retry. Tailor is not marked filed |
| FAIL link sticky | Pick without a selection / missing id | Retry Pick or Create once |
| Fit approve disabled | Open asks | Fill/dismiss or **Continue with open asks** (explicit warn) |
| Empty no job | `gj_current_job` unset | Go to Jobs (mailbox leads) or Capture → Poll/Apply |

Filing a sticky does **not** submit an application. Handoff writes local TSV/seeds plus (Phase H) fill pack files.

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| journal keys `asks`, `sticky_answers`, `sticky_categories` | journal JSON blob (`JOURNAL_DB_PATH`) | Durable store (Decision 0015) |
| `gj_fit_approved` | UI session | HITL Fit gate (not the sticky store) |
| `TailoredApplication.qa_answers` | tailor package | Working drafts only |

## Agent

### Entry points

- `identify` (preserves filed/drafted `sticky:{id}`), `map_ask` (exact vs near), `fill_from_store` (`sticky_id=` required for near), `create_once`, `file_sticky`, `dismiss_ask`, `list_store`, `fit_gate`, `miss_primary_cta`, `should_preserve_sticky_map`, `has_near_candidates`
- `GomJobbar.asks_identify|asks_fill|asks_create|asks_file|asks_list|asks_dismiss`
- CLI: `main_cli` → `asks` subcommands
- UI: `render_fit_asks`, `render_tailor_asks`

### Data shapes

Ask: `id`, `job_id`, `prompt_text`, `prompt_fingerprint`, `source` (`fit_gap`\|`posting_form`\|`behavioral`\|`operator`), `status` (`open`\|`drafted`\|`filed`\|`dismissed`), `mapped_fact_refs`, `draft_text`, `map_status` (`reuse`\|`fact`\|`miss`\|`conflict`), `map_candidates` (near/conflict: id, preview, category, optional score).

StickyAnswer: `id`, `prompt_fingerprint`, `answer_text`, `category_id`, `tags`, `source_ask_ids`, `updated_at`.

Category: `id`, `name`, `created_from` — new names allowed at create-once.

### Callers / callees

UI Fit/Tailor and CLI → `GomJobbar.asks_*` → `asks.py` → `ExperienceJournalDB.insert_or_update` (raw dict).

### Invariants

- Durable write is journal keys, not session, not `qa_answers` alone (0015).
- Never write career-ops sacred files (0005).
- Never auto-submit (0006). File ≠ submit.
- No new primary nav place (0013 / design 08).
- Operate-or-FAIL on identify / fill / create / file / Pick.
- Filed/drafted + valid `sticky:{id}` survive re-identify (0017). Open asks may still exact-fp map.
- Near never writes reuse/draft without Pick / `--sticky-id` (0018).
- `identify` does not draft an answer from an experience marked `journal` or `private` (Decision 0034). A hidden record stays stored and is not quoted.
- One primary CTA per miss row; near strip primary is **Pick selected**; Continue-with-warn only on the Fit gate.
- Post–Phase I miss-path regression (`tests/test_asks_miss_regression.py`, design 43–45) must stay green on tip ≥ `a5a9621`.

### Extension points

- Journal Asks library chrome (OQ-0012) — browse stickies offline the loop; not C0.
- Fuzzy/near-paraphrase expansion is **parked** (design 21 / 26) — near strip is Pick-only, not Expansion.

### Do not

- Add sidebar “Asks” / “Forms”
- Invent asks via JobSpy / ATS-gap scrapers
- Fuzzy-auto-pick a sticky on miss or re-identify
- Silent Jaccard/near auto-fill (`map=reuse` without Pick)
- Treat tailor MD/TSV as the home of answers
- Dump uncategorized answers into `raw_*` as the happy path
- Auto-submit (file/pick ≠ submit)
