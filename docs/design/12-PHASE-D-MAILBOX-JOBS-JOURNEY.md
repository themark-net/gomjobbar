# Phase D — Operator journey: mailbox → Jobs

**Goal:** Restore the natural walk **Poll → Distill → Jobs(leads) → Fit → Tailor → Handoff**.  
**Root cause:** `distill_catches` already extracts job URLs into `proposed_job_leads` / journal `job_leads`; Phase B Jobs UI never lists them — only career-ops Discover + URL. Regression/gap, not missing IMAP.

**Tip researched:** `989d3e0` · `gomjobbar/ui/app.py` `page_jobs` · `Intelligence.distill_catches` (`include_job_leads=True`, apply merges into `journal["job_leads"]`).

---

## Happy path (UI default)

| Step | Place | Operator sees | Control | PASS | FAIL |
|------|-------|---------------|---------|------|------|
| 1 | Catch → Catchbox | Catchbox READY | **Poll inbox** | “N new · D dupes”; raw_catches grow | FAIL panel + next (edit IMAP / Test). Prior journal unchanged. |
| 2 | Catch → Distill | Preview gate | **Preview distill** | “P experiences · L job leads”; leads listed with title → URL | Partial FAIL lists errors; preview still usable |
| 3 | Catch → Distill | Review gate | Confirm + **Apply distill** | “PASS · experiences added”; **job leads applied to journal**; next CTA toward Jobs | FAIL if not confirmed / backend did not apply |
| 4 | Jobs | Mailbox leads **primary** | Select lead + **Use this lead** | Current job set (load URL or keep lead payload); Fit unlocked when job has title+description enough to score | FAIL on load with next (retry / paste JSON); lead stays in list |
| 5 | Fit → … | Unchanged Phase B/C | existing | Asks inline preserved | — |

CLI remains first-class for the same stages (Advanced expander + parity commands/tests).

---

## Empty / loading / error / needs-judgment

### Catch — Catchbox tab

| State | Copy / behavior |
|-------|-----------------|
| **Empty** (no catches) | “No catches ingested yet. Poll inbox, or import a file.” Primary: **Poll inbox**. |
| **Loading** | Spinner “Polling inbox…” |
| **Error** | FAIL · reason · next (Test / fix `.env` IMAP_*). |
| **After poll, 0 new** | “Last poll: 0 new · N dupes.” Not an error. Offer Distill if raw_catches already exist. |

### Catch — Distill tab

| State | Copy / behavior |
|-------|-----------------|
| **Empty preview** | “No distill preview yet. Preview first — Apply mutates the journal.” |
| **Preview with leads=0, exps>0** | Show experiences; caption: “No job URLs found in these catches.” Still allow Apply for experiences. |
| **Preview with leads>0** | List leads (title → URL, load_status chip). Caption: “After Apply, these appear under Jobs → Mailbox leads.” |
| **Loading** | “Distilling (preview, not applied)…” / “Applying distill…” |
| **Error / partial** | FAIL panel for distill errors; do not claim Apply succeeded. |
| **After Apply** | PASS experiences; if leads applied: “**L mailbox leads ready on Jobs.**” Primary CTA: **Continue to Jobs** (or optional **Open mailbox leads**). |

### Jobs

| State | Copy / behavior |
|-------|-----------------|
| **Empty (no leads, no current, no discover)** | “No mailbox leads yet. Poll Catchbox and Apply distill — or load a URL / Discover from career-ops.” CTAs: **Go to Catch**, secondary URL / Discover. |
| **Leads present** | Primary list: Mailbox leads. Secondary: URL. Tertiary: Discover. |
| **Lead fetch thin / failed** | needs-judgment: show lead with `load_status=fetch_failed`; **Use this lead** may still set current from stored title/URL; Fit may need paste JSON — explicit, not silent. |
| **Loading** | “Loading job details…” on Use-this-lead / Load URL / Refresh pipeline. |
| **Error** | FAIL · Job URL / Discover · next (retry, paste JSON, pick another lead). |

### Fit / Tailor / Handoff

Unchanged. No Phase D chrome. Asks stay inline. Handoff never submits.

---

## Natural loop strip reading

After distill apply with leads: Today/loop should treat **Job** stage as actionable via mailbox leads (not “stuck until Discover”). Exact loop-strip copy may stay “pick a job” — Jobs empty state and Catch after-Apply CTA do the teaching.

---

## Success check (founder)

1. Forward a job-alert email into Catchbox.  
2. Poll → Preview distill (see lead) → Apply.  
3. Open Jobs — lead is selectable without Discover or typing the URL.  
4. Use this lead → Fit → Tailor → Handoff as today.
