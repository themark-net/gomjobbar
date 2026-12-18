# Explicit non-goals (Phase A / B)

Do **not** design or implement:

1. **Auto-apply / auto-submit** — Decision 0006. No control that submits applications.  
2. **Mutating career-ops sacred user layer** — cv.md, profile, etc. are read-only.  
3. **Rebuilding career-ops PDF generator or Go tracker UI** — handoff only (TSV / seeds / paths).  
4. **Niche scrapers / JobSpy / ATS-gap expansion** — frozen until the process loop is daily-usable.  
5. **Resurrecting retired full-stack TS / Flutter career-system** as primary path.  
6. **Treating long agent chats as the product.**  
7. **UI-only religion** — do not demote, hide, or remove CLI; CLI stays first-class for power users, automation, and tests.  
8. **CLI-only religion** — do not force CLI-first or leave Streamlit as an undesigned button wall.

If a control cannot operate what it offers, show FAIL + next.
