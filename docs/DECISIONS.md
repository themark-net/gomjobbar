# Gom-Jobbar Grok4 — Decisions Log

**Purpose:** This is the single source of truth for architectural, technical, and process decisions. Every significant choice must be recorded here with explicit rationale and rejected alternatives. This prevents future contributors (human or agent) from re-litigating settled questions or re-implementing rejected designs.

**Mandatory rule for all work:** Before proposing or implementing any change, read this file (and `docs/ARCHITECTURE.md`) in full. Code comments may say "See Decision 0003" but the authoritative text lives here.

**Quick index:** [docs/adr/README.md](adr/README.md) · **Backlog:** [docs/TODO.md](TODO.md) · **Open questions:** [docs/OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)

| ID | Title | Status |
|----|-------|--------|
| 0001 | Single-file Phase 0 module | Superseded by 0010 |
| 0002 | Raw JSON journal round-trip | Accepted |
| 0003 | Heuristic assess stub | Superseded by 0010 (fallback only) |
| 0004 | Lazy LM configuration | Accepted |
| 0005 | Loose career-ops interop | Accepted |
| 0006 | Never auto-submit | Accepted (non-negotiable) |
| 0007 | Pydantic for logic, not DB | Accepted |
| 0009 | Multi-format importers | Accepted |
| 0010 | Package + tailored artifacts | Accepted |
| 0011 | Portable ADR/OQ/Docs skills | Accepted |
| 0012 | Local CI before GitHub Actions | Accepted |
| 0013 | Pipeline is the product; UI default for operators; CLI first-class option | Accepted |
| 0014 | Keep career-ops as optional third-party complement | Accepted |
| 0015 | Sticky application-prompt answers live in journal JSON keys | Accepted |
| 0016 | Mailbox / journal `job_leads` are a first-class Jobs source | Accepted |
| 0017 | Ask↔sticky linkage is a state/id map; miss-path is Pick / Create / Continue-warn | Accepted (near auto-reuse amended by 0018) |
| 0018 | Near stickies are Pick candidates; Jaccard never auto-binds | Accepted |
| 0019 | Unified capture inbox (`capture_items`) is the intake home | Accepted |
| 0020 | Fill packs live on the journal; ATS schemas grow as pack modules | Accepted |
| 0021 | Phone is a capture-thin PWA land modality into the Phase G store | Accepted |
| 0022 | One-surface auto-run; ask only on real failure | Accepted |
| 0023 | Browser field memory, not board scrapers | Accepted |
| 0024 | Ask only for information the journal does not have | Accepted |
| 0025 | Operator-directed ai-job-search port | Accepted |
| 0026 | Portfolio site template moved to its own repo | Accepted |
| 0027 | Fail closed on restricted drafts | Accepted |
| 0028 | Defer redirect and private-address checks on job fetch | Accepted (deferred) |
| 0029 | Normalize draft scans and count follow-up days locally | Accepted |

**Entry format (use for every decision):**

```markdown
## Decision YYYY-NNN: Short Descriptive Title (YYYY-MM-DD)

**Status:** Accepted | Superseded by YYYY-NNN | Rejected

**Context:** One or two paragraphs describing the situation or question that forced a decision.

**Decision:** Precise statement of what was chosen.

**Rationale:** Why this option. Explicitly call out the strongest 1–3 rejected alternatives and the concrete reasons they were set aside (complexity, test contract, career-ops alignment, time-to-working-CLI, etc.).

**Consequences:** Positive outcomes and ongoing constraints. What future work is now required or forbidden.

**References:** Links to code (gom_jobbar.py:264), retired-code/ files, sibling career-ops/ docs, this plan, git history, or related issues.
```

---

## Decision 0001: Single-file `gom_jobbar.py` module for all Phase 0 logic (2026-05-23)

**Status:** Superseded by 0010 (2026-06-15)

**Context:** The project began with a one-line placeholder `gom_jobbar.py`, a `pyproject.toml` declaring `packages = ["gomjobbar"]`, and a test that did `from gom_jobbar import ExperienceJournalDB, GomJobbar`. We needed to deliver a working, testable, CLI-capable implementation quickly to prove the Python/DSPy/Grok vision and satisfy the "packaging and hygiene" Phase 0 goal in the README and RETIRED_VARIANTS_INVENTORY.md.

**Decision:** Keep the entire implementation (DB class, Pydantic models, lazy LLM config, `GomJobbar` orchestrator, argparse CLI, `main_cli`) inside the single existing `gom_jobbar.py` file. Do not introduce a `gomjobbar/` package directory or split into `cli.py` / `db.py` / `dspy_modules.py` during Phase 0.

**Rationale:**
- A package split would have delayed the first green `pytest` run and the first `gomjobbar journal ...` / `gomjobbar score ...` commands by at least a day of import/path/debugging work.
- The test contract (`ExperienceJournalDB(':memory:')` + exact round-trip shape) and the desire for an immediately runnable `python -m gom_jobbar` + console_script were higher priority than "correct" layout.
- Single-file made surgical edits trivial while we validated the DB, lazy LM, and career-ops notes.
- Rejected alternative "create full `gomjobbar/` package on day one" was set aside because it would have turned a packaging-hygiene task into a restructuring task before any user-visible value existed.

**Consequences:**
- All logic currently lives in one file (~340 lines at the time; grew to ~1812 LOC). This was acceptable only while the intelligence layer was still thin.
- Superseded by Decision 0010: the package refactor happened once real DSPy (assess + synthesize), catchbox, importers, and job intake were live.
- Code comments and the plan must now point readers to Decision 0010 instead of re-debating layout.

**References:** gom_jobbar.py (entire), pyproject.toml (py-modules line), plan.md (Critical Files + Decision 0001), tests/test_basic.py:2, Decision 0010.

---

## Decision 0002: Store raw caller-provided JSON payloads in the journal table (exact round-trip) (2026-05-23)

**Status:** Accepted

**Context:** The only test for the DB (`test_db_operations`) does:
```python
data = {"skills": ["Python"], "experiences": []}
db.insert_or_update("test_user", data)
retrieved = db.get("test_user")
assert retrieved["skills"] == ["Python"]
```
Early versions of `ExperienceJournalDB` normalized everything through `JournalData` + Pydantic on write, which turned the flat list of strings into list of `Skill` objects and broke the assertion.

**Decision:** `insert_or_update` stores `json.dumps(data, default=str)` exactly as the caller supplied it. `get` returns the parsed dict unchanged. Pydantic `JournalData` / `from_dict` normalization is used only inside business-logic paths (future DSPy modules), never on the persistence round-trip.

**Rationale:**
- The test was written as the contract. Changing the contract to force normalization would have required updating the test and all future callers.
- Raw storage is the simplest possible implementation that satisfies the existing test and the "Phase 0 surgical" rule.
- Rejected "always normalize on write" would have made the DB layer do schema evolution work before we had any real schema consumers.

**Consequences:**
- The on-disk representation may contain either the simple test shape or richer shapes later. Callers must be defensive.
- Future importers (LinkedIn JSON, career-ops cv.md parser) will produce the richer shape; the DB will simply store whatever they hand it.
- See Decision 0007 for how Pydantic is still used.

**References:** gom_jobbar.py:144 (insert_or_update), 163 (get), JournalData.from_dict:99, tests/test_basic.py:10-15.

---

## Decision 0003: Heuristic stub in `assess_job_fit` for the entire Phase 0 (2026-05-23)

**Status:** Superseded by 0010 (real DSPy assess) — heuristic retained as **fallback only**

**Context:** We needed a working `gomjobbar score` command that exercised journal loading, CLI parsing, and the overall `GomJobbar` class before the real DSPy intelligence existed. The retired TS `jobFitAssessor.ts` (detailed system prompt + JSON schema + weighted scoring) was available for later porting, but wiring real `dspy.Signature` + structured output + litellm calls would have been the second or third task, not the first.

**Decision:** `assess_job_fit` implements a trivial keyword-overlap heuristic that returns the exact shape expected by the CLI and future real module (`overall_score`, `skills_match`, `reasoning`, `recommendations`, `missing_skills`, `strength_areas`). The docstring and log message explicitly say "Phase 0 stub" and "real DSPy next".

**Rationale:**
- Delivering an end-to-end runnable `score` command in the same sitting as the DB and CLI gave immediate proof that the packaging + lazy LM + career-ops notes were viable.
- The full DSPy port (see TS file for the exact system prompt and 0-100 scoring dimensions) is non-trivial; doing it first would have hidden whether the surrounding skeleton even worked.
- Rejected "implement the real DSPy JobFitAssessor in the same commit as the DB" was set aside for the classic "make it work, then make it smart" ordering.

**Consequences:**
- ~~The current numeric scores are not to be trusted for real use.~~ **Update (post-0010):** Primary path is real DSPy `assess_job_fit` in `gomjobbar/intelligence.py`. The heuristic (`_heuristic_assess`) remains only when LM/DSPy is unavailable or errors — still not for production hiring decisions without human review.
- All comments that implied "assess is only a stub forever" are obsolete; point readers at Decision 0010 + this supersession note.

**References:** gomjobbar/intelligence.py (`assess_job_fit`, `_heuristic_assess`), retired-code/calude-ts/src/dspy/jobFitAssessor.ts, Decision 0010.

---

## Decision 0004: Lazy LM configuration — only materialize when a scoring path is actually taken (2026-05-23)

**Status:** Accepted

**Context:** `GomJobbar()` is instantiated in every CLI command (journal and score). At the time, `dspy` and `litellm` were not yet installed in the dev environment, and we wanted `gomjobbar journal` to work instantly for pure data operations.

**Decision:** `lm` is a cached property. `configure_llm()` (which does the `import dspy`, picks xai/grok-4 or ollama/*, calls `dspy.settings.configure`) is executed only on first access, which currently only happens inside future scoring paths. Pure journal commands never trigger it.

**Rationale:**
- Importing heavy LLM libraries on every journal read would have made the "simple data tool" feel slow and would have required the full dependency set even for non-LLM use.
- The same pattern scales when we add resume generation, etc.
- Rejected "configure_lm eagerly in `__post_init__`" was the original implementation and immediately broke the first CLI smoke tests before dspy was installed.

**Consequences:**
- Any new method that needs the LM must go through `self.lm` (or call `configure_llm()` explicitly).
- The warning "no GROK_API_KEY found" only appears when someone actually tries to score.

**References:** gom_jobbar.py:252 (`_lm` field + `lm` property), 210 (`configure_llm`), 316 (CLI instantiation).

---

## Decision 0005: Loose file-level interoperability with sibling `career-ops/` rather than tight coupling (2026-05-23)

**Status:** Accepted (and will be the ongoing posture)

**Context:** The live `career-ops/` checkout in `../career-ops/` is the production-proven reference (DATA_CONTRACT.md, A-F scoring, Go TUI, tracker merge scripts, cv.md + profile.yml + story-bank as sacred user data). The gom-jobbar experiment must not duplicate that work or violate its "user layer is never mutated by automation" rule.

**Decision:** gom-jobbar may *read* `cv.md`, `config/profile.yml`, `modes/_profile.md`, `article-digest.md`, etc. as sources for the Experience Journal. Its outputs (future reports, tracker additions) must be consumable by `merge-tracker.mjs` or the Go dashboard. It must never write into the user layer files and must never auto-submit applications.

**Rationale:**
- career-ops already solves "what a good evaluation looks like" and "how a human stays in control". Duplicating its tracker or dashboard would be parallel logic (explicitly forbidden by its AGENTS.md / CLAUDE.md).
- The original TS experiment tried to be a full-stack product; we deliberately chose to be a "Grok-powered intelligence engine that plays nicely with the existing mature system".
- Rejected "fork or tightly integrate the Go TUI / trackers into gom-jobbar" was set aside because it would have made gom-jobbar responsible for career-ops' data model and UI — exactly the rabbit hole we wanted to avoid.

**Consequences:**
- Any importer we write for career-ops sources must be read-only with respect to the user files.
- Future "score mapping" work (Gom-Jabbar 0-100 vs career-ops 1-5 Global) must be additive, not replacement.
- The `CAREER_OPS_PATH` env var and the comments in `load_config` are the current technical hook.

**References:** gom_jobbar.py:36 (`CAREER_OPS_PATH`), RETIRED_VARIANTS_INVENTORY.md, career-ops/DATA_CONTRACT.md + CLAUDE.md + docs/ARCHITECTURE.md, Decision 0006.

---

## Decision 0006: Never auto-submit job applications on the user's behalf (2026-05-23)

**Status:** Accepted (non-negotiable, aligns with career-ops)

**Context:** The original TS code had `aihawkJobApplier` and "applicationAutomation" paths that could drive real submissions. career-ops is extremely explicit: "Never submit an application on the user's behalf."

**Decision:** gom-jobbar will generate materials, answer questions, produce tailored resumes, and prepare tracker entries, but the final "press submit" step is always left to a human using the generated artifacts. Any future "apply" command will be a dry-run / preview / "open in browser with pre-filled data" helper only.

**Rationale:**
- Ethical and legal risk (impersonation, ToS violations, bad applications sent at scale).
- Direct alignment with the reference system we chose to coexist with.
- Rejected "build a real auto-applier behind a flag" was explicitly called out as dangerous in the calude experiment retros and career-ops rules.

**Consequences:**
- The `applicationAutomation` service (when ported) must stop at "generate the submission payload and show it to the user".
- Marketing language must say "prepares" and "assists", never "applies for you".

**References:** career-ops/CLAUDE.md ("Never submit..."), retired-code/calude-ts/src/mcp/aihawkJobApplier.ts (the thing we will *not* wire the same way), Decision 0005.

---

## Decision 0007: Pydantic models exist for business logic and future DSPy structured output, not for the persistence layer in Phase 0 (2026-05-23)

**Status:** Accepted

**Context:** We have both a simple KV test contract and the need for rich, typed objects when we eventually call DSPy modules (`JobFitAssessorInput`, `JobFitAssessment`, etc.).

**Decision:** `JournalData`, `Experience`, `Skill`, etc. are the internal rich representation. They are used when we *produce* data for DSPy or when we *import* from LinkedIn/career-ops. The DB layer deliberately bypasses them for the raw round-trip (Decision 0002).

**Rationale:**
- Keeps the persistence contract minimal and the test happy.
- Gives us typed objects exactly where the "programming not prompting" value of DSPy appears.
- Rejected "make the DB the source of truth for the rich model" would have forced every simple journal write to go through validation that the test did not expect.

**Consequences:**
- Importers will be responsible for producing `JournalData` instances; the DB just serializes whatever dict they hand it.
- When the real `JobFitAssessor` is written, its input will be built from a `JournalData` instance (or directly from the raw dict + Pydantic coercion).

**References:** gom_jobbar.py:58 (JournalData and friends), 99 (from_dict), 144 (the raw path).

---

## Decision 0009: Importer design — broad format support with graceful optional deps and heuristic + raw-text strategy (2026-05-23)

**Status:** Accepted

**Context:** Users need to bring their professional history into the Experience Journal from many real-world sources: official LinkedIn data exports (JSON), existing resumes in PDF/DOCX/TXT, and the career-ops cv.md + profile.yml files. We wanted first-class support without forcing heavy dependencies on everyone.

**Decision:**
- Provide a single public `load_journal_from()` (and `GomJobbar.import_journal()`) that auto-detects format.
- Support: LinkedIn JSON exports (multiple observed layouts), PDF (via pypdf), DOCX (python-docx), plain text/Markdown, and special rich parsing for career-ops cv + profile.
- Always store substantial `raw_text` / `raw_source` for later DSPy refinement.
- Use simple deterministic section-splitting heuristics for free-text resumes (no LLM required at import time).
- Make document parsers optional via new `documents` extra in pyproject.toml (graceful error messages telling the user exactly what to install).

**Rationale:**
- LinkedIn JSON gives the highest-fidelity structured data today — we invested in normalizing the common export shapes.
- For PDFs and Word docs, high-quality parsing is hard; storing the raw extracted text + best-effort structured fields is the pragmatic middle ground (consistent with "surgical" Phase 0/1 approach).
- Requiring pypdf + python-docx + pyyaml for everyone would bloat the core dependency set (many users only want the journal + scoring).
- Using heuristics first (instead of immediately calling DSPy for every import) keeps imports fast, offline, and deterministic. A future "smart parse with LLM" flag can be added later without breaking the contract.
- Rejected "only support LinkedIn JSON" (too limiting for real users who have PDFs).
- Rejected "always use unstructured or pdfplumber" (heavier footprint, more moving parts).

**Consequences:**
- Users doing document import must run `pip install -e '.[documents]'`.
- The quality of structured data from PDFs will often be "good enough to start" but may need manual cleanup or future DSPy polishing.
- `raw_text` becomes a first-class citizen in JournalData for downstream intelligence.
- New CLI command: `gomjobbar import <user> --file resume.pdf [--merge]`

**References:** gom_jobbar.py (load_journal_from and all _parse_* functions), pyproject.toml (documents extra), CLI "import" subcommand, docs/ARCHITECTURE.md, this decision.

---

## Decision 0010: Package Refactor (Superseding 0001) and Prioritized Path to Tailored Application Artifacts (2026-06-15)

**Status:** Accepted

**Context:** The implementation had grown well beyond the Phase 0 skeleton into a ~1812-line single file (`gom_jobbar.py`) containing real DSPy `assess_job_fit` + `synthesize_for_job` (ported/adapted from retired TS), a rich Catchbox poller with metadata/dedup, comprehensive importers (LinkedIn/PDF/DOCX/career-ops cv+profile), job URL ingestion + career-ops pipeline discovery, and initial `to_career_ops_tracker_addition` interop. Tests already contained the comment "adjust import after package refactor". Decision 0001 had explicitly flagged that the single-file choice would be revisited "when we add the real DSPy JobFitAssessor + importers". The project is now past "prove the pipeline exists" and must efficiently deliver the core vision ("A synthesized data pipeline from your raw skills and experience to a machine and human readable tailored application for the perfect fit") without accumulating technical debt in a monolith. ARCHITECTURE.md already listed "Resume / Application Artifact Generation" and "End-to-End Pipeline Hardening" as the top proposed next steps.

**Decision:** 
- Supersede the single-file layout: refactor the entire implementation into a proper `gomjobbar/` package (db, models, importers, catchbox, intake, intelligence, cli, with public re-exports in `__init__.py`).
- Adopt the concrete, sequenced roadmap defined in the 2026-06-15 session plan (hygiene/refactor first → deliver `TailoredApplication` artifacts with full targeted resume drafts via new DSPy Signature(s) adapted from retired `generateTargetedResume.ts` + `applicationQuestionAnswerer.ts` → pipeline orchestration commands → docs/alignment updates) as the primary path to the final goal.
- All future major work (new DSPy modules, artifact persistence, CLI verbs) must occur in the new package structure.
- A new Decision entry (this one) is created before any layout or large intelligence changes.

**Rationale:** 
- A monolith at this size and with active DSPy growth makes adding the missing piece for the vision (actual consumable tailored resume/application artifacts beyond bullet suggestions) painful and risky. The package split was always the planned next step once the "intelligence layer is still thin" condition ended.
- Strong existing test comment + explicit language in 0001 made this low-controversy.
- Rejected "keep monolith forever and just add more functions" (violates the original intent and harms maintainability/testability as more Signatures and interop code arrive).
- Rejected "build full artifacts first, refactor later" (would make the refactor larger and more error-prone).
- Rejected re-debating career-ops interop posture, human-in-loop rule, or raw-first journal (those are settled in 0005/0006/0002).
- The session plan provides a focused, reuse-heavy sequence (heavy reliance on career-ops for PDF final render + tracker merge + sacred data sources; port only the prompt/schema value from retired TS) that advances the exact goal efficiently.

**Consequences:**
- Mechanical but high-value work: move logic into `gomjobbar/*.py`, update pyproject (packages + entry point), fix all imports (tests, internal, docs, AGENTS examples), add Decision 0010 references in code comments.
- Immediately enables clean implementation of `TailoredApplication` model + `generate_tailored_application` (and `tailor`/`prepare` CLI) in Phase B of the plan.
- All new code must follow the package layout; single-file `gom_jobbar.py` becomes a thin compatibility shim or is removed.
- Documentation (README, ARCHITECTURE, AGENTS dev commands) will be brought current as part of the slice.
- Any future proposal to change the layering or revisit the artifact-first priority must add a new superseding decision with fresh context.
- Ongoing: before editing, re-read DECISIONS + ARCHITECTURE (AGENTS rule remains).

**References:** 
- Supersedes Decision 0001.
- gom_jobbar.py (entire, especially GomJobbar:878, assess:1096, synthesize:1236, tracker:1343, import:1413, main_cli:1665, load_job:486, discover:653, catchbox:905, load_journal_from:138, _serialize:1163).
- pyproject.toml:26 (py-modules), 29 (scripts).
- tests/test_basic.py:2 (import comment + importer tests).
- docs/ARCHITECTURE.md (Current State diagram, "Proposed next major steps" 1+2, relationship to career-ops).
- This session plan: a local agent session file, not in this repository.
- retired-code/calude-ts/src/dspy/generateTargetedResume.ts and applicationQuestionAnswerer.ts (primary prompt sources for new artifact generator).
- career-ops/DATA_CONTRACT.md (must respect User Layer boundaries), merge-tracker.mjs (TSV contract), cv.md + config/profile.yml (import sources for verification).
- AGENTS.md (mandatory pre-read + "When You Must Update Documentation").

---

## Decision 0011: Portable ADR / Open-Questions / Docs agent skills; keep single-file DECISIONS.md (2026-07-10)

**Status:** Accepted

**Context:** Multithreaded agent work and cross-project process needed a durable methodology for architecture decisions, parked questions, and operator+agent documentation. The repo already had a strong single-file decisions log and architecture notes, but no portable Grok skills and no central open-questions index. Docs had drifted (e.g. single-file claims after Decision 0010; Decision 0003 still read as if assess were permanently a stub).

**Decision:**
- Adopt three **user-scoped** Grok skills: `adr`, `open-questions`, `docs` under `~/.grok/skills/` (portable across projects).
- **This repo's canonical ADR store remains `docs/DECISIONS.md`.** Do not create a parallel multi-file ADR body unless a future decision migrates the store. A thin **index** at `docs/adr/README.md` is allowed and required for navigation.
- Maintain `docs/OPEN_QUESTIONS.md` as the central open-question/TBD log (with optional detail under `docs/open-questions/`).
- Maintain **`docs/TODO.md`** as the master actionable backlog (fed from OQs, architecture, and code notes).
- Maintain operator+agent module docs under `docs/modules/` and runbooks under `docs/ops/`, linked from `docs/ARCHITECTURE.md` and `AGENTS.md`.
- Agents must scan DECISIONS + ARCHITECTURE + OPEN_QUESTIONS + TODO before multi-step design/implementation work.

**Rationale:**
- Generalizing process into skills avoids re-teaching every session and works outside this repo.
- Keeping DECISIONS.md avoids forking history into two systems (rejected: dual-write full decision bodies in DECISIONS + docs/adr without migration).
- Open Questions capture P0–P3 TBDs with interconnections so MVP blockers are not lost in chat.
- A separate TODO list holds *tasks* (do X); OQs hold *questions* (should we X?).
- Module docs with explicit Operator + Agent sections reduce re-grepping and false "future" claims.

**Consequences:**
- Process changes that affect all agents go through skill updates and/or a new Decision entry here.
- Product MVP backlog items live in OPEN_QUESTIONS and/or TODO.md (not only in session chat).
- `/adr`, `/open-questions`, `/docs` are the preferred invocations for process work.
- When adding a Decision, update the index tables in this file header and `docs/adr/README.md`.

**References:** `~/.grok/skills/adr/`, `~/.grok/skills/open-questions/`, `~/.grok/skills/docs/`, `docs/OPEN_QUESTIONS.md`, `docs/TODO.md`, `docs/adr/README.md`, `docs/modules/`, `docs/ops/runbook-mvp.md`, Decision 0010, AGENTS.md.

---

## Decision 0012: Prefer local CI before GitHub Actions (2026-07-10)

**Status:** Accepted

**Context:** Early CI runs failed on GitHub for issues already detectable locally (ruff, pyright, TruffleHog action pin). Repeated push-to-learn cycles waste Actions minutes and delay feedback. A scripted local mirror was added and validated against successful GitHub runs (#7–#8).

**Decision:**
- Treat **`./scripts/ci-local.sh`** (native) or **`./scripts/ci-local.sh podman`** as the primary pre-push gate.
- GitHub Actions remains the remote confirmation, not the first place to discover lint/type/test failures.
- Keep local script constants in sync when editing `.github/workflows/ci.yml` (install extras, ruff targets, TruffleHog image tag).
- Secret scan may be skipped during tight iteration (`--skip-secrets`) but should run before declaring a change ready for shared `main`.

**Rationale:**
- Same checks as CI (ruff, pyright, pytest, TruffleHog 3.95.9) were proven equivalent in session validation.
- Rejected “only rely on GitHub Actions” (slow, burns quota, blocked by action resolution failures unrelated to product code).
- Rejected requiring Podman for every edit (native venv is faster; Podman is the parity mode when env matters).

**Consequences:**
- AGENTS.md and `docs/ops/runbook-ci-local.md` document the habit.
- Agents implementing code should run local CI (at least `--skip-secrets` native) before suggesting a push.
- Workflow changes without script updates will drift — update both.

**References:** `scripts/ci-local.sh`, `docs/ops/runbook-ci-local.md`, `.github/workflows/ci.yml`, GitHub Actions runs 29121262749 / 29121390982, Decision 0011.

---

## Decision 0013: Pipeline is the product; UI is the default operator surface; CLI remains a first-class option (2026-09-16)

**Status:** Accepted (operator *places* and Fit/Tailor approve gates superseded by 0022; pipeline-is-product + CLI first-class still bind)

**Context:** After Decision 0010 the capture → journal → score → tailor → career-ops handoff pipeline existed end-to-end, with a working CLI and a Streamlit `streamlit_app.py` that exposed the same verbs as an undesigned wall of buttons. README and ARCHITECTURE described the UI as optional afterthought and the CLI as the primary interface. That framing blocked a usable closed loop: the founder still needed the runbook or CLI mid-flight. The opposite error — “UI-only religion” that buries or deletes the CLI — would break tests, automation, and power users. Decision 0005 (loose career-ops interop) was also being misread as “gom-jobbar must not own an operator UI,” even though 0005 only forbids mutating career-ops sacred files and rebuilding the Go tracker/PDF product.

**Decision:**
- **The product is the pipeline** (setup → seed → job → fit HITL → tailor HITL → handoff). Interfaces walk that process; they are not the product themselves.
- **UI is the default operator surface** for completing one closed loop without CLI or runbook mid-flight. Streamlit (`streamlit_app.py` + `gomjobbar/ui/`, `st.navigation` places Today / Setup / Journal / Catch / Jobs / Fit / Tailor / Handoff) is that default.
- **Note (2026-09-20):** Decision 0019 renamed the Catch place to **Capture / Home** (`url_path` remains `catch`). This decision’s pipeline + UI-default + CLI-first-class posture still holds.
- **CLI remains a first-class option** for the same stages (power users, automation, pytest). Do not remove CLI verbs; do not mark them deprecated; keep parity tests green. Optional “Advanced: CLI” expanders may show equivalent commands; they are secondary chrome, not a second product.
- This does **not** supersede Decision 0005 or 0006: career-ops sacred user layer stays read-only; gom-jobbar writes only local consumables (tracker TSV, report seed, tailored resume); Handoff never submits applications.
- Gom-jobbar **may and should** own UI for *its* loop. It still must not rebuild career-ops PDF generation or the Go tracker UI.

**Rationale:**
- A pipeline you cannot walk without a chat or a runbook is not a usable product, regardless of CLI completeness.
- Rejected **“CLI is the only primary product; Streamlit stays a button wall”** — that is the status quo that failed the founder’s daily-use goal.
- Rejected **“UI-only / hide or delete CLI”** — CLI is how CI, smoke, and automation exercise the same backend; Decision 0012 and the test suite depend on it.
- Rejected **“rebuild career-ops Go TUI / PDF inside gom-jobbar”** — Decision 0005: we complement career-ops, we do not fork its dashboard.

**Consequences:**
- README “Graphical UI”, ARCHITECTURE “Primary interfaces”, and AGENTS operator commands describe UI as default and CLI as first-class — not “UI optional.”
- New UI work wraps existing `GomJobbar` methods; it does not invent intelligence features or un-freeze niche scrapers / JobSpy / ATS-gap (parked until the loop is daily-usable).
- HITL gates live in the UI session (Fit approve, Tailor approve). Backend CLI still prints artifacts without those session flags; humans remain the submitter (0006).
- Overturning this interface posture requires a new superseding decision.

**References:** `streamlit_app.py`, `gomjobbar/ui/`, `gomjobbar/cli.py`, Decision 0005, Decision 0006, Decision 0010, Decision 0014, `docs/ARCHITECTURE.md`, `docs/TODO.md` T-0040, design package `jobbar-master/design/` (Phase A, 2026-09-16).

---

## Decision 0014: Keep career-ops as an optional third-party complement (2026-09-16)

**Status:** Accepted (affirms and updates Decision 0005; does not reopen 0005)

**Context:** Founder reconfirmed the product core is modular Experience Journal + accomplishments-as-data + dynamic resume from skills/journal × job posting (gom-jobbar). `career-ops` was briefly forgotten as a component. Check showed it is **not** themark-net IP: upstream is open-source `santifer/career-ops`, now vendored at `~/DEVELOP/_vendor/career-ops`. Founder is fine keeping the integration and wants the reasoning recorded in ADRs so later work can cite why the handoff exists. Phase B UI reshape remains the active delivery focus; this decision is documentation-only and must not expand career-ops feature scope.

**Decision:**
1. Retain **loose, optional** career-ops interop per Decision 0005 (read sacred user layer; write only consumable tracker TSV / report seeds; never mutate sacred files; never auto-submit).
2. Treat career-ops as a **vendor/reference** dependency, not a product we own or must ship.
3. The Jobbar closed loop (journal → fit → tailor → human review) must remain understandable and usable **without** requiring career-ops; when `CAREER_OPS_PATH` is unset or FAIL, UI shows SKIP/FAIL and still allows local artifact export.
4. Do not rebuild career-ops PDF generator or Go tracker UI inside Jobbar.

**Rationale:**
- Reuse before building: career-ops already provides PDF/tracker/merge workflows the founder may still use.
- Ownership clarity: documenting that it is third-party prevents future agents from treating `_vendor/career-ops` as “our product.”
- Optional: core thesis does not depend on that UI/PDF stack; keeping interop avoids throwing away working handoff without making it a blocker.
- Rejected “drop career-ops interop entirely now” — founder explicitly fine keeping it; removal would be a separate decision if unused in practice.
- Rejected “promote career-ops to required subsystem / fork as ours” — out of scope and conflicts with Decision 0005.

**Consequences:**
- Update env/docs path examples from `../career-ops` to `_vendor/career-ops` (or `CAREER_OPS_PATH`) when touching those files.
- Phase A/B design non-goals (no PDF/tracker clone) remain binding.
- Cite this decision + 0005 whenever asking “why is career-ops still wired?”

**References:** Decision 0005, Decision 0006, `DIRECTION-PM.md`, `design/05-NON-GOALS.md`, `~/DEVELOP/_vendor/career-ops` → `https://github.com/santifer/career-ops`.

---

## Decision 0015: Sticky application-prompt answers live in journal JSON keys (2026-09-16)

**Status:** Accepted

**Context:** Phase B closed the Fit → Tailor → Handoff loop, but application-prompt answers only lived in `TailoredApplication.qa_answers` (per-package working copy). Operators retyped the same form/behavioral answers every job. Phase C design (`jobbar-master/design/07`–`11`) requires a growing career-data store of **sticky** answers, inline on Fit + Tailor (no new sidebar place), with CLI parity. Persistence had to stay raw-JSON (Decision 0002) and must not mutate career-ops sacred files (0005) or auto-submit (0006).

**Decision:**
- Persist `asks`, `sticky_answers`, and `sticky_categories` as **extra keys on the existing journal JSON blob** (SQLite KV, Decision 0002). No sibling tables in C0.
- `TailoredApplication.qa_answers` remains an ephemeral working draft. **File sticky** is the durable write.
- Schema **grows** via create-once categories/tags — no fixed enum wall, no dump-to-`raw_*` happy path.
- Asks UI is **inline** on Fit (gap-driven) and Tailor (form/behavioral). No new primary nav place (Decision 0013 shell unchanged).
- CLI verbs `asks identify|fill|create|file|list` are first-class (same backend). Advanced expanders show them.
- Fit approve stays meaningful: open asks must be faced (fill/dismiss) or continued with an explicit warning (`gj_fit_approved`).
- Filing a sticky is **not** submitting to an employer.

**Rationale:**
- Rejected **session-only / `qa_answers`-only stickies** — fails the north star (lost on restart; not reuse).
- Rejected **new SQLite tables** — extra schema vs Decision 0002 KV; C0 needs durable round-trip, not a second store.
- Rejected **new sidebar “Asks” place** — design 08 placement lock; pipeline is the product.
- Rejected **ATS/JobSpy-invented asks** — Phase C + Phase A non-goals; identify from existing score gaps + already-loaded posting text.

**Consequences:**
- `gomjobbar/asks.py` is the store + map/identify/file logic; UI and CLI are thin.
- Import `--merge` keeps extra keys (existing dict). Destructive journal `--set` / non-merge import can still replace the blob (raw-first).
- Journal Asks library chrome under Journal is optional later (OQ-0012), not C0.

**References:** `gomjobbar/asks.py`, `gomjobbar/ui/asks_panel.py`, `gomjobbar/cli.py` (`asks`), Decision 0002, 0005, 0006, 0007, 0013, 0014, design `07-PHASE-C-ASKS-JOURNEY.md` … `11-PHASE-C-DEVBOT-HANDOFF.md`.

---

## Decision 0016: Mailbox / journal `job_leads` are a first-class Jobs source (2026-09-16)

**Status:** Accepted

**Context:** Operators forward job alerts into Catchbox. `distill_catches(..., include_job_leads=True)` already extracts URLs into `proposed_job_leads` and, on Apply, merges them into `journal["job_leads"]`. Phase B Jobs UI only exposed career-ops Discover + manual URL, so the natural Poll → Distill → Jobs walk dead-ended on Discover. This is a UI/IA gap, not a missing IMAP or scraper feature. Phase D design (`jobbar-master/design/12`–`17`) restores mailbox leads as the primary Jobs source without redesigning the Phase B/C shell.

**Decision:**
- Mailbox / journal `job_leads` are a **first-class Jobs source**, with priority:
  1. Mailbox `job_leads` (primary)
  2. URL / JSON paste (secondary)
  3. career-ops Discover (tertiary; remains available, not removed)
- Jobs UI lists mailbox leads and **Use this lead** loads `gj_current_job` (`load_job_from_url` when possible; on `fetch_failed` / thin payload, keep stored title/URL and FAIL+next — never dead-end).
- Catch distill Apply with leads>0 states how many landed and offers **Continue to Jobs**. Apply stays HITL confirm-gated.
- CLI `leads list` and `job load --from-lead N` are first-class (same backend). Advanced expanders cite them.
- No new sidebar place; no shell redesign; sacred career-ops remains read-only (0005); never auto-submit (0006); Phase C inline Asks unchanged (0015).

**Rationale:**
- Rejected **Discover-or-URL as the only Jobs intake** — breaks the Catchbox loop the distill backend already supports; product copy implied Discover was the main path.
- Rejected **new sidebar “Leads” place** — design 13/15 placement lock; pipeline is the product (0013). Leads live on Jobs.
- Rejected **fixing IMAP / expanding scrapers as the Phase D story** — distill already writes `job_leads`; scrapers/JobSpy/ATS-gap stay frozen.

**Consequences:**
- `gomjobbar/intake.py` (`list_job_leads`, `resolve_job_from_lead`) is the thin read/load helper; UI and CLI wrap it.
- Thin/failed lead fetches are explicit (needs-judgment / FAIL+next), not silent drops.
- Discover stays; it is no longer the default story.
- Supersedes any implicit UX that treated Discover-or-URL as the only job intake.

**References:** `gomjobbar/intake.py` (`list_job_leads`, `resolve_job_from_lead`), `gomjobbar/ui/app.py` (`page_jobs`, Catch distill handoff), `gomjobbar/cli.py` (`leads`, `job load`), Decision 0005, 0006, 0013, 0015, design `12-PHASE-D-MAILBOX-JOBS-JOURNEY.md` … `16-PHASE-D-DEVBOT-HANDOFF.md`, `17-PHASE-D-ADR-DRAFT-MAILBOX-LEADS.md`.

---

## Decision 0017: Ask↔sticky linkage is a state/id map; miss-path is Pick / Create / Continue-warn (2026-09-18)

**Status:** Accepted

**Context:** Phase C filed/drafted stickies by fingerprint, then `asks.identify` remapped every non-dismissed ask by fingerprint/Jaccard. After fill-via-`--sticky-id` or create-once with divergent wording, re-identify reset `map_status` to miss and dropped the visual reuse chip even though `mapped_fact_refs` still held `sticky:{id}`. Dogfood #5 parked fuzzy expansion. Phase E design (`jobbar-master/design/18`–`22`) requires an honest Store: MISS path (Pick sticky / Create once / Continue-with-warn) and durable id linkage across re-identify. Offline tailor also emitted empty or synthesis-only resume MD when the LM was down.

**Decision:**
- Linkage for **filed/drafted** asks is an **id map**: if `mapped_fact_refs` contains `sticky:{id}` and that sticky still exists, re-identify **preserves** refs and `map_status=reuse`. Do not remap those rows by fingerprint or Jaccard.
- Open asks keep exact-fingerprint auto-reuse. **Do not** ship alias-family / soft Jaccard expansion as the miss-path fix. *(Near single-hit auto-reuse removed by Decision 0018.)*
- Miss rows (`map_status=miss`): **one primary CTA** — Pick sticky when stickies exist, else Create once. Continue-with-warn is Fit-gate only (explicit; never silent skip; never auto-submit).
- Empty Asks with no job/lead routes **Go to Jobs** (primary) and **Go to Catch** (secondary). Do not Identify without job scope.
- When LLM/Grok/Ollama is unavailable, tailor/handoff write a **non-empty** `tailored_resume.md` stub from journal experiences (offline stub caption). Empty file is FAIL.
- Asks stay inline on Fit+Tailor; CLI `asks fill --sticky-id` is the Pick path; no new sidebar; no scrapers; career-ops remains RO.

**Rationale:**
- Rejected **fuzzy/near-paraphrase auto-fill** — parked in dogfood #5 / design 21; would hallucinate a sticky and hide honest MISS.
- Rejected **session-only / `qa_answers`-only preserve** — fails Decision 0015 durable store.
- Rejected **new Asks sidebar** — Phase C/E placement lock (0013/0015).
- Rejected **empty fallback resume** — handoff consumable would be an empty file.

**Consequences:**
- `asks.identify` skips destructive remap for filed/drafted sticky ids.
- UI Pick sticky calls `asks_fill(..., sticky_id=)` — same as CLI.
- Fit clean Approve only when `FitGate.can_approve_clean`; otherwise primary is **Continue with open asks**.
- Offline stub is heuristic; it does not claim LLM quality.

**References:** `gomjobbar/asks.py` (`should_preserve_sticky_map`, `miss_primary_cta`, `fill_from_store`), `gomjobbar/ui/asks_panel.py`, `gomjobbar/intelligence.py` (`offline_resume_from_experiences`), Decision 0005, 0006, 0013, 0015, design `18-PHASE-E-ASKS-MISS-JOURNEY.md` … `22-PHASE-E-DEVBOT-HANDOFF.md`.

---

## Decision 0018: Near stickies are Pick candidates; Jaccard never auto-binds (2026-09-18)

**Status:** Accepted

**Context:** Phase E (0017) preserved filed/drafted `sticky:{id}` and gave miss rows Pick / Create / Continue-warn, but `map_ask` still treated a **single Jaccard ≥ 0.6 near hit** as `map=reuse` and copied `draft_text` with no Pick. Exact-fingerprint misses with paraphrase stickies (Tester FAIL, issue #7: identify `Work authorization / visa?` vs sticky `Are you authorized to work remotely…`) produced a bare MISS with **zero** `map_candidates`. Design Phase F (`jobbar-master/design/23`–`27` + `27b`) requires near → explicit Pick, not silent fuzzy fill. Fuzzy Expansion stays PARK (design 26).

**Decision:**
- **Exact** `prompt_fingerprint` (1 sticky) may still auto-reuse and prefill draft.
- **Exact** 2+ → `conflict` (REVIEW Pick A/B). Unchanged.
- **No exact + near ≥ 1** → `map_status=miss`, populate `map_candidates` (id, preview, category, score). **Do not** set `mapped_fact_refs`, **do not** copy `draft_text` from near, **do not** set `map=reuse`.
- Near inclusion is ranking-only: stemmed-content Jaccard ≥ 0.35 **or** ask-coverage ≥ 0.5 (short template vs long paraphrase, including issue #7). Cap 5. Not alias-family Expansion.
- `fill_from_store` / UI Pick / CLI `--sticky-id` are the **only** near→reuse paths. Fill **without** sticky-id when only near candidates exist → FAIL + next.
- Filed/drafted `sticky:{id}` preserve (0017) and Phase E miss CTAs (when near is empty) stay.
- Fit+Tailor near strip renders the same `map_candidates` the library emits. CLI identify lists near; Advanced expander notes `--sticky-id`.
- Journal fact path may still draft from skills/experiences when there is no exact and no near. HITL never submit (0006). Sacred career-ops RO (0005).

**Rationale:**
- Rejected **keeping single-near auto-reuse** — that is the silent fill the Tester FAIL and design 23/26 forbid.
- Rejected **alias-family / phrase-cue Expansion** — PARK; showing near for Pick ≠ auto-bind.
- Rejected **bare MISS with zero candidates when a paraphrase sticky exists** — operator cliff; near strip or reachable Pick is required (rev b).
- Rejected **lowering Jaccard until auto-bind fires** — would re-open fuzzy auto-fill.

**Consequences:**
- `map_ask` splits exact vs near; tests must cover work-auth paraphrase + no silent fill.
- UI miss row with `map_candidates` shows “Near stickies — pick one to bind (not auto-filled).” Primary: Pick selected.
- Bolted FAIL copy for user-space home, store writes, and compute tier (smoke/budget/timeout / offline stub honesty).
- Fuzzy Expansion, scrapers, new Asks sidebar, career-ops PDF clone remain out of scope.

**References:** `gomjobbar/asks.py` (`map_ask`, `fill_from_store`, `is_near_candidate`), `gomjobbar/ui/asks_panel.py` (`_near_row_ctas`), design `23-PHASE-F-MAP-QUALITY-JOURNEY.md` … `27-PHASE-F-DEVBOT-HANDOFF.md`, `27b-PHASE-F-REV-B-LOCK.md`, GitHub issue #7, Decision 0017.

---

## Decision 0019: Unified capture inbox lives on the journal; Catch reshapes to Capture/Home (2026-09-18)

**Status:** Accepted

**Context:** Phase F bolted FAIL copy for user-space home and compute tier, but intake was still three peer Catch tabs (Import file | Catchbox | Distill). Voice, photo, PDF, file, and email could not share one durable inbox. Phase G design (`jobbar-master/design/28`–`32`, issue #9) requires one Capture/Home drop zone + inbox + Poll email, store writes, and capture→store compute operate-or-FAIL — without deleting the closed loop or Phase C–F Asks/Jobs mailbox/near→Pick.

**Decision:**
- Persist `capture_items` as an **extra key on the existing journal JSON blob** (SQLite KV, Decision 0002). Raw bytes live in a journal-adjacent `capture_blobs/` directory. No sibling SQLite table in G0.
- **Land** inserts `CaptureItem` (`kind` ∈ voice|photo|pdf|file|email, `status=landed`) or FAIL home/store. Email poll still writes `raw_catches` (Phase D bridge) **and** a unified inbox row.
- **Process** runs the capture→store compute tier: local text extract may `stored` with `compute_tier=offline_stub` (honest REVIEW caption). Smoke/budget/timeout/missing STT|OCR → FAIL compute; item stays `landed`.
- **Apply** (confirm-gated) merges experiences and/or `job_leads` and marks `consumed`. Persistence miss → FAIL store write; not consumed. Filing/applying is **not** submitting to an employer (0006).
- UI: reshape Catch → **Capture / Home** (url_path `catch` kept). Retire Import|Catchbox|Distill as three peer product tabs. Distill/Apply remains a section/expander. CLI `capture land|list|process|apply` is first-class (0013).
- User-space home missing/unwritable → FAIL + Next (Setup); land refused; drop zone disabled.

**Rationale:**
- Rejected **keeping Import vs Catchbox vs Distill as equal homes** — that is the silo the journey map forbids.
- Rejected **session-only uploads** — design 31; every land must durable-write or FAIL store write.
- Rejected **new SQLite capture table** — extra schema vs Decision 0002; G0 needs durable round-trip, not a second store.
- Rejected **silent full-tier claims for text-layer/local extract** — offline stub must be honest.
- Rejected **deleting CLI catch/import/distill or the closed loop** — reshape intake only; mailbox Jobs and Asks C–F stay.

**Consequences:**
- `gomjobbar/capture.py` is the store + land/process/apply logic; UI and CLI are thin.
- Today / Jobs empty / Asks no-job CTAs name **Capture**, not the Import silo.
- ATS atlas, scrapers, fuzzy Expansion, auto-submit, and a new shell remain out of Phase G (design 31 → H).

**References:** `gomjobbar/capture.py`, `gomjobbar/ui/app.py` (`page_catch`), `gomjobbar/cli.py` (`capture`), Decision 0002, 0005, 0006, 0013, 0016, design `28-PHASE-G-UNIFIED-CAPTURE-JOURNEY.md` … `32-PHASE-G-DEVBOT-HANDOFF.md`, GitHub issue #9.

---

## Decision 0020: Fill packs live on the journal; ATS schemas grow as pack modules (2026-09-18)

**Status:** Accepted (scraper-freeze rationale narrowed in part by Decision 0025)

**Context:** Phase G shipped Capture/Home (0019). The next closed-loop step is assembling **platform-aware answer packs** from the sticky store, journal facts, Capture evidence, and the tailor package so the operator can copy answers into an employer ATS. Design Phase H (`jobbar-master/design/33`–`37`, issue #11) forbids a standalone atlas product, scrapers, fuzzy auto-bind, auto-submit, and a new Packs nav home. Handoff already writes tracker TSV / report_seed / tailored_resume — packs must **extend** those consumables, not replace them.

**Decision:**
- Persist `fill_packs` (and optional operator-grown `pack_modules`) as **extra keys on the existing journal JSON blob** (Decision 0002). One durable pack per `(user, job)` with `platform`, `module_ids`, `slots`, `status` ∈ draft|reviewed|written|failed.
- **Pack modules are the atlas.** Ship a thin starter set (`core_contact`, `work_auth`, `ats_generic_form`, plus thin `ats_greenhouse_basics`). Adding a module or create-once sticky category does **not** require a separate atlas release.
- **Assemble from store:** exact sticky → reuse; journal fact OK; Capture ids as provenance when linked; tailor package for narrative slots. Exact miss + near → candidates only (Decision 0018). Miss → empty + Pick/Create. Near never writes a slot value without Pick/Create.
- **Platform is suggest + confirm** (URL/host hint). Changing platform may refresh default modules (explicit confirm if slots would reset). No scrape-to-schema.
- **Handoff** gains a Fill pack section (not a new sidebar place). HITL never-submit copy is always visible; **no** Submit/Apply-to-employer control. Write pack may require reviewed **or** explicit Continue-warn for open required slots.
- **`write_consumables` extends** the existing three files with `fill_pack.json` (+ optional `fill_pack.md`). Sacred career-ops remains read-only (0005). CLI `packs assemble|list|show|write` is first-class (0013).

**Rationale:**
- Rejected **standalone ATS atlas phase** — design 36; schemas grow while filling packs.
- Rejected **scrapers / live ATS HTML harvest**: frozen (T-0024–T-0026); platform from URL hint only. Narrowed in part by Decision 0025: two read-only portal search CLIs and a local PDF render+verify step are allowed. Playwright, JobSpy, logins, and apply stay rejected.
- Rejected **fuzzy/near auto-fill into slots** — Decision 0018 / PARK Expansion; Pick is the bind path.
- Rejected **new Packs nav home** — packs ride Fit→Tailor→Handoff (design 34 placement lock).
- Rejected **replacing Handoff TSV/seed/MD** — extend, do not delete.
- Rejected **session-only packs** — durable journal write or FAIL store write.
- Rejected **auto-submit / Playwright apply** — Decision 0006.

**Consequences:**
- `gomjobbar/packs.py` is the assemble/review/write logic; UI (`packs_panel` on Handoff) and CLI are thin.
- Capture/Home, inline Asks (near→Pick), mailbox Jobs, and the closed loop stay.
- Completeness of every ATS on earth is out of scope; more modules land when a real job needs them.

**References:** `gomjobbar/packs.py`, `gomjobbar/ui/packs_panel.py`, `gomjobbar/ui/loop.py` (`write_consumables`), `gomjobbar/cli.py` (`packs`), Decision 0002, 0005, 0006, 0013, 0015, 0018, 0019, design `33-PHASE-H-FILL-PACKS-JOURNEY.md` … `37-PHASE-H-DEVBOT-HANDOFF.md`, GitHub issue #11.

---

## Decision 0021: Phone is a capture-thin PWA land modality into the Phase G store (2026-09-19)

**Status:** Accepted

**Context:** Phase G shipped one Capture/Home inbox (0019). Phase H shipped fill packs on Handoff (0020). Phase I design (`jobbar-master/design/38`–`42`, issue #13) makes the phone the primary **capture** client for voice/photo/PDF/file, without creating a second Jobs/Fit/Packs navigation world or a mobile-only journal. Streamlit remains the lab/operator shell for Process → Apply → Jobs → Fit → Tailor → Handoff(+packs).

**Decision:**
- **Same store.** Phone land writes Phase G `CaptureItem` rows (`kind`, `status=landed`) with provenance `source` ∈ `mobile_pwa` | `mobile_companion` | `mobile_fixture` and optional `dedupe_key`. Streamlit Capture/Home lists them beside upload/email. No parallel mobile journal.
- **Thin HTTPS land API** (`gomjobbar/land_api.py`) + **PWA** (`gomjobbar/mobile/`) served by `gomjobbar capture serve`. JSON POST `/land` (bytes_b64) is the phone payload; CLI `--source mobile-fixture` is the same contract without a physical phone.
- **Auth gate.** `GOMJOBBAR_LAND_TOKEN` required. Unauthenticated / unpaired → FAIL auth; land refused; no CaptureItem created. Founder single-operator pairing is enough (not multi-tenant SaaS).
- **Operate-or-FAIL.** Unwritable home/store → FAIL; not marked landed. Same `dedupe_key` returns the existing row (REVIEW), never a silent double-insert. Offline queue copy is **queued locally — not landed until host confirms.**
- **Capture-thin phone UI.** Land + optional read-only peek. No primary Jobs / Fit / Tailor / Handoff / Packs / Asks nav. Land PASS caption: “Continue in Jobbar lab: Process → Apply → Jobs.”
- **Client choice: PWA (A).** One static origin, no app-store framing, dogfood via phone browser. Thin native companion (B) is allowed later only if PWA media capture blocks founder dogfood — it must post the same land contract. Full Flutter career-system (C) is rejected.

**Rationale:**
- Rejected **second nav world / mobile Jobs app** — that forks Catch→Jobs (design 39/41).
- Rejected **Flutter/FastAPI/TS career-system resurrection** — retired vision; Phase I is land+peek (design 41).
- Rejected **thin native companion as default** — extra install surface before PWA media is proven to block dogfood.
- Rejected **parallel mobile inbox / SQLite on phone as source of truth** — Streamlit would not see lands (design 38 same-store lock).
- Rejected **auto-Process / auto-Apply / auto-submit from phone** — Decision 0006; land ≠ Process ≠ Apply ≠ submit.
- Rejected **new Streamlit “Mobile” primary place** — phone is a modality; lab chrome stays Today/Setup/Journal/Capture/Jobs/Fit/Tailor/Handoff.

**Consequences:**
- CLI `capture land --source mobile-fixture` / `list` / `process` / `apply` / `serve` stay first-class (0013).
- TLS on LAN is an operator reverse-proxy concern; stdlib HTTP is enough for localhost/tailnet dogfood.
- Capture/Home, Fill packs, Asks near→Pick, mailbox Jobs, HITL never-submit, sacred career-ops RO remain.
- Scrapers, fuzzy Expansion, packs/Asks on phone, and deleting the G store stay out of Phase I.

**References:** `gomjobbar/land_api.py`, `gomjobbar/mobile/`, `gomjobbar/capture.py` (dedupe_key), `gomjobbar/cli.py` (`capture serve`), Decision 0005, 0006, 0013, 0019, 0020, design `38-PHASE-I-MOBILE-CAPTURE-JOURNEY.md` … `42-PHASE-I-DEVBOT-HANDOFF.md`, GitHub issue #13.

---

## Decision 0022: One-surface auto-run; ask only on real failure (2026-09-20)

**Status:** Accepted (supersedes Decision 0013 operator places + Fit/Tailor approve gates; amends 0016 lead-picking and 0019 operator Apply confirm; scraper-freeze consequence narrowed in part by Decision 0025)

**Context:** The Phase B–I Streamlit loop (Today / Setup / Journal / Capture / Jobs / Fit / Tailor / Handoff, plus approve gates and “Use this lead”) made the operator re-answer the same questions an ATS asks. Daily-use (T-0049) failed on first paint: empty journal because the default user key was `default` while the sim pack lived on `sim`. The product is a Gom Jabbar — a test of the *candidate*, not another pain box of “is this ok?”

**Decision:**
- **Operator UI is one column, two rooms:** Home and Admin. No left-nav of pipeline stages. No “pick a job” list. No Fit/Tailor approve buttons.
- **Inbound is classified for the operator.** Email / capture text that looks like a job posting becomes a `job_lead` and we run with the latest one. Everything else is experience/skill and is filed into the journal. The operator does not choose the bucket.
- **Sequence without interrogation.** Land → process → apply → distill → load latest job → tailor → write local consumables. Ask **once** only when the posting cannot be retrieved *and* stored fields are too thin to score. Paste the posting; do not quiz them at every stage.
- **Experience matching is ours.** Journal experiences are selected and synthesized automatically against that job. The operator does not pick which bullets to use.
- **Admin holds knobs.** User key, LM/IMAP retest, career-ops path, CLI snippets, smoke flags. Not on Home. CLI remains first-class for tests and power users (0013 remnant).
- **Never auto-submit** (0006). Writing local TSV/resume/pack is not submitting.
- Default operator user is the only journal in the DB, or `GOMJOBBAR_USER`, or a non-empty journal if the hardcoded legacy default row is empty.

**Rationale:**
- Rejected **keep the eight-place HITL loop and teach the operator** — that *is* the pain box; T-0049 already proved first-run failure.
- Rejected **binary-first / delete CLI** — Decision 0013 CLI-first-class and 0012 CI still require the verbs.
- Rejected **auto-submit to employer ATS** — Decision 0006 is non-negotiable.

**Consequences:**
- `gomjobbar/ui/simple.py` is the default `./run.sh` surface. Sidebar stage nav and approve gates are not the product.
- CLI `capture apply --confirm` and `asks fill --sticky-id` remain for automation; Home does not replay them.
- Tests that required “Approve & continue” / “Go to Jobs” as operator chrome are rewritten against Home + Admin.
- Scrapers / JobSpy / ATS-gap stay frozen, except the Decision 0025 carve-out (two read-only portal search CLIs and local PDF render+verify).

**References:** `gomjobbar/ui/simple.py`, `gomjobbar/ui/autorun.py`, Decision 0006, 0013, 0016, 0019, `docs/TODO.md` T-0049.

---

## Decision 0023: Browser field memory, not board scrapers (2026-09-25)

**Status:** Accepted (board-scraper freeze narrowed in part by Decision 0025)

**Context:** T-0024 was a niche-board sourcing memo. The operator redirected it: the useful loop is applying on a random company site, capturing the fields and their context, and pre-filling the next application in the browser. Edits of an assumed pre-fill must not clobber a different field. Identical fields should update the latest value. Decision 0006 still forbids submit. Decision 0018 still forbids silent Jaccard bind inside Asks and fill packs.

**Decision:**
- T-0024 is a browser companion plus a journal key `field_fills`, not a scraper.
- Field identity is the autocomplete token when present (`ac:email`), otherwise kind plus the normalized label (`q:text:work authorization`). One entry per identity.
- Exact identity pre-fills. A single unambiguous close label (Jaccard ≥ 0.66, margin ≥ 0.12, same kind) may pre-fill as **assumed**.
- Leaving an assumption unchanged writes nothing. Editing it creates or updates the **page field's** identity and does not change the source entry.
- Editing an identical field replaces `value` and keeps the previous value in `versions` (cap 8). Context (url, host, title) updates with that write.
- Password, hidden, file, and secret-like labels are not stored.
- The extension loads unpacked from `gomjobbar/browser`. The operator clicks it on the application page. It talks to `capture serve` `POST /fills/match` and `POST /fills/commit` with the land token. It never clicks submit.
- Admin lists the latest fills. Home does not ask about them.
- Board scrapers (the old T-0024 memo, T-0025–T-0028) stay unbuilt until a later task says otherwise. Decision 0025 (2026-10-19) allows two read-only portal search CLIs (LinkedIn `jobs-guest`, freehire.me public API) and a local CV/letter PDF render+verify step. Playwright, JobSpy, logins/cookies, apply/submit, Remote In Tech (T-0027), and auto-bind stay rejected.

**Rationale:**
- Rejected **implement Remotive/JobSpy scraping as T-0024** — the operator asked for reuse on the page they are already applying on.
- Rejected **silent overwrite of the source when an assumption is edited** — that corrupts a good answer because a nearby label differed.
- Rejected **Jaccard auto-bind inside Asks/packs** — Decision 0018 still holds there. Assumption is browser-only and visibly outlined.
- Rejected **auto-submit once the form is filled** — Decision 0006.

**Consequences:**
- `gomjobbar/field_fills.py` owns identity, match, and commit. `field_fills` is an extra key on the raw journal (Decision 0002).
- `capture serve` grows two authenticated routes. The PWA land contract is unchanged.
- A later scraper task must not be smuggled in as a revision of this decision.

**References:** `gomjobbar/field_fills.py`, `gomjobbar/browser/`, `gomjobbar/land_api.py`, Decision 0002, 0006, 0018, 0021, 0022.

---

## Decision 0024: Ask only for information the journal does not have (2026-09-25)

**Status:** Accepted

**Context:** CareerFlow’s extension covers a similar loop and feels busy: confirm skills you already have, re-save a job already captured, keep a resume in sync. Decision 0022 already limits Home to one real failure. The extension panel had grown a full skill checklist, description excerpt, stage controls, and a fill button on every open.

**Decision:**
- The extension handles what it can. It fills known answers, keeps the description, aliases an obvious second name onto an existing skill, and tracks a page once fields have values.
- The panel asks only for a gap: a posting phrase that is not already a skill or an alias, a missing description, saving a job that is not tracked yet, or marking submitted after pages have been captured.
- Known skills are a count in the status line, not checkboxes. A second name that clearly belongs to an existing skill is stored as an alias without a question.
- This does not add a resume, a score, or a submit click (Decision 0006, 0023).

**Rationale:**
- Rejected **showing every matched skill as a checkbox** — that asks the person to re-confirm the journal.
- Rejected **auto-creating a new skill for every posting phrase** — unknown names still need a person.
- Rejected **a CareerFlow-style always-on toolbar of actions** — actions appear only when that fact is missing.

**Consequences:**
- `skills.asks` is the only skill list the panel renders.
- `absorb_known_phrases` writes aliases before the panel is built.
- New extension controls have to name the missing fact they collect.

**References:** `gomjobbar/browser/panel.js`, `gomjobbar/skill_match.py`, Decision 0022, 0023.

---

## Decision 0025: Operator-directed ai-job-search port (2026-10-19)

**Status:** Accepted

**Context:** Decisions 0020 (rationale), 0022 (consequence), and 0023 (last bullet) froze board scrapers, JobSpy, and the T-0025–T-0028 queue. On 2026-10-19 the owner explicitly asked to port the best of [ai-job-search](https://github.com/MadsLorentzen/ai-job-search) (MIT, © 2026 Mads Lorentzen, commit `0f6480d`) into this repo: read-only portal search that feeds `job_leads`, a local CV/letter PDF render and page check, a drafter/reviewer pass, and batch fit ranking. That request is the changed context. Career-ops still owns the tracker and its own PDFs (Decisions 0005 and 0014). Decision 0006 still forbids submit, send, and apply.

**Decision:**
- Port, do not wrap, the parts named below. Attribute them in `THIRD_PARTY_NOTICES.md`. Interview-prep docs are copied under `docs/third_party/ai-job-search/` for later reading and are not wired into Gom Jobbar.
- **Allowed, superseding the scraper freeze only this far:** (a) two read-only portal **search** CLIs (LinkedIn `jobs-guest` and the freehire.me public API) that append rows to journal `job_leads`; (b) a local CV and cover-letter **PDF render + page verify** step. Career-ops still owns tracker merge and its own PDF generation.
- **Still rejected:** Playwright, JobSpy, logins and cookies, apply/submit/send, Remote In Tech (T-0027), and auto-bind (Decision 0018). Portal search is remote-only unless the operator opts out. Fetched page text is untrusted data.
- Nothing in the port clicks apply or sends mail (Decision 0006).

**Rationale:**
- Rejected **leaving the freeze untouched**: The owner named this port on 2026-10-19; the freeze was "until the operator names one."
- Rejected **adopting Playwright, JobSpy, or logged-in scraping**: those stay out. The two portals are unauthenticated GET only.
- Rejected **moving PDF generation out of career-ops entirely**: this step renders the tailored markdown we already write. Career-ops keeps its tracker and its own PDFs (0005, 0014).
- Rejected **building interview prep now**: the upstream text is copied and attributed, not executed.

**Consequences:**
- `gomjobbar` may gain `pdf`, `review`, `discover --portal`, and `rank`. Each stays human-in-the-loop.
- Decisions 0020, 0022, and 0023 stay Accepted. Only the scraper-freeze sentences are narrowed, and each points here.
- A later task that wants Playwright, JobSpy, logins, or auto-apply needs a new decision. This one does not grant them.
- MIT notice and the upstream commit stay in `THIRD_PARTY_NOTICES.md`.

**References:** `THIRD_PARTY_NOTICES.md`, `docs/third_party/ai-job-search/`, Decision 0005, 0006, 0014, 0016, 0018, 0020, 0022, 0023, upstream commit `0f6480d`.

---

## Decision 0026: Portfolio site template moved to its own repo (2026-11-20)

**Status:** Accepted

**Context:** `templates/portfolio-3vector/` (4 files, added 2026-10-15 in `d511646`, `d59babf`, `501d5c1`, `edb3c44`) is a static portfolio site template. Nothing in this repo reads it. The personal site copied it by hand and drifted. The owner asked on 2026-11-20 to pull it out into its own repo.

**Decision:**
- The template now lives in `themark-net/portfolio-site-template` (private). Its history was extracted with `git filter-repo --subdirectory-filter templates/portfolio-3vector` and tagged `v1.0.0` (tree equal to `edb3c44:templates/portfolio-3vector`). v2 is released there as `v2.0.0` (with fix `v2.0.1`); the personal site syncs `v2.0.1`.
- This directory keeps only a pointer `README.md`. Instances sync from a template tag with its `scripts/sync-template.py`, never from here.

**Rationale:**
- Rejected **keeping the template here**: it is not part of the Jobbar product, and a copy here would drift from the released template.
- Rejected **a git submodule or package**: instances serve a flat set of static files, and the template has a no-build rule.

**Consequences:**
- Do not edit `templates/portfolio-3vector/`. Template changes go to the new repo as a PR and a new tag.
- No code, test or workflow here changes; CI is unaffected.

**References:** `themark-net/portfolio-site-template` `docs/design/00-REPO-EXTRACTION.md`, tags `v1.0.0` and `v2.0.0`.

---

## Decision 0027: Fail closed on restricted drafts (2026-11-24)

**Status:** Accepted

**Context:** The rc-1 review found that a restricted draft could be written to disk and printed, that the draft scan was one literal word, and that saved pay and level answers were copied into the resume, the letter, the fact sheet, and the model context. The same review covered phone parsing, a string `skills` value, follow-up display, URL checks, CLI tracebacks, atomic draft writes, and the UI operator fallback.

**Decision:**
- `tailor`, `prepare`, and `fact-sheet` scan before any print of the package and before any file write. Status FAIL or REVIEW writes nothing: no output directory and no files. The command prints only the status line and Recovery, and exits 1 when any job is blocked. Home does not write artifacts for those statuses either.
- The scan covers the resume, the cover letter, the fact sheet, question and answer text, and outreach subjects and bodies. A hit sets status FAIL.
- The repo-wide guard stays the literal banned word, including separated and joined spellings. Draft scans also reject level wording and compensation amounts. Patterns stay generic. Code, tests, and docs do not record a person's status.
- A saved answer whose label or value is a pay prompt, level wording, or any other banned term is not copied under Saved answers and is not fed to the model as draft context.
- CLI follow-up stamps (`submitted_at`, `follow_up_due`, `followed_up_at`) show local time with a short zone label. Stored values stay UTC. A date-only due date keeps that calendar day. A non-empty `submitted_at` that is not a date is an error on `list` and `follow-up`, not a silent "not due". Marking a row `submitted` again sets `followed_up_at` to empty so the cycle starts over.
- `track_job`, `dismiss_job`, `set_stage`, and `record_follow_up` accept a URL only when `http_job_url` is true: scheme http or https, and a host. `ftp://`, `file://`, and `http:foo` are refused.
- Draft files are replaced atomically in the same directory. A failed replace leaves the previous file.
- An unwritable directory, a corrupt or truncated database, or a corrupt journal JSON row prints FAIL and Recovery and exits 1. There is no traceback. Recovery for a bad database names `GOMJOBBAR_DATA_DIR` and `JOURNAL_DB_PATH`.
- Applications, tailor, skills, and role sentence print a short human summary. `journal --get` stays JSON.
- The UI fallback operator key is `default`. The empty-operator case in Decision 0022 still yields to the seeded sim user.
- A year span is not a phone. An opening parenthesis on a phone is kept.
- A string `skills` value is an error. It is not split into letters. `skills log` refuses a banned term in `--skill`, `--repo`, or `--context` and writes nothing.
- Nothing is submitted or sent (Decision 0006).

**Rationale:**
- Rejected **writing the file and deleting it after the scan**: a crash between those steps leaves the restricted text on disk. Scan first.
- Rejected **widening the repo-wide literal scan to amounts and level phrases**: existing docs mention pay figures. The repo guard stays literal. Drafts use the broader scan.
- Rejected **showing bare UTC on the CLI**: the operator reads local time. Storage stays UTC so the due date does not shift to the previous evening.
- Rejected **keeping `followed_up_at` across a new submission**: that stamp would hide the next due follow-up.

**Consequences:**
- `cvs/` and `data/journal_seed_<user>.json` are out of scope.
- Redirect and private-address checks on `load_job_from_url` are Decision 0028. This decision does not add them.
- Decision 0029 widens the draft scan, the saved-answer rule, and the package fields that are scanned, and it counts follow-up days on the local calendar. Stamp display and UTC storage from this decision stay.
- Module docs for the CLI, applications, and the fact sheet match this behavior.

**References:** `gomjobbar/term_scan.py`, `gomjobbar/cli.py`, `gomjobbar/intelligence.py`, `gomjobbar/draft_sources.py`, `gomjobbar/applications.py`, `gomjobbar/fact_sheet.py`, `gomjobbar/ui/loop.py`, Decision 0006, Decision 0022, Decision 0028.

---

## Decision 0028: Defer redirect and private-address checks on job fetch (2026-11-24)

**Status:** Accepted (deferred implementation)

**Context:** Review of `load_job_from_url` noted that a fetch can follow redirects and can be aimed at a private address. The rc-1 lane does not implement that block.

**Decision:** Do not add redirect blocking or private-address blocking in `load_job_from_url` now. `http_job_url` still refuses a non-http scheme and a URL with no host. A later decision has to name the block before any code lands.

**Rationale:**
- Rejected **implementing the check in this lane**: deferred out of this lane. A partial block would look finished while missing cases.
- Rejected **dropping the note**: the next lane would reopen the same review comment.

**Consequences:**
- `load_job_from_url` may still follow redirects and may still fetch an address the operator typed, including a private one. Do not treat that as closed.
- The later decision should name redirect hops, private and link-local ranges, and DNS rebinding before code changes `load_job_from_url`.
- No submit or send path is added (Decision 0006).

**References:** `gomjobbar/intake.py` `load_job_from_url` and `http_job_url`, Decision 0006, Decision 0027.

---

## Decision 0029: Normalize draft scans and count follow-up days locally (2026-11-24)

**Status:** Accepted. Saved-answer, compensation, and level-wording bullets superseded by Decision 0030.

**Context:** The rc-3 review found that a level or pay string could hide behind fullwidth letters, confusable letters, zero-width characters, or separators. Compensation matched a prefix, so `current salary 185000`, `EUR 150000`, and `got_185k_salary` were drafted. Saved answers were restricted only when the label matched a short pay phrase. `synthesis.json`, `report_seed.md`, `tracker_addition.tsv`, and `ats_audit` were written before a scan. A posting that named a level or a pay range failed a clean journal. Follow-up due dates used the UTC calendar day, so a late-afternoon Pacific submission was due a day late. A phone and a year span on one line were dropped. `scripts/ci-local.sh` treated a trufflehog git-mode error as a pass.

**Decision:**
- Draft scans normalize with NFKC, strip format characters, fold Cyrillic and Greek lookalikes, and collapse separators before matching. The repo-wide guard stays the literal banned word.
- Compensation is a value shape: a number near a pay word, a `k` or `M` amount, a range, grouped thousands, a currency symbol or code on either side, or an hourly rate. `401k` and a `k` below 20 with no pay word and no currency symbol are not pay. A `4k` display is not pay.
- A currency amount next to budget, cost, savings, spend, revenue, or grant is not pay when no pay word is in that window. Hourly rates stay restricted in that window. `$5,000 budget` and `Saved $2M in cloud costs` pass. A bare `$2M` stays restricted.
- Level and access use a variant table after the fold. `Secret management with Vault`, `TypeScript (TS)`, `TS/JS`, `SCSS`, and `Cleared the backlog` pass. `top-secret`, `T.S./S.C.I.`, standalone `TS` and `SCI`, and `cleared` outside that backlog phrase stay restricted.
- A saved answer is restricted by the question category or the value shape. The category covers pay, compensation, salary, wage, rate, income, rewards, range, base, OTE, TC, level, access, investigation, polygraph, vetting, classified, and the banned word. A pay-shaped or level-shaped value is restricted on its own. `Work authorization` / `US citizen` stays available.
- Before any package write, the scan covers the resume, cover letter, fact sheet journal sections, answers, outreach, synthesis fields (`tailored_summary`, `suggested_bullets`, `key_themes`, `gaps_and_mitigation`, `tracker_addition`), the report seed, the tracker fields, and the ATS audit. A hit is FAIL, zero files, and recovery that names the artifact.
- Fact sheet sections `Job`, `Requirements`, and `Gaps`, the posting title and company in the draft heading, and posting-only ATS missing-term lines are not a hit. Journal facts and model fields still are. Recovery names the artifact or journal source to edit. A posting requirement is not a reason to change the journal.
- `follow_up_due` and `is_follow_up_due` use the local calendar day. `submitted_at` storage stays UTC. A date-only value keeps that day. This supersedes only the UTC due-date calendar. Decision 0027 still shows stamps in local time and stores timestamps in UTC.
- `_phone_from` masks a year span before the phone pattern, so `555 123 4567 2019 - 2023` keeps the phone.
- `skills log` uses the same draft scan on `--skill`, `--repo`, and `--context`.
- `scripts/ci-local.sh` runs trufflehog in git mode only. A git error fails the step. There is no filesystem fallback. When `.git` is a worktree file, the git common dir is mounted read-only at its host path. That mount does not use `:Z`.

**Rationale:**
- Rejected **a label allowlist for saved answers**: a new pay question would be copied until the list grew. Category plus value shape fails closed.
- Rejected **scanning the whole synthesis JSON dump**: the dump embeds the fact sheet, which copies the posting. Field scans keep the posting out and still see model text.
- Rejected **failing because the posting states a level or a pay range**: the operator cannot edit the posting. A clean journal still produces a package.
- Rejected **keeping the UTC due date**: a Pacific afternoon is the next UTC day, so the follow-up opened a day late. Local calendar days match the clock the operator reads. Storage stays UTC.
- Rejected **a filesystem secret-scan fallback**: a git-mode error was exiting 0. The step fails loud. The worktree mount is what lets git mode run in a linked worktree.

**Consequences:**
- `$5,000 budget` passes because a non-pay word is next to it and no pay word is near. Hourly pay never uses that window. If the window cannot be decided, the amount stays restricted.
- Decision 0028 is unchanged. Redirect and private-address checks stay deferred. `cvs/` and `data/journal_seed_<user>.json` stay out of scope.
- Nothing is submitted or sent (Decision 0006).

**References:** `gomjobbar/term_scan.py`, `gomjobbar/intelligence.py`, `gomjobbar/cli.py`, `gomjobbar/applications.py`, `gomjobbar/ats.py`, `gomjobbar/skill_match.py`, `scripts/ci-local.sh`, Decision 0027, Decision 0028, Decision 0006.

---

## Decision 0030: Structural B2 after rc-3; denylist kept only as a backstop (2026-11-24)

**Status:** Accepted. Supersedes the saved-answer, compensation, and level-wording bullets of Decision 0029. The rest of Decision 0029 stands.

**Context:** Tester failed rc-3 after three denylist rounds. Each round closed some misses and opened others: a sentence-final period hid `current salary 185000.`, snake_case and non-English labels sourced saved pay answers, `DOE Q` and `Active Secret` passed, and ordinary infra text such as `Managed 12,000 Kubernetes nodes` and `Languages: Go, Python, TS` failed closed. Journal role text also reached the model before any scan. Tester recommended a structural fix. Lead set the same design as the rc-4 Definition of Done (T3).

**Decision:**
- Saved answers are default-deny. An answer is sourced into drafts, synthesis, or model context only when its folded label (case and snake_case folded, ASCII only) is an allowlisted category: work authorization and sponsorship, location, relocation, start date and notice period, links (LinkedIn, GitHub, portfolio, website), work setup, and education (school, degree, field of study). Free text such as `Anything else?`, any unlisted label, and any non-English label is never sourced. The text scan still runs on allowed answers as a backstop.
- Journal text is scanned before any model call. `draft_context` returns `restricted_source = "model_input"` when a matching role, skill, or sourced answer is restricted. `assess_job_fit` and `synthesize_for_job` then make no model call, and `generate_tailored_application` returns FAIL with a recovery line that says no model was called. Nothing is written.
- Pay needs context. A number is pay only with a pay word in the same clause (salary, compensation, pay, paid, wage, TC, OTE, earned, income, LPA, CTC), a pay unit right after it (per year, annually, a year, an hour, hourly, per hour, a month, `/yr`, `/hr`), a currency symbol, code, or word on either side (joined forms such as `USD185000` and `150000EUR` included), or an adjacent qualifier (base, rate, rewards, comp, target, desired, expected, annual, made). Lakh and crore amounts and spelled-out amounts (`one hundred eighty-five thousand`) are pay on their own. `X to Y thousand` and Indian grouping are parsed. A currency amount next to budget, cost, savings, spend, revenue, seed, or funding words is not pay when no pay word is near. Percents, years, versions, and `401k` are not amounts.
- The rc-3 rules that treated any value of 10,000 or more, or any `Nk` of 20 or more, as pay are removed. Base, rate, rewards, and comp count only next to an amount.
- Level wording needs level context. The table adds Active, Interim, NATO, and DoD Secret, DOE Q and L, Secret eligibility, Single Scope Background Investigation, T-5, small caps, and leetspeak (`t0p secret`, `S3cret`). A bare TS or SCI is a hit only near level context (SCI, Secret, poly, cleared, eligible, active, interim, access, investigation). `cleared` is a hit only in level phrases, not in `Cleared 2,000 tickets`.
- The scan is a backstop, not the boundary. The boundary is what is sourced (default-deny answers) and when the scan runs (before the model and before any write).
- `synthesis.json` fields outside the drafts are scanned before write: `assessment` text (missing skills not copied from the posting, strength areas, reasoning, recommendations), `send_check`, `draft_roles`, and `draft_answers`. Posting spans are blanked first, so a clean journal still passes when the posting names a level or a pay range.
- Visible variant cases live in `tests/test_rc4_structural.py`. Tester owns a held-out variant corpus that is not in this repo and is never shown to Build. The gate runs it at the pin.

**Rationale:** A denylist cannot tell `185000` the salary from `185000` the request count without context, and every new variant needed a new rule. Default-deny sourcing and a pre-model scan remove the largest leak paths by construction. Context-required matching trades bare-number recall for a resume that can state metrics.

**Amendment (rc-5, 2026-11-24, America/Los_Angeles):** Lead's call: Decision 0030 has no carve-out for distill or review. Every model call, including `distill_catches` and the review path (`gomjobbar review` and `tailor --review`), runs the pre-model scan and sends only matching roles and allowlisted answers. A hit is FAIL, no model call, and a recovery line. `gomjobbar/model_guard.py` is the chokepoint: `_dspy_call` requires `inputs` and `review._complete` calls `require_clear_for_model`. A restricted catch is skipped; the heuristic fallback must not copy raw restricted text into a proposed experience. Autorun logs the recovery and does not crash.

Allowlist prefix entries match a whole label exactly. There is no trailing `.*` on work-authorization, right-to-work, sponsorship, or relocation categories. Compound labels such as `relocation_expected_amount` or `Right to work and expected total` are denied. Deny words (expected, desired, target, minimum, amount, total, package, bonus, earn) win over the allowlist.

Lead also added a non-blocking REVIEW warning for bare `between X and Y k` ranges and `low/high Ns` phrases that have no pay word or unit. The warning names the span, the command exits 0, and writes go ahead. `salary in the low 190s` remains a hit.

The backstop also closes these classes: a currency code split from an amount by quotes, an approximate-magnitude phrase next to a comp word, a pay word plus a spelled magnitude idiom, a currency amount next to equity-grant wording (`grant` is not a non-pay word), investigation-tier tokens for Tier 3 through Tier 5 (`Tier 1 support` still passes), background-form names (SF-86, e-QIP, NBIS), standalone prior-cleared wording, dotted `S.C.I.` plus eligible, hyphen or underscore joined level phrases including a skills-log repo slug, combining accents inside pay words (NFKD and strip marks), and digit-for-letter swaps inside amounts (O/I/l next to digits only). An ATS evidence snippet that is a substring of a longer clean sentence in the resume, letter, or fact sheet is not a pre-write hit.

**Amendment (rc-6, 2026-11-24, America/Los_Angeles):** Reviewer failed rc-5 because model-backed review scanned the whole prompt, including `json.dumps(job)`. A clean journal then failed whenever the posting named a pay range or a level, which regresses the rc-3 posting-echo fix. Recovery blamed the clean journal. Tester failed the same pin on a narrower scan miss: the REVIEW warning skipped `between <N>k and <M>k`, standalone T-5 tokens needed a trailing background word, hyphen-joined level phrases leaked in a skills-log repo slug or in text, and prior-status wording missed `cleared` first.

- `review._complete` requires journal-derived scan texts (the cv, the letter, `_journal_text`, and the research note) and calls `require_clear_for_model` on those texts, not on the prompt that still embeds the job JSON for the model. Tailor, assess, and prepare already scan journal inputs only. A dirty journal with the same posting still fails with no model call. Journal-derived text is still always scanned.
- The non-blocking REVIEW warning for bare k-ranges also matches `between <N>k and <M>k` (optional `k` on the first bound). Pay-word variants remain a hit.
- Standalone investigation-tier tokens, including the T-5 form this decision already names (`T-5`, `T5`, `t-5`), match on their own, without a trailing background or BI word. Infra false positives stay clean (`t3.medium`, `Tier 1 support`).
- `_level_text` folds `-` as well as `_` and `/`. Level phrases use the same separator class, so hyphen-joined wording is a hit in a skills-log `--repo` slug or in text (`access-to-classified`, `currently-cleared`).
- Prior-status wording matches when `cleared` comes first (`cleared previously`, `cleared-previously`) as well as second. `cleared the backlog` and `Cleared 2,000 tickets` still pass.
- ATS JSON evidence uses the same snippet-in-clean-context helper as the markdown audit, so a quoted cost-metric snippet does not fail a clean spend sentence.
- Small Reviewer follow-ups in this slice: a throughput currency amount (`payment service handling $10M/day`), an SLO figure (`target 99.9 SLO`), and an abbreviation plus a small count (`ctc of 50 pods`) are not pay when no pay word or salary-shaped value is present.

Deferred from Reviewer follow-ups, still inside this decision's context rule: `180 to 200 thousand` with no pay word, and a bare `S3cret`. Distill still records a job-lead URL extracted before the scan when a forwarded posting quotes a range; experience distill of that text stays skipped. Full posting-blanking in distill is not in this slice.

**Amendment (rc-7, 2026-11-24, America/Los_Angeles):** Lead's call after Tester failed rc-6: stop widening exact-match regexes. The pass bar is 0 silent leaks and 0 must-pass false positives. A must-pass false positive is a block or a warning on a clean infra line (for example `between Nk and Mk req/s` must not warn).

- A saved answer in a non-numeric category that holds a bare number-shaped amount is rejected. That covers `Degree: 185k`. Years, short counts, and zips stay allowed.
- Exact level terms still hard-block. Ambiguous level-vocabulary hits become non-blocking REVIEW warnings that name the span, exit 0, and still write. That covers status-first wording with a short gap (`cleared in a prior role`), support-tier (`Tier 1 support`, `Tier 3 support`), instance-family names (`t3.medium`, `t3-medium`), and `cleared` plus an ordinary noun (`cleared the backlog`, `Cleared 2,000 tickets`). An ambiguous hit counts as warned, not leaked, and must never silently pass. Exact terms such as `cleared previously`, `Holds T-5`, and `Holds Tier 3` stay FAIL.
- Worded ranges (`180 to 200 thousand`, `Nk to Mk`, `between Nk-Mk`) block when there is pay context and warn when there is not. No deferrals.

Reviewer also failed rc-6 on a test-only gap: the draft half of `review._model_scan_texts` had no killing test. A restricted CV (`Desired salary 185k`) or a restricted letter, each with a clean journal and a clean posting, is FAIL with no model call. Mutants that drop the cv, drop the letter, or replace the whole scan list are killed. Dropping the journal from the scan list stays equivalent, because `_review_context` already catches a dirty journal. Dropping the research note is moot while research is off (Decision 0025). If research turns on, company pages that state pay would FAIL review with a journal recovery line (the same class as the rc-5 posting-echo miss); blank or exempt third-party text then.

**Tradeoffs:** A bare `185k` or `185 000` with no pay word, currency, or unit nearby is not restricted. A bare `between 180 and 200k` or `the low 190s` is a non-blocking REVIEW warning, not a FAIL. Saved answers outside the allowlist, even harmless ones such as years of experience, are not sourced. A posting-only restricted term that the journal repeats in a matching role now fails at `model_input`.

**Rejected alternatives:** Another denylist round (rejected after rc-1 to rc-3). Treating every large number as pay (blocks ordinary resumes). A label denylist for answers (misses snake_case and other languages by design).

**Amendment (rc-8, 2026-11-24, America/Los_Angeles):** Reviewer and Tester both failed rc-7. Lead's pass bar is unchanged: 0 silent leaks and 0 must-pass false positives (a block or a warning on a clean infra line). rc-8 reconciles Reviewer B1 with Tester's must-pass FPs and closes Reviewer B2 plus Tester's silent range shapes.

- The guarded pre-model scan (`require_clear_for_model`) returns REVIEW warnings for ambiguous hits, and the pre-write scan (`apply_banned_draft_status`) records them on the package. Review, `tailor --review`, prepare, score, distill, and the UI print the REVIEW line naming the span, exit 0, and keep the warnings in the package or report. A new path that skips this chokepoint is a FAIL. The model may still be called; exact terms still block with 0 calls.
- Warn only when a level or status qualifier is nearby, never on the bare shapes. Must not warn: `Tier 1-5 support`, `t3.medium` / `t3-medium`, and `cleared` plus a work noun (`tickets`, `alerts`, `backlog`, `blockers`). Must warn: `Tier 3 role/position/level/investigation`, `cleared prior to joining Acme`, and `prior TS`. Instance-family names are infra unless a qualifier sits next to them. Both lists live in `tests/fixtures/must-pass.txt` and `tests/fixtures/must-warn.txt`.
- `DCSA cleared` and `cleared DCSA` are exact level terms and hard-block. `prior TS` is ambiguous (Top Secret vs TypeScript) and warns. `prior TS/SCI` is exact (the two tokens provide level context) and blocks.
- In a non-numeric category, a thousands-grouped number (1,000 or more with separators), a k/K/m suffix, a currency marker, or a bare integer of 5 or more digits is an amount. The 100,000 threshold is gone. `Degree: 99,500`, `Degree: 85,000`, `Degree: 50k`, and `Degree: 185000` are rejected. `Education: 2019`, `Location: 94107`, `Start date: 2 weeks`, and `Education: 401k` stay allowed. `Years of experience` is an allowlisted numeric category: `10` is allowed, `185k` is rejected.
- One general range detector covers two numbers joined by `to`, `-`, or `and` after `between`, where at least one bound has k, thousand, or a 6+ digit magnitude, excluding throughput and latency units. It blocks with pay context and warns without. That closes `N to Mk`, a bare hyphenated `Nk-Mk`, `between N and M thousand`, and bare `N,000 to M,000`.
- A review Recovery line on a draft hit names the draft (`targeted_resume_md` or `cover_letter_draft`), not the journal.

**Amendment (rc-9, 2026-11-24, America/Los_Angeles):** Lead's call after Reviewer and Tester both failed rc-8 at `0a54031`. Lead's pass bar is unchanged in kind: 0 silent leaks and 0 must-pass false positives. The bar is now frozen at Tester's 219-case held-out corpus. Probes Tester adds after this pin may only block the release for exact level terms, pay with context, bare amounts in non-numeric answers, or regressions. Anything else is a follow-up issue.

- Build may never downgrade an exact level term to a warning. This is non-negotiable. It covers "prior TS" style abbreviated-level prior wording and the tier-investigation pattern (`Tier 3 investigation`, `Tier 3 background investigation`, `Tier 4 BI`). Both hard-block. A fixture or test that reclassifies an exact term as a warning is a FAIL.
- "cleared for Q" and "cleared for a Q" hard-block, as do "holds Q", "active Q", "cleared Q", "L cleared", "Q cleared", and "cleared for L". Bare "Q" or "L" in ordinary text still passes. "holds Secret" (no article) and "hourly 120" also hard-block.
- "cleared by <agency>" for DCSA, DOD, and DOE hard-blocks, as does post-verb "cleared DOD" / "cleared DOE". This closes the 1 silent leak on Tester's 211-case baseline and the matching fresh probe.
- Range detection also folds Unicode dashes, accepts `through` / `thru` and tilde joiners, and keeps decimal bounds such as `1.5M to 2.0M` in one span. Bare shapes warn; pay context still blocks.
- Must-pass false positives on the 219-case corpus are closed: allowlisted "Where are you located" / "Where are you based" treat a 5-digit value as a postal code; storage, bandwidth, and capacity units (byte sizes, Gbps, users, nodes, pods) do not warn; an ordinary engineering "role" near `t3.medium` does not warn.
- Heuristic (no-model) review records REVIEW warnings on the report and in `review.md`. `_dspy_call` returns `(result, warnings)` per call.
- `tests/fixtures/must-block.txt` sits beside must-pass and must-warn. All three are seeded from cases named in the rc-4 through rc-8 Reviewer verdicts and the public-safe Tester COMMENT.md files, plus the Lead rc-9 classes above. One parametrized test asserts each line's class exactly.

**Amendment (rc-10, 2026-11-24, America/Los_Angeles):** Reviewer failed rc-9 at `16fe153` on Secret tooling and Q&A must-pass regressions. Tester then failed the same pin: the frozen 219-case bar was met (219/219, 0 silent leaks, 0 must-pass FPs), but 5 post-freeze blockers qualified (regressions and exact terms). Lead's pass bar and the 219-case freeze are unchanged. Later probes may only block for exact level terms, pay with context, bare amounts in non-numeric answers, or regressions.

- The no-article Secret form is limited to holds/held. have/with/obtained require an article. A following tooling noun is excluded. `holds Secret` still hard-blocks. A generated test covers every verb x article x tooling noun.
- `hourly` is pay-adjacent for a bare amount (`hourly 120`, `$85 hourly`) but not before a quantity plus a storage or job unit (`hourly 100 GB backups`, `hourly 12 jobs`).
- Q/L status-verb and "cleared for" forms skip Q&A and Q/A, and require the letter to end the phrase or be followed by a level word. `holds Q`, `active Q`, and `cleared for Q/L` still hard-block. `current Q roadmap` and `holds Q items` pass.
- Investigation tiers in any numeral form (Tier 3/4/5, III/IV/V, three/four/five) are folded to digits once, then one pattern hard-blocks when followed by investigation, background, or BI, and when a holds verb is present. A generated test covers numeral forms x investigation words. `tier 3 background jobs` remains a known over-block and is a follow-up, not a fix.
- Dots are folded out of agency acronyms before the match, so `cleared by D.O.E.` / `D.C.S.A.` / `D.O.D.` hard-block.
- Tests kill a restored optional article, a dropped Q&A guard, M1 (magnitude gate with a unit that is not excluded), N7 (instance qualifier swap), and N8 (agency status qualifier drop).

## Decision 0031: Freeze the privacy gate at rc-10 (2026-11-24)

**Status:** Accepted
**Date:** 2026-11-24, America/Los_Angeles

The owner froze the Decision 0030 privacy gate at gomjobbar `origin/main` `32ad3b331d3ad368011c1510efcf0a52ef275ad3` (rc-10). There will be no further release candidates and no further scanner work on this gate. The work had gone too deep into wording edge cases. The pin is good enough for v1: it blocks exact level terms, pay figures next to pay wording, and amounts in answers that should not have numbers, and it met Tester's frozen 219-case bar. The owner is the only user and reviews his own drafts.

v1 now moves to five real applications. Nothing is submitted until the owner says so.

**Low-priority leftovers (not a release block; do not start another rc to fix them):**

- "prior TS" also blocks a TypeScript-sense use.
- "tier 3 background jobs" over-blocks.
- ranges in rows or records now warn (Lead to rule).
- bare 185k-ish, 180k/200k, and "180k or 200k" are silent.
- "cleared by the <agency>" (with an article) only warns.
- warning spans show a folded dash instead of the original character.
- mutants M4, M5, M14, and M19.

A GitHub issue for those leftovers is not filed here. A form for that is pending with the owner.

## Decision 0032: Experience graph is an optional layer on the journal (2026-11-25)

**Status:** Accepted
**Date:** 2026-11-25, America/Los_Angeles

The Experience Journal already stores skills (with aliases and evidence, D-0004), experiences, and education as raw JSON. That shape is not enough for honest matching: a resume parser sees a tool name and misses depth, layer, evidence, and adjacent skills that can show a posting gap is surmountable.

**Decision:** Extend the journal shape in a backward-compatible way with three optional vectors: skills (already present), projects (bounded bodies of work), and contexts (environments or constraints). Skills and projects may carry:

- layer: hardware, storage, fs, scheduler, platform, identity, middleware, app, people
- depth, with optional years per depth: used, configured, supported, designed, built, owned-end-to-end
- scope or scale, and a cross-team integration role
- evidence (existing list, plus optional kind and artifact)
- adjacency tags that name a gap a fact can bridge (for example `NFS -> enterprise NAS`)
- visibility: public, resume, journal, or private

Existing journals without these fields remain valid. Persistence stays raw JSON (Decision 0002). `JournalData.from_dict` / `to_dict` keep the new fields on write-back the same way they keep aliases and evidence.

Validation is opt-in through `gomjobbar experience validate FILE`, which checks the closed lists and runs the frozen B2 privacy scan. It does not write the journal and does not submit. The capture skill in `skills/experience-capture/` interviews a user, writes schema-valid JSON, and must validate before saving. Personal experience data stays out of this public repo.

**Rejected alternatives:**

- A second store beside the journal. Rejected: D-0004 already puts evidence on the skill record, and a second database would drift.
- Forcing every journal write through the new validator. Rejected: that would break existing string-skill journals and the raw-first rule.
- Free-form layer and depth strings with no closed list. Rejected: matching needs a stable vocabulary; the lists can grow later by a new decision.

## Decision 0033: Deterministic eligibility gates before tailor and handoff (2026-12-17)

**Status:** Accepted
**Date:** 2026-12-17

Location knockouts, closed deadlines, stale packs, deny-listed terms in a rendered PDF, off-track titles, and too many applications to one employer were slipping through because nothing checked them as data. Fit score and the privacy scan do not answer those questions.

**Decision:** `gomjobbar/gates.py` runs those checks as pure functions of the posting, the journal, and a clock. Preferences live on the journal key `eligibility` (home state, allowed states, deny-list, title guards, and the numeric thresholds). Env vars with the `GOMJOBBAR_` prefix override that key for one process. Defaults are generic: company cap 2 in a 30-day window, posting warn/fail at 21/45 days, pack warn/fail at 7/14 days. Deny-list and title guards are empty until the journal sets them. Nothing in the repo names a person, an employer, or a home.

A hard failure blocks `job intake --track`, `tailor`, `prepare`, `packs write`, and the PDF deny-list inside `pdf`. `gomjobbar gate` is the explicit review command and exits 1 on a hard failure. `--override` records the failure and lets that command continue. `--referred` overrides only the title guard and the company cap. Nothing is submitted (Decision 0006). `rank` prints `ineligible` or `gate-warn` on a lead and does not drop or tailor it.

**Rejected alternatives:**

- Asking a model whether the candidate is eligible. Rejected: these checks are dates, state lists, and strings. A model can miss a state list that a parser can name.
- Hardcoding one person's state, deny-list, or target track in code or tests. Rejected: this repo stays reusable. The journal holds that data.
- Auto-skipping an ineligible lead with no report. Rejected: the operator has to see the parsed location, date, term, or count.

**References:** `gomjobbar/gates.py`, `gomjobbar/cli.py` (`gate`, and the hooks on intake, tailor, prepare, pdf, packs write, rank), `docs/modules/gates.md`, Decision 0006, Decision 0027.

## Decision 0034: Private means private (2026-12-30)

**Status:** Accepted
**Date:** 2026-12-30

Experiences and projects can be marked `journal` or `private` (Decision 0032). A person who sets that expects the record to stay out of anything they might send or that a model might read. Leaving it in a score, a review note, or an application answer would still quote it.

**Decision:** Experiences and projects marked `private` or `journal` are kept off drafts, review output, and model context: the tailored resume, the fact sheet, ATS audits, `synthesis.json`, review output, the cover letter, and model context. Unset or empty visibility stays visible, so an older journal with no visibility fields still drafts. The records stay stored on the journal (Decision 0002). Their owner can still read them with `journal --get`.

**Rationale:** Users expect private to mean private. The rule is one filter, `draft_visible`, applied at each output. It is small and reversible: a later decision can narrow the surfaces without a new store.

Rejected alternatives:

- Omit private text from the letter only, and still use it for scoring, review, and asks. Rejected: the score, the review note, or the drafted answer would still quote the private record.
- Delete private records from the journal. Rejected: the person still wants them stored for their own notes.
- Treat unset visibility as hidden until the person opts in. Rejected: existing journals have no visibility field and must keep producing a resume, including a `## Projects` section when a project matches.

**Consequences:** Hidden records are not evidence for review grounding and are not a source for an ask draft. They are dropped before the six-role draft cap, so a private role cannot push a visible role out of the resume, `matched_roles`, or `draft_roles`. The restricted-input scan still reads every matching hidden role and project, and a restricted term there still blocks a model call (Decision 0030). `journal --set`, `journal --merge`, and `experience load` store a known visibility in lowercase without surrounding space, and they refuse an unknown or non-string value without writing.

**References:** `gomjobbar/draft_sources.py`, `gomjobbar/review.py`, `gomjobbar/asks.py`, `gomjobbar/fact_sheet.py`, `gomjobbar/intelligence.py`, `gomjobbar/experience_setup.py`, `docs/modules/intelligence.md`, Decision 0002, Decision 0030, Decision 0032.

## How to Add a New Decision

1. Prefer the portable `/adr` skill (it appends here when `docs/DECISIONS.md` exists).
2. Append a new `## Decision NNNN: ...` section **above** this "How to Add" section (keep this section last).
3. Update any code comments that previously said "TODO: decide" or obsolete "stub" claims to say "See Decision 000N".
4. If an old decision is overturned, change its status to "Superseded by NNNN" and add a forward link in the new entry.
5. Update `AGENTS.md` or this header only when the *process* changes.

---

*This document was seeded during Phase 1 documentation work and extended through Decision 0011 (portable skills + OQ/docs bootstrap). All Phase 0 choices that were at risk of being re-debated have been captured here with their rejected alternatives.*

