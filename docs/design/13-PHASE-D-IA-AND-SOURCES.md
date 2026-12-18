# Phase D — IA delta and Jobs sources

**Rule:** No new sidebar place. Fix the Catch↔Jobs joint only. Phase B shell + Phase C Asks stay.

---

## IA delta

| Area | Change |
|------|--------|
| Sidebar | **None** — still Today / Setup / Journal / Catch / Jobs / Fit / Tailor / Handoff |
| Jobs page | **Reorder content:** Mailbox leads (primary) → Current job / URL (secondary) → career-ops Discover (tertiary) |
| Catch → Distill | After Apply: surface lead count + CTA to Jobs |
| Catch → Distill preview | Already shows `proposed_job_leads` — keep; make Apply success copy mention leads |
| Loop strip | No new stage; Job stage fed by mailbox leads first |
| Asks | Untouched (still inline Fit+Tailor per Phase C) |

### Page → backend (Jobs delta)

| Place | Backend |
|-------|---------|
| Jobs (primary) | Read `journal["job_leads"]` for user key; select → `load_job_from_url(source_url)` or promote stored lead dict to `gj_current_job` |
| Jobs (secondary) | Existing URL / paste JSON |
| Jobs (tertiary) | Existing `load_discovered_jobs_from_career_ops()` |
| Catch Distill | Existing `distill_catches(..., include_job_leads=True)`; apply already merges leads |

---

## Jobs source priority (binding)

1. **Mailbox `job_leads`** — primary  
2. **URL / JSON paste** — secondary  
3. **career-ops Discover** — tertiary  

Product copy must not imply Discover is the main path. Empty state starts with Catchbox/distill.

---

## Catch → Jobs handoff

| Moment | Behavior |
|--------|----------|
| Distill **preview** | Show proposed_job_leads (already). |
| Distill **apply** PASS | Persist leads in journal (already). UI: state how many leads landed; **Continue to Jobs** primary when L>0. |
| Optional: **auto-surface** | After Apply with L>0, may `st.switch_page` to Jobs **or** sticky next-card “Review L mailbox leads” on Catch/Today. Prefer explicit CTA over silent navigation if either is unclear — pick one and make it operate-or-FAIL. |
| Optional: **Poll & distill** | Single Catchbox control that polls then opens Distill preview is nice-to-have, not required for Phase D DoD. Do not block on it. |

Do **not** invent a second “Leads” nav item.

---

## Data shape (existing — do not redesign)

Journal key `job_leads`: list of dicts roughly:

- `source_url` (dedupe key)  
- `title`, `company`, `description` (may be partial)  
- `source` (`catchbox` / `catchbox_dspy` / …)  
- `caught_ts`, `from_catch_subject`  
- `load_status` (`success` / `fetch_failed` / `dspy_extracted` / `scraped_from_page` / …)  
- optional `fetch_error`

Preview report key: `proposed_job_leads` (same shape before apply).

---

## CLI / Advanced

Document/parity: list journal job_leads; load lead by index/URL into the same current-job notion tests already use. Advanced expander on Jobs cites the commands. First-class, not primary chrome.
