# Gom-Jobbar — Design (pipeline is the product)

**Status:** Phase A–I + Post–I Asks regression; **ATS-GAP 46–50** (engine OK / Streamlit chrome FAIL); **51 Home/browser/fit amend** AUTHORIZES PR #34 / Decision 0022–0023 chrome for re-gate — **Not Feature GO**  
**Owner:** Design Bot  
**Date:** 2026-10-06 PT  
**Canonical code:** `themark-net/gomjobbar` · PR #34 tip cited `c337521` (docs tip after this amend lands)  
**Brief:** `../DIRECTION-PM.md` + Decisions **0022** / **0023** + amend `51`  
**Surfaces:** Operator UI = **Home + Admin** (Decision 0022). Streamlit = host. Phone = capture modality (Phase I). Browser companion = field memory (0023). Scrapers / JobSpy / fuzzy **FROZEN**. Full shell redesign beyond Home+Admin **FROZEN**.
**Git home:** this pack lives in-repo at `docs/design/`. CEO pause / next-harness queue: [`docs/PENDING-HANDOFF.md`](../PENDING-HANDOFF.md).

## Thesis (binding)

**Core product = the pipeline / process:**

`Capture(land) → Process → Distill/Apply → Jobs(leads) → Fit → Tailor → Handoff` (+ Fill packs)

## Post–Phase I one-liner (this slice)

**Asks miss-path regression (thin):** lock identify → Store:MISS → Pick sticky / Create-once → re-identify preserves `sticky:{id}` map so Phase I capture work does **not** regress Phase E miss-path. **Not** a Phase letter. **Not** fuzzy Expansion. **Not** sim-dogfood pack-green-on-main as the product slice.

### CRITICAL BOUNDARY

| Keep (C–I) | This slice | Still PARK / frozen |
|------------|------------|---------------------|
| Phase E miss CTAs + durable sticky:{id} map (`18`–`22`) | **Regression tests + minimal UI copy** so miss-path cannot regress | Scrapers / JobSpy / ATS-gap |
| Phase F near→Pick (not silent fuzzy) | Fingerprint/sticky cliffs from sim-dogfood as **exit tests** | Fuzzy Expansion PARK |
| One-path Catch→Jobs; Streamlit lab shell; phone capture-thin | Cite Phase E; do not redesign shell | Auto-submit; inventing Phase J |
| Phase I land → same G store | No new nav / no second Jobs home | Second Asks sidebar |

### Dogfood cliffs this locks (sim-dogfood REPORT)

| Cliff | Design answer |
|-------|----------------|
| Auto fill FAIL — identify templates ≠ sticky fingerprints | Miss is honest; primary CTA = Pick sticky (by id) or Create-once with **exact** ask prompt |
| Re-identify resets map=miss after fill-via-sticky-id | Preserve filed/drafted `mapped_fact_refs` across identify (Phase E lock) |
| Create-once only sticks on fingerprint equality | Create sets fp from *this* ask’s prompt; regression asserts reuse on re-identify |
| why-us sticky never identify-hit | Out of this thin slice (optional later identify surfacing) |

## Artifacts

### Phase A (closed loop shell)

| File | Contents |
|------|----------|
| [01-JOURNEY-MAP.md](01-JOURNEY-MAP.md) | Process journey (UI default + CLI power path) |
| [02-INFORMATION-ARCHITECTURE.md](02-INFORMATION-ARCHITECTURE.md) | Primary screens + navigation |
| [03-WIREFRAMES.md](03-WIREFRAMES.md) | Screen wireframes (Streamlit-mappable) |
| [04-VISUAL-SYSTEM.md](04-VISUAL-SYSTEM.md) | Typography, density, hierarchy |
| [05-NON-GOALS.md](05-NON-GOALS.md) | Explicit out of scope |
| [06-DEVBOT-HANDOFF.md](06-DEVBOT-HANDOFF.md) | Phase B implementer DoD |

### Phase C (Asks / sticky store)

| File | Contents |
|------|----------|
| [07-PHASE-C-ASKS-JOURNEY.md](07-PHASE-C-ASKS-JOURNEY.md) | Asks on Fit→Tailor |
| [08-PHASE-C-IA-AND-STORE.md](08-PHASE-C-IA-AND-STORE.md) | IA delta + durable store |
| [09-PHASE-C-WIREFRAMES.md](09-PHASE-C-WIREFRAMES.md) | Inline Asks wireframes |
| [10-PHASE-C-NON-GOALS.md](10-PHASE-C-NON-GOALS.md) | Phase C non-goals |
| [11-PHASE-C-DEVBOT-HANDOFF.md](11-PHASE-C-DEVBOT-HANDOFF.md) | Phase C DevBot DoD |

### Phase D (mailbox → Jobs)

| File | Contents |
|------|----------|
| [12-PHASE-D-MAILBOX-JOBS-JOURNEY.md](12-PHASE-D-MAILBOX-JOBS-JOURNEY.md) | Operator journey Poll→Distill→Jobs(leads)→Fit… |
| [13-PHASE-D-IA-AND-SOURCES.md](13-PHASE-D-IA-AND-SOURCES.md) | IA delta; source priority |
| [14-PHASE-D-WIREFRAMES.md](14-PHASE-D-WIREFRAMES.md) | Mailbox leads primary |
| [15-PHASE-D-NON-GOALS.md](15-PHASE-D-NON-GOALS.md) | Phase D non-goals |
| [16-PHASE-D-DEVBOT-HANDOFF.md](16-PHASE-D-DEVBOT-HANDOFF.md) | Phase D DevBot DoD |
| [17-PHASE-D-ADR-DRAFT-MAILBOX-LEADS.md](17-PHASE-D-ADR-DRAFT-MAILBOX-LEADS.md) | ADR draft: mailbox leads |

### Phase E (Asks miss-path + durable linkage) — **cite for this slice**

| File | Contents |
|------|----------|
| [18-PHASE-E-ASKS-MISS-JOURNEY.md](18-PHASE-E-ASKS-MISS-JOURNEY.md) | Miss-path journey: Pick · Create-once · Continue-warn |
| [19-PHASE-E-IA-AND-LINKAGE.md](19-PHASE-E-IA-AND-LINKAGE.md) | IA delta; ask↔sticky map; re-identify preserve filed/drafted |
| [20-PHASE-E-WIREFRAMES.md](20-PHASE-E-WIREFRAMES.md) | Fit+Tailor miss-path; one primary CTA; states |
| [21-PHASE-E-NON-GOALS.md](21-PHASE-E-NON-GOALS.md) | Phase E non-goals |
| [22-PHASE-E-DEVBOT-HANDOFF.md](22-PHASE-E-DEVBOT-HANDOFF.md) | Phase E DevBot DoD |

### Phase F (map quality + bolted empty/error)

| File | Contents |
|------|----------|
| [23-PHASE-F-MAP-QUALITY-JOURNEY.md](23-PHASE-F-MAP-QUALITY-JOURNEY.md) | Near→Pick journey; boundary vs E |
| [24-PHASE-F-IA-NEAR-PICK.md](24-PHASE-F-IA-NEAR-PICK.md) | IA: near candidates → Pick; bolted FAIL surfaces |
| [25-PHASE-F-WIREFRAMES.md](25-PHASE-F-WIREFRAMES.md) | Near sticky picker; bolted home/store/compute copy |
| [26-PHASE-F-NON-GOALS.md](26-PHASE-F-NON-GOALS.md) | Fuzzy PARK; scrapers; auto-submit |
| [27-PHASE-F-DEVBOT-HANDOFF.md](27-PHASE-F-DEVBOT-HANDOFF.md) | Phase F DevBot DoD |

### Phase G (unified capture)

| File | Contents |
|------|----------|
| [28-PHASE-G-UNIFIED-CAPTURE-JOURNEY.md](28-PHASE-G-UNIFIED-CAPTURE-JOURNEY.md) | Operator journey: one home → one inbox/store → closed loop |
| [29-PHASE-G-IA-HOME-AND-STORE.md](29-PHASE-G-IA-HOME-AND-STORE.md) | IA: Capture/Home; CaptureItem model; how modalities land |
| [30-PHASE-G-WIREFRAMES.md](30-PHASE-G-WIREFRAMES.md) | Drop zone; inbox; compute tier; empty/loading/error/needs-judgment |
| [31-PHASE-G-NON-GOALS.md](31-PHASE-G-NON-GOALS.md) | ATS atlas→H; scrapers; fuzzy; auto-submit; new shell |
| [32-PHASE-G-DEVBOT-HANDOFF.md](32-PHASE-G-DEVBOT-HANDOFF.md) | Tight DevBot DoD + tests + CLI parity |

### Phase H (fill packs)

| File | Contents |
|------|----------|
| [33-PHASE-H-FILL-PACKS-JOURNEY.md](33-PHASE-H-FILL-PACKS-JOURNEY.md) | Operator journey: assemble → review → HITL write |
| [34-PHASE-H-IA-PACKS-AND-MODULES.md](34-PHASE-H-IA-PACKS-AND-MODULES.md) | Pack model; ATS schemas as modules; platform awareness |
| [35-PHASE-H-WIREFRAMES.md](35-PHASE-H-WIREFRAMES.md) | Pack review UI; module picker; HITL gate; empty/error |
| [36-PHASE-H-NON-GOALS.md](36-PHASE-H-NON-GOALS.md) | No atlas phase; scrapers/fuzzy/auto-submit frozen |
| [37-PHASE-H-DEVBOT-HANDOFF.md](37-PHASE-H-DEVBOT-HANDOFF.md) | Tight DevBot DoD + tests + CLI parity |

### Phase I (mobile-first capture) — **preserve; do not rewrite**

| File | Contents |
|------|----------|
| [38-PHASE-I-MOBILE-CAPTURE-JOURNEY.md](38-PHASE-I-MOBILE-CAPTURE-JOURNEY.md) | Happy path phone land → store → Catch→Jobs; FAIL paths; one-path lock |
| [39-PHASE-I-IA-ONE-PATH.md](39-PHASE-I-IA-ONE-PATH.md) | IA: mobile as capture modality; Streamlit = lab shell; no second nav |
| [40-PHASE-I-WIREFRAMES.md](40-PHASE-I-WIREFRAMES.md) | Phone capture screens + Streamlit same inbox; Catch→Jobs unchanged |
| [41-PHASE-I-NON-GOALS.md](41-PHASE-I-NON-GOALS.md) | No second nav; no Flutter resurrection; scrapers/fuzzy/auto-submit frozen |
| [42-PHASE-I-DEVBOT-HANDOFF.md](42-PHASE-I-DEVBOT-HANDOFF.md) | Tight DevBot DoD + tests + CLI/API parity; tip ≥ ba5dd5c |

### Post–Phase I — Asks miss-path regression (thin) — **Design DoD ready**

| File | Contents |
|------|----------|
| [43-POST-I-ASKS-MISS-REGRESSION-JOURNEY.md](43-POST-I-ASKS-MISS-REGRESSION-JOURNEY.md) | Dogfood cliffs → operator after lock; cite Phase E |
| [44-POST-I-ASKS-MISS-NON-GOALS.md](44-POST-I-ASKS-MISS-NON-GOALS.md) | Scrapers/JobSpy/fuzzy frozen; no Phase letter; no second Jobs home |
| [45-POST-I-ASKS-MISS-DEVBOT-HANDOFF.md](45-POST-I-ASKS-MISS-DEVBOT-HANDOFF.md) | Regression DoD + exit tests; tip ≥ Phase I; scrapers frozen |



### ATS-GAP (keyword-gap Feature GO) — packs on disk; chrome MERGE-CLEAR still waits

| File | Contents |
|------|----------|
| [46-ATS-GAP-JOURNEY.md](46-ATS-GAP-JOURNEY.md) | ATS keyword-gap journey |
| [47-ATS-GAP-IA.md](47-ATS-GAP-IA.md) | ATS IA |
| [48-ATS-GAP-WIREFRAMES.md](48-ATS-GAP-WIREFRAMES.md) | ATS wireframes |
| [49-ATS-GAP-NON-GOALS.md](49-ATS-GAP-NON-GOALS.md) | ATS non-goals (Streamlit-as-product FAIL for that slice) |
| [50-ATS-GAP-DEVBOT-HANDOFF.md](50-ATS-GAP-DEVBOT-HANDOFF.md) | ATS DevBot handoff |

### Home / browser / fit amend (PR #34 reconcile) — **AUTHORIZE landed chrome**

| File | Contents |
|------|----------|
| [51-HOME-BROWSER-FIT-AMEND.md](51-HOME-BROWSER-FIT-AMEND.md) | IA Home+Admin; journeys 0022/0023; iron; SHELL LOCK authorize vs frozen; Trophy tests; DevBot docs handoff. Tip `c337521`. Not Feature GO. |

## Binding constraints (all phases)

- HITL always — **never auto-submit** (Decision 0006).
- career-ops sacred user layer **read-only** (Decision 0005).
- **Operate-or-FAIL** — every control runs or shows FAIL + next.
- Preserve Phase C **inline Asks**; Phase D **mailbox leads**; Phase E **miss-path + sticky:{id}**; Phase F near→Pick (not silent fuzzy).
- Phase G/H/I: one Capture/Home; packs on Handoff; phone capture-thin; **one-path** Catch→Jobs; Streamlit = lab shell.
- **Scrapers / JobSpy / fuzzy Expansion stay FROZEN.**
- **Do not invent a Phase letter** for this slice — PM assigns letter later if wanted.
- Product copy only.

## Success (this slice)

DevBot lands regression tests (+ minimal UI copy if miss CTAs drifted) so identify → miss → Pick/Create-once → re-identify preserve cannot regress after Phase I; Design `43`–`45` ready; Phase I `38`–`42` untouched; scrapers frozen.
