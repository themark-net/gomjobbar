# Module: gomjobbar.cli

**Architecture layer:** CLI  
**Code:** `gomjobbar/cli.py`  
**Related ADR / Decisions:** 0010 (entry point + verbs), 0006 (human-in-loop messaging), 0013 (CLI first-class), 0022 (UI Home does not replay confirm/pick verbs), 0015 (`asks` verbs), 0016 (`leads` / `job load`), 0017 (`asks fill --sticky-id` miss path), 0018 (near candidates require `--sticky-id`), 0019 (`capture` land/list/process/apply), 0020 (`packs` assemble/list/show/write), 0021 (`capture serve` + `--source mobile-fixture`), 0023 (`fills list` + `/fills/match`), 0025 (`pdf` render + verify, `rank` over portal leads)

## Operator

### What it does

Console entry point for all primary verbs. Same backend as Streamlit Home. First-class option for the pipeline (Decision 0013). Home does not ask the operator to replay `--confirm` / `--from-lead` / `--sticky-id` (Decision 0022); those stay here for automation and tests.

### How to run

```bash
uv sync --frozen          # installs the gomjobbar command into .venv
uv run gomjobbar --help
# or after install: .venv/bin/gomjobbar --help
python -m gomjobbar ...    # only when the package is installed
```

### First run for a new user

```bash
export GOMJOBBAR_DATA_DIR="$HOME/.local/share/gomjobbar"
gomjobbar experience init USER [--name NAME] [--path FILE] [--force]
gomjobbar experience validate experience/USER.json
gomjobbar experience load USER experience/USER.json
gomjobbar experience eligibility USER [--home-state WA] [--home-country US] [--allowed-states WA,OR] \
    [--remote-ok true|false] [--onsite-ok true|false] [--hybrid-ok true|false] \
    [--deny-terms a,b] [--company-cap N] [--clear]
gomjobbar journal USER --merge '{"name":"..."}'      # or --merge @FILE
gomjobbar applications outcome USER --url URL --status rejected
gomjobbar applications outcome USER --id ID --status rejected   # ID from applications list
gomjobbar applications list USER --db ./journal.db              # --db overrides JOURNAL_DB_PATH
gomjobbar applications list USER --closed                       # only closed applications
gomjobbar applications list USER --all                          # includes rejected or withdrawn stages
```

`experience init` writes a blank, valid `gomjobbar.experience/v1` starter and refuses to overwrite an existing file unless `--force` is passed. `experience load` validates the document first and then stores it as the journal, keeping journal-only keys that are already there (`applications`, `eligibility`, `job_leads`, and other keys the document does not set). An empty or null `raw_catches` (`[]` or `null`) or empty or null `raw_linkedin` (`{}` or `null`) in the document does not erase stored catches or LinkedIn text, and `raw_catches_count` stays in sync. If the document's `user_key` differs from USER, a warning is printed before the journal is written, the document is still loaded, and the journal stores USER as its `user_key`. `experience eligibility` with no flags prints the current rules; flags merge into `eligibility` and never replace the journal. `journal --set` replaces the whole journal, so use `journal --merge` or `experience eligibility` to change one key. `journal --set` and `journal --merge` accept `@FILE`. `applications outcome` stores `{"status": ..., "date": ...}` on the row and leaves the stage alone; `rejected` and `withdrawn` close a submitted row for follow-up. `applications list` prints each row's `id`, and prints `outcome` when a row has one. It does not print `follow_up_due` on rows closed by a `rejected` or `withdrawn` outcome. By default it hides rows whose stage is `rejected` or `withdrawn`. `applications list USER --closed` prints only closed applications (stage `rejected` or `withdrawn`, or a `rejected` or `withdrawn` outcome), and `applications list USER --all` prints the default rows plus rows whose stage is `rejected` or `withdrawn`. Dismissed rows are never listed. `--closed` and `--all` together exit non-zero with a recovery line and write nothing. `applications stage` and `applications outcome` take either `--url URL` or `--id ID`; passing both, neither, or an unknown id exits non-zero and writes nothing.

`journal --set`, `journal --merge`, and `experience load` fold visibility to `public`, `resume`, `journal`, or `private`. ` Public ` is stored as `public`. Any other value, including a non-string, is refused and nothing is written. Draft commands leave `journal` and `private` experiences and projects out of the resume, letter, fact sheet, and ATS audit (Decision 0034). The stored journal is unchanged by that filter. A journal with no visibility fields still gets a `## Projects` section in `tailored_resume.md` when a project matches, and project and story text in `fact_sheet.md`.

`--db PATH` picks the journal database for one run of `experience load`, `experience eligibility`, any `applications` subcommand, or `gate`. Put it before the command (`gomjobbar --db PATH applications list USER`), after `experience` or `applications`, or after the subcommand. It overrides `JOURNAL_DB_PATH`. Passing `--db` more than once with different paths exits non-zero with a recovery line and writes nothing; repeating the same path is fine. If the parent folder of `PATH` does not exist, the command exits non-zero with a recovery line and creates no folder and no database file.

The CLI prints warnings and errors only. Set `GOMJOBBAR_LOG_LEVEL=info` or `debug` to see log lines such as `config loaded`.

| Command | Purpose |
|---------|---------|
| `journal` | get, replace (`--set`), or merge top-level keys (`--merge`) of the journal JSON. Both accept inline JSON or `@FILE` |
| `experience init` / `validate` / `load` / `eligibility` | Write a starter `experience/USER.json`, validate a document, load a validated document into the journal (keeps applications and eligibility), or show and change eligibility rules. Local only. Does not submit |
| `skills log` / `skills list` | Append evidence on a journal skill, or print skills and their evidence. Local write only. Does not submit. Drop-in: `templates/skill-tracking/` |
| `role sentence` | Save one sentence on a journal role (`--title`, optional `--company`, `--sentence`). Local write only. Does not submit. |
| `applications list` / `track` / `stage` / `outcome` / `follow-up` / `followed-up` | `outcome --url URL` (or `--id ID`) `--status STATUS` records pending, interview, offer, no_response, rejected, or withdrawn and leaves the stage. Application list on the journal key `applications`. `stage submitted` stores `submitted_at` and `follow_up_due` (local calendar date plus 5 days) and clears `followed_up_at`. `follow-up` lists due rows. `followed-up` sets `followed_up_at` and leaves the stage. Stamps print in local time with a short zone label. Empty fields are omitted. An unparseable `submitted_at` is printed once. Local record only. Does not submit and does not send mail. See [applications.md](applications.md) |
| `score` | fit assessment (`--job` JSON or `--job-url`) |
| `synthesize` | tailored materials + optional tracker print |
| `tailor` | full application package + optional `--output` dir. On PASS, `--output` writes `tailored_resume.md`, `cover_letter.md`, and `fact_sheet.md` with an atomic replace, and the command prints a short summary (job, fit, status, paths, `Nothing was submitted.`). `--outreach` adds draft text only (`outreach_variants.md` when `--output` is set) and prints `Nothing was sent` with `submitted=false`. `--review` (requires `--output`) runs the fresh-context reviewer. A missing role sentence is REVIEW and writes nothing. A restricted term in the resume, letter, fact sheet journal sections, answers, outreach, synthesis, report seed, tracker row, or ATS audit is FAIL and writes nothing. A level or pay range that appears only in the posting does not fail a clean journal. `submitted` stays false (#24) |
| `fact-sheet` | `fact_sheet.md` for one posting from the journal. `--job` JSON or `--job-url`. On PASS, `--output DIR` writes that directory. Without `--output`, writes `<data-dir>/artifacts/<slug>/fact_sheet.md` and prints the path. Does not require a role sentence. Does not submit. A banned term is FAIL before any directory or file is created |
| `prepare` | batch orchestration (career-ops discover or single job). Writes `fact_sheet.md` next to the resume and letter |
| `import` | load resume/LinkedIn/career-ops into journal |
| `catch` | IMAP test / view / poll |
| `discover` | career-ops pipeline, `--niche` seeded boards (T-0024 / #24), or `--portal linkedin\|freehire` (Decision 0025). `--fetch` and portal search are read-only GET and never submit. `--to-leads USER` appends new `job_leads` only |
| `distill` | raw_catches → structured proposals |
| `asks identify` | gap-driven asks; prints `MISS near: sty(~score)` when candidates exist (no auto-fill) |
| `asks fill` | `--from-store` draft from sticky; `--sticky-id` required for near-only (Pick). Exact reuse may omit it. |
| `asks create` | create-once + category (schema grows) |
| `asks file` | durable journal sticky write |
| `asks list` | dump asks + stickies + categories |
| `leads list` | list journal mailbox `job_leads` |
| `job load` | `--from-lead N` or `--job-url` → current-job JSON. `--no-fetch` uses stored lead fields (no HTTP; sim dummy URLs) |
| `job intake` | Exactly one of `--job-url`, `--html FILE`, or `--job JSON`. Prints title, company, url, and description. `--track` records the job on the application list. `--html` does not open the network. Does not submit. A thin page, a non-http URL, or a missing journal exits non-zero |
| `capture land` | land file or `--email-fixture` into unified inbox; `--source mobile-fixture --dedupe-key` matches phone |
| `capture list` | list CaptureItems |
| `capture process` | capture→store compute tier (`--id`) |
| `capture apply` | `--ids` + `--confirm` → experiences / job_leads (not submit) |
| `capture serve` | land API + capture PWA + `POST /fills/match` and `/fills/commit` (token required) |
| `fills list` | saved application-field identities and latest values (Decision 0023) |
| `packs assemble` | draft FillPack from store (`--platform`, `--module`) |
| `packs list` | packs for current user/job |
| `packs show` | slots + provenance |
| `packs write` | emit `fill_pack.json`/`md` **alongside** tracker TSV / seed / resume (not submit) |
| `ats-audit` | deterministic ATS keyword coverage vs journal (no LLM). `--pdf FILE` checks the rendered text layer (contact, section order, keyword drift) |
| `pdf` | render `tailored_resume.md` + `cover_letter.md` to PDF, verify page counts, cut lowest-relevance bullets if too long (Decision 0025). Uses `*.revised.md` only when `review.json` records that file as applied and verified. Does not submit |
| `review` | fresh-context review of the drafts in `--artifacts`. Local Ollama when that model is installed, otherwise the heuristic (`--heuristic` forces offline). Does not fetch a company site. Does not submit |
| `rank` | score `job_leads` best-first. Default backend is local Ollama, else heuristic. `--cloud` opts into Grok. `--fetch` loads a LinkedIn guest posting or a freehire API URL. Other hosts are skipped. `--write` stores `job_rank`. A row marked `ineligible` or `gate-warn` failed or warned on the eligibility gate (Decision 0033). Does not tailor or submit |
| `gate` | Deterministic location, deadline, freshness, rendered-PDF deny-list, title/track, and company-cap checks (Decision 0033). `--job`, `--html`, or `--job-url`, plus `--pdf`, `--artifacts`, or `--pack-id`. `--artifacts` without `--pack-id` ages `<dir>/fill_pack.json` only. A missing directory or a bad `fill_pack.json` exits 1. A missing PDF fails even when another PDF exists. `--json` prints the report. Exit 1 on FAIL. `--override` records the failure and exits 0. `--referred` skips only the title guard and the company cap. Does not submit |

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| command not found, or `Failed to spawn: gomjobbar` | project environment not synced yet, or an old environment from before the project was packaged | `uv sync --frozen`, then `uv run gomjobbar ...`, or `./run.sh` once |
| `FAIL: no journal for USER` | nothing has been loaded for that user yet | Follow the `Recovery` line: `experience init USER`, fill in the file, `experience load USER experience/USER.json` |
| `FAIL: the JSON you passed could not be read` | bad inline JSON for `journal --set` or `--merge` | Fix the quoting, or pass `@FILE`. Nothing was written |
| missing required args | argparse | re-read `--help` for that subcommand |
| `skills log` blank name, no repo/commit/link, bad date, a string `skills` value, or a banned term in `--skill`, `--repo`, or `--context` | the log was refused and nothing was written | Read the `FAIL` and `Recovery` lines. Pass a skill name and at least one of `--repo`, `--commit`, `--link`. Use `--date YYYY-MM-DD` or omit it. Store `skills` as a list, not a string. |
| `skills log` cannot open the journal | data folder missing or not writable | `FAIL` + `Recovery` names `GOMJOBBAR_DATA_DIR` or `JOURNAL_DB_PATH`. Point either at a writable folder. |
| `role sentence` exits non-zero | sentence shorter than 8 characters, or title/company does not match a journal role | Read the `Recovery` line. Pass a longer `--sentence`, or copy `--title` and `--company` from `journal USER --get`. |
| `tailor` / `prepare` exit non-zero before drafts exist | every matching role has no description and no achievement | Save a sentence with `gomjobbar role sentence` or the Home form, then run the command again. Nothing was submitted. `fact-sheet` can still write from journal facts. |
| `tailor` / `prepare` exit non-zero and write nothing | a banned term is in the resume, letter, fact sheet, answers, or outreach | Rewrite that text without the term and run the command again. Nothing was written and nothing was submitted. |
| `fact-sheet` exits non-zero before a file exists | no journal for that user, or the job JSON/URL cannot be read | Read the `Recovery` line. Import or set the journal, or pass a readable `--job` / `--job-url`. |
| `fact-sheet` exits non-zero and writes nothing | a banned term is in a journal fact on the sheet | Remove that term from the journal fact and run the command again. Nothing was submitted. |
| any command prints `FAIL` and names `GOMJOBBAR_DATA_DIR` | the database is missing, unwritable, corrupt, or truncated, or a journal row is not JSON | Move or back up the bad database, or set `GOMJOBBAR_DATA_DIR` or `JOURNAL_DB_PATH` to a fresh writable folder. There is no traceback. |
| `applications` exits non-zero, text says no journal | That user has no journal | `gomjobbar import USER --file resume.md` or `gomjobbar journal USER --set '{...}'`, then run the command again. Nothing was submitted. |
| `applications stage` exits non-zero | Bad URL, unknown stage, or the job is not tracked yet | Read the `Recovery` line. Track the URL first. `submitted` only records that you already applied. |
| `applications followed-up` exits non-zero | The row is missing or not submitted | Track it, mark it submitted after you apply, then record the follow-up. Nothing was sent. |
| `applications follow-up` prints no rows | Nothing is due | Exit 0. That includes an empty list, a date before `follow_up_due`, dismissed rows, rejected or withdrawn rows, and rows already followed up. |
| `job intake` exits non-zero | Missing journal, unreadable file, non-http URL, a page with no usable title and description, or an eligibility gate failure (location, deadline, title, company cap) | Read the `Recovery` line. Create the journal, paste `--job` JSON, or pass `--html`. `--override` continues after a gate failure. `--referred` skips the title guard and company cap only. Nothing was submitted. |
| `gate` exits 1 | A hard check failed, `--artifacts` is missing or not a directory, `fill_pack.json` is unreadable or not a JSON object, or a listed PDF is missing | Read the check line. Pass an existing artifacts directory, replace a bad `fill_pack.json`, or render the missing PDF. A malformed numeric eligibility value uses that field's default and prints `note:`. `company_cap` of `0` still turns the cap off. Nothing was submitted. |

## Configuration / variables

CLI inherits CONFIG via `GomJobbar()`. Artifact paths come from flags (`--output`, `--artifacts`, `--artifacts-dir`).

| Variable | Used by | Default |
|----------|---------|---------|
| `GOMJOBBAR_CV_PAGES` | `pdf` | 2 |
| `GOMJOBBAR_LETTER_PAGES` | `pdf` | 1 |
| `USE_OLLAMA` | older score/tailor paths | reviewer and rank ignore this for cloud fallback. They use a local Ollama model when `/api/tags` lists it |
| `OLLAMA_HOST` | `review` | `http://localhost:11434`. Probe is `/api/tags`. The reviewer posts to `{host}/api/generate`. A trailing `/v1` is removed. |
| `--strict` | `review` | off. Exit 2 when status is REVIEW. FAIL stays exit 1. Default exit 0 still prints a heuristic pass. |
| `REVIEWER_OLLAMA_MODEL` | `review` | unset; then `OLLAMA_MODEL`, then `qwen2.5:14b` |
| `FREEHIRE_API_URL` | `discover --portal freehire` | `https://freehire.me` |
| `--delay` | `discover --portal` | 2 seconds, floor 1 |
| `LLM_MAX_CALLS` | `rank` | 6. Further leads are heuristic and marked `budget_exhausted` |
| `--source` | `rank` | `all`. `mailbox` also matches catchbox / email / imap |
| `--remote-only` | `rank` | off |
| `--fetch` | `rank` | off. LinkedIn guest detail and the freehire API only. Every other host is skipped with a warning and zero requests. Never submits |
| `--cloud` | `rank` | off. Score with Grok. Without it the backend is `ollama:<model>` or `heuristic` |
| `--heuristic` | `review`, `tailor --review` | off. Force the offline reviewer |
| `eligibility` | `gate`, `job intake`, `tailor`, `prepare`, `packs write`, `pdf`, `rank` | Journal key. See [gates.md](gates.md). Env `GOMJOBBAR_HOME_STATE`, `GOMJOBBAR_DENY_TERMS`, `GOMJOBBAR_COMPANY_CAP`, and the other `GOMJOBBAR_*` threshold names override it |
| `--override` | `gate`, `job intake`, `tailor`, `prepare`, `packs write`, `pdf` | off. A hard gate failure still prints and the command continues. Does not submit |
| `--referred` | `gate`, `job intake`, `tailor`, `prepare`, `packs write` | off. Skips the title guard and the company cap only |
| `--json` | `gate` | off. Print the gate report as JSON |
| `--deny-term` | `gate`, `pdf` | repeatable extra deny-list term for that run |

## Agent

### Entry points

- `main_cli(argv=None) -> int`: setuptools script `gomjobbar`
- `fact-sheet` calls `build_fact_sheet` in `gomjobbar/fact_sheet.py` and scans the sheet with `text_has_banned_term`. It does not call `generate_tailored_application`, so a missing role sentence is not invented.
- `applications` calls `track_job`, `set_stage`, `list_applications`, `list_due_follow_ups`, and `record_follow_up` in `gomjobbar/applications.py`. `stage submitted` and `followed-up` are local records. They do not submit or send mail.
- `job intake` calls `parse_job_posting` for `--html` and `load_job_from_url` for `--job-url`. It runs the eligibility gate before `--track`. A hard failure does not record the job. `--track` calls `track_job` and stores `company` when the posting has one. It does not submit.
- `gate` calls `evaluate_gates` in `gomjobbar/gates.py`. `--job-url` uses `fetch_posting`. HTTP 404 and 410 are a hard `posting_open` failure and do not raise.
- `skills log|list` calls `record_observed_skill` / `list_observed_skills` in `gomjobbar/skill_match.py`. Evidence is a list on the skill record in the journal JSON.
- `__main__.py` delegates to `main_cli`

### Data shapes

Argparse `Namespace` → constructs jobs/paths → prints JSON/TSV/files.

### Callers / callees

User shell → `main_cli` → `GomJobbar` + `list_job_leads` / `resolve_job_from_lead` / `load_job_from_url` / `load_discovered_jobs_from_career_ops` / `load_journal_from`.

### Invariants

- Human review messaging on prepare/tailor outputs.
- Exit non-zero on load failures for job URL paths (`job load --job-url`, score/tailor `--job-url`).
- Mailbox `job load --from-lead` still emits a job JSON (exit 0) on fetch_failed/thin — FAIL+next, never dead-end (Decision 0016).

### Extension points

- New subparsers for future verbs (after ADR if architectural)
- ~~`score --job-url`~~ done (T-0010 / OQ-0002)
- ~~`asks identify|fill|create|file|list`~~ done (T-0041 / Decision 0015)
- ~~`leads list` / `job load --from-lead`~~ done (T-0042 / Decision 0016)
- ~~`capture land|list|process|apply`~~ done (T-0046 / Decision 0019)
- ~~`packs assemble|list|show|write`~~ done (T-0047 / Decision 0020)
- ~~`capture serve` + `--source mobile-fixture`~~ done (T-0048 / Decision 0021)
- ~~`ats-audit`~~ done (T-0026 / OQ-0013)
- `discover --niche` / `--fetch --board` — T-0024 seed + read-only feed (#24). Do not add a submit flag.
- `discover --portal linkedin|freehire`: read-only search (Decision 0025). Do not add a login or apply flag. JobSpy stays rejected.
- `tailor --outreach` — draft text only (#24). Do not add a send flag.
- `review` / `tailor --review`: drafts and notes only (Decision 0025). Do not add a submit flag.
- `rank`: scores stored leads only (Decision 0025). Do not auto-tailor or apply the top row.

### Do not

- Add auto-submit command
- Send outreach from `tailor --outreach` (Decision 0006)
- Bypass journal for “one-shot apply”
