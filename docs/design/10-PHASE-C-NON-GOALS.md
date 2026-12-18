# Explicit non-goals (Phase C)

Do **not** design or implement in Phase C:

1. **New primary sidebar place for Asks** — C0 is INLINE on Fit + Tailor only. Library under Journal is optional later, not required chrome.  
2. **Redesigning the closed-loop shell** — Today/Setup/Journal/Catch/Jobs/Fit/Tailor/Handoff stay; extend Fit + Tailor.  
3. **Auto-apply / auto-submit** — Decision 0006. Filing a sticky is not submitting to an employer.  
4. **Mutating career-ops sacred user layer** — cv.md, profile, etc. remain read-only. Sticky store lives in Jobbar journal/store.  
5. **Rebuilding career-ops PDF generator or Go tracker UI** — handoff stays TSV / seeds / paths.  
6. **Niche scrapers / JobSpy / ATS-gap expansion** — still parked; do not invent asks via new scrapers.  
7. **Session-only “sticky”** — writing answers only into `TailoredApplication.qa_answers` without durable journal/store file is a FAIL vs north star.  
8. **Dead-end static MD forever** — tailor export alone is not the Asks product; store must grow.  
9. **Standalone journal polish product** — maintenance rides the application path; no separate chore app in C0.  
10. **UI-only or CLI-only religion** — CLI Asks path stays first-class; UI is default walk.  
11. **Treating long agent chats as the product.**  
12. **Resurrecting retired full-stack TS / Flutter career-system** as primary path.

If a control cannot operate what it offers (identify, file, create), show **FAIL + next**.
