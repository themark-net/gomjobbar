# Module: gomjobbar.niche_sources

**Architecture layer:** Integrations (niche board seed + read-only fetch)
**Code:** `gomjobbar/niche_sources.py`, `data/niche_job_boards.json`
**Related:** T-0024, issue #24, Decision 0006, `docs/NICHE_REMOTE_PLATFORMS_STRATEGY.md`

## Operator

### What it does

Loads the seeded catalog of 30 niche remote boards and their strategy tiers.
`discover --niche` prints that catalog and does not use the network.
`discover --niche --fetch --board <id>` performs one HTTPS GET when the board
publishes a machine-readable public feed. Today that is Remotive's public JSON
API only. Every other board, including Dynamite Jobs, fails closed.

Nothing in this module submits an application. Listings are printed for a human
to review. There is no Streamlit control and no scraper button.

A posting that names a catalog id, or that came back from the Remotive fetch,
carries `source_platform` and `tier` from this seed. The seed wins. A caller
cannot invent a board or a tier. `JobPosting.submitted` stays false.

`assess_job_fit` then adds a platform boost. `synthesize_for_job` does not add
it again; it keeps the assessment score.

| Tier on the seed | Boost on a passing fit read |
|------------------|-----------------------------|
| S | +3 |
| A | +2 |
| B, C, D | 0 |
| unset (untiered) | 0 |
| unknown id, missing platform, catalog unreadable | 0 |

A passing fit read is an unboosted `overall_score` of at least 50. Below that
the points are withheld (`platform_boost` 0, `platform_boost_withheld` 3 or 2)
and `fit_read` stays `fail`. A 49 does not become a 52. The boost is capped so
the score cannot go above 100. The assessment shows `platform_boost`,
`base_score`, `tier`, `source_platform`, `platform_read`, and `fit_read`.

`tailor --outreach` writes three draft texts (direct technical, resilience,
proof of work) and, with `--output`, `outreach_variants.md`. It does not send
mail or POST. `submitted` stays false (Decision 0006). Omit the flag and no
drafts are added.

### How to run

```bash
uv run gomjobbar discover --niche
uv run gomjobbar discover --niche --tier S
uv run gomjobbar discover --niche --fetch --board remotive --limit 20
uv run gomjobbar tailor <user> --job '{"title":"...","source_platform":"remotive"}' --outreach --output ./artifacts/job --skip-preflight
```

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| catalog missing / bad schema | seed file edited or not checked out | Restore `data/niche_job_boards.json`. Do not invent boards. |
| no public read-only feed | `fetch.kind` is `none` | Paste one job URL into `tailor --job-url` or `job load --job-url`. |
| operate-or-FAIL on Remotive | bad JSON, HTTP error, or `job-count` mismatch | Retry later or paste one URL. Do not scrape the HTML. |
| unknown board `jobspy` | a different task | Do not add that board to this catalog. |
| Caller tier does not match the seed, or the id is unknown / untiered | code trusted the caller | Seed tier wins. Unknown and untiered boost 0. Do not invent a tier. |
| Catalog missing while scoring a niche posting | failed catalog read | `platform_read=fail`, boost 0, fit read unchanged. Restore the JSON. |
| Tier S/A score moved by more than +3 / +2 | boost applied twice | `synthesize_for_job` must keep the `assess_job_fit` score. |
| Score under 50 became a pass on a tier S/A posting | boost crossed the line | Withhold the points. `fit_read` stays `fail`. The tier is not an approval. |
| `tailor --outreach` sent mail or `submitted` is true | a send path was added | Drafts only. The human sends the text. |

## Agent

### Invariants

- `auto_submit` is false on the catalog and on every board.
- Fetch method is GET. Apply-looking URLs are refused before the request.
- A payload without a `jobs` list, or with `job-count` != len(jobs), is a failure, not an empty success.
- `--fetch` without exactly one `--board` does not send requests.
- `source_platform` and `tier` on a niche or Remotive posting come from the seed row. Fetch re-reads that row by id, so a mutated board dict cannot change the tier or the feed URL.
- Platform boost is +3 (S) or +2 (A) on a passing fit read only. It is applied in `assess_job_fit` once. `synthesize_for_job` shares that score.
- `platform_read=fail` is never rewritten to `ok` by the boost.
- Outreach variants are draft strings. `submitted` is false. No SMTP client in this path.

### Do not

- Add Playwright, Streamlit buttons, or an apply/submit command here.
- Implement JobSpy, Remote In Tech, career-ops interop, or journal ROI in this module.
- Send the outreach drafts.
