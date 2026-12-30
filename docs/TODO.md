# Master ToDo List: Gom Jobbar

**Purpose:** Single actionable backlog for humans and agents.  
**Sources:** `docs/OPEN_QUESTIONS.md`, `docs/ARCHITECTURE.md`, code comments, CI/ops notes.  
**Architecture *why*:** `docs/DECISIONS.md` (index: `docs/adr/README.md`).  
**Last refreshed:** 2026-12-25 (B-0001 sim-dogfood walk on synthetic Alex Example data; `main` started at `d766127`).

**Release state:** The public repository was published on 2026-12-18 as Apache 2.0 with fresh history (`e36018e`, "Initial public release (Apache 2.0)"; see `LICENSE` and `NOTICE`). Earlier development branches, pull requests, and issue numbers are not part of this repository, so older rows below that cite them are kept for orientation only. The package version is 0.2.0 (`pyproject.toml`). The next milestone is v1.0.0: use the shipped loop for real application packages and fix the breaks that show up, one at a time (Decision 0031; see `docs/PENDING-HANDOFF.md`).

**Rules:**

- Prefer linking **OQ-NNNN** or **Decision NNNN** over inventing parallel trackers.
- When a task answers an open question, update OQ status and this file together.
- Architectural choices → `/adr` → `docs/DECISIONS.md`, not only a checkbox here.
- Run `./scripts/ci-local.sh` (or `podman`) **before** push (Decision 0012).
- **One task at a time.** Do not start a later ID while an earlier open ID in the serialized queue is unfinished.

---

## Serialized queue (do in this order)

Baseline: Phases B–I on `main`; public copy matches HITL (OQ-0014 answered; OQ-0013 is ATS). Do **not** fan out.

| # | ID | Status | What “done” means |
|---|-----|--------|-------------------|
| 1 | T-0049 | **done** | Operator assumed Home daily-usable on 2026-09-25 (no new walk). Iterate if a break shows up in `docs/ops/sim-dogfood-BREAK-REPORT.md`. |
| 2 | T-0020 | **done** | `send_check` on the tailored resume (OQ-0004). Advisory. Does not gate Home. |
| 3 | T-0024 | **done (both intents)** | Local: browser field memory (Decision 0023) — `field_fills` + extension. Origin: niche seed/Remotive/catalog tier/S/A boost/outreach (pulls 25/29). Remaining niche HTML scrapers / ROI still later. |
| — | T-0022 | parked | Job URL / ATS failure inventory (OQ-0006). Promote only if a real fetch walk dead-ends. |
| — | T-0023 | parked | Distill DSPy enhance (OQ-0011). Only if quality demands it. |
| n/a | T-0025 / T-0027 / T-0028 | partial / waiting | T-0025 partial: two public GET portals (Decision 0025). T-0028 partial: local PDF verify only. T-0027 and JobSpy/Playwright still waiting. T-0026 ATS-gap already on main. |
| — | T-0030–T-0034 | P3 | Privacy PDFs, A–F map, Reactive Resume, scheduled poll, Catchbox threading. |
| — | T-0050 | P3 leftover | Optional Release PyInstaller → `gomjobbar.cli` + `mobile/*`. |

---

## v1.0.0 backlog

One item at a time. Each item lands with behavior tests and `./scripts/ci-local.sh` green. The tool never submits.

| ID | Status | Item | Done means |
|----|--------|------|------------|
| B-0001 | done | Exercise the shipped loop end to end on synthetic data (`./scripts/seed-sim-dogfood.sh`, `docs/ops/sim-dogfood-checklist.md`) and fix breaks one at a time. Walked seed, journal, leads, distill dry-run, job load, score, asks, tailor, review, gate, packs, applications, capture, pdf, and Streamlit import. Fixed: heuristic review flagged journal role dates and treated the next sentence as part of an employer; `applications track` left company empty so the company cap could not count the row. Checklist now documents stored-lead load and `--no-fetch`. | Each break found has a fix and a regression test. `tests/test_b0001_sim_loop.py` |
| B-0002 | done | `applications follow-up` skips rejected and withdrawn applications | A row with stage `rejected`/`withdrawn`, or stage `submitted` with `outcome.status` `rejected`/`withdrawn`, is never listed as due; active submitted rows past the window still are. `tests/test_follow_up_closed.py` |
| B-0003 | done | Gate polish: negative numeric eligibility settings (`company_cap`, `company_window_days`, day limits) are accepted as-is and can disable a gate. Fixed: negative values (ints or numeric strings) fall back to the documented default and add a setting_notes entry; 0 stays valid | Negative values are treated as malformed: fall back to the documented default and emit a `setting_notes` entry, with tests |
| B-0004 | done | Gate polish: a structured location (for example `{"city": "...", "state": "CA"}`) silently skips the location check. Fixed: dict locations (city, state, country, remote, JSON-LD address) are read and evaluated; an unreadable structured location fails the location check | Structured locations are read (or fail closed with a named check), with tests |
| B-0005 | done | Gate polish: remote roles restricted to a non-US country or region (`Remote - Canada`, `Remote (EMEA)`, `Remote, United Kingdom`) pass for a US home country. Fixed: remote roles restricted to a non-US country or region, and non-remote locations naming a non-US country, fail for a US home country (warn when no location preference is set) | Such roles fail or warn for a configured US home country, with tests |
| B-0006 | done | Gate polish: add a test that pipeline commands (`intake --track`, `tailor`, `prepare`, `packs write`) honor `--override`. Added: tests/test_gate_hardening.py checks that intake --track, tailor, prepare, and packs write block an ineligible posting and continue with --override | A test fails if `--override` is ignored on a pipeline command |
| B-0007 | open | Gate scope decision: `synthesize`, `applications track`, and direct Streamlit calls are not gated (Decision 0033 lists the gated commands) | A decision records whether to gate them; implement if yes |
| B-0008 | done | Gate polish: a `fill_pack.json` that is a directory or dangling symlink is treated as absent by `gate --artifacts`; echoed bad setting values in `setting_notes` are not truncated. Fixed: gate --artifacts fails closed when fill_pack.json is a directory or dangling symlink, and echoed bad setting values in setting_notes are truncated to 100 characters plus ... | Both fail closed or are bounded, with tests |
| B-0009 | done | Record an application outcome from the CLI (for example rejected or withdrawn) so operators do not edit the journal by hand | `gomjobbar applications outcome USER --url URL --status pending\|interview\|offer\|no_response\|rejected\|withdrawn` sets `outcome` on a tracked row, leaves the stage, and rejected/withdrawn stop follow-up. `tests/test_fresh_user_e2e.py` |
| B-0010 | done | Fresh-user onboarding: a starter experience document, a way to load it into the journal, a way to set eligibility without replacing the journal, and first-run errors that say what to do next | `experience init`, `experience load`, `experience eligibility`, `journal --merge`, `@FILE` for `journal --set`, and actionable errors. README "Command line from zero". `tests/test_fresh_user_e2e.py` |
| B-0011 | done | `uv sync` did not install the `gomjobbar` command (no `[build-system]`, so uv treated the project as unpackaged); the README documented `uv pip install -e .` as a workaround. Fixed: `[build-system]` uses setuptools, `uv sync` installs the command, and the README and CLI docs show `uv sync --frozen` + `uv run gomjobbar --help` | `uv run gomjobbar --help` works right after `uv sync` on a fresh clone, with `uv.lock` reviewed on purpose |
| B-0012 | done | `applications list` hides rows whose stage is `rejected` or `withdrawn` only by stage; decide whether closed rows should be shown with their outcome or moved to a closed view. Done: `applications list --closed` shows only closed applications (stage rejected or withdrawn, or a rejected or withdrawn outcome) with id, stage, and outcome; `--all` adds rows whose stage is rejected or withdrawn; the default list is unchanged | A documented list view shows closed applications and their outcomes, with tests. `tests/test_slice8_closed_view_and_polish.py` |
| B-0013 | open | The first-run path is CLI only; the Streamlit Home has no guided setup for a new user | A new user can create a starter experience document and set eligibility from the UI |
| B-0014 | done | `applications list` still prints `follow_up_due` on rows closed by outcome (`rejected` or `withdrawn`), which reads as a pending reminder even though `applications follow-up` skips them. Fixed: closed rows show no `follow_up_due` in `applications list` (the stored date is unchanged) | Closed rows show no `follow_up_due` (or mark it closed) in `applications list`, with tests |
| B-0015 | done | `applications outcome` and `applications stage` select a row only by `--url`; tracked rows without a URL cannot be updated from the CLI. Fixed: both accept `--id`, and `applications list` prints each row id | Both commands accept `--id` (the row id from `applications list`) as an alternative to `--url`, with tests |
| B-0016 | done | Follow-up from B-0012: `applications list --closed` lists a row whose stage is `dismissed` when that row also has a `rejected` or `withdrawn` outcome, while the default list and `--all` hide dismissed rows | A dismissed row is never listed by `--closed`, matching "Dismissed rows are never listed" in `docs/modules/applications.md`, with a regression test |
| B-0017 | done | Follow-up: the `gate --artifacts` error for a FIFO or other non-regular `fill_pack.json` repeats itself ("is not a regular file, not a regular file.") | The message names the problem once, with a test |
| B-0018 | done | Follow-up: no test covers `--db` passed twice with different paths at the same parser position (both before the command, or both after the subcommand) | A test fails if same-position duplicate `--db` paths with different values are accepted |
| B-0019 | done | Follow-up: duplicate `--db` compares path strings as written, so `a.db` and `./a.db` count as different and are rejected (fails closed) | Compare resolved paths, or document the literal comparison |
| B-0020 | open | Follow-up: the missing-parent-folder check applies to `--db` only; `JOURNAL_DB_PATH` pointing into a missing folder still creates the folder and the database file | Decide whether the environment path should fail the same way, then implement or document it |

Privacy gate leftovers from Decision 0031 stay low priority and do not block v1 (listed in `docs/PENDING-HANDOFF.md`).

---

## Now (P0) — do next

No open P0. Decision 0023 browser field memory and origin niche catalog tier are both landed. Decision 0025 landed two read-only portal searches and a local PDF check. Decision 0033 landed deterministic eligibility gates (`gomjobbar gate`: location, deadline, pack age, rendered-PDF deny-list, title/track, company cap). JobSpy, Playwright, T-0027, and the rest of T-0028 stay waiting. Do not fan out. No Feature GO.

---

## Next (P1) — parked unless a walk says otherwise

No open P1 implementation. T-0022 stays parked unless a fetch walk dead-ends. T-0023 stays parked until quality demands it. Decision 0028 defers redirect and private-address checks on `load_job_from_url`. Do not add that block until a later decision names the ranges and the redirect rule.

---

## Later (P2) — quality & reliability

**Both T-0024 intents kept:** Decision 0023 shipped browser field memory (local). Origin also shipped niche seed + Remotive GET + catalog tier/S/A boost/outreach (pulls 25/29). T-0026 ATS-gap landed. Decision 0025 made T-0025 partial and the local-PDF slice of T-0028 partial. HTML scrapers, journal ROI, JobSpy, T-0027, and the rest of T-0028 stay later. One task at a time. Never auto-submit. No Feature GO.

| ID | Task | Source | Notes |
|----|------|--------|-------|
| T-0020 | ~~Define “good enough” tailored resume checklist / light eval~~ | done | `gomjobbar/resume_check.py`; OQ-0004 answered |
| T-0021 | ~~PDF/DOCX / markdown import quality~~ | done | career-ops md experience/skills/edu parse improved |
| T-0022 | **Job URL / ATS failure inventory** | OQ-0006, streamlit UI note | Document which domains need Playwright (`scraping` extra); keep `--job` JSON escape hatch |
| T-0023 | **Distill enrichment with DSPy (optional)** | `intelligence.py` comment | Current distill is heuristic-heavy; “enhance” pass when quality demands it |
| T-0024 | ~~done (both)~~ browser field memory + niche catalog | Decision 0023 + Issue #24 | Local: `field_fills` + `gomjobbar/browser` (Decision 0023). Origin: seed + Remotive GET + catalog `source_platform`/`tier` + S/A boost + outreach drafts (pulls 25/29). Still later: HTML scrapers, journal ROI. Never auto-submit. No Feature GO. |
| T-0025 | **Partial (2026-10-19, Decision 0025):** LinkedIn guest + freehire read-only search into `job_leads` (`gomjobbar/portals.py`). JobSpy, logins, cookies, and other board scrapers stay rejected. | New 2026-07-18 competitive analysis | Two public GET portals only. Remote-only by default. No Playwright. | 
| T-0026 | ~~ATS/keyword quantitative analysis & gap reporting (Resume-Matcher parity)~~ | done 2026-08-23 | See Done | 
| T-0027 | **Remote In Tech company directory importer & targeting (from X post 2078434645742625007)** | New 2026-07-18 competitive analysis | Ingest github.com/remoteintech/remote-jobs structured Markdown/frontmatter. Filter by remote_policy + tech stack (infra/Linux friendly). Integrate into outreach generator and job enrichment. Proactive company targeting mode. | 
| T-0028 | **Partial (2026-10-19):** local CV/letter PDF render, page-count verify, and ATS text-layer check (`gomjobbar/pdf_render.py`, `ats-audit --pdf`). Career-ops still owns tracker PDFs. Playwright portal connectors, batch portal parity, and A–F export stay open. | New 2026-07-18 competitive analysis | Decision 0025. No Chrome, no LaTeX. | 
| T-0051 | **Interview prep from the copied ai-job-search docs** | Decision 0025 | Docs only under `docs/third_party/ai-job-search/` (STAR, mock interview, 07-interview-prep). Not wired. Do not build a prep command until the operator asks. | 

---

## Someday (P3)

| ID | Task | Source | Notes |
|----|------|--------|-------|
| T-0030 | **Public-repo policy for `cvs/*.pdf`** | OQ-0007 | gitignore vs history purge if repo is public |
| T-0031 | **Gom-Jabbar 0–100 ↔ career-ops A–F mapping** | OQ-0008, Decision 0005 | Additive only; never replace career-ops scoring |
| T-0032 | **Reactive Resume thin wiring** | OQ-0009 | Out of MVP; Markdown → career-ops PDF may be enough |
| T-0033 | **Scheduled catchbox poll** | `intelligence.catchbox_poll` docstring | cron / systemd timer; not required for interactive MVP |
| T-0034 | **Catchbox threading / provenance UX** | `catchbox.py` header notes | Headers already stored; UI/CLI surfacing later |

---

## Explicitly out of scope (do not add as “features”)

| Item | Authority |
|------|-----------|
| Auto-submit applications | Decision 0006 |
| Mutating career-ops sacred user layer (`cv.md`, profile, etc.) | Decision 0005 |
| Resurrecting retired full-stack TS product | `RETIRED_VARIANTS_INVENTORY.md`, Decision 0010 |
| Dual ADR trees (`docs/adr/*.md` as second log) | Decision 0011 — index only |
| Demoting or deleting the CLI in favor of UI-only | Decision 0013 |
| Fan-out across T-0024–T-0028 in one change | Serialized queue — one task at a time |
| Binary-first / drop the Python package | Stay `uv`/`pip`; Release PyInstaller is optional CLI-only |

---

## Done (recent — keep for orientation)

| When | Item | Evidence |
|------|------|----------|
| 2026-06 | Package refactor + tailor/prepare/distill pipeline | Decision 0010, `gomjobbar/` |
| 2026-07-10 | Docs process: OQ log, module docs, MVP runbook | Decision 0011 |
| 2026-07-10 | CI green (ruff, pyright, pytest, trufflehog) | GitHub Actions run #7–#8 success |
| 2026-07-10 | Local CI runner (native + Podman) | `scripts/ci-local.sh`, Decision 0012 |
| 2026-07-10 | Validated local Podman CI ≡ GitHub step outcomes | Session validation |
| 2026-07-10 | **T-0001** offline LLM-path tests (mocked DSPy + golden fixtures) | `tests/test_intelligence_offline.py`, OQ-0001 answered |
| 2026-07-10 | **Job control** (timeout, budget, smoke model, preflight) | `gomjobbar/job_control.py`, `tests/test_job_control.py`; default Ollama → `llama3.1:8b` |
| 2026-07-10 | **T-0002** MVP smoke with `--smoke` + 8b | ~66s, score 85, 4 artifacts; OQ-0003 answered; `docs/ops/smoke-results.md` |
| 2026-07-10 | **T-0012** unit tests import/catch/intake/distill/tracker | 44 tests total offline; `tests/test_{importers,catchbox,intake,distill_and_tracker}.py` |
| 2026-07-11 | **T-0010** `score --job-url` + shared job resolver | OQ-0002 answered; `tests/test_cli_score.py` |
| 2026-07-11 | **T-0011** real-credential operator path | Confirmed by operator; catch + smoke tailor already executed |
| 2026-07-11 | **T-0021** import fidelity for career-ops markdown CVs | `importers.py` experience/skills/edu parsers; OQ-0005 answered |
| 2026-09-16 | **T-0040** UI closed loop (Phase B) | Decision 0013; `gomjobbar/ui/`; Fit/Tailor HITL; Handoff never submits |
| 2026-09-16 | **T-0041** Phase C asks/store | Decision 0015; `gomjobbar/asks.py`; inline Fit/Tailor; CLI `asks`; durable journal stickies |
| 2026-09-16 | **T-0042** Phase D mailbox→Jobs | Decision 0016; Jobs lists `job_leads`; `leads list` / `job load --from-lead`; Capture Continue to Jobs |
| 2026-09-17 | **T-0043** Simulation dogfood pack | dummy journal + roles + stickies; seed script; checklist; smoke `tests/test_sim_dogfood.py` |
| 2026-09-18 | **T-0044** Phase E Asks miss-path UX | Decision 0017; Pick / Create / Continue-warn; preserve `sticky:{id}` |
| 2026-09-18 | **T-0045** Phase F map quality | Decision 0018; near candidates + Pick; no silent near auto-fill; issue #7 work-auth; designs 23–27 + 27b |
| 2026-09-18 | **T-0046** Phase G unified capture | Decision 0019; Capture/Home drop zone + inbox; `capture_items`; CLI land/list/process/apply; issue #9; designs 28–32 |
| 2026-09-18 | **T-0047** Phase H fill packs | Decision 0020; `fill_packs` + pack modules; Handoff pack section; CLI `packs assemble\|list\|show\|write`; issue #11; designs 33–37 |
| 2026-09-19 | **T-0048** Phase I mobile-first capture | Decision 0021; PWA + land API; `--source mobile-fixture`; same `capture_items`; issue #13; designs 38–42 |
| 2026-09-20 | **Docs HITL alignment** | README/pyproject/CLI match Decision 0006; strategy memos parked; OQ-0014 answered |
| 2026-09-20 | **Decision 0022 Home + Admin** | One-column UI; classify inbound; ask only on thin+fetch fail; knobs in Admin |
| 2026-09-21 | **Issue #15** Post–Phase I Asks miss-path regression | `tests/test_asks_miss_regression.py`; design 43–45 + Phase E 18–22; Pick / Create-once preserve `sticky:{id}`; no fuzzy / scrapers / Phase J |
| 2026-08-23 | **T-0026** ATS keyword gap report (deterministic overlap, no LLM) | `gomjobbar/ats.py`, `ats-audit` CLI, attached to score/tailor; `tests/test_ats.py`; OQ-0013 answered |
| 2026-09-25 | **T-0049** daily-usable by assumption | Operator skipped a new Home walk; iterate if a break shows up |
| 2026-09-25 | **T-0020** send-check | `send_check` / `format_send_check`; five structural checks; advisory on Home |
| 2026-09-25 | **T-0024** browser field memory (local ID reuse) | Decision 0023; `gomjobbar/field_fills.py`; extension under `gomjobbar/browser`. Origin niche catalog/tier also on main (pulls 25/29). |
| 2026-10-19 | **ajs-port** Decision 0025 | MIT notice + unwired interview docs; PDF verify; ATS text layer; fresh-context review; LinkedIn guest + freehire; `rank`. `docs/ops/HANDOFF-ajs-port-2026-10-19.md`. |
| 2026-12-18 | **Public Apache 2.0 release** | `e36018e`, fresh history; `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md` |
| 2026-12-20 | **Decision 0033** deterministic eligibility gates (`gomjobbar gate`) | `25821425`: location, deadline, pack age, rendered-PDF deny-list, title/track guards, company cap; fail closed on missing artifacts or PDFs; CI runs on `bot/**` branches. `docs/modules/gates.md` |
| 2026-12-20 | **Gate hardening** (B-0003, B-0004, B-0005, B-0006, B-0008) | `2946f8c`, `8f8291e`: negative settings fall back to defaults; structured locations read or fail closed; non-US remote and foreign hybrid/onsite locations fail for a US home country; US-plus-foreign remote stays eligible; `gate --artifacts` fails closed on directory or dangling-symlink `fill_pack.json`; `tests/test_gate_hardening.py` |
| 2026-12-20 | **Follow-up skips closed applications** (B-0002) | `ab7bd3b`; `tests/test_follow_up_closed.py` |
| 2026-12-20 | **Fresh-user onboarding and packaging** (B-0009, B-0010, B-0011) | `582b87d`, `acbac10`, `dc50619`: `experience init`, `experience load`, `experience eligibility`, `applications outcome`, `journal --merge`; `uv sync` installs the command; `tests/test_fresh_user_e2e.py` |
| 2026-12-20 | **CLI ergonomics** (B-0014, B-0015) | `10cb6a4`: `--db`, `--id` for `applications stage` and `applications outcome`, no `follow_up_due` on closed rows |
| 2026-12-20 | **Closed and all application list views** (B-0012) | `bec373b`: `applications list --closed` / `--all`; duplicate and missing-parent `--db` checks; `tests/test_slice8_closed_view_and_polish.py` |
| 2026-12-30 | **Story-shaped cover letters** | Offline `cover_letter.md` tells one or two situation/action/outcome stories, or names a missing outcome and asks. Review warns when a letter reads as a fact list and does not FAIL for that. Optional story fields on experiences and projects. `tests/test_story_letters.py` |

---

## How to add work

1. **Question / TBD** → `docs/OPEN_QUESTIONS.md` (OQ) then a row here with `OQ-NNNN` link.  
2. **Clear implementation task** → row in this file (T-NNNN); bump priority as needed.  
3. **Binding design choice** → Decision entry first, then task if work remains.  
4. **Mark done** → move to Done table; set related OQ to `answered` / `promoted-to-adr`.
