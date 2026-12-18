# ADR draft — Mailbox / `job_leads` as first-class Jobs source

- **Status:** Accepted draft (for DevBot / docs landing)  
- **Date:** 2026-09-16  
- **Deciders:** Design Bot (draft) → PM/CEO (accept into `docs/DECISIONS.md` / adr index when implementing)  
- **Tip context:** `989d3e0` — distill already writes `journal["job_leads"]`; Jobs UI omitted them.

## Context

Operators forward job alerts into Catchbox. `distill_catches(..., include_job_leads=True)` extracts URLs into `proposed_job_leads` and, on Apply, merges into `journal["job_leads"]`. Phase B Jobs UI only exposed career-ops Discover + manual URL, breaking the natural Poll → Distill → Jobs walk.

## Decision

**Mailbox / journal `job_leads` are a first-class Jobs source**, with priority:

1. Mailbox `job_leads` (primary)  
2. URL / JSON paste (secondary)  
3. career-ops Discover (tertiary)

Jobs UI must list and load mailbox leads. Catch distill Apply must hand off clearly to Jobs when leads landed. No new sidebar place; no shell redesign; HITL and career-ops sacred RO unchanged; never auto-submit.

## Consequences

- DevBot Phase D implements list/load + empty states + CLI parity per design `12`–`16`.  
- Discover remains available but is not the default story.  
- Thin/failed lead fetches are explicit (needs-judgment / FAIL+next), not silent drops.  
- Supersedes any implicit UX that treated Discover-or-URL as the only intake.

## Non-goals (see also design 15)

Scrapers/JobSpy/ATS-gap expansion; auto-submit; IMAP “fixes” as the Phase D narrative; new Leads nav item.
