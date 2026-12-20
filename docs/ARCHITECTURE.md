# Gom-Jobbar Grok4 Architecture

**One-line vision:** A synthesized data pipeline from raw skills and experience to machine- and human-readable tailored application materials for a strong fit. Not an autonomous apply agent.

> Naming: practical **Gom Jobbar** (job application synthesis engine). Rigorous evaluation, human-in-the-loop — never auto-submit (Decision 0006).

**Authoritative *why*:** `docs/DECISIONS.md` · index `docs/adr/README.md`  
**Open TBDs:** `docs/OPEN_QUESTIONS.md`  
**Master backlog:** `docs/TODO.md`  
**Module operator + agent docs:** `docs/modules/`  
**MVP operator path:** `docs/ops/runbook-mvp.md`  
**Sim dogfood (no IMAP):** `docs/ops/sim-dogfood-checklist.md` · `./scripts/seed-sim-dogfood.sh`  
**Local CI:** `docs/ops/runbook-ci-local.md` · `./scripts/ci-local.sh`

---

## Current state (2026-09)

Package layout is live (Decision 0010). Core pipeline is implemented end-to-end:

```
Raw Capture (Phase G — Decision 0019; operator Home — Decision 0022)
  • Home drop / Check mail: voice / photo / PDF / file / email → unified `capture_items` inbox
  • Catchbox IMAP still polls → raw_catches **and** email CaptureItems (Phase D bridge)
  • Process/Apply/distill run automatically; inbound is classified as job vs experience
         ↓
Experience Journal (SQLite, raw-first JSON KV — Decision 0002)
         ↓
Job Intake
  • mailbox journal job_leads (primary — Capture Apply / distill; Decision 0016)
  • --job JSON / --job-url (JSON-LD + robust fallback)
  • discover --from-career-ops (pipeline.md, tertiary)
         ↓
Intelligence (gomjobbar/intelligence.py)
  • assess_job_fit — real DSPy + heuristic fallback
  • synthesize_for_job
  • generate_tailored_application / tailor
  • distill_catches (raw → structured experiences / job leads)
         ↓
Artifacts + Career-Ops Interop
  • tailored_resume.md, synthesis JSON, report_seed.md
  • tracker_addition TSV (merge-tracker.mjs consumable)
  • fill_pack.json / fill_pack.md (Phase H — Decision 0020; extends, does not replace)
         ↓
Local files → career-ops PDF/tracker merge → **human** submit (never auto-submit)
```

**Primary interfaces (Decision 0022, 0013 remnant):** the **pipeline** is the product. **UI** (`./run.sh`) is one column: **Home** (drop / check mail / result) plus **Admin** (knobs). No stage sidebar, no job picker, no approve gates. **CLI** (`gomjobbar` / `uv run gomjobbar`) is first-class for the same stages (automation, tests, power users).

---

## Package layering

```
CLI (gomjobbar/cli.py)  +  UI (streamlit_app.py → gomjobbar/ui/simple.py Home+Admin, [ui] extra)
       │
Intelligence / orchestration (gomjobbar/intelligence.py — GomJobbar)
  - assess_job_fit, synthesize_for_job, generate_tailored_application
  - distill_catches, catchbox_poll facade, import_journal
  - asks_identify / fill / create / file / list (Phase C; Decision 0015)
  - capture_land / list / process / apply (Phase G; Decision 0019); land API + PWA (Phase I; Decision 0021)
  - packs_assemble / list / show / write (Phase H; Decision 0020)
  - to_career_ops_tracker_addition, to_career_ops_report_seed
       │
Domain helpers
  - models.py     JournalData, TailoredApplication, Experience, Ask, StickyAnswer, …
  - asks.py       sticky store + gap identify + map ask→fact; Phase E preserve sticky:{id} + miss CTAs; Phase F near candidates (no Jaccard auto-bind, Decision 0018)
  - applications.py journal key `applications`: local stages, fill-page snapshots, stored 5-day follow-up (S4). Nothing is submitted. Career-ops is not this list.
  - capture.py    unified inbox (`capture_items`) land/process/apply (Decision 0019/0021)
  - land_api.py   token-gated POST /land + capture-thin PWA (Decision 0021)
  - packs.py      fill packs + pack modules (Decision 0020); assemble from stickies/facts/capture/tailor
  - importers.py  load_journal_from + format parsers
  - intake.py     list_job_leads, resolve_job_from_lead, parse_job_posting, load_job_from_url, load_discovered_jobs_from_career_ops. `job intake` structures a public posting and can track it. Nothing is submitted.
  - portals.py    LinkedIn guest + freehire read-only search into job_leads (Decision 0025); no login, no apply
  - catchbox.py   IMAP test + message → catch record
  - pdf_render.py local CV/letter PDF + page verify (Decision 0025); career-ops still owns its own PDFs
  - review.py      fresh-context reviewer (Decision 0025); never submits. Company-site research is not in this PR
  - rank.py        batch assess_job_fit over job_leads; --write stores job_rank; never tailors or submits. Rows carry an eligibility label (Decision 0033)
  - gates.py       deterministic location, deadline, freshness, PDF deny-list, title/track, and company-cap checks (Decision 0033). Never submits
  - docs/third_party/ai-job-search/  interview-prep copies (MIT, Decision 0025); not wired
  - job_control.py  LLM timeout / budget / smoke preflight (not a product surface)
  - sim_dogfood.py  dummy journal seed for offline Poll→Handoff (T-0043)
       │
Persistence (gomjobbar/db.py — ExperienceJournalDB)
       │
Config (gomjobbar/config.py — CONFIG from .env)
       │
External
  - career-ops/ (read-only user layer; write only consumable TSV/seeds + fill pack JSON/MD)
  - xAI Grok / Ollama via DSPy + litellm
  - GMX IMAP (catchbox)
```

| Module doc | Path |
|------------|------|
| Catchbox | [modules/catchbox.md](modules/catchbox.md) |
| Intelligence | [modules/intelligence.md](modules/intelligence.md) |
| ATS audit | [modules/ats.md](modules/ats.md) |
| Importers | [modules/importers.md](modules/importers.md) |
| Intake | [modules/intake.md](modules/intake.md) |
| Portal search | [modules/portals.md](modules/portals.md) |
| CLI | [modules/cli.md](modules/cli.md) |
| Applications | [modules/applications.md](modules/applications.md) |
| DB | [modules/db.md](modules/db.md) |
| UI | [modules/ui.md](modules/ui.md) |
| Asks / sticky store | [modules/asks.md](modules/asks.md) |
| Capture / unified inbox | [modules/capture.md](modules/capture.md) |
| Land API + capture PWA | [modules/land_api.md](modules/land_api.md) |
| Fill packs | [modules/packs.md](modules/packs.md) |
| Sim dogfood pack | [modules/sim-dogfood.md](modules/sim-dogfood.md) |
| PDF render + verify | [modules/pdf.md](modules/pdf.md) |
| Drafter review | [modules/review.md](modules/review.md) |
| Eligibility gates | [modules/gates.md](modules/gates.md) |

Thin shim: `gom_jobbar.py` re-exports for old import paths. Entry point: `gomjobbar.cli:main_cli` (`pyproject.toml`).

---

## Relationship to `career-ops/` (primary reference)

Gom-jobbar is **not** a replacement for career-ops. It is a Grok/DSPy intelligence engine designed to coexist:

```
career-ops (sibling)                  gom-jobbar (this repo)
────────────────────────────────────────────────────────────────
cv.md + profile.yml + _profile.md  ◄──  importers (read-only)
pipeline.md                        ◄──  discover / prepare
                                   ──►  tracker_addition TSV
                                   ──►  report_seed.md
A-F + 6-dimension scoring          ◄──  Gom-Jabbar 0–100 (additive map TBD)
"Never auto-submit"                ◄──  Decision 0006 (non-negotiable)
Go dashboard / PDF gen             ◄──  human uses career-ops after review
```

See career-ops `DATA_CONTRACT.md`, `CLAUDE.md`, and its architecture docs. Sacred user layer is never mutated by this tool (Decision 0005).

---

## MVP boundary

**In MVP (closed loop without writing Python):**

Default operator path is the UI (`./run.sh`): drop a note or Check mail. We classify job vs experience, run the latest inbound job, and write local files. Paste the posting only if fetch failed and stored text is thin. CLI verbs remain the same stages.

1. Configure `.env` (LLM + optional GMX).
2. Drop a file / Check mail, or `./scripts/seed-sim-dogfood.sh` for an offline dummy walk (no IMAP). Home picks the seeded user (e.g. `sim`) — do not type a user key first.
3. Sequence (no quizzes): land → process → apply → distill → latest job → tailor → local consumables.
4. Ask once only when the posting cannot be retrieved *and* stored fields are too thin.
5. Local tracker TSV + seeds + fill pack. Human merges into career-ops and submits (never auto-submit). Knobs live in Admin.

**Out of MVP:** Reactive Resume wiring, auto-submit, full ATS expansion, deep eval harness, Go dashboard as a direct consumer, distillation quality research.

Details: [ops/runbook-mvp.md](ops/runbook-mvp.md). Product gaps: [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

---

## Guiding principles (see DECISIONS.md)

- Reuse before building (especially career-ops).
- Human stays in the loop on every submission (0006).
- Raw-first journal persistence (0002); Pydantic for logic (0007).
- Loose file-level career-ops interop (0005).
- Pipeline is the product; UI is Home + Admin (0022); CLI first-class (0013).
- Mailbox journal `job_leads` are the primary job source; Home auto-runs the latest one (0016 amended by 0022).
- Unified capture inbox (`capture_items`) is the intake; Home classifies job vs experience (0019/0022).
- Fill packs assemble with the tailor write; ATS schemas grow as pack modules (0020).
- Phone is a capture-thin PWA land modality into that same inbox (0021).
- Browser field memory (`field_fills`) pre-fills company application pages. Exact identity updates the latest value; an edited assumption becomes its own entry (0023). The extension never submits.
- Application rows live on the journal key `applications`, including the stored 5-day follow-up (S4). Career-ops is not that list. Marking a row submitted does not submit.
- Decisions are authoritative; overturn only via superseding entry (0011 process).
- Portable skills: `/adr`, `/open-questions`, `/docs` (0011).

---

## Forward direction (after Phases B–I)

See **[docs/TODO.md](TODO.md) — Serialized queue**. Snapshot:

1. **Done 2026-09-25 (local UI):** T-0049 assumed daily-usable (Home auto-run); T-0020 send-check; Decision 0023 browser field memory (`field_fills` + extension).
2. **On main already (pulls 29–31, no Feature GO):** niche catalog tier / S/A boost / outreach drafts, T-0049 offline CLI fixes, heuristic identify skill gaps. ATS keyword gap (`ats-audit` / T-0026) is shipped.
3. **Still parked:** HTML scrapers, journal ROI, T-0025, T-0027, T-0028. T-0022 unless a walk dead-ends on URLs; T-0023 until quality demands distill. P3 OQs stay parked. No open P0 unless the operator names one.

For the rationale behind any box above, see `docs/DECISIONS.md`.
