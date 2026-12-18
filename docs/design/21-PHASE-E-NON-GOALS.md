# Explicit non-goals (Phase E)

Do **not** design or implement in Phase E:

1. **Fuzzy / near-paraphrase sticky auto-match expansion** — dogfood #5 and Stress Test parked this. Linkage is **state/id map** (`mapped_fact_refs` + status), not softer Jaccard/alias families. Exact fingerprint reuse for *open* asks may remain as today; do not ship new fuzzy fill as the miss-path “fix.”  
2. **New scrapers / JobSpy / ATS-gap / niche boards** — still frozen (DIRECTION-PM / T-0024–T-0026). Do not invent asks via scraping.  
3. **New primary sidebar or nav place for Asks** — Phase C lock: INLINE on Fit+Tailor only.  
4. **Career-ops PDF / Go tracker / submit UI clone** — handoff stays local TSV/seeds/paths; sacred user layer read-only (Decision 0005).  
5. **Auto-submit / auto-apply** — Decision 0006. Filing or picking a sticky is not submitting.  
6. **Redesigning Phase B/C/D shell chrome** — miss-path + linkage only; mailbox leads stay primary on Jobs.  
7. **Demoting or deleting CLI** — miss path must have CLI parity (Decision 0013).  
8. **Session-only answers** — Pick/Create must durable-write; `qa_answers` alone is not the store.  
9. **Treating long agent chats as the product UX.**  
10. **Resurrecting retired full-stack TS / Flutter career-system** as primary path.

If a control cannot operate what it offers (Pick, Create, Identify, File), show **FAIL + next**.
