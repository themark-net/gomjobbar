# Handoff: ajs-port 2026-10-19

**Status: DONE** (port items 0–7 and fix round 1 items 1–7). PR **#36 is open**.

Branch `build/ajs-port` off `origin/main` @ `edb3c44`. Worktree `~/DEVELOP/jobbar-master/tmp/ajs-port`. Clock start `2026-10-19T01:59:54-07:00`. Upstream [ai-job-search](https://github.com/MadsLorentzen/ai-job-search) commit `0f6480d` (MIT, © 2026 Mads Lorentzen).

## What landed

| Item | Commit | What |
|------|--------|------|
| 0 | `43b132b` | Build drop-in |
| 1 | `eb3c380` | Decision 0025, MIT notice, upstream interview docs (not wired) |
| 2 | `81b80cb` | PDF render + page verify + relevance cut |
| 3 | `3e26925` | ATS text-layer check on the rendered PDF |
| 4 | `e0022c5` | Fresh-context reviewer + robots-aware company research |
| 5 | `b9e4742` | LinkedIn guest + freehire search into `job_leads` |
| 6 | `f4c8fd6` | `rank`: batch fit scoring over `job_leads` |
| 7 | `5637159` | Handoff + changelog |

## What's left

- PR #36 is open (`build/ajs-port` → `main`). Do not edit the PR from this build.
- Interview prep stays docs-only (`docs/third_party/ai-job-search/`). T-0051.
- T-0025 is partial: two public GET portals. JobSpy and other boards stay rejected.
- T-0028 PDF part is partial: local fpdf2 render + verify. Career-ops still owns tracker PDFs. Playwright portal connectors stay rejected.
- T-0027 Remote In Tech stays rejected.
- Draft PR #33 was not touched. `~/DEVELOP/jobbar-master/current` was not touched.

## How to verify

```bash
cd ~/DEVELOP/jobbar-master/tmp/ajs-port
git checkout build/ajs-port
./scripts/ci-local.sh native --skip-secrets
./.venv-ci/bin/python -m pytest -q tests/test_third_party_notice.py tests/test_pdf_render.py tests/test_ats_text_layer.py tests/test_review.py tests/test_portals.py tests/test_rank.py
```

Live smokes (opt-in, not CI):

```bash
env -u GROK_API_KEY -u XAI_API_KEY GOMJOBBAR_LIVE=1 USE_OLLAMA=true \
  REVIEWER_OLLAMA_MODEL=qwen2.5-coder:1.5b OLLAMA_HOST=http://127.0.0.1:11434 \
  ./.venv-ci/bin/python -m pytest -q tests/test_review.py::test_live_ollama_smoke_skipped_unless_opt_in
env -u GROK_API_KEY -u XAI_API_KEY GOMJOBBAR_LIVE=1 \
  ./.venv-ci/bin/python -m pytest -q tests/test_portals.py::test_live_portal_smoke_skipped_unless_opt_in
```

## Baseline → Final

| Gate | Result |
|------|--------|
| Baseline `./scripts/ci-local.sh native --skip-secrets` | ruff clean, pyright 0, **282 passed**, BASELINE_RC=0 |
| Item 1 CI | ruff clean, pyright 0, **287 passed**, ITEM1_CI_RC=0 |
| Item 2 CI | ruff clean, pyright 0, **293 passed**, ITEM2_CI_RC=0 |
| Item 3 CI | ruff clean, pyright 0, **298 passed**, ITEM3_CI_RC=0 |
| Item 4 CI | ruff clean, pyright 0, **305 passed, 1 skipped**, ITEM4_CI_RC=0 |
| Item 5 CI | ruff clean, pyright 0, **313 passed, 2 skipped** (pyright retry once, then green) |
| Item 6 CI | ruff clean, pyright 0, **319 passed, 2 skipped** (pyright retry once, then green) |
| Final `./scripts/ci-local.sh native --skip-secrets` | ruff clean, pyright 0, **319 passed, 2 skipped** in 4.85s, ITEM7_CI_RC=0 |

Skipped tests are the two `GOMJOBBAR_LIVE=1` smokes (review from item 4, portals from item 5).

## RED / GREEN

Each RED is `./.venv-ci/bin/python -m pytest -q <file>` before the module existed. rc 1. GREEN is the same file after the implementation, then the CI gate above.

| Item | RED (rc 1) | Last lines |
|------|------------|------------|
| 1 | `tests/test_third_party_notice.py` | `2 failed, 3 passed in 0.06s` / `RC=1`. Notice file and `docs/third_party/ai-job-search/` missing. |
| 2 | `tests/test_pdf_render.py` | `6 failed in 0.05s` / `RC=1`. `No module named 'gomjobbar.pdf_render'`; `pdf` not a command. |
| 3 | `tests/test_ats_text_layer.py` | `5 failed in 0.30s` / `RC=1`. `audit_pdf_text_layer` missing; `--pdf` unrecognized. |
| 4 | `tests/test_review.py` | `5 failed, 1 skipped in 0.21s` / `RC=1`. `No module named 'gomjobbar.review'`. |
| 5 | `tests/test_portals.py --tb=line` | `8 failed, 1 skipped in 0.04s` / `PYTEST_RC=1`. `No module named 'gomjobbar.portals'`; `--portal` unrecognized. |
| 6 | `tests/test_rank.py --tb=line` | `6 failed in 0.05s` / `PYTEST_RC=1`. `No module named 'gomjobbar.rank'`; `rank` not a command. |

Item 6 GREEN before the full gate: `6 passed in 0.09s` / `PYTEST_RC=0`.

## Live smokes

| Smoke | Result |
|-------|--------|
| Reviewer `qwen2.5-coder:1.5b` via `OLLAMA_HOST/v1` | passed in 2.10s. A first call with a bare host returned 404 and the heuristic path; the shipped client uses `/v1`. |
| Portals, limit 3, counts only | LinkedIn `PASS` count **0**. freehire `PASS` count **3**. `1 passed in 27.40s`. |

## How it fails and how to recover

| Failure | Recovery |
|---------|----------|
| `pdf` says fpdf2 or pypdf is missing | `uv pip install -e '.[documents,pdf]'`. The command exits 1 and names that install. |
| PDF text layer empty or contact split | `ats_text_layer.json` is FAIL and names the field. Re-render. Do not treat a REVIEW page count as a pass on a broken text layer. |
| Reviewer flags an invented number or year | The heuristic lists the flag (`new_string` null, `applied` false) and leaves the file unchanged. An LLM edit that adds or alters a number, year, date, percentage, or employer the journal does not contain is skipped. Ambiguous `old_string` is skipped. Originals stay on disk. |
| Ollama down during review | Log line starts `REVIEW:`. Status `REVIEW`, heuristic flags only, no `*.revised.md`, exit 0. Not a crash. |
| Portal 429 that does not clear | FAIL, recovery text contains `429` and `Recovery`. No leads written. |
| `rank` on a missing user | FAIL, recovery says to import or seed, exit 1. Empty `job_leads` prints `No job leads` and exits 0. A non-object lead is a warning; the other leads still score. |
| Rank budget spent | Rows are `backend: heuristic` and `budget_exhausted: true`. Raise `LLM_MAX_CALLS` or accept the labels. |

## Non-goals

- No submit, send, or apply path (Decision 0006).
- Draft PR #33 untouched. The owner's `current` checkout untouched.
- No Playwright, no JobSpy, no portal logins or cookies.
- Interview prep is copied for later use and is not wired.
- `rank` does not tailor.

## Small choices

`docs/ops/AUTONOMOUS-DECISIONS-2026-10-19.md`.

## Fix round 1

Reviewer FAIL on PR #36. Clock start `/tmp/ajs-port-fix1.start` = `2026-10-19T19:27:36-07:00`. Head before the round: `47cba46` on `5637159`.

Shipped behavior:

- Reviewer backends are an injected LM, local Ollama (name does not end in `:cloud`), or the heuristic. No cloud fallback. CLI `review` and `tailor --review` use Ollama when `OLLAMA_HOST` answers and the model is installed; otherwise status `REVIEW` and the heuristic. `--heuristic` forces offline.
- Heuristic review flags only. It does not rewrite drafts and does not write `*.revised.md`. An LLM edit applies only when `old_string` matches once, it does not add or alter a number, year, date, percentage, or employer unless the journal contains it, and the file still contains every journal-grounded number and date. `review.json` `revision` is `{applied, verified, edits_applied, files}`. `pdf` uses a revised file only when that file is `applied` and `verified`.
- Company research is opt-in (`--research`, default off) through the portals polite client (gom-jabbar user-agent, at least 1s between GETs, robots.txt first). ATS and job-board hosts are denied. **Superseded in fix round 2:** `--research` was removed from PR #36 (Decision 0025 does not authorise it); see `docs/ops/HANDOFF-pr36-r2-2026-10-20.md`.
- `rank` scores with local Ollama under `dspy.context` when the model is up, else the heuristic. `backend` is `ollama:<model>`, `heuristic`, or `grok`. Grok is `rank --cloud` only, and only when `USE_OLLAMA` is not the configured backend.
- `rank --fetch` stays. LinkedIn `/jobs/view/<id>` leads request only `https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/<id>`. Every other host is skipped with a warning and zero requests. A freehire API URL (path `/api/`) may be fetched. `intake.load_job_from_url` was not changed; rank does not call it.
- Regression fixtures: `tests/fixtures/review/` (`12+ services`, year `2019`). `/tmp/pr36/work/` was absent, so the fixtures were written here.
- Banned-term guard also matches letters with up to two separators, the reversed form, and scans `docs/build-dropins/`. The check is `tests/test_third_party_notice.py`.
- Nits done: `--details` fetches only kept leads, at most `--limit`. `Retry-After` accepts delta-seconds and an HTTP date, capped at 60 seconds. A failed detail stamps now, so the next GET still waits the full gap.

### Item → SHA

| Item | SHA | What |
|------|-----|------|
| fix1.0 | `47cba46` | Drop-in |
| fix1.1 | `d5a7a56` | Company research opt-in and polite |
| fix1.2 | `d5c9037` | `rank --fetch` uses the LinkedIn guest endpoint |
| fix1.3 | `4e265ca` | Reviewer and rank stay local unless `rank --cloud` |
| fix1.4 | `f1d4987` | Heuristic flags only; revisions must verify |
| fix1.5 | `8b23e0b` | Banned-term guard catches letter-separated forms |
| fix1.6 | `676a25c` | Handoff + changelog |
| fix1.7 | `6bb2c62` | Portal nits: details follow the limit, Retry-After capped |

### Fix-1 Baseline → Final

| Gate | Result |
|------|--------|
| Fix-1 Baseline `./scripts/ci-local.sh native --skip-secrets` on `47cba46` | ruff clean, pyright 0, **319 passed, 2 skipped**, rc 0 |
| fix1.1 CI | ruff clean, pyright 0, **322 passed, 2 skipped** |
| fix1.2 CI | ruff clean, pyright 0, **324 passed, 2 skipped** |
| fix1.3 CI | ruff clean, pyright 0, **328 passed, 2 skipped** (first CI failed `test_unchanged_lead_is_not_rescored` because the default path no longer calls `assess_job_fit`; the test now counts `_heuristic_assess`) |
| fix1.4 CI | ruff clean, pyright 0, **332 passed, 2 skipped** |
| fix1.5 CI | ruff clean, pyright 0, **333 passed, 2 skipped** |
| fix1.6 CI | ruff clean, pyright 0, **333 passed, 2 skipped** |
| fix1.7 CI | ruff clean, pyright 0, **336 passed, 2 skipped** |
| Final | ruff clean, pyright 0, **336 passed, 2 skipped** |

Skips remain the two `GOMJOBBAR_LIVE=1` smokes.

### Evidence

fix1.1 RED: `./.venv-ci/bin/python -m pytest -q tests/test_review_research.py --tb=line` → `3 failed in 0.02s` / `PYTEST_RC=1`. Default review fetched robots, `/`, and `/about`; user-agent was empty; an ATS host was fetched.

fix1.1 GREEN: same command → `3 passed in 0.04s` / `PYTEST_RC=0`.

fix1.2 RED: `./.venv-ci/bin/python -m pytest -q tests/test_rank_fetch.py --tb=line` → `1 failed, 1 passed in 0.06s` / `PYTEST_RC=1`. Requests were `/jobs/view/111` and `/jobs/view/222`.

fix1.2 GREEN: same command → `2 passed in 0.05s` / `PYTEST_RC=0`.

fix1.3 RED: `./.venv-ci/bin/python -m pytest -q tests/test_review_local.py --tb=line` → `4 failed in 0.21s` / `PYTEST_RC=1`. A cloud model id was constructed, CLI `review` stayed `heuristic`, a down probe stayed `PASS`, and rank selected grok while a key was set.

fix1.3 GREEN: same command → `4 passed in 0.22s` / `PYTEST_RC=0`.

fix1.4 RED: `./.venv-ci/bin/python -m pytest -q tests/test_review_revision.py --tb=line` → `3 failed in 0.49s` / `PYTEST_RC=1`. Heuristic wrote `tailored_resume.revised.md`. The model path produced `a measured gain+ services` and replaced `2019`. PDF source was `tailored_resume.revised.md`.

fix1.4 GREEN: `./.venv-ci/bin/python -m pytest -q tests/test_review_revision.py tests/test_review.py tests/test_pdf_render.py --tb=line` → `17 passed, 1 skipped in 2.20s` / `PYTEST_RC=0`.

fix1.5 RED: `./.venv-ci/bin/python -m pytest -q tests/test_third_party_notice.py --tb=line` → `1 failed, 5 passed in 0.02s` / `PYTEST_RC=1`. `FAIL: banned term in docs/build-dropins/ajs-port.md`.

fix1.5 GREEN: same command → `6 passed in 0.02s` / `PYTEST_RC=0`. `git grep` of the branch, excluding `tests/test_third_party_notice.py`, printed nothing.

### Live smoke (fix round)

One opt-in review against local `qwen2.5:14b` (`GOMJOBBAR_LIVE=1`, API key env vars unset). `backend=ollama:qwen2.5:14b`. `status=REVIEW`. The earlier port smoke on `qwen2.5-coder:1.5b` is unchanged history above.
