# Phase E handoff — DevBot

**Design PASS (DoD):** 2026-09-18 PT  
**Implement against:** this folder (Phase E docs `18`–`22`) + backend in `current/` @ tip **`fb58857`** (dogfood #5)  
**Do not** redesign Phase B/C/D shell; **do not** ship fuzzy sticky expansion; **do not** invent scrapers/auto-submit.

Cite in PR/commit notes: `18`–`22` under `jobbar-master/design/`.

---

## Product framing

- **Pipeline is the product.** Asks miss-path rides Fit → Tailor → Handoff.  
- **Miss CTAs:** Pick sticky | Create once (+categorize) | Continue with warn — **one primary CTA**.  
- **Durable ask↔sticky map** by **state/id** across re-identify when filed/drafted — **not** fuzzy text match.  
- **UI** default walk; **CLI** first-class Asks parity.  
- Product copy only — **operate-or-FAIL**; empty / loading / error / needs-judgment explicit.  
- Preserve Phase C inline Asks; preserve Phase D mailbox leads primary.

---

## DoD (must all PASS)

### Miss-path UI (Fit + Tailor)

1. **Miss row CTAs** — when `map_status=miss` (or equivalent Store: MISS):  
   - If stickies exist → primary **Pick sticky**; secondary Create once… / Dismiss.  
   - If stickies empty → primary **Create once…**; secondary Dismiss.  
   - Exactly **one** primary button style per row ([20](20-PHASE-E-WIREFRAMES.md)).  
2. **Pick sticky** — UI lists stickies by **id** + preview + category; on confirm calls the same path as `asks fill --sticky-id` (binds `mapped_fact_refs`, status drafted, map=reuse). No fuzzy auto-pick.  
3. **Create once (+categorize)** — existing dialog wired; durable journal write; ask linked by sticky id; schema may grow.  
4. **Continue with warn** — Fit approve strip: when open misses/asks remain, primary warn CTA **Continue with open asks** (explicit); clean Approve when `FitGate.can_approve_clean`. Never silent skip; never auto-submit.  
5. **States** — empty / loading / error / needs-judgment on miss surfaces per [18](18-PHASE-E-ASKS-MISS-JOURNEY.md), [20](20-PHASE-E-WIREFRAMES.md).  
6. **Empty no job/lead** — Asks panel copy routes **Go to Jobs** (primary) and **Go to Catch** (secondary: Poll→Distill→leads). Do not Identify without job scope.

### Linkage (re-identify preserve)

7. **Preserve filed/drafted map** — on `asks.identify` / UI Re-scan: if ask `status ∈ {filed, drafted}` and `mapped_fact_refs` has `sticky:{id}` and sticky exists → **do not clear** refs / do not force map=miss; keep map=reuse + refresh note from sticky. See [19](19-PHASE-E-IA-AND-LINKAGE.md).  
8. **Not fuzzy** — do not add alias-family / soft Jaccard expansion as the fix for miss or re-identify. Id/state map only for preserve. Open asks may keep today’s exact-fp (+ existing near→conflict/reuse) behavior.  
9. **Visual continuity** — after re-identify, filed/drafted rows still show reuse chip / Filed caption (not a MISS flash).

### Offline tailor stub

10. **Non-empty `tailored_resume.md`** — when LLM/Grok/Ollama unavailable (or smoke/offline path), tailor/handoff write path must emit a **non-empty** `targeted_resume_md` / `tailored_resume.md` built from journal **experiences** (title/company/dates/achievements/description). Heuristic stub OK; empty file is FAIL. Does not claim LLM quality; product copy may caption “offline stub.”

### Locks / parity / tests

11. **HITL / never submit** — Decision 0006; Handoff unchanged; no employer POST.  
12. **Sacred career-ops RO** — Decision 0005; no sacred writes.  
13. **Operate-or-FAIL** — Pick / Create / Identify / File / Continue-warn either work or FAIL + next.  
14. **CLI parity** — `asks identify` (preserve rules), `asks fill --sticky-id`, `asks create`, `asks file`, `asks list`; Advanced expander notes miss path; **parity tests green**.  
15. **Respect non-goals** — [21-PHASE-E-NON-GOALS.md](21-PHASE-E-NON-GOALS.md).  
16. **Tests (minimum)**  
    - Miss UI/helpers: Pick binds sticky id; Create-once files + links; one-primary selection logic (stickies>0 vs 0).  
    - Re-identify: filed ask with `sticky:id` survives identify remap (map stays reuse; refs intact).  
    - Re-identify: drafted + sticky id survives.  
    - Open ask without sticky still maps to miss (honest).  
    - Offline tailor: experiences present → `tailored_resume.md` non-empty without LM.  
    - No sacred mutation; handoff non-submit; Phase C/D smoke still green.

---

## Suggested build order

1. `asks.identify` preserve filed/drafted sticky refs (+ unit tests)  
2. Pick sticky UI → `asks_fill(..., sticky_id=)` on Fit + Tailor miss rows  
3. Primary CTA selection (stickies empty vs not); Continue-with-warn copy on Fit gate  
4. Empty no-job routing CTAs  
5. Offline tailor stub from experiences → non-empty resume MD  
6. CLI docs / Advanced expander touch-up  
7. Copy pass (product voice) + full test run (`./scripts/ci-local.sh`)

---

## Out of Phase E

Fuzzy sticky Expansion; scrapers/JobSpy/ATS-gap; new Asks sidebar; career-ops PDF clone; shell redesign; demoting CLI; auto-submit.

---

## Success check (founder)

1. Seed sim dogfood (`fb58857` pack) → Fit Identify → gap ask Store: MISS.  
2. **Pick sticky** (or Create once) → chip shows; File if needed.  
3. **Re-identify** → filed/drafted row still linked (not MISS).  
4. Optional Continue-with-warn is explicit.  
5. Offline tailor → open `tailored_resume.md` → non-empty experience stub.  
6. CLI: `asks fill --sticky-id` + re-`identify` same preserve.
