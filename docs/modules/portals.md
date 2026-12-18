# Module: gomjobbar.portals

**Architecture layer:** intake (read-only discovery)  
**Code:** `gomjobbar/portals.py`  
**Related:** Decision 0025 (LinkedIn guest + freehire only), Decision 0016 (`job_leads`), Decision 0006 (never submit). Request shapes ported from Mads Lorentzen `linkedin-search` and `freehire-search` (ai-job-search, MIT, commit `0f6480d`). Job identity follows the idea in upstream `tools/job_key.py`: a portal id, otherwise a normalized URL.

Personal use, low volume. LinkedIn's public guest endpoints are not a license to crawl. This module does not log in, store cookies, or click apply.

## Operator

### What it does

Searches two public endpoints and prints normalized leads. With `--to-leads USER` it appends only the new ones onto `job_leads`. It does not set `load_status`, does not fetch the posting into an application, and does not submit.

Remote-only by default. LinkedIn sends `f_WT=2` and a 7-day `f_TPR=r604800`. freehire sends `work_mode=remote`. Hits whose location text is not remote are dropped unless you pass `--include-onsite`.

```bash
uv run gomjobbar discover --portal linkedin --query "platform engineer"
uv run gomjobbar discover --portal freehire --query "platform engineer" --location "Remote" --limit 25
uv run gomjobbar discover --portal linkedin --query "platform engineer" --details --to-leads me@example.com
uv run gomjobbar discover --portal freehire --query "platform engineer" --include-onsite --delay 2
```

Existing `discover --niche` and `discover --from-career-ops` are unchanged. Do not combine them with `--portal`.

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| `FAIL` and HTTP 429 after 3 tries | The portal asked us to slow down | Wait. Retry with a higher `--delay` and a smaller `--limit`. Nothing was saved |
| `FAIL` freehire error envelope | The JSON `error` field is set | Change the query. An empty `data` list with an error is not zero jobs |
| `FAIL` payload is not JSON | The body was HTML or garbage | Retry later, or point `FREEHIRE_API_URL` at an instance that returns `{data, meta, error}` |
| `FAIL: --portal needs --query` | Keywords were omitted | `discover --portal linkedin --query "platform engineer"` |
| `FAIL` limit outside 1..100 | `--limit` is 0 or above 100 | Pass `--limit` from 1 to 100 |
| Zero leads and status PASS | Remote filter dropped on-site cards, or the page was empty | That is a real empty page. Pass `--include-onsite` only when you mean to leave remote-only |

## Configuration / variables

| Variable | Default | Effect |
|----------|---------|--------|
| `FREEHIRE_API_URL` | `https://freehire.me` | Base URL. The path is `/api/v1/agent/jobs/search` |
| `--limit` | 25 for a portal (max 100) | Shared discover flag. Niche and career-ops still default to 50 when omitted |
| `--delay` | 2 seconds, floor 1 | Gap between requests. 429/5xx also backs off. `Retry-After` (delta-seconds or HTTP date) wins when it is longer, and is capped at 60 seconds |
| `--include-onsite` | off | Drop the remote filter and the remote query flags |
| `--details` | off | LinkedIn: extra GET `/jobs-guest/jobs/api/jobPosting/<id>` for kept leads only, at most `--limit` |
| `--to-leads USER` | off | Append new leads. `load_status` stays unset |
| User-Agent | `gom-jabbar/ajs-port (portal-search; ...)` | Sent on every GET. No `Cookie`, no `Authorization` |

No new pip packages. The client is `urllib.request`.

## Agent

### Entry points

- `parse_linkedin_cards(html) -> list[dict]`
- `parse_freehire_envelope(body) -> list[dict]`: raises `PortalError` on a bad or error envelope
- `search_portal(portal, query, *, location, limit, include_onsite, details, delay, existing, transport, sleep, clock, rng) -> dict`
- CLI: `discover --portal linkedin|freehire --query Q`

### Invariants

- GET only. Three tries on 429/5xx, then `FAIL` with a recovery string. A malformed body or an `error` envelope is `FAIL`, never a successful empty list.
- A real empty page (no cards, or every card failed the remote filter) is `PASS` with `leads: []`.
- Dedup key is `source:portal_id` when the portal gave an id, plus the URL with the query stripped and the host lowercased.
- New rows use `source` `linkedin` or `freehire`. They copy `url` to `source_url` so intake can match them later. They do not set `load_status`.
- `--to-leads` appends. It does not replace the journal and it does not call the job loader.
- `submitted` is false.

### How this fails

A portal that keeps returning 429, a freehire body that is not the envelope, or a request that throws is `FAIL` plus recovery, and `--to-leads` does not write. A short page stops paging. Detail fetches that fail leave the card without a description instead of dropping the title.
