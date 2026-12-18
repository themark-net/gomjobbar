# Phase C handoff — DevBot

**Design PASS (DoD):** 2026-09-16  
**Implement against:** this folder (Phase C docs) + existing backend in `current/`  
**Do not** redesign Phase B shell; **do not** invent scrapers/auto-submit.

Cite in PR/commit notes: `07`–`11` under `jobbar-master/design/`.

## Product framing

- **Pipeline is the product.** Asks ride Fit → Tailor → Handoff.  
- **North star:** growing career-data store including **sticky application-prompt answers**.  
- **UI** default walk; **CLI** first-class Asks parity (Advanced expander + commands/tests).  
- Product copy only — operate-or-FAIL; no consultant lectures in UI strings.

## DoD (must all PASS)

1. **Inline Asks on Fit** — gap-driven panel per [09-PHASE-C-WIREFRAMES.md](09-PHASE-C-WIREFRAMES.md); no new primary nav place ([08-PHASE-C-IA-AND-STORE.md](08-PHASE-C-IA-AND-STORE.md)).  
2. **Inline Asks on Tailor** — form/behavioral/QA beside artifact tabs; drafts editable.  
3. **Fill-from-store or create-once** — reuse chip when mapped; create-once + categorize when miss; schema may grow.  
4. **Durable sticky write** — File sticky persists to journal/store (not session-only; not only `TailoredApplication.qa_answers`). Round-trip survives restart.  
5. **Fit gate** — Approve/continue respects open asks (`gj_fit_approved` remains meaningful: faced or explicit warn).  
6. **HITL preserved** — Fit approve, Tailor approve; **Handoff never submits**; no control that posts to employers.  
7. **Sacred career-ops RO** — no writes to sacred user layer; handoff = consumable TSV/seeds/paths only.  
8. **States explicit** — empty / loading / error / needs-judgment on Asks surfaces ([07](07-PHASE-C-ASKS-JOURNEY.md), [08](08-PHASE-C-IA-AND-STORE.md)).  
9. **Operate-or-FAIL** — Identify / Create / File controls either work or show FAIL + next.  
10. **CLI parity** — document/implement identify·fill·create·file·list (or equivalent flags); Advanced expander; **parity tests green**.  
11. **Respect non-goals** — [10-PHASE-C-NON-GOALS.md](10-PHASE-C-NON-GOALS.md) + Phase A [05-NON-GOALS.md](05-NON-GOALS.md).  
12. **Tests** — unit/integration: durable file + reload; reuse map; Fit gate; no sacred mutation; handoff non-submit.

## Suggested build order

1. Store entities / journal keys for StickyAnswer + Category (+ Ask records as needed)  
2. Map ask→fact + identify-from-gaps (thin over existing score gaps)  
3. Fit Asks panel + gate  
4. Tailor Asks panel + File sticky  
5. Create-once dialog  
6. CLI + Advanced expander  
7. Tests + copy pass (product voice)

## Out of Phase C

New sidebar Asks place; career-ops PDF/tracker clone; JobSpy/ATS-gap/scrapers; auto-submit; deleting CLI; full Journal Asks library chrome (optional later).

## Success check (founder)

Mid Fit/Tailor: see asks for this job → fill from store or create-once with category → sticky reused → store grows → Handoff still local consumables → CLI path noted.
