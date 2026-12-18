# Runbook: MVP closed loop

**Goal:** In under ~30 minutes, go from empty/local setup to reviewable tailored application artifacts without writing Python.  
**Architecture:** [docs/ARCHITECTURE.md](../ARCHITECTURE.md)  
**Open gaps:** [docs/OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md) (esp. OQ-0001–0003)  
**Default surface:** UI (`./run.sh`) — Decision 0022 Home + Admin. CLI below is the first-class alternate for the same stages (0013).

## Prerequisites

- Python 3.10+, `uv` recommended
- Repo checkout: `gomjobbar`
- Optional sibling: `../career-ops` with `cv.md`
- LLM: either `GROK_API_KEY` / `XAI_API_KEY` **or** Ollama with `USE_OLLAMA=true`
- Optional: GMX IMAP credentials for Catchbox

## 1. Environment

```bash
cd /path/to/gomjobbar
cp .env.example .env
# Edit .env:
#   GROK_API_KEY=...   OR   USE_OLLAMA=true + OLLAMA_MODEL=...
#   Optional: GMX_IMAP_USER, GMX_IMAP_PASSWORD
#   Optional: CAREER_OPS_PATH=/path/to/career-ops

uv venv .venv && source .venv/bin/activate
uv pip install -e '.[documents,ui]'
```

Default after env is set: `./run.sh` (drop a file or Check mail; we run). CLI commands below are the same loop without the quizzes.

## 2. Seed the journal

Pick one or more:

**Simulation dogfood (no IMAP — dummy Alex Example):**

```bash
./scripts/seed-sim-dogfood.sh
export JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db
# UI: JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db ./run.sh  → Home picks `sim`
```

Step-by-step Poll→Handoff with IMAP **SKIP**, sacred career-ops RO, never submit: [sim-dogfood-checklist.md](sim-dogfood-checklist.md).

```bash
USER_KEY="you@example.com"

# A) career-ops CV (high signal)
uv run gomjobbar import "$USER_KEY" --file "$CAREER_OPS_PATH/cv.md" --format career-ops

# B) PDF / text resume
uv run gomjobbar import "$USER_KEY" --file ./path/to/resume.pdf --format pdf

# C) Catchbox email notes (also lands email CaptureItems)
uv run gomjobbar catch --test
uv run gomjobbar catch "$USER_KEY" --poll

# D) Unified capture (PDF / file / email fixture)
uv run gomjobbar capture land "$USER_KEY" --file ./path/to/resume.pdf
uv run gomjobbar capture land "$USER_KEY" --file ./note.wav --source mobile-fixture --dedupe-key phone-1
uv run gomjobbar capture list "$USER_KEY"
uv run gomjobbar capture process "$USER_KEY" --id cap_01
uv run gomjobbar capture apply "$USER_KEY" --ids cap_01 --confirm
# Optional phone land API (same inbox): set GOMJOBBAR_LAND_TOKEN then
# uv run gomjobbar capture serve "$USER_KEY"

# Optional: promote raw_catches → structured experiences (bridge)
uv run gomjobbar distill "$USER_KEY" --dry-run
uv run gomjobbar distill "$USER_KEY" --apply

# Verify
uv run gomjobbar journal "$USER_KEY" --get | head
```

## 3. Target a job

**Mailbox leads (primary — after Capture Apply / distill):**

```bash
uv run gomjobbar distill "$USER_KEY" --apply
uv run gomjobbar leads list "$USER_KEY"
uv run gomjobbar job load "$USER_KEY" --from-lead 0
```

**Saved public posting (no network) or one URL.** Does not submit. `--track` records it on the application list.

```bash
uv run gomjobbar job intake "$USER_KEY" --html ./posting.html
uv run gomjobbar job intake "$USER_KEY" --job-url 'https://...' --track
```

In the UI: drop the email/file or Check mail. Home classifies and runs the latest job. Paste only if retrieve failed and the stored text is thin.

**URL / JSON (secondary) · Discover (tertiary):**

**Fixture path (smoke — small model + timeouts):**

```bash
# Prefer smoke mode so we never hang on 30B models during MVP validation.
# Requires Ollama with OLLAMA_MODEL_SMOKE (default llama3.1:8b) pulled.
export LLM_SMOKE_MODE=true
export LLM_TIMEOUT_SEC=120
export OLLAMA_MODEL_SMOKE=llama3.1:8b

JOB='{"title":"Senior Platform Engineer","description":"Kubernetes, Python, Linux, observability. Own CI/CD and reliability.","requirements":"5+ years backend or platform; k8s; Python or Go"}'
uv run gomjobbar tailor "$USER_KEY" --job "$JOB" --smoke --output "./artifacts/mvp-fixture" --print-tracker
```

Preflight fails fast if Ollama is down or the smoke model is missing (exit code 2).  
Job control: per-call `LLM_TIMEOUT_SEC`, `LLM_MAX_CALLS` budget, automatic heuristic fallback on timeout.

**Live URL path:**

```bash
uv run gomjobbar tailor "$USER_KEY" --job-url 'https://...' --output "./artifacts/mvp-live" --print-tracker
```

**Career-ops pipeline batch:**

```bash
uv run gomjobbar prepare "$USER_KEY" --from-career-ops --limit 3 --artifacts-dir ./artifacts
```

## 4. Review artifacts

In the output directory expect:

| File | Use |
|------|-----|
| `tailored_resume.md` | Human-edited resume draft |
| `cover_letter.md` | Offline or model letter draft. Human edits it |
| `fact_sheet.md` | Bullet sheet for this posting: job, requirements, matching journal facts, gaps. Human edits it. Not a second resume |
| `synthesis.json` | Full machine package (assessment, bullets, …) |
| `report_seed.md` | Seed for career-ops-style report sections |
| `tracker_addition.tsv` | Paste/merge into career-ops tracker flow |
| `fill_pack.json` / `fill_pack.md` | Phase H answer pack (platform, modules, slots). Optional until `packs assemble` then write. |

**Human only:** edit for truth, merge tracker in career-ops, paste pack into the employer ATS, generate PDF there if desired, submit the application yourself (Decision 0006).

**Asks (Phase C):** Home files experience and runs the job without a sticky quiz. Power-user path on CLI:

```bash
uv run gomjobbar asks identify "$USER_KEY" --job "$JOB"
uv run gomjobbar asks list "$USER_KEY"
```

Stickies persist in the journal DB (not only tailor `qa_answers`). Filing is not submit.

**Fill packs (Phase H):** Home writes a pack when assemble succeeds. CLI:

```bash
uv run gomjobbar packs assemble "$USER_KEY" --job "$JOB" --platform greenhouse
uv run gomjobbar packs write "$USER_KEY" --output "./artifacts/mvp-fixture"
```

## 5. Smoke checklist

- [ ] `./run.sh` Home: drop or Check mail; no sidebar stages
- [ ] `catch --test` ok (if using email)
- [ ] `journal --get` shows skills/experiences and/or raw_catches
- [ ] `tailor` wrote the resume, the letter, and `fact_sheet.md`
- [ ] Resume draft is truthful (no invented employers)
- [ ] Tracker TSV line looks consumable
- [ ] Notes on quality filed under OPEN_QUESTIONS if issues found

## 6. When something fails

| Step | Fallback |
|------|----------|
| LLM errors | Switch Ollama ↔ Grok; check logs; heuristic assess still returns a shape |
| Job URL fails | Use `--job` JSON (OQ-0006) |
| PDF import weak | Prefer career-ops cv.md or LinkedIn (OQ-0005) |
| Unsure of design | Read `docs/DECISIONS.md`; park TBD in OPEN_QUESTIONS |

## 7. Fill a company application in the browser

Decision 0023. This does not submit.

1. `uv run gomjobbar capture serve <user>` with `GOMJOBBAR_LAND_TOKEN` set. Leave it running.
2. Chrome → Extensions → Load unpacked → `gomjobbar/browser`.
3. Extension options: origin `http://127.0.0.1:8765` and the same token.
4. Open the company application. Click the toolbar icon.
5. Exact saved fields pre-fill with a solid outline. A close label pre-fills dashed (an assumption).
6. Edit an identical field and leave the control: that field's latest value updates, previous value kept.
7. Edit an assumption: a new field entry is saved. The field it was copied from stays as it was.
8. Leaving an assumption untouched writes nothing.
9. `uv run gomjobbar fills list <user>` or Admin → Application fields shows what was saved.

Password and secret-like fields are ignored.

## Out of this runbook

Reactive Resume, auto-submit, deep eval harness, Playwright ATS scraping — see OPEN_QUESTIONS P2/P3.
