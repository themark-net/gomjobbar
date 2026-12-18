# ATS keyword gap — DevBot handoff

**Design verdict:** FAIL PR #1 Streamlit as product UI. Engine (`gomjobbar/ats.py`, `ats-audit` CLI, `ats_audit` on score/tailor) can stay. MERGE-CLEAR of operator chrome waits on this pack, not on the current `streamlit_app.py` layout.

**Cite tip:** `0696966` on `feat/t-0026-ats-gap-report`
**Pack:** `docs/design/` 46–50

## Why FAIL (tip `streamlit_app.py`)

- Sidebar asks User Key and warns to type `default` (we already know the operator).
- ATS is another stage button on a 1→7 pipeline, not lists on the current job.
- Present/missing render as comma strings, not rows with a lever.
- Header "Poll Inbox" button does not run poll.
- Captions and JSON expanders are debug/status dump, not operator copy.

## Must prove

1. Current job shows Overall and ATS together. ATS does not replace overall.
2. Present rows show term + evidence. Missing rows show term + Copy.
3. Copy copies or shows FAIL on that row. It does not insert the term into the resume.
4. No user-key, URL, or journal prompt when the job is already loaded.
5. No lexicon terms → "no terms found", not a green 0.
6. No scraper controls on this view.

UI: Design-in-loop. Pack in docs/design/ before product UI. Never ask what we know. Levers stay contextual to the current view. Lab bolts OK; product/dogfood UI needs Design pass. UI is the app.

Tests: prefer E2E/integration/operate-or-FAIL (Trophy). No tautological or implementation-detail unit sprawl. Unit tests only for shaky behavior; must be able to fail with the bug present (sociable where possible). For each risk: how could this fail + how do we recover.

Risk: missing term copied into the resume by the UI. Recover: Copy only; tailor text unchanged. Risk: audit throws and the page stays on the last score. Recover: FAIL in this view and keep the prior lists labeled stale or clear them.
