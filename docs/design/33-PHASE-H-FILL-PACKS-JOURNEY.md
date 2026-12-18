# Phase H — Operator journey: Fill packs

**Status:** Design DoD 2026-09-18 PT  
**Issue:** https://github.com/themark-net/gomjobbar/issues/11  
**Tip base:** ≥ `547be91` (Phase G SHIP — Decision 0019 Capture/Home)  
**Extends:** Fit → Tailor → **Handoff** consumables path — packs ride the closed loop; they do **not** replace HITL handoff or invent a new silo.

**Goal:** From the career-data store (stickies + asks + Capture inbox evidence + tailor package), assemble **platform-aware answer packs**. ATS / posting schemas grow **as pack modules** (atlas emerges). Operator reviews the pack; **HITL only** — never auto-submit.

---

## Binding thesis (carry forward)

| Lock | Detail |
|------|--------|
| Pipeline is the product | `Poll → Distill → Jobs(leads) → Fit → Tailor → Handoff` (+ Fill pack assembly on that spine) |
| UI default | Operator walks pack review in Streamlit |
| CLI first-class | `packs assemble \| review \| write \| list` (names flexible) + Advanced |
| HITL | Never auto-submit (Decision 0006) — pack “ready” ≠ submit |
| career-ops sacred RO | Write only local consumables (Decision 0005) — packs extend TSV/seed/MD, never sacred files |
| Sticky store + Capture | Phase C–F stickies/asks + Phase G Capture inbox **feed** packs |
| Preserve G + C–F | Capture/Home; inline Asks; near→Pick; mailbox leads primary on Jobs |
| Scrapers / fuzzy | Frozen / PARK |
| Operate-or-FAIL | Assemble / module pick / review / write either work or FAIL + next |

**Phase H owns:** pack IA, module model (ATS schemas as modules), pack review + HITL submit gate, DevBot handoff. **Do not** ship scrapers, fuzzy Expansion, auto-submit, or a standalone atlas phase.

---

## Happy path (UI default)

| Step | Place | Operator sees | Control | PASS | FAIL |
|------|-------|---------------|---------|------|------|
| 1 | Jobs → Fit | Mailbox lead / job set (Phase D) | Use this lead | Current job; Fit unlocked | Unchanged D |
| 2 | Fit → Tailor | Inline Asks; near→Pick; file stickies (C–F) | Identify / Pick / Create / File | Stickies durable; gaps faced | Unchanged C–F FAIL paths |
| 3 | Tailor (approve) | Artifacts READY | Approve artifacts | Handoff unlocked (existing) | Unchanged |
| 4 | **Fill pack** (on Fit/Tailor/Handoff spine — not new nav home) | Platform chip + module picker + pack field list sourced from store | **Assemble pack** (platform + modules) | FillPack `draft` with slots filled from stickies/facts/capture refs; gaps marked open | FAIL assemble + next (no job / store home / compute / empty store honesty) |
| 5 | Pack review | Slot-by-slot answers; provenance chips (sticky / fact / capture / tailor) | Edit slot · Pick sticky · Create once · Drop module | Pack `reviewed` — operator faced every required slot or Continue-warn | FAIL store write; or REVIEW ambiguous module/platform |
| 6 | **HITL submit gate** | Explicit gate: “Jobbar does not submit. You copy / merge / submit elsewhere.” | **Write pack consumables** (extends handoff) — **no** Submit-to-employer control | Local files written: pack JSON/MD (+ existing tracker TSV / report_seed / resume). Caption: never auto-submit | FAIL write; nothing posted |
| 7 | Handoff | Existing consumables **plus** pack paths | Download / Copy path / Start another job | Sacred career-ops untouched; human submits in career-ops or ATS UI | Unchanged 0005/0006 |

CLI remains first-class for assemble / list / review-export / write (Advanced expander + parity tests).

---

## What a Fill pack is (operator language)

A **Fill pack** is a reviewable bundle of answers for **this job on this platform**, built from data the operator already owns in Jobbar:

- Filed sticky answers (Phase C–F)  
- Journal facts (skills / experiences / education)  
- Capture evidence ids (Phase G) when linked  
- Tailor package fields (summary, QA drafts already approved)

It is **not** a scraper result, **not** an auto-filled ATS POST, and **not** a second product beside Capture or Asks.

### Platform awareness

| Platform signal | Operator effect |
|-----------------|-----------------|
| Known ATS family (e.g. Greenhouse / Lever / Ashby / Workday-ish / generic web form) | Default **module set** loads for that family |
| Unknown / custom | **Generic form** module + operator may add modules |
| Job URL / lead provenance | May suggest platform (hint only — operator confirms module set) |

Platform detection is **assistive**. Wrong guess → operator changes modules. No silent scrape to “discover” forms.

---

## Modules (ATS schemas emerge here)

| Idea | Rule |
|------|------|
| **Pack module** | Named schema slice: required/optional slots, prompt fingerprints, value kinds |
| **Atlas** | Emerges as the library of modules grows with use — **not** a Phase H standalone atlas product |
| **Add module** | Operator (or DevBot later) adds a module when a new ATS field set appears — schema grows like sticky categories |
| **No atlas phase** | Do not block H on a complete Greenhouse/Lever/… encyclopedia |

Starter modules (design guidance — DevBot ships thin set + growth path):

1. `core_contact` — name, email, phone, links  
2. `work_auth` — work authorization / visa sticky category  
3. `experience_narrative` — role story / sticky + experiences  
4. `behavioral_star` — sticky behavioral prompts  
5. `ats_greenhouse_basics` (optional thin) — common GH fields as slots mapped to stickies  
6. `ats_generic_form` — free-form slot list from identified asks for this job  

More ATS modules land when a real job needs them — that **is** the atlas emerging.

---

## Empty / loading / error / needs-judgment

### Assemble

| State | Copy / behavior |
|-------|-----------------|
| **Empty store** | “No stickies or capture evidence yet. Land in Capture or File asks on Fit/Tailor, then assemble.” Primary: Capture / Fit Asks. |
| **No job** | “Pick a job on Jobs before assembling a pack.” |
| **Loading** | “Assembling pack from store…” — CTA disabled |
| **Error** | FAIL — could not assemble pack. Next: retry / check journal path / re-identify asks. |
| **User-space home FAIL** | FAIL user-space home — cannot read store. Next: Setup. |

### Pack review

| State | Copy / behavior |
|-------|-----------------|
| **Slots filled** | READY chips + sticky/fact provenance |
| **Open required** | REVIEW — N required slots open. Pick sticky / Create once / or Continue-warn. |
| **Module conflict** | REVIEW — two modules claim the same slot. Pick one module or edit. |
| **Near sticky** | Near strip → Pick id (Phase F rules) — never silent fuzzy fill into pack slots |
| **Store write FAIL** | FAIL store write — pack not marked reviewed/filed. |

### HITL submit gate

| State | Copy / behavior |
|-------|-----------------|
| **Gate visible** | “Jobbar prepares the pack. **You** submit in career-ops or the employer ATS. There is no submit control here.” |
| **Write OK** | Paths listed; Download/Copy; sacred files not modified |
| **Write FAIL** | FAIL handoff/pack write — Next: retry local path. Nothing was submitted. |
| **Forbidden** | Any control labeled Submit / Apply-to-employer / Auto-fill-and-send → **must not exist** |

---

## Relationship to Handoff (binding)

Handoff today writes local consumables via `write_consumables` → `tracker_addition.tsv`, `report_seed.md`, `tailored_resume.md`.

Phase H **extends** that set:

| Consumable | Role |
|------------|------|
| Existing three | Unchanged career-ops merge/PDF path |
| `fill_pack.json` (or equivalent) | Structured pack: platform, modules, slots, sticky ids, provenance |
| `fill_pack.md` (optional human view) | Readable answers for copy-paste into ATS |

Pack write may share the Handoff page section **or** a panel on Tailor after approve — same spine, one product. Prefer **Handoff gains a Fill pack section** so Capture/Asks stay upstream and Handoff remains the consumables home.

---

## CLI power path (first-class)

| Verb | Intent |
|------|--------|
| `packs assemble --job … --platform … [--module …]` | Build draft from store |
| `packs list` | Packs for current user/job |
| `packs show` | Slots + provenance |
| `packs write --output DIR` | Emit pack consumables (+ optional handoff bundle) |

Same semantics as UI. Advanced expander notes the verbs. Parity tests green.

---

## Success (founder / Tester)

1. After Capture + Asks dogfood on tip ≥ `547be91`, Assemble pack for a mailbox lead.  
2. See platform/modules; slots filled from stickies where filed; open slots have Pick/Create — not silent fuzzy.  
3. Review → Write pack consumables on Handoff; existing TSV/seed/MD still written.  
4. Confirm **no** submit-to-employer control; sacred career-ops untouched.  
5. CLI assemble/list/write round-trip.  
6. Capture/Home + C–F Asks/near→Pick/mailbox Jobs regressions green.
