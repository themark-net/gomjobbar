# Post–Phase I handoff — Asks miss-path regression — DevBot

**Design PASS (DoD):** 2026-09-19 PT  
**Slice:** Post–Phase I — Asks miss-path regression (thin) — **not** a Phase letter  
**Implement against:** design docs `43`–`45` + Phase E `18`–`22` (behavior already specified) + `current/` @ tip **≥ `a5a9621851c9d9764f1831385e2d181082300f67`** (Phase I SHIP; also ≥ Phase I design base `ba5dd5c` from `42`)  
**Do not** ship scrapers, JobSpy, fuzzy Expansion, auto-submit, a second nav world, or invent “Phase J.”  
**Do not** rewrite Phase I `38`–`42`. Prefer Grok Build on the local build host.

Cite in PR/commit notes: `43`–`45` under `jobbar-master/design/` (and Phase E `18`–`22` as the UX contract).

---

## Product framing

- **Pipeline is the product.** This slice **locks** the Asks miss-path so it cannot regress after Phase I.  
- **Miss CTAs** (Phase E): Pick sticky | Create once (+categorize) | Continue with warn — **one primary CTA**.  
- **Durable ask↔sticky map** by **state/id** across re-identify when filed/drafted — **not** fuzzy text match.  
- **UI** default; **CLI** first-class parity.  
- **One-path** Catch→Jobs unchanged.  
- Scrapers / JobSpy / fuzzy **FROZEN**.

---

## DoD (must all PASS)

### Regression suite (primary deliverable)

1. **Miss after identify** — given job + identify producing a templated ask that does **not** exact-fp-match seeded stickies → `map_status=miss` (honest; no auto fuzzy fill).  
2. **Pick sticky binds by id** — `asks fill --sticky-id` (or UI Pick) sets `mapped_fact_refs=["sticky:{id}"]`, status drafted, map=reuse.  
3. **Create-once with exact ask prompt** — `asks create … --ask-id` with prompt text matching the identified ask → sticky + filed/reuse; **re-identify** → map=reuse (no duplicate sticky for same fp).  
4. **Re-identify preserve filed** — ask `status=filed` + valid `sticky:{id}` → after `asks identify` / UI Re-scan: refs intact, map stays reuse (not miss flash).  
5. **Re-identify preserve drafted** — same for `status=drafted` + sticky id.  
6. **Open ask without sticky still miss** — honest miss when no sticky ref and no exact fp.  
7. **CLI parity** — same preserve/miss rules on CLI path; Advanced expander may note “miss → Pick or Create-once.”  
8. **No sacred mutation / never submit** — Decisions 0005 / 0006.

### Minimal UI copy (only if drifted)

9. **Miss row CTAs** — if Fit/Tailor miss rows lost Phase E primary CTA selection (stickies>0 → Pick primary; else Create-once primary), restore copy/buttons per `20-PHASE-E-WIREFRAMES.md`. **No** new chrome, no second nav.  
10. **Continue-with-warn** — Fit gate still explicit when open misses remain.

### Explicitly out of this PR

11. Fuzzy Expansion; JobSpy/scrapers; full sim-dogfood pack landing as *this* issue; offline tailor stub; why-us identify surfacing; phone/Capture changes.

### Tests / CI

12. Add focused pytest (or existing asks tests) covering items 1–6 above — preferably using disposable journal / sim fixtures if present; else minimal inline fixtures.  
13. `./scripts/ci-local.sh` green before push; no owner ops dump in PR.  
14. Respect [44-POST-I-ASKS-MISS-NON-GOALS.md](44-POST-I-ASKS-MISS-NON-GOALS.md).

---

## Suggested build order

1. Unit/integration: re-identify preserve filed/drafted sticky refs (fail if Phase I tip regresses).  
2. Miss + Pick sticky-id + Create-once exact-fp reuse tests (sim-dogfood cliffs).  
3. Spot-check Fit/Tailor miss CTAs; minimal copy fix only if broken.  
4. CLI parity assert + `./scripts/ci-local.sh`.

---

## Dogfood exit tests (Tester / founder)

With tip ≥ `a5a9621` and disposable journal (sim seed OK if available):

1. Identify → at least one **Store: MISS**.  
2. Pick sticky **or** Create-once (exact prompt) → reuse chip.  
3. Re-identify → **still reuse** (not miss).  
4. CI regression suite green.  
5. Confirm scrapers/fuzzy untouched; no Phase J branding in product copy.

---

## Success check

DevBot PR = **regression (+ minimal miss copy if needed)** citing `43`–`45` and Phase E. Miss-path cannot regress after Phase I. Thin — not a mega phase.
