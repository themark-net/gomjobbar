# Module: gomjobbar.intake

**Architecture layer:** Integrations (job intake)  
**Code:** `gomjobbar/intake.py`  
**Related ADR / Decisions:** 0005 (career-ops discover), 0010, 0016 (mailbox `job_leads` primary)

## Operator

### What it does

Turns a public job URL or a saved posting file into a structured job dict (title, company, description, requirements, url) using JSON-LD when present and HTML fallbacks for public Greenhouse, Lever, Ashby, and Workday `jobPostingInfo` pages. Reads journal mailbox `job_leads` (primary Jobs source, Decision 0016) and discovers pending jobs from career-ops `data/pipeline.md` (tertiary). Intake does not submit and does not write career-ops.

### How to run

```bash
# Via commands that accept --job-url
uv run gomjobbar synthesize <user> --job-url 'https://...'
uv run gomjobbar tailor <user> --job-url 'https://...' --output ./artifacts/x
uv run gomjobbar prepare <user> --job-url 'https://...'

# One public posting (S5). Exactly one source. Does not submit.
uv run gomjobbar job intake <user> --html ./posting.html
uv run gomjobbar job intake <user> --html ./posting.html --track
uv run gomjobbar job intake <user> --job-url 'https://...'
uv run gomjobbar job intake <user> --job '{"title":"...","company":"...","url":"https://...","description":"..."}'

# Mailbox leads (primary Jobs source)
uv run gomjobbar leads list <user>
uv run gomjobbar job load <user> --from-lead 0

# Discover from career-ops (tertiary)
uv run gomjobbar discover --from-career-ops --limit 20
uv run gomjobbar discover --niche --tier S
uv run gomjobbar discover --niche --fetch --board remotive   # GET only; never submits
uv run gomjobbar discover --portal linkedin --query "platform engineer"   # remote-only guest search
uv run gomjobbar discover --portal freehire --query "platform engineer" --to-leads <user>
uv run gomjobbar prepare <user> --from-career-ops --limit 5
```

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| `job intake` exits non-zero | Non-http URL, authwall, empty page, boilerplate title, thin or script-only description, or an eligibility gate failure | Paste `--job` JSON or pass `--html` of a saved posting. A gate failure names the parsed location or date. `--override` continues. Nothing was submitted |
| Failed to load job from URL | JS-heavy ATS / bot wall | `job intake --html` of a saved page, or paste JSON via `--job`. See OQ-0006 |
| Discover empty | No pipeline / wrong CAREER_OPS_PATH | Set path; check career-ops `data/pipeline.md` |
| `discover --niche --fetch` FAIL, no public feed | Board has `fetch.kind=none` (most of the seed, including Dynamite Jobs) | Paste one job URL into `tailor --job-url`. Do not add a scraper button. |
| Remotive fetch FAIL operate-or-FAIL | Non-JSON, HTTP error, or `job-count` != len(jobs) | Retry later or paste one URL. Do not treat an empty printout as success and do not scrape HTML. |
| `discover --portal` FAIL | 429 after 3 tries, freehire `error` envelope, or a body that is not JSON | Wait, raise `--delay`, or fix the query. Nothing is written on FAIL. See `docs/modules/portals.md` |

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| `CAREER_OPS_PATH` | `.env` → CONFIG | Root for pipeline.md discovery |
| HTTP client | `requests` in module | Fetch posting HTML |

There is no Playwright setting. Saved HTML and pasted JSON are the recovery when a fetch is thin.

## Agent

### Entry points

- `parse_job_posting(html, url) -> dict` (no I/O). Also copies `location`, `date_posted`, and `deadline` when JSON-LD or a Workday blob has them.
- `posting_facts(html) -> {location, date_posted, deadline}`
- `load_job_from_url(url) -> dict` (fetch, then `parse_job_posting`)
- `posting_url_from_html(html) -> str`
- `http_job_url(url) -> bool`
- `job_payload_is_thin(job) -> bool` (also boilerplate titles and login-prompt descriptions)
- `list_job_leads(journal) -> list[dict]`
- `resolve_job_from_lead(lead) -> {job, ok, fetch_failed, thin, error}`
- `load_discovered_jobs_from_career_ops(career_ops_path=None) -> list[dict]`

### Data shapes

Job dict (flexible): at least `title`, `description`; often `url`, `requirements`, `company`, `location`, `date_posted`, and `deadline`.

### Callers / callees

CLI `leads` / `job load` / `job intake` / synthesize/tailor/prepare/discover; Streamlit Jobs page; intelligence package methods receive the dict. `job intake --track` calls `applications.track_job`.

### Invariants

- JSON-LD is preferred. Host fallbacks fill gaps. Script and style text is not a description.
- A thin or boilerplate result is not a successful `job intake`. `job load --from-lead` still prints stored fields and exits 0 (Decision 0016).
- career-ops discovery is read-only on pipeline files.
- `--track` writes the existing `applications` row only, after the eligibility gate passes. A hard failure does not record the job. Nothing is submitted.

### Extension points

- Another public host fallback behind `parse_job_posting`, with a synthetic fixture
- ~~`--job-url` on score~~ done (OQ-0002)
- ~~`job intake`~~ done (S5, ops D-0008)

### Do not

- Write into career-ops pipeline as a side effect of discover or intake
- Add Playwright, JobSpy, logins, cookies, or an apply automation path
- Treat a login wall, empty body, or script-only page as a successful job
