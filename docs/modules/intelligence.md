# Module: gomjobbar.intelligence

**Architecture layer:** Intelligence / orchestration  
**Code:** `gomjobbar/intelligence.py`  
**Related ADR / Decisions:** 0003 (heuristic fallback; superseded primary path), 0004 (lazy LM), 0005/0006 (career-ops / no auto-submit), 0010 (package + tailored artifacts), 0015 (`asks_*` sticky store), 0016 (mailbox `job_leads` on Apply), 0017 (offline resume stub from experiences), 0019 (capture facade), 0020 (packs facade)

## Operator

### What it does

`GomJobbar` is the main orchestrator: journal CRUD, catchbox poll, capture land/process/apply, job fit assessment, synthesis, full tailored application packages, distill, sticky `asks_*`, fill packs, and career-ops tracker/report seeds. It does not submit applications.

### How to run

```bash
uv run gomjobbar score <user> --job '{"title":"...","description":"..."}'
uv run gomjobbar synthesize <user> --job-url https://...
uv run gomjobbar tailor <user> --job-url https://... --output ./artifacts/job-x --print-tracker
uv run gomjobbar prepare <user> --from-career-ops --artifacts-dir ./artifacts
uv run gomjobbar distill <user> --dry-run
uv run gomjobbar distill <user> --apply
uv run gomjobbar asks list <user>
uv run gomjobbar ats-audit <user> --job-url https://...
uv run gomjobbar rank <user> --source mailbox
uv run gomjobbar rank <user> --write --limit 25
```

### Rank (`gomjobbar rank`)

Scores every stored `job_leads` row with `assess_job_fit` and prints a table plus JSON, best score first. It does not tailor and it does not submit (Decision 0006).

```bash
uv run gomjobbar rank <user>
uv run gomjobbar rank <user> --source mailbox --remote-only --limit 10
uv run gomjobbar rank <user> --source linkedin --write
uv run gomjobbar rank <user> --rescore --write
```

`--source mailbox` also keeps catchbox, email, and imap leads (the sim journal uses `source=catchbox`). `--source all` is the default. `--remote-only` drops a lead whose `remote` flag is false, and a lead with no flag unless the location, title, or description says remote. `--fetch` is off unless you set it. A thin LinkedIn `/jobs/view/<id>` lead is loaded from the guest detail endpoint only. Any other URL uses the polite client (gom-jabbar user-agent, robots.txt, at least 1 second between requests). A failed fetch is a warning and the stored text is still scored.

An unchanged job key (lead id, else `source:portal_id`, else a normalized URL) with the same title, company, description, requirements, and URL is not scored again. `--rescore` forces a new score. `--write` stores the extra journal key `job_rank` (`entries` plus `updated_at`). Without `--write` the journal is left as it was.

The default backend is local Ollama when that model is installed and its name does not end in `:cloud` (`backend` is `ollama:<model>`). Otherwise the row is `heuristic`. `--cloud` is the only path that scores with Grok (`backend` is `grok`). Past `LLM_MAX_CALLS`, remaining rows use the heuristic assessor and are marked `budget_exhausted: true` / `backend: heuristic`. With no LLM backend, every row is heuristic and `budget_exhausted` stays false.

Verdict bands on the 0–100 score: 75 Strong, 60 Good, 45 Moderate, 30 Weak, otherwise Poor.

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| `FAIL` and no rows | No journal for that user | Import a resume or seed the sim journal, then rank again |
| `No job leads.` | The journal has an empty `job_leads` list (exit 0) | Discover or catch a lead, then rank again |
| `warning: skipped corrupt...` | A `job_leads` entry is not an object | Fix that row. The other leads are still scored |
| Every row says `budget` | `LLM_MAX_CALLS` is already spent | Raise `LLM_MAX_CALLS` or accept the heuristic labels. `--rescore` does not add budget |
| A lead you expected is missing | `--source` or `--remote-only` filtered it out | Rank with `--source all` and without `--remote-only` |

LLM: set `GROK_API_KEY` / `XAI_API_KEY` **or** `USE_OLLAMA=true` (+ model/host).

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| Scores look keyword-y / low quality | DSPy path failed → heuristic fallback | Check API key / Ollama; logs via structlog |
| Empty tailored MD | LM error or empty journal | Offline path now writes an **experience stub** (caption “offline stub”). Import/catch first if experiences are missing; re-run with Ollama/Grok for LLM quality. |
| Home says “Not sendable yet” | Draft failed the structural send-check | Read the caption. Usual causes: offline stub, missing `## Summary` / `## Experience`, fewer than two bullets, job title absent, or no journal role/company in the text. Fit score is separate and does not refuse the draft. You still submit. |
| No journal | Wrong user key or empty DB | `journal <user> --get`; check `JOURNAL_DB_PATH` |

### Send-check (T-0020)

`gomjobbar/resume_check.py` attaches `send_check` to every tailor package. Sendable means all five pass:

1. `## Summary` and `## Experience` headings
2. At least two markdown bullets
3. Not an offline stub
4. Job title appears in the draft (skipped when the title is shorter than four characters)
5. A journal experience title or company appears

Home shows `format_send_check` as a caption. It does not block writing local files and it does not submit.

### Cover letter

A letter is one or two stories. Each story is a situation, an action, and an outcome already stored on an experience or a project. Visibility must be `resume`, `public`, or unset. Records marked `journal` or `private` are left out. The offline letter is deterministic and says it is an offline stub. It does not open with "I am writing to apply" or "I am writing about", does not list skills, and does not copy achievement bullets. Numbers stay on the resume unless the stored outcome already includes that number.

When a relevant story has no outcome, that story is skipped. The letter names the role or project and asks what the result was. It does not invent an outcome. The same rules are on the `GenerateTargetedMaterials` cover-letter field, so a model draft is asked to follow them. The model context (`draft_context`) leaves out experiences and projects marked `journal` or `private`, and it lists matching resume or public projects with their story parts, so project stories can be used. Returned `roles` are the visible matches, which is what `matched_roles` and `draft_roles` record. Hidden roles are dropped before that list is cut to six, so a private role cannot push a visible role out. The restricted-input scan still reads every matching hidden role and project, and that scan runs before any model call. Missing-part notes and questions appear only when no complete story was told. The resume stub, fact sheet, and ATS evidence use the same visible set. Unset visibility stays visible. A journal with no visibility fields still gets a `## Projects` section in the offline resume when a project matches, and that project's name, summary, and story text in the fact sheet when they share words with the posting. A non-string visibility is hidden. Asks do not draft an answer from a hidden experience (Decision 0034).

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| `GROK_API_KEY` / `XAI_API_KEY` | `.env` → CONFIG | xAI / Grok auth |
| `USE_OLLAMA` | `.env` | Prefer local Ollama LM |
| `OLLAMA_MODEL`, `OLLAMA_HOST` | `.env` | Ollama target |
| `DEFAULT_MODEL` | `.env` | litellm model id (default `xai/grok-4`) |
| `TEMPERATURE`, `MAX_TOKENS` | `.env` | Generation knobs |
| `CAREER_OPS_PATH` | `.env` | Sibling career-ops for discover/import |
| `JOURNAL_DB_PATH` | `.env` | SQLite path |
| `LLM_MAX_CALLS` | env → `JobControl.max_llm_calls` | Rank stops calling the LM after this many calls (default 6) and labels the rest heuristic |

Lazy LM: `GomJobbar.lm` property calls `configure_llm()` only on first intelligence use (Decision 0004).

## Agent

### Entry points

| Method | Role |
|--------|------|
| `get_journal` / `update_journal` | Persistence facade |
| `catchbox_poll` | IMAP → raw_catches |
| `assess_job_fit` | DSPy fit score (+ `_heuristic_assess` fallback) + `ats_audit` |
| `rank_leads` (`gomjobbar/rank.py`) | Batch `assess_job_fit` over `job_leads`. Skip unchanged keys. `--write` stores `job_rank`. No tailor, no submit |
| `ats_audit` | Deterministic keyword coverage vs journal (T-0026, no LLM) |
| `synthesize_for_job` | Tailored summary/bullets/themes/gaps |
| `generate_tailored_application` | Full package + resume MD + cover + `fact_sheet_draft` + qa. REVIEW when every matching role has no sentence (fact sheet draft stays empty). FAIL when the resume, letter, or fact sheet hits the banned-term scan. |
| `offline_resume_from_experiences` | Heuristic non-empty `tailored_resume.md` stub when LLM is down (Phase E) |
| `offline_cover_letter` | Heuristic `cover_letter.md` from one or two stories (situation, action, outcome) on resume-visible experiences or projects. Labeled as an offline stub. Does not paste achievement bullets. If no story is complete, the letter names the missing part and asks. |
| `build_fact_sheet` (`gomjobbar/fact_sheet.py`) | Offline `fact_sheet.md`. Journal wording and posting requirements only. No LLM. |
| `send_check` / `format_send_check` | Structural sendable/not-sendable on the tailor package (`resume_check.py`, T-0020). Advisory. |
| `distill_catches` | raw_catches → experiences / journal `job_leads` (Apply is HITL) |
| `import_journal` | Importer facade |
| `to_career_ops_tracker_addition` | Tracker row dict |
| `format_tracker_addition_tsv` | TSV line |
| `to_career_ops_report_seed` | Markdown seed for career-ops reports |

### Data shapes

- Journal: raw dict (Decision 0002); logical shape via `JournalData`
- Assessment: `overall_score`, `skills_match`, `reasoning`, `recommendations`, `missing_skills`, `strength_areas`, …
- `TailoredApplication` (`models.py`): `targeted_resume_md`, `tracker_addition`, `career_ops_report_seed`, nested assessment/synthesis fields

### Callers / callees

- CLI and Streamlit → `GomJobbar`
- Uses: `db`, `importers.load_journal_from`, `intake.*`, `catchbox._extract_catch_from_message`, DSPy `Predict` signatures defined inline

### Invariants

- Never auto-submit applications (0006). `generate_tailored_application(..., generate_outreach=True)` adds draft text only; `submitted` stays false.
- `rank` never calls tailor or apply. `submitted` on the rank report stays false. `job_rank` is an extra journal key (Decision 0002), written only with `--write`.
- Niche platform boost is applied once inside `assess_job_fit` (+3 tier S, +2 tier A, and only when the unboosted score is >= 50). `synthesize_for_job` reuses that assessment and must not add the boost again. See `docs/modules/niche_sources.md`.
- Do not write career-ops sacred user files (0005).
- Heuristic assess is fallback only (0003 superseded note).
- With no LLM backend, heuristic `missing_skills` is the ATS required terms the journal does not evidence (posting display text, T-0026). Preferred-only misses are omitted. DSPy `missing_skills` is left as the model returned it. The journal is not edited to fill a gap.
- Truthful to journal/raw_catches — no fabrication in prompts/signatures.

### Extension points

- New DSPy Signatures as methods on `GomJobbar` or extracted modules under package
- Richer prepare orchestration (batch UX)
- Send-check rules live in `resume_check.py` (OQ-0004 answered). Do not add an LLM judge there.

### Do not

- Re-monolith into `gom_jobbar.py` (0010)
- Call external apply/automation that submits for the user
- Normalize journal on DB write in a way that breaks Decision 0002 test contract
