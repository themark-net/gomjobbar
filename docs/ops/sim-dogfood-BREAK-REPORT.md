# Sim dogfood — break report (DevBot)

## 2026-10-04 — T-0049 offline closed-loop walk (this worktree)

**When:** 2026-10-04 PT  
**Branch:** `bot/t0049-sim-dogfood` @ `d246612` (origin/main) plus this pass  
**Tree:** `jobbar-master/tmp/t0049-sim-dogfood` (local worktree)  
**Seed:** `./scripts/seed-sim-dogfood.sh --user sim --db tmp/t0049-dogfood/journal.db --force`  
**DB:** `tmp/t0049-dogfood/journal.db` (never `gomjobbar_journal.db`, never user `default`)  
**Constraints:** no live HTTP, no LLM keys, no Streamlit, no scrapers/Playwright/JobSpy, no auto-submit. This does **not** declare T-0049 passed.

### Scorecard (as walked)

| Step | Result | Command | Error / notes |
|------|--------|---------|---------------|
| 0 Seed | **PASS** | `./scripts/seed-sim-dogfood.sh --user sim --db tmp/t0049-dogfood/journal.db --force` | experiences=3, skills=8, education=1, raw_catches=4, job_leads=2, stickies=4. Operator DB not written. |
| Today (UI) | **SKIP** | Streamlit `page_today` | No browser. Python `derive_loop` next=`setup` (no LLM keys). |
| Setup (CLI) | **PASS** | `JOURNAL_DB_PATH=… uv run gomjobbar journal sim --get` | Alex Example / alex@example.com. |
| Setup (UI) | **SKIP** | Streamlit `page_setup` | Not exercised. Python health: LLM **FAIL** (no GROK/Ollama), Catchbox **SKIP**, land endpoint **FAIL** unpaired. |
| Capture land phone | **PASS** | `uv run gomjobbar capture land sim --file tmp/t0049-dogfood/capture/phone-note.md --source mobile-fixture --dedupe-key phone-1` | `PASS cap_d625d6f548 file landed`. Retry same key → `REVIEW` not a second insert. |
| Capture list/process/apply | **PASS** | `capture list` / `process --id cap_d625d6f548` / `apply --ids … --confirm` | Process `offline_stub` stored. Apply experiences+=1. |
| Capture serve (PWA) | **FAIL** (expected unpaired) | `uv run gomjobbar capture serve sim` | `FAIL auth — unpaired. No GOMJOBBAR_LAND_TOKEN.` UI/PWA not exercised. |
| Distill dry-run (as found) | **FAIL** then **fixed** | `uv run gomjobbar distill sim --dry-run` | As found: no key still configured `xai/grok-4` and waited ~27s per walk before `heuristic_catch_fallback`. After fix: 0.15s heuristic, no `configure_llm`. |
| Jobs leads list | **PASS** | `uv run gomjobbar leads list sim` | Staff Platform Engineer @ Example Corp; Senior SRE @ Northwind Labs. |
| Job load `--from-lead 0` (as found) | **FAIL** (live HTTP) then **fixed** | `uv run gomjobbar job load sim --from-lead 0` | CLI always GET the dummy URL. Offline walk patched `load_job_from_url` → `FAIL Job URL — offline: no live HTTP` + stored fields (desc_len=535). Fix: `--no-fetch`. |
| Job load `--no-fetch` (after fix) | **PASS** | `uv run gomjobbar job load sim --from-lead 0 --no-fetch` | Staff Platform Engineer, `from_mailbox_lead=true`, no HTTP. |
| Fit score documented command (as found) | **FAIL** then **fixed** | `uv run gomjobbar score sim --job "$(uv run python -m gomjobbar.sim_dogfood --print-role 0)"` | `Bad --job JSON: Extra data: line 1 column 5 (char 4)` — structlog `config loaded` on stdout. |
| Fit score (after fix) | **PASS** | same documented command | `assessment_method=heuristic_fallback` overall=81.2. No Grok LM constructed. |
| Asks identify / list / fill | **PASS** (gap **fixed**) | `asks identify sim --job "$(…print-role 0)"` ; `asks list sim` ; `asks fill sim --from-store --ask-id ask_83fb2e54f6` | 4/4 reuse (why-us, work-auth, compensation, behavioral). As walked, heuristic `missing_skills=[]` so “Can you cite Go?” was not emitted. **Fixed** on `bot/identify-skill-gap`: with no LLM, `missing_skills` is the required ATS terms the journal does not evidence, and identify emits that Go gap. Skills the journal shows are not gap asks. |
| ATS audit | **PASS** | `uv run gomjobbar ats-audit sim --job "$(…print-role 0)"` | Missing required **Go**; present k8s/Python/Linux/…. |
| Tailor `--outreach` | **FAIL** (frozen, not implemented) | `uv run gomjobbar tailor sim --job '…' --outreach` | `unrecognized arguments: --outreach`. T-0024 remainder. Listed only. |
| Tailor `--output --print-tracker` | **PASS** | `uv run gomjobbar tailor sim --job "$(…print-role 0)" --output tmp/t0049-dogfood/artifacts/tailor --print-tracker` | `offline_stub` resume with Acme Labs experiences; tracker TSV; no submit. |
| Handoff packs | **PASS** | `packs assemble sim --job … --platform greenhouse` ; `packs list` ; `packs show` ; `packs write sim --output tmp/t0049-dogfood/artifacts/handoff --job …` | required 3/3; wrote fill_pack.json/md + tracker/resume/seed. `Jobbar does not submit.` Sacred career-ops not written. |
| IMAP / scrapers / Playwright / JobSpy | **SKIP** | — | Frozen. |
| Today/Setup/Jobs/Fit/Tailor/Handoff Streamlit | **SKIP** | `./run.sh` | UI out of this pass (unmerged UI work). The owner declares daily-usable. |

### Status on main (`a5a379c`)

The rows above are the 2026-10-04 walk. Since that walk:

- `tailor --outreach` shipped in pull 29 (`b1808e8`). Draft text only. Nothing is sent.
- The no-keys hang, stdout pollution, and `job load --no-fetch` were fixed in pull 30 (`75e337c`).
- The Go gap ask was fixed in pull 31 (`a5a379c`). With no LLM, identify emits `Can you cite Go?` for sim role 0.

Still open: the UI walk was not exercised (Today / Setup / Jobs / Fit / Tailor / Handoff). `capture serve` stays unpaired without `GOMJOBBAR_LAND_TOKEN`, as expected. Gap-skill fill still needs a create-once sticky.

### Non-UI fixes in this pass

1. **structlog → stderr** (`gomjobbar/config.py`) so `--print-role` / `score --job "$(print-role 0)"` is parseable JSON.
2. **Skip DSPy when no LLM backend** (`GomJobbar._llm_backend_ready`) — score / synthesize / tailor / distill no longer construct `xai/grok-4` without a key. Distill Predict now uses `_dspy_call` (timeout).
3. **`job load --from-lead N --no-fetch`** — stored Fit-ready fields, no HTTP. Dummy example.com GET is no longer required for the offline walk.
4. **Heuristic skill-gap asks** (`bot/identify-skill-gap`, after this walk) — `required_skill_gaps` copies T-0026 required misses (display text) into heuristic `missing_skills`. Identify emits `Can you cite Go?` for sim role 0. It does not emit a gap for a skill the journal already shows, and it does not add skills or evidence to the journal.

Tests: `test_print_role_subprocess_stdout_is_json_only`, `test_documented_score_job_print_role_no_longer_bad_json`, `test_score_without_llm_backend_skips_configure_llm`, `test_tailor_without_llm_backend_skips_configure_llm`, `test_distill_without_llm_backend_skips_configure_llm`, `test_job_load_no_fetch_uses_stored_fields_without_http`, `test_identify_without_llm_emits_go_gap_on_sim_role`.

### UI breaks (record only — do not edit `gomjobbar/ui/` or `streamlit_app.py`)

- Today / Setup / Jobs / Fit approve / Tailor approve / Handoff chrome not walked.
- Setup loop shows **FAIL** without GROK/Ollama even when the sim journal is seeded (operator next = Fix environment).
- Mobile land endpoint unpaired without `GOMJOBBAR_LAND_TOKEN`; `capture serve` FAILs closed.
- `tailor --outreach` did not exist on this walk (T-0024 remainder). Pull 29 shipped the drafts. Nothing is sent.

---

**When:** 2026-09-17 PT  
**Pack tip (this PR):** feat/sim-dogfood-pack  
**Tree:** `jobbar-master/current` (local checkout)  
**Seed:** `./scripts/seed-sim-dogfood.sh` → `JOURNAL_DB_PATH=artifacts/sim-dogfood/journal.db`, user `sim` (also pass `--user sim-founder`)

## Scorecard

| Step | Result | Notes |
|------|--------|-------|
| One-command seed | **PASS** | experiences=3, skills=8, raw_catches=4, job_leads=2, stickies=4 |
| Leads list | **PASS** | Staff Platform Engineer, Senior SRE |
| Load lead offline (`fetch=False` / stored fields) | **PASS** | title+description Fit-ready (desc_len≈535) |
| Load lead with live fetch to example.com | **FAIL+next OK** | `fetch_failed=True`; use stored fields — never dead-end if caller unwraps `result["job"]` |
| Score (heuristic / smoke) | **PASS / slow** | Heuristic fallback works; live Ollama smoke can burn 120s timeout before falling back |
| Identify | **PASS** | Adds form/behavioral/why-us/comp + gap asks (e.g. missing skill Go) |
| Fill-from-store (aligned stickies) | **PASS 4/5** | Why us / work-auth / compensation / behavioral reuse |
| Fill-from-store (gap ask “Can you cite Go?”) | **FAIL+next** | No sticky — create-once required |
| Create-once + file | **PASS** | `create_once(..., category=..., prompt_text=..., ask_id=...)` then `file_sticky` |
| Handoff consumables | **PASS** | Local TSV/seed/resume paths; sacred `cv.md` refuse |
| Never submit | **PASS** | No submit control |
| Scrapers / IMAP | **SKIP** | Frozen / optional |

## Fill / create-once scores (this pack)

| Capability | Score | Detail |
|------------|-------|--------|
| Auto fill when sticky prompt matches identify text | **4/5** | Seed stickies use identify template wording → Jaccard/fingerprint hit |
| Auto fill for gap-driven asks (missing skills) | **1/5** | Identify emits `Can you cite {skill}?` with no seed sticky — honest Store miss |
| Create-once | **5/5** | Works when `prompt_text` = ask prompt; category schema grows |
| Offline tailor resume without GROK | **PARTIAL** | Code has `synthesis_fallback` non-empty MD; live path may hang on Ollama smoke before fallback — dogfood should set `LLM_SMOKE_MODE` and prefer heuristic / short timeout, or skip live tailor and paste checklist note |

## Vs Product Idea Stress Test findings

Their FAIL on auto fill was **paraphrase stickies vs identify templates**. This pack seeds stickies with the **same prompt text** identify emits for why-us / work-auth / compensation / behavioral — so fill PASSes for those. Gap-skill asks still FAIL until create-once (expected).

Their empty `tailored_resume.md` under no GROK is still a risk if the operator waits on a long Ollama timeout; checklist documents FAIL+next.

## Operator next

1. `./scripts/seed-sim-dogfood.sh`
2. `export JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db`
3. Follow `docs/ops/sim-dogfood-checklist.md` (IMAP Poll = SKIP)
4. For gap asks: create-once with the **exact** identified prompt text

Scrapers frozen. Sacred career-ops RO. Handoff never submits.

---

## Addendum — UI sim walk (2026-09-20)

**How launched:** `JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db ./run.sh` → http://localhost:8501  
**User key that owns the pack:** `sim` (not the UI default `default`)

| Step | Result | Notes |
|------|--------|-------|
| UI boots | **PASS** | Sidebar Today/Setup/Journal/Capture/Jobs/Fit/Tailor/Handoff; loop strip; “never auto-submit” |
| First paint as `default` | **FAIL+next** | Today/Journal/Jobs say “Nothing seeded” even though the sim DB is loaded. Next: type User key `sim` and click a nav item to commit. |
| Setup health | **MIXED** | user-space home READY. career-ops path FAIL and Mobile land FAIL look blocking but are optional. Header “LM READY” vs Setup “LLM IDLE” disagree until Retest. |
| Jobs after `sim` | **PASS** | 2 mailbox leads (Staff Platform Engineer, Senior SRE) |
| Use this lead (example.com) | **FAIL+next OK** | 404 fetch; stored fields load; current job set |
| Continue to Fit | **PARTIAL** | Loop updates (“Fit not run yet”); button does not change the sidebar page — operator must click **Fit** |
| Run fit review | **NOT COMPLETED** | Click did not show a spinner in this walk. Default LM is `qwen3-coder:30b` — hang risk vs smoke 8b |

**Serialized next (still T-0049):** default User key from `JOURNAL_DB_PATH` / last user, or a `sim` chip when that journal has a `sim` row. Do not start scrapers.

## Addendum — Decision 0022 (2026-09-20)

The eight-place sidebar + approve gates *were* the pain box. Response:

- Home + Admin only (`gomjobbar/ui/simple.py`). No left column of stages.
- `pick_operator_user` chooses the seeded journal (`sim` over empty `default`).
- Inbound is classified; latest job runs; paste only when fetch failed **and** text is thin.
- Knobs (user key, retest, CLI) live in Admin.

T-0049 remains open until an operator walks **this** surface and writes “UI daily-usable.”

## Addendum — closed by assumption (2026-09-25)

The operator closed T-0049 without a new walk of Home: treat the Decision 0022 surface as daily-usable and iterate if a break shows up. No new break was filed. T-0020 send-check is an advisory caption on that surface; it does not add a question.
