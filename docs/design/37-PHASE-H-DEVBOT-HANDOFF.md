# Phase H handoff — DevBot

**Design PASS (DoD):** 2026-09-18 PT  
**Issue:** https://github.com/themark-net/gomjobbar/issues/11  
**Implement against:** this folder (Phase H docs `33`–`37`) + backend in `current/` @ tip **≥ `547be91`** (Phase G SHIP — Decision 0019)  
**Do not** ship scrapers, fuzzy Expansion, auto-submit, or a standalone ATS atlas product.  
**Do not** delete Capture/Home, closed loop, or Phase C–F Asks/Jobs mailbox/near→Pick.  
**Do not** replace Handoff consumables — **extend** them with fill packs.

Cite in PR/commit notes: `33`–`37` under `jobbar-master/design/`. Prefer Grok Build on the local build host.

---

## Product framing

- **Pipeline is the product.** Fill packs assemble on Fit → Tailor → **Handoff**.  
- **Platform-aware answer packs** from sticky store + Capture evidence + tailor package.  
- **ATS schemas = pack modules**; atlas **emerges** — no atlas phase.  
- **HITL / never submit** — Decision 0006. Write pack files ≠ submit.  
- **Sacred career-ops RO** — Decision 0005.  
- **UI** default; **CLI** first-class (Decision 0013).  
- **Operate-or-FAIL** — Assemble / module pick / slot bind / Write either work or FAIL + next.  
- Product copy only.

---

## DoD (must all PASS)

### Pack assemble + modules

1. **FillPack model** — durable pack for `(user, job)` with `platform`, `module_ids`, `slots`, `status` (draft|reviewed|written|failed). Persistence on journal/store (Decision 0002 spirit — thin, round-trip safe).  
2. **PackModule starter set** — at least: `core_contact`, `work_auth` (or sticky-category driven), `ats_generic_form` (slots from identified asks), plus optional thin `ats_greenhouse_basics` **or** document deferral with generic covering H0. Modules versioned; packs pin version used.  
3. **Platform suggest + confirm** — optional URL/host hint; operator can change platform; changing platform may refresh default modules (confirm if slots would reset).  
4. **Assemble from store** — slots fill: exact sticky → reuse; journal fact path OK; Capture evidence as provenance when linked; tailor package fields usable for narrative slots. Exact miss + near → candidates only (Phase F). Miss → empty + Pick/Create CTAs.  
5. **No fuzzy auto** — near never writes slot value without Pick/Create.  
6. **Module picker** — add/remove modules; `ats_generic_form` pulls open/filed asks for this job into slots.  
7. **Schema growth** — adding a module or create-once sticky category does not require a separate atlas release.

### HITL + Handoff extension

8. **HITL submit gate** — Handoff (and any pack UI) shows explicit never-submit copy; **no** Submit/Apply-to-employer control.  
9. **Extend write_consumables** — writing pack emits `fill_pack.json` (+ optional `fill_pack.md`) **alongside** existing `tracker_addition.tsv`, `report_seed.md`, `tailored_resume.md`. Do not remove the three.  
10. **Sacred RO** — refuse writes into career-ops sacred user layer; PermissionError + FAIL copy (existing pattern).  
11. **Reviewed gate** — Write pack may require reviewed **or** explicit Continue-warn for open required slots (Phase E pattern). Do not silently write empty required slots as success without warn.

### Preserve G + C–F

12. **Capture/Home** — unchanged as intake home; packs do not become a second drop zone.  
13. **Asks** — Fit+Tailor inline; near→Pick; miss CTAs; durable sticky:{id}.  
14. **Jobs** — mailbox leads remain primary.  
15. **Closed loop** — Poll→Distill→Jobs→Fit→Tailor→Handoff intact.

### Locks / parity / tests

16. **HITL / never submit** — Decision 0006.  
17. **Sacred career-ops RO** — Decision 0005.  
18. **CLI parity** — `packs assemble|list|show|write` (names flexible) with same semantics; Advanced expander; parity tests green.  
19. **Respect non-goals** — [36-PHASE-H-NON-GOALS.md](36-PHASE-H-NON-GOALS.md).  
20. **Tests (minimum)**  
    - Assemble with filed sticky → slot source=sticky + value present.  
    - Assemble with near-only sticky → slot empty, candidates non-empty; after Pick → filled.  
    - Assemble with no stickies → miss CTAs / empty required honesty.  
    - Module add `ats_generic_form` includes identified asks as slots.  
    - Write consumables → pack JSON path exists **and** tracker TSV / resume still written.  
    - No code path submits to employer (grep/guard test or architectural assert).  
    - Sacred path write attempt → FAIL / PermissionError.  
    - Capture land + Asks near→Pick + mailbox Jobs regressions still pass.  
    - CLI assemble/list/write parity.  
    - `./scripts/ci-local.sh` green before push; no orphan GHA red; no owner ops dump in PR.

---

## Suggested build order

1. Pack + Module models + journal persistence + assemble from asks/stickies  
2. Handoff UI: platform/modules + slot list + Pick/Create wiring to existing asks helpers  
3. Extend `write_consumables` / handoff write with pack files + HITL gate copy  
4. CLI packs.* + Advanced expander  
5. Regression suite (G capture, C–F asks, D leads) + full `./scripts/ci-local.sh`

---

## Out of Phase H

Standalone atlas product; scrapers/JobSpy/ATS-gap/live form harvest; fuzzy Expansion; auto-submit; new Packs nav home; demoting CLI; deleting Capture or Asks; replacing handoff TSV/seed/MD; new shell.

---

## Success check (founder / Tester)

1. Tip ≥ `547be91` with Capture + Asks dogfood stickies present.  
2. Open Handoff after Tailor approve — Fill pack section visible.  
3. Assemble → slots from store; near requires Pick; Write → pack JSON + existing consumables.  
4. Confirm no submit control; sacred untouched.  
5. CLI assemble/show/write round-trip.  
6. Design `33`–`37` cited; GHA green; no owner ops dump.
