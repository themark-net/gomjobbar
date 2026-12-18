# Open Questions

**Purpose:** Central index of open questions, TBDs, and parked decisions for multithreaded work.  
**Agents:** Scan this file at the start of multi-step work. Promote architectural answers via `/adr` (appends to `docs/DECISIONS.md` — Decision 0011).  
**Methodology skill:** `~/.grok/skills/open-questions/`

**Status values:** open | blocked | tbd | answered | promoted-to-adr | wont-do  
**Priority:** P0 (blocks MVP) | P1 (next milestone) | P2 | P3 (someday)

## Index

| ID | Priority | Status | Title | Blocks | Related |
|----|----------|--------|-------|--------|---------|
| OQ-0001 | P0 | answered | Test hardening without live LLM | MVP CI confidence | tests/test_intelligence_offline.py |
| OQ-0002 | P1 | answered | Add `--job-url` to `score` CLI | CLI parity / operator UX | cli.py, intake.py |
| OQ-0003 | P1 | answered | MVP smoke: one fixture + optional live dry-run | MVP declaration | ops/runbook-mvp.md, ops/smoke-results.md |
| OQ-0004 | P2 | answered | Output quality criteria / lightweight eval | Post-MVP quality loop | tailor artifacts |
| OQ-0005 | P2 | answered | PDF/DOCX structured import quality ceiling | Journal fidelity | importers.py, Decision 0009 |
| OQ-0006 | P2 | tbd | Job URL fetch failures on some ATS pages | Job intake reliability | intake.py |
| OQ-0007 | P3 | tbd | Public-repo policy for `cvs/*.pdf` personal resumes | Privacy if repo public | cvs/, .gitignore |
| OQ-0008 | P3 | tbd | Gom-Jabbar 0–100 ↔ career-ops A–F score mapping | Deeper interop | Decision 0005 |
| OQ-0009 | P3 | tbd | Reactive Resume thin wiring | Optional export path | Decision 0010 forward notes |
| OQ-0010 | P3 | tbd | Scheduled catchbox poll (cron/systemd) | Hands-off capture | intelligence.catchbox_poll |
| OQ-0011 | P2 | tbd | Distill DSPy “enhance” vs heuristics | Journal quality from catches | intelligence.distill_catches |
| OQ-0012 | P2 | tbd | Journal Asks library chrome (browse stickies offline the loop) | Optional later UX | Decision 0015, design 08 |
| OQ-0013 | P2 | answered | ATS/keyword gap report: overlap vs embeddings | Post-MVP quality / send-time checklist | T-0026, gomjobbar/ats.py |
| OQ-0014 | P1 | answered | Public copy vs shipped HITL product | Agent/operator confusion | README, pyproject, Decision 0006 |

**Master task backlog:** [docs/TODO.md](TODO.md) (maps OQs → T-NNNN tasks).  
**ADR index:** [docs/adr/README.md](adr/README.md).

## Detail

### OQ-0001: Test hardening without live LLM

- **Priority:** P0
- **Status:** answered
- **Created:** 2026-07-10
- **Updated:** 2026-07-10
- **Blocks:** Declaring MVP “CI-proven”
- **Blocked-by:** —
- **Related-ADR:** Decision 0010, Decision 0012
- **Related-code:** `tests/test_intelligence_offline.py`, `tests/fixtures/`, `gomjobbar/intelligence.py`
- **Feature/runbook:** mvp-closed-loop

**Question:** What is the minimum mock/fixture set so assess/tailor/distill shapes and CLI wiring are tested without calling Grok/Ollama?

**Context:** `test_dspy_llm_stub` was `assert True`. Shape tests existed but did not prove the DSPy path.

**Options:**
1. Mock `GomJobbar.lm` / `dspy.Predict` return values for fixed fixtures.
2. Golden journal + job JSON with recorded offline responses (VCR-style).
3. Split “unit shape” vs “live integration” markers; only unit in default CI.

**Recommendation:** (1) + one golden fixture for default CI; live optional.

**Resolution notes:**
- 2026-07-10: Chose (1)+(golden fixtures). `tests/fixtures/golden_*.json`, `tests/conftest.py` (`memory_jb`, `_RoutingPredict`), `tests/test_intelligence_offline.py` cover mocked assess/synthesize/tailor, heuristic fallback, distill with seeded catches, in-memory DB isolation. Default CI stays offline (T-0001 done).

---

### OQ-0002: Add `--job-url` to `score` CLI

- **Priority:** P1
- **Status:** answered
- **Created:** 2026-07-10
- **Updated:** 2026-07-11
- **Blocks:** Operator parity with synthesize/tailor/prepare
- **Blocked-by:** —
- **Related-ADR:** —
- **Related-code:** `gomjobbar/cli.py` (`score` + `_resolve_job_from_args`), `gomjobbar/intake.py`
- **Feature/runbook:** mvp-closed-loop

**Question:** Should `score` accept `--job-url` the same way as `synthesize`/`tailor`?

**Context:** Previously `score` required `--job` JSON only. Operators already use URL intake elsewhere.

**Options:**
1. Yes — mirror synthesize/tailor argument pattern (recommended for UX).
2. No — force score via tailor package assessment only.

**Recommendation:** (1).

**Resolution notes:**
- 2026-07-11: Implemented (1). Shared `_resolve_job_from_args` for score/synthesize/tailor. Tests in `tests/test_cli_score.py` (T-0010).

---

### OQ-0003: MVP smoke — fixture + optional live dry-run

- **Priority:** P1
- **Status:** answered
- **Created:** 2026-07-10
- **Updated:** 2026-07-10
- **Blocks:** Confidence that runbook-mvp works on this machine
- **Blocked-by:** OQ-0001 helpful but not strictly required for a manual smoke
- **Related-ADR:** Decision 0011, job control
- **Related-code:** `docs/ops/runbook-mvp.md`, CLI
- **Feature/runbook:** mvp-closed-loop

**Question:** When will we execute the documented MVP closed loop once (fixture job JSON, and optionally catch + real job URL) and capture quality notes?

**Context:** Pipeline code exists; process docs now exist. Execution is still an open human/agent task.

**Resolution notes:**
- 2026-07-10: Smoke completed with job control. `import` career-ops cv (md), `tailor --smoke` on fixture job with `llama3.1:8b`, ~66s total, score 85, all 4 artifacts written. Earlier 30B run hung and was killed. Catch poll worked earlier in session (1 message). Live job-url not required for T-0002. See `docs/ops/smoke-results.md`.

---

### OQ-0004: Output quality criteria / lightweight eval

- **Priority:** P2
- **Status:** answered
- **Created:** 2026-07-10
- **Updated:** 2026-09-25
- **Blocks:** Post-MVP quality loop
- **Blocked-by:** OQ-0003 (need real outputs first)
- **Related-ADR:** Decision 0010
- **Related-code:** `gomjobbar/resume_check.py`, `generate_tailored_application`, Home caption
- **Feature/runbook:** quality-loop

**Question:** What objective or checklist criteria mean a tailored resume is “good enough” for human send?

**Context:** Fit score exists; no eval harness or golden comparison.

**Resolution notes:**
- 2026-09-25 (T-0020): Five structural checks, no LLM and no fit-score cutoff. Sendable only when all pass: `## Summary` and `## Experience`; at least two bullets; text is not an offline stub; the job title appears (when it is at least four characters); a journal experience title or company appears. `send_check` rides on the tailor package. Home shows one caption. The human still submits (Decision 0006). A weak fit score is a separate number, not a refusal.

---

### OQ-0005: PDF/DOCX structured import quality ceiling

- **Priority:** P2
- **Status:** answered
- **Created:** 2026-07-10
- **Updated:** 2026-07-11
- **Blocks:** High-fidelity journal from PDFs alone
- **Blocked-by:** —
- **Related-ADR:** Decision 0009
- **Related-code:** `gomjobbar/importers.py`
- **Feature/runbook:** ingestion

**Question:** Is heuristic section-splitting + raw_text enough for MVP, or do we need optional LLM parse?

**Context:** Decision 0009 already chose heuristics + raw preservation. May revisit if PDF quality blocks real applications.

**Resolution notes:**
- 2026-07-11 (T-0021): Improved heuristic parsers for career-ops markdown (`**Title**` / `*Company* | loc | dates`, bullet skills, education degrees). PDF/DOCX still go through the same text path after extract + always keep `raw_text`. Optional LLM parse deferred until heuristics fail real applications (still YAGNI).

---

### OQ-0006: Job URL fetch failures on some ATS pages

- **Priority:** P2
- **Status:** tbd
- **Created:** 2026-07-10
- **Updated:** 2026-11-24
- **Blocks:** Fully automated intake for all portals
- **Blocked-by:** —
- **Related-ADR:** —
- **Related-code:** `gomjobbar/intake.py`
- **Feature/runbook:** job-intake

**Question:** Which ATS domains fail JSON-LD/fallback, and is Playwright (`scraping` extra) worth enabling for MVP?

**Context:** UI notes Indeed-style pages often fail full fetch; URL still recorded as lead.

**Resolution notes:**
- Accept manual `--job` JSON paste as MVP escape hatch.
- 2026-11-24 (S5, ops D-0008): `job intake` parses a saved public Greenhouse, Lever, or Ashby page (and Workday HTML that already contains `jobPostingInfo`) with no network. A login wall or thin body still fails. Recovery remains `--job` JSON or `--html` of a saved posting. Playwright stays out. Not every board is solved, so this question stays open.

---

### OQ-0007: Public-repo policy for `cvs/*.pdf`

- **Priority:** P3
- **Status:** tbd
- **Created:** 2026-07-10
- **Updated:** 2026-07-10
- **Blocks:** Safe public GitHub exposure
- **Blocked-by:** —
- **Related-ADR:** —
- **Related-code:** `cvs/`, `.gitignore`
- **Feature/runbook:** ops-privacy

**Question:** Should personal resume PDFs stay in git, be gitignored, or be history-purged if the repo is/becomes public?

**Resolution notes:**
- (none yet)

---

### OQ-0008: Score mapping Gom-Jabbar ↔ career-ops

- **Priority:** P3
- **Status:** tbd
- **Created:** 2026-07-10
- **Updated:** 2026-07-10
- **Blocks:** Unified scoring UX across tools
- **Blocked-by:** —
- **Related-ADR:** Decision 0005
- **Related-code:** tracker addition fields, career-ops DATA_CONTRACT
- **Feature/runbook:** career-ops-interop

**Question:** How to map 0–100 Gom-Jabbar scores to career-ops 1–5 / A–F without replacing career-ops scoring?

**Resolution notes:**
- Additive only per Decision 0005; design when tracker merge friction appears.

---

### OQ-0009: Reactive Resume thin wiring

- **Priority:** P3
- **Status:** tbd
- **Created:** 2026-07-10
- **Updated:** 2026-07-10
- **Blocks:** —
- **Blocked-by:** MVP closed loop first
- **Related-ADR:** Decision 0010 forward notes
- **Related-code:** CONFIG `reactive_resume_url`
- **Feature/runbook:** export

**Question:** Is Reactive Resume integration still desired, or is Markdown → career-ops PDF enough?

**Resolution notes:**
- Out of MVP.

---

### OQ-0010: Scheduled catchbox poll

- **Priority:** P3
- **Status:** tbd
- **Created:** 2026-07-10
- **Updated:** 2026-07-10
- **Blocks:** Fully unattended raw capture
- **Blocked-by:** Stable interactive catch (already works)
- **Related-ADR:** —
- **Related-code:** `GomJobbar.catchbox_poll`, docs note “future scheduled job”
- **Feature/runbook:** ingestion

**Question:** Should we ship a cron/systemd example for periodic `gomjobbar catch --poll`, or leave scheduling to the operator?

**Resolution notes:**
- Interactive poll is enough for MVP; document example only when requested.

---

### OQ-0011: Distill DSPy enhance vs heuristics

- **Priority:** P2
- **Status:** tbd
- **Created:** 2026-07-10
- **Updated:** 2026-07-10
- **Blocks:** Higher-quality structured experiences from raw_catches
- **Blocked-by:** OQ-0003 quality baseline helpful
- **Related-ADR:** Decision 0010
- **Related-code:** `intelligence.distill_catches` (“could be DSPy enhance in future”)
- **Feature/runbook:** ingestion

**Question:** When do heuristic distill proposals become insufficient, and should we add an optional DSPy enhance pass?

**Resolution notes:**
- (none yet)

---

### OQ-0012: Journal Asks library chrome

- **Priority:** P2
- **Status:** tbd
- **Created:** 2026-09-16
- **Updated:** 2026-09-16
- **Blocks:** Offline browse/edit of stickies without a live job
- **Blocked-by:** Phase C C0 inline path (Fit/Tailor) shipping first
- **Related-ADR:** Decision 0015
- **Related-code:** `gomjobbar/asks.py`, `gomjobbar/ui/` Journal page
- **Feature/runbook:** asks-store

**Question:** After C0, should Journal grow an optional “career data / Asks library” to browse and edit stickies off the application path?

**Context:** Design 08 parks this as optional later chrome. C0 identifies/files along Fit → Tailor only.

**Options:**
1. Keep maintenance on the application path only (C0).
2. Add a Journal sub-panel later (not a new primary nav place).

**Recommendation:** (2) later; do not block C0.

**Resolution notes:**
- Parked. Do not add a sidebar Asks place.

---

### OQ-0013: ATS/keyword gap report — overlap vs embeddings

- **Priority:** P2
- **Status:** answered
- **Created:** 2026-08-23
- **Updated:** 2026-08-23
- **Blocks:** Send-time “will this resume pass keyword ATS?” check
- **Blocked-by:** —
- **Related-ADR:** Decision 0010 (additive artifacts)
- **Related-code:** `gomjobbar/ats.py`, `GomJobbar.ats_audit`, CLI `ats-audit`
- **Feature/runbook:** quality-loop / T-0026

**Question:** Should ATS coverage use embeddings / vector similarity (Resume-Matcher style) or deterministic keyword overlap?

**Context:** Resume-Matcher is the high-star reference. Embeddings add deps and opacity. Gom-Jabbar already has a qualitative 0–100 DSPy score; ATS needs a second, inspectable number plus a missing-term list so the human does not invent keywords.

**Options:**
1. Lexicon + alias overlap, required vs preferred weights, evidence citations (no LLM).
2. Local embeddings (FastEmbed / LiteLLM) for fuzzy similarity.
3. LLM extraction of JD keywords then overlap.

**Recommendation:** (1) now. (2)/(3) only if real applications show systematic false misses.

**Resolution notes:**
- 2026-08-23: Shipped (1). `ats_score` is additive and never replaces Gom-Jabbar `overall_score`. Missing terms are listed with “do not invent.” Score/synthesize/tailor attach `ats_audit`; `ats-audit` CLI is the no-LLM path.

---

### OQ-0014: Public copy vs shipped HITL product

- **Priority:** P1
- **Status:** answered
- **Created:** 2026-09-20
- **Updated:** 2026-09-20
- **Blocks:** Honest operator onboarding; freeze on scrapers
- **Blocked-by:** —
- **Related-ADR:** Decision 0006, 0013, 0019–0021
- **Related-code:** `README.md`, `pyproject.toml`, `gomjobbar/cli.py`, `gomjobbar/intelligence.py`
- **Feature/runbook:** docs-alignment

**Question:** Does the advertised product (autonomous apply agent, JobSpy/niche scrapers as current, interview prep) match what is shipped?

**Context:** README/pyproject said “Autonomous AI Job Application Agent” while Architecture and the UI say HITL, never submit. Strategy memos were linked as if live. T-0049 daily-use was not yet declared.

**Options:**
1. Keep marketing copy; implement scrapers to match.
2. Rewrite public + package + CLI copy to the shipped HITL loop; park strategy memos until T-0049.

**Recommendation:** (2).

**Resolution notes:**
- 2026-09-20: Chose (2). README, pyproject `0.2.0`, CLI `--help`, `GomJobbar` docstring, strategy banners, Decision 0013 Capture note. Serialized queue lives in `docs/TODO.md` starting at T-0049. Did **not** create a new ADR — 0006 already forbids auto-submit. Renumbered to OQ-0014 on reconcile because origin already used OQ-0013 for ATS.
