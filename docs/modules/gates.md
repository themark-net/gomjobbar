# Module: gomjobbar.gates

**Architecture layer:** Domain helpers (pre-submit checks)
**Code:** `gomjobbar/gates.py`
**Related:** Decision 0033 (these checks), Decision 0006 (never submit), Decision 0027 (fail closed on restricted drafts; this gate is separate from that privacy scan)

## Operator

### What it does

Checks hard data before tailoring or handoff. It parses location and deadline text, compares them to the journal, reads the rendered PDF with pypdf, and counts applications to the same employer. A hard failure stops `job intake --track`, `tailor`, `prepare`, `packs write`, and a deny-list hit inside `pdf`. `rank` only labels the lead. Nothing is submitted.

`US, Remote`, `Remote - US`, and `Remote (Anywhere in US)` are nationwide remote. `US, CA, Remote` and `Remote: TX, DC, NY, TN, CO` are state-restricted. Onsite and hybrid lines are read from a location field or a `Location:` line.

### How to run

```bash
uv run gomjobbar gate USER --job '{"title":"Platform Engineer","company":"Example Org","location":"US, Remote","description":"..."}'
uv run gomjobbar gate USER --html ./posting.html
uv run gomjobbar gate USER --job-url https://jobs.example.test/role --json
uv run gomjobbar gate USER --pdf ./artifacts/job/cv.pdf
uv run gomjobbar gate USER --pack-id pack_01
uv run gomjobbar gate USER --job '{"title":"...","location":"US, CA, Remote","description":"..."}' --override
uv run gomjobbar gate USER --job '{"title":"Software Engineer","company":"Example Org","description":"..."}' --referred
```

Exit 1 when status is FAIL. `--override` prints the failure and exits 0. `--json` prints the report only. `--referred` skips the title guard and the company cap. It does not skip location, deadline, freshness, or the PDF deny-list.

`tailor`, `prepare`, `job intake`, and `packs write` accept the same `--override` and `--referred` flags. `pdf` accepts `--deny-term` (repeatable) and `--override`.

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| `location: FAIL` and the parsed snippet | Home or allowed state is outside the posting | Pick another posting, or add that state under `eligibility`, or pass `--override` |
| `location: WARN` and no home state | State-restricted posting and `eligibility.home_state` is empty | Set `home_state` or `allowed_states` on the journal |
| `deadline: FAIL` | Closing date is before today, or the page says the role is filled | Do not apply. Nothing was submitted |
| `posting_open: FAIL` with HTTP 404 or 410 | The live URL is gone | Pass `--html` or `--job` for a saved copy, or pick another posting |
| `posting_age` or `pack_age: FAIL` | Older than the fail threshold | Refresh the posting or assemble a new pack. `--override` continues |
| `pdf_deny: FAIL` names a term, page, and context | That term is in the rendered PDF text | Edit the draft and re-render |
| `title_track: FAIL` | Title matches a guard and none of `require_any` appear | Skip the role, or pass `--referred` when a person was invited |
| `company_cap: FAIL` | Active applications to that company in the window are at the cap | Wait, or pass `--referred` / `--override` |

### Configuration

Journal key `eligibility`. Env overrides the same fields for one process. Title guards and the deny-list stay empty until set. A company cap of `0` turns the cap off.

| Field | Default | Env |
|-------|---------|-----|
| `home_state` | empty | `GOMJOBBAR_HOME_STATE` |
| `home_country` | empty (US when a state is set) | `GOMJOBBAR_HOME_COUNTRY` |
| `allowed_states` | empty | `GOMJOBBAR_ALLOWED_STATES` (comma-separated) |
| `remote_ok` / `onsite_ok` / `hybrid_ok` | unset | `GOMJOBBAR_REMOTE_OK`, `GOMJOBBAR_ONSITE_OK`, `GOMJOBBAR_HYBRID_OK` (`true`/`false`) |
| `deny_terms` | empty | `GOMJOBBAR_DENY_TERMS` (comma-separated; union with the journal) |
| `title_guards` | empty | journal only. Each item is `{pattern, require_any, severity}` with `severity` `block` or `warn` |
| `company_cap` | 2 | `GOMJOBBAR_COMPANY_CAP` |
| `company_window_days` | 30 | `GOMJOBBAR_COMPANY_WINDOW_DAYS` |
| `posting_warn_days` / `posting_fail_days` | 21 / 45 | `GOMJOBBAR_POSTING_WARN_DAYS`, `GOMJOBBAR_POSTING_FAIL_DAYS` |
| `pack_warn_days` / `pack_fail_days` | 7 / 14 | `GOMJOBBAR_PACK_WARN_DAYS`, `GOMJOBBAR_PACK_FAIL_DAYS` |

Age fails when the date is older than the fail threshold (`age > fail_days`). A pack uses `created_at`, then `provenance.assembled_at`.

Example, not a default:

```json
{
  "eligibility": {
    "home_state": "WA",
    "home_country": "US",
    "deny_terms": ["cobol"],
    "title_guards": [
      {"pattern": "Software Engineer", "require_any": ["Python", "Go"], "severity": "block"}
    ]
  }
}
```

## Agent

### Entry points

- `evaluate_gates(journal, job=None, *, pdf_paths, pack, html, http_status, fetch_error, today, referred, extra_deny_terms) -> dict`
- `parse_location_text(text) -> {mode, states, raw, country}`
- `extract_deadline(job) -> (date | None, snippet)`
- `check_pdf_deny_list(paths, terms) -> check`
- `fetch_posting(url, *, transport) -> {ok, http_status, html, error}`
- `eligibility_label(journal, job) -> "pass" | "warn" | "fail"`
- CLI: `main_cli(["gate", user, ...])`

`mode` is `remote-us`, `remote-state`, `remote-unspecified`, `hybrid`, `onsite`, or `unknown`. State-restricted remote wins when the same posting also has a nationwide phrase.

The report is `{status, checks, hard_fail, recovery, submitted: false}`. `status` is `PASS`, `WARN`, or `FAIL`. Each check is `{id, status, detail}` plus `parsed` or `matches` when those exist. PDF matches include `term`, `matched`, `page`, `file`, and `context`.

### Invariants

- No network except `fetch_posting` and `gate --job-url`.
- No submit, send, or apply path.
- Tests inject `today` and a transport. The clock is not the wall clock inside unit tests.
- A missing location preference does not fail a state list. It warns. A configured state outside that list fails.
- Deny-list matching is case-insensitive and does not match inside a longer alphanumeric token (`Go` does not match `Google`).
- Dismissed applications and the current URL do not count toward the company cap. Rows with no timestamp still count.

### How this fails

A hard check returns FAIL and a recovery line. The CLI exits 1. `--override` does not clear the status. It only changes the exit code. A 404 is FAIL with no traceback.
