# Retired Gom-Jobbar Variants — Full Inventory & Salvage Log

**Date archived:** 2026-05-23
**Base chosen:** `gomjobbar/` (clean, Grok-branded, best packaging foundation)
**Archived (full tars kept locally, outside this repository):**
- `2026-05-23-gom-jobbar-calude-full-retired.tar.gz`
- `2026-05-23-gomjobbar-career-system-full-retired.tar.gz`

**Purpose:** Complete backup of the experimental variants so we can later extract any useful code, prompts, architecture, or the recent Ollama work without losing history.

---

## 1. gom-jobbar-calude (the substantial TS experiment)

### Origin & History
- Git remote: `git@github.com:themark-net/gom-jobbar-calude.git` (master)
- Only 3 commits total; last one `8cddaf0` ("whatever today") — messy history with throwaway commits ("garbage from claude").
- Branch tracking: origin/master (no unpushed commits on the branch itself).
- Heavily modified locally at archive time (see "Local Edits" section).

### High-Level Stats at Archive Time (non-huge paths)
- ~193 meaningful files (excluding node_modules/.git inside sub-clones)
- src/: 30 TypeScript files (core logic)
- frontend/src/: 12 files (React/TSX demo UI)
- Nested full copy of `career-ops/` (27M source + its own .git + some user PDFs)
- node_modules/: ~295M (full deps for the TS app + mcp-tools)
- dist/: build output
- logs/, data/, prisma/

### Architecture (what was attempted)
This was a full-stack "product" vision for gom-jobbar:
- **Backend**: Express + TypeScript, Prisma + SQLite, structured error handling, logging (Winston).
- **Intelligence Layer**: DSPy-style modules reimplemented in TS (not the real Python DSPy).
  - `ParseLinkedInProfile`
  - `JobFitAssessor` (detailed scoring + JSON schema validation)
  - `GenerateTargetedResume`
  - `ApplicationQuestionAnswerer`
- **MCP Layer** (Model Context Protocol): wrappers for external tools
  - linkedinScraper
  - aihawkJobApplier
  - reactiveResume
  - resumeMatcher
- **Services/Pipelines**: experienceJournal, jobAnalysisPipeline, resumeGenerationPipeline, applicationAutomation
- **API Routes**: auth, jobs, resumes, applications, dashboard (many still stubbed with "for now return []")
- **Frontend**: Vite + React/TSX + Tailwind, basic pages (Dashboard, Jobs, Applications, Profile, Setup) + recent demo UI additions
- **Local LLM support**: Recent active work on Ollama integration (see dedicated section)
- **Other**: deployment scripts, vitest configs (unit/integration/dspy), optimize-dspy script, SQLite setup, Prisma.

**Key promising ideas worth extracting later**:
- The DSPy module pattern + base class with `callLLM`
- The MCP tool abstraction (especially if we want to integrate external job tools)
- The service pipeline composition
- Ollama detection + model listing helpers
- The detailed JobFitAssessor prompt and schema (good structured output example)
- Prisma schema for the data model
- Demo UI patterns and the added CLAUDE.md coding guidelines

### Recent Uncommitted Work (the "newest" development)
At the time of archiving, the working tree had:
- **Modified** (tracked): CLAUDE.md, frontend/src/App.tsx (large demo UI added), package*.json, src/dspy/base.ts, src/types/index.ts, src/utils/config.ts
- **Untracked (new)**: AGENTS.md, OLLAMA_USAGE.md, prisma.config.ts, src/utils/ollama.ts, test-ollama-config.ts, + the entire `career-ops/` nested tree

**Ollama-specific new files** (copied to `retired-code/calude-ollama/`):
- `src/utils/ollama.ts` — `isOllamaAvailable()`, `getAvailableOllamaModels()`
- `test-ollama-config.ts`
- `OLLAMA_USAGE.md` — env vars (USE_OLLAMA, OLLAMA_MODEL=qwen3-coder:30b, OLLAMA_HOST, temperature, etc.)

**Local edits diff** saved in full as `retired-code/calude-local-edits.diff` (869 lines). Highlights:
- Switched caching mention from PostgreSQL → SQLite
- Large placeholder/demo UI added to App.tsx showing features, AI providers (including local Ollama qwen3-coder:30b), usage instructions
- Appended a full set of "CLAUDE.md behavioral guidelines" (think before coding, simplicity first, surgical changes, goal-driven execution, etc.)

These edits show active iteration on making the app more usable in demo mode with local models.

### Nested career-ops/ copy (also archived)
A complete snapshot of the reference `santifer/career-ops` (including its own .git, modes/ (all languages), dashboard/ Go TUI code, .claude/skills/, .opencode/ commands, PDFs, etc.).  
We already have a live top-level copy of career-ops/ in DEVELOP/, so this was redundant. Kept in the full tar for completeness.

---

## 2. gomjobbar-career-system (the near-empty skeleton)

### Stats
- 2 commits (newest in the family on 2026-05-17)
- Tracked remote: themark-net/gomjobbar-career-system
- Almost no source code

### Contents (everything that existed)
- `pyproject.toml` — declares `gomjobbar = "gomjobbar.cli:main"` (the module never existed)
- `docker-compose.yml` — server + ollama services (ports 8000 + 11434)
- `README.md` — 2-sentence vision ("CLI, GUI, server backend, and mobile client")
- `.env.example` — GROK_API_KEY, OLLAMA_*, REACTIVE_RESUME_API
- `uv.lock` + a populated `.venv/`
- Nothing else of substance

**Verdict:** Pure placeholder. Archived for the record; almost zero code to extract.

---

## 3. What Was Saved Immediately (in the new base)

All high-value, non-huge source was copied **before** archiving into:

`gomjobbar/retired-code/`

- `calude-ts/src/` — full dspy/, mcp/, services/, routes/, utils/ (including the ollama.ts at the time of copy), types/, db/, middleware/, index.ts
- `calude-ts/frontend/src/` — all pages + components + types + api utils
- `calude-ts/scripts/` — all 6 scripts (optimize-dspy.ts, setup-sqlite.sh, deploy-*, fix-imports, init-db)
- `calude-ts/` — package.json, tsconfig, prisma/schema.prisma, prisma.config.ts
- `calude-ollama/` — the exact newest Ollama files + OLLAMA_USAGE.md + AGENTS.md
- `calude-other/` — README, DEPLOYMENT.md, mcp-tools/README
- `skeleton/` — the entire (tiny) content of the career-system variant
- `calude-local-edits.diff` — complete 869-line git diff of the local modifications

These copies are small (~83K), immediately usable, and under git in the new base. We can now iterate on them cleanly (port the good DSPy/MCP/Ollama patterns, the pipeline ideas, etc. into a proper Python/DSPy + Grok implementation or hybrid).

---

## 4. Full Tars Created

Location: local archive outside this repository

- `2026-05-23-gom-jobbar-calude-full-retired.tar.gz` — **everything** (node_modules, .git histories of both the app and the nested career-ops, logs, dist, PDFs, uncommitted files, everything). Use `tar tzvf ... | less` or extract selectively later.
- `2026-05-23-gomjobbar-career-system-full-retired.tar.gz` — the complete (small) skeleton including its .venv.

Both tars contain **all files** exactly as requested. The .git directories inside preserve the (short/messy) commit histories if needed for archaeology.

---

## 5. How to Use Later (extraction examples)

```bash
# List what's in the big tar without extracting
tar tzvf 2026-05-23-gom-jobbar-calude-full-retired.tar.gz | less

# Extract only the interesting source (example)
mkdir -p extracted-calude && tar xzvf 2026-05-23-gom-jobbar-calude-full-retired.tar.gz \
  --wildcards '*/src/dspy/*' '*/src/mcp/*' '*/src/utils/ollama.ts' '*/OLLAMA_USAGE.md' \
  -C extracted-calude

# Or the entire nested career-ops snapshot
tar xzvf ... --wildcards '*/career-ops/*' -C extracted
```

We also have the much more convenient already-extracted copies in `retired-code/`.

---

## 6. Notes & Recommendations for Future Work

- The **DSPy-in-TS + MCP** pattern and the **service pipeline composition** are the strongest conceptual takeaways from the calude experiment.
- The recent **Ollama work** is directly relevant to our Grok + local LLM goals — start there when enhancing the Python base.
- The detailed JobFitAssessor prompt + JSON schema validation is worth porting/adapting.
- We now have a clean, Grok-named, well-packaged base (`gomjobbar/`) with all the good ideas from the variants safely saved and documented.
- The top-level `career-ops/` remains untouched as the primary reference for the mature modes, Go TUI dashboard, evaluation rubrics, tracker logic, etc.

---

**This inventory + the retired-code/ copies + the full tars give us a complete, auditable record.** Nothing valuable was lost.

Next steps (after cleanup): we work exclusively inside the new root `gomjobbar/`, porting the best pieces from the retired experiments (and from the live career-ops reference) into a cohesive Grok-powered implementation.

Generated automatically during the consolidation process.
