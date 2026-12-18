# MVP smoke results (T-0002)

**Date:** 2026-07-10  
**Commit baseline:** job control `e2bca14`+  
**Operator path:** fixture job JSON + local Ollama smoke model

## Environment

| Setting | Value |
|---------|--------|
| Model | `llama3.1:8b` (`--smoke` / `LLM_SMOKE_MODE`) |
| Timeout | `LLM_TIMEOUT_SEC=90` per call |
| Max calls | `LLM_MAX_CALLS=6` |
| Journal | `artifacts/mvp-smoke/smoke_journal.db` |
| User key | `mvp-smoke@local` |
| Wall clock (tailor) | **~66s** (start 14:03:18 → end 14:04:24) |

## Checklist

| Step | Result |
|------|--------|
| Offline unit tests (25) | pass |
| Job control tests | pass |
| Preflight Ollama + model | ok |
| Import career-ops `cv.md` as md | 14 skills, 4 experiences (heading parse fix) |
| Catchbox earlier in session | ok (IMAP); 1 message polled |
| `tailor --smoke` fixture job | **success**, method=dspy |
| Artifacts (4 files) | written under `artifacts/mvp-fixture/` |

## Artifacts produced

| File | Size (approx) |
|------|----------------|
| `tailored_resume.md` | ~1.5 KB |
| `synthesis.json` | ~10 KB |
| `report_seed.md` | ~4 KB |
| `tracker_addition.tsv` | 1 row, score **85** |

## LLM call chain (job control)

1. `assess_job_fit` — used=1 — ~28s — score **85**  
2. `synthesize_for_job` — used=2 — ~21s  
3. `generate_targeted_materials` — used=3 — ~16s  

No timeouts, no budget exhaust. Contrast: prior run on `qwen3-coder:30b` without control hung 15+ minutes with no artifacts.

## Quality notes (sample CV “Jane Smith”)

- Output is reviewable and structured (summary, experience, skills, cover draft).
- Assessment listed **Kubernetes** under missing skills while resume is AI/ML-heavy — honest gap for a platform/k8s-leaning fixture role.
- Experience section titles from import still rough for markdown `**Title**` / `*Company*` lines (import quality — related OQ-0005); raw_text + LLM still produced usable draft.
- Tracker TSV company field empty (fixture job had no company key) — fine for smoke.

## Not run this smoke

- Live `--job-url` tailor  
- `prepare --from-career-ops` batch  
- Full human career-ops PDF merge  

## Reproduce

```bash
export JOURNAL_DB_PATH=./artifacts/mvp-smoke/smoke_journal.db
export LLM_SMOKE_MODE=true LLM_TIMEOUT_SEC=90 OLLAMA_MODEL_SMOKE=llama3.1:8b USE_OLLAMA=true
uv run gomjobbar import mvp-smoke@local --file ../career-ops/cv.md --format md
uv run gomjobbar tailor mvp-smoke@local --smoke \
  --job '{"title":"Senior Platform Engineer","description":"Kubernetes, Python, Linux...","requirements":"..."}' \
  --output ./artifacts/mvp-fixture --print-tracker
```
