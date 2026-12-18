# Phase D handoff — DevBot

**Design PASS (DoD):** 2026-09-16  
**Implement against:** this folder (Phase D docs `12`–`17`) + backend already in `current/` @ `989d3e0`  
**Do not** redesign Phase B/C shell; **do not** invent scrapers/auto-submit; **do not** “fix IMAP.”

Cite in PR/commit notes: `12`–`16` (and ADR draft `17`) under `jobbar-master/design/`.

---

## Product framing

- **Pipeline is the product.** Natural loop: Poll → Distill → Jobs(leads) → Fit → Tailor → Handoff.  
- **Mailbox `job_leads` = first-class Jobs source** (priority over URL and Discover).  
- **UI** default walk; **CLI** first-class list/load parity.  
- Product copy only — **operate-or-FAIL**; empty / loading / error / needs-judgment explicit.

---

## DoD (must all PASS)

1. **List `job_leads` on Jobs** — read journal `job_leads` for the active user key; show selectable list as **primary** Jobs content ([14](14-PHASE-D-WIREFRAMES.md), [13](13-PHASE-D-IA-AND-SOURCES.md)).  
2. **Load lead → current job** — **Use this lead** sets `gj_current_job` (fetch URL when possible; on `fetch_failed` / thin payload, still operable with FAIL/next or stored fields — never dead-end).  
3. **Source priority** — mailbox leads primary; URL secondary; career-ops Discover tertiary (Discover not removed).  
4. **Empty states** — Jobs empty points to Catch distill; Catch empty/after-poll/after-distill per [12](12-PHASE-D-MAILBOX-JOBS-JOURNEY.md). After Apply with leads>0: PASS copy + **Continue to Jobs**.  
5. **Operate-or-FAIL** — Poll / Preview / Apply / Use-this-lead / Load URL / Discover either work or FAIL + next.  
6. **Preserve Fit / Tailor Asks** — Phase C inline Asks and sticky store behavior unchanged.  
7. **Sacred career-ops RO** — no sacred mutation; Discover remains read of pipeline.md only.  
8. **Never submit** — Handoff unchanged; no auto-submit control.  
9. **HITL** — distill Apply stays confirm-gated; no silent journal mutation from Jobs list alone.  
10. **CLI parity** — list leads + load-from-lead (or equivalent); Advanced expander; tests green.  
11. **Respect non-goals** — [15-PHASE-D-NON-GOALS.md](15-PHASE-D-NON-GOALS.md).  
12. **Tests** — journal with `job_leads` appears in Jobs list helper/UI path; load lead sets current job; empty journal → empty state; no sacred writes; handoff still non-submit; Asks smoke still green.

---

## Suggested build order

1. Journal read helper for `job_leads` (thin)  
2. Jobs UI: mailbox list + Use this lead (reorder vs Discover)  
3. Catch Apply success + Continue to Jobs when leads applied  
4. Empty/loading/error copy pass  
5. CLI list/load + Advanced  
6. Tests  

---

## Out of Phase D

New sidebar place; shell redesign; scraper expansion; auto-submit; IMAP rewrites; demoting CLI; Asks changes.

---

## Success check (founder)

Job-forward email in Catchbox → Poll → Distill Apply → appear as selectable Jobs row → Use this lead → Fit without Discover or manual URL as the only path.
