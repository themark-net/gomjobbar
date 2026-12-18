# Phase H — IA: Fill packs + pack modules (platform-aware)

**Status:** Design DoD 2026-09-18 PT  
**Base IA:** Phase A–G (`02`, `08`, `13`, `19`, `24`, `29`)  
**Issue:** #11

## Placement lock (H0)

| Decision | Detail |
|----------|--------|
| **No new primary nav place** | Today / Setup / Journal / Capture / Jobs / Fit / Tailor / **Handoff** unchanged as chrome. Fill packs are **not** a sibling home. |
| **Packs sit on Fit → Tailor → Handoff** | Assemble/review after Asks + tailor approve; consumables land on **Handoff** (extend `write_consumables`). Optional thin “Assemble pack” CTA on Tailor when artifacts approved. |
| **Asks stay INLINE** | Fit+Tailor (Phase C–F). Packs **consume** filed stickies; they do not replace Asks panels. |
| **Capture stays Capture/Home** | Phase G inbox feeds evidence links into pack slots — not a second pack intake silo. |
| **Jobs unchanged priority** | Mailbox leads → URL → Discover (Phase D). |
| **Shell chrome** | Streamlit reshape only — no new unrelated shell. |

```
┌─────────────────────────────────────────────────────────────┐
│ Gom-Jobbar   loop: Setup ▸ Seed ▸ Job ▸ Fit ▸ Tailor ▸ Handoff │
│              [never auto-submit]              user · LM chip  │
├──────────┬──────────────────────────────────────────────────┤
│ Today    │  Fit/Tailor: INLINE Asks (C–F) → stickies filed  │
│ Setup    │  Tailor: Approve artifacts                       │
│ Journal  │  Handoff: Write consumables                      │
│ Capture  │    · tracker TSV · report_seed · resume MD       │
│ Jobs     │    · **Fill pack** section (platform + modules)  │
│ Fit      │    · HITL gate copy — no submit control          │
│ Tailor   │  Packs assemble from sticky store + Capture refs │
│ Handoff● │                                                  │
└──────────┴──────────────────────────────────────────────────┘
```

### Demote / do not add in H0

- Primary nav “Packs” / “ATS Atlas” / “Forms library” as a product home.  
- Standalone atlas browser phase before any pack works.  
- Auto-submit / “Apply on Greenhouse” buttons.  
- Session-only packs that never durable-write.  
- Replacing Handoff consumables with packs-only (extend, don’t delete).

---

## Pack model

### FillPack

| Field | Intent |
|-------|--------|
| `id` | Stable id |
| `job_id` / posting ref | Scoped to this application |
| `platform` | `greenhouse` \| `lever` \| `ashby` \| `workday` \| `generic` \| `unknown` (operator-confirmable) |
| `module_ids` | Ordered list of pack modules composing this pack |
| `status` | `draft` \| `reviewed` \| `written` \| `failed` |
| `slots` | List of PackSlot (below) |
| `provenance` | assembled_at, store snapshot hints, capture_item ids used |
| `consumable_paths` | After write: local paths for pack JSON/MD |
| `error` / `next_hint` | Operate-or-FAIL |

### PackSlot

| Field | Intent |
|-------|--------|
| `slot_key` | Stable within module (e.g. `work_auth.visa_status`) |
| `prompt_text` | What the form/ATS asks |
| `required` | bool |
| `value_text` | Operator-approved answer (may be empty) |
| `source` | `sticky` \| `fact` \| `capture` \| `tailor` \| `operator` \| `empty` |
| `source_refs` | `sticky:{id}` / experience ids / capture_item ids |
| `map_status` | Align with Asks: `reuse` \| `miss` \| `conflict` \| `fact` \| `near_pending` |
| `map_candidates` | Near stickies for Pick (Phase F rules) |

### PackModule (ATS schema as module)

| Field | Intent |
|-------|--------|
| `id` / `name` | e.g. `core_contact`, `ats_greenhouse_basics` |
| `platform_affinity` | Which platforms suggest this module by default |
| `slot_defs` | Ordered slot templates (key, prompt, required, category hint) |
| `version` | Module schema version — packs pin the version used at assemble |
| `created_from` | “emerged” when first needed — atlas growth provenance |

**Atlas rule:** The set of PackModules **is** the emerging atlas. Phase H ships a thin starter set + persistence for new modules. Completeness of every ATS on earth is explicitly **out of scope**.

---

## Platform awareness (binding)

1. **Suggest, don’t dictate** — URL/host heuristics or lead tags may set `platform` default; operator can change.  
2. **Module set from platform** — choosing platform loads default `module_ids`; operator can add/remove modules.  
3. **Job asks overlay** — identified Asks for this job (Phase C) map into slots by fingerprint; unmatched asks become slots under `ats_generic_form` or a job-local module.  
4. **No scrape-to-schema** — do not fetch live ATS HTML/API to build modules in H0 (scrapers frozen). Modules are store/operator-defined.  
5. **Sticky-first fill** — for each slot: exact sticky → reuse; near → candidates + Pick; miss → Create once / Continue-warn (same C–F ethics).

---

## Data flow (extend, don’t replace)

```
Capture inbox (G) ──evidence ids──┐
Sticky / Asks (C–F) ──────────────┼──► Assemble FillPack ──► Review (HITL)
Journal facts ────────────────────┤         │
Tailor package (approved) ────────┘         ▼
                                   Write consumables (Handoff)
                                   ├── tracker_addition.tsv   (existing)
                                   ├── report_seed.md         (existing)
                                   ├── tailored_resume.md     (existing)
                                   ├── fill_pack.json         (H)
                                   └── fill_pack.md           (H, optional)
```

Handoff `write_consumables` (or sibling) gains pack writers. Sacred career-ops path still RO; PermissionError if targeting sacred tree.

---

## Page → backend mapping (H delta)

| Place | Backend |
|-------|---------|
| Fit / Tailor Asks | Unchanged C–F; filing stickies improves pack fill rate |
| Tailor (post-approve) | Optional CTA: Assemble pack / Continue to Handoff pack section |
| Handoff | Platform + module picker; Assemble; slot review; Write pack + existing consumables; HITL gate copy |
| Capture | Read-only evidence for provenance chips; no pack chrome on Capture home |
| Jobs | Unchanged leads |
| Setup | User-space home / compute FAIL still gate assemble |
| CLI | `packs assemble\|list\|show\|write` + Advanced |
| Journal (optional later) | Browse pack history — not H0 required chrome |

---

## States (binding copy)

| State | Copy pattern |
|-------|----------------|
| Empty pack | “No pack yet. Assemble from store for this job.” |
| Draft | “Draft pack · N/M required filled” |
| Reviewed | READY — reviewed; write consumables when ready |
| Written | Paths + “Sacred career-ops files were not modified.” |
| Near pending | “Near stickies — pick one to bind (not auto-filled).” |
| FAIL assemble | FAIL — could not assemble pack. Next: … |
| FAIL write | FAIL — pack/handoff write. Next: … Nothing was submitted. |

## Visual system

Reuse `04-VISUAL-SYSTEM.md`: READY / FAIL / REVIEW; one primary CTA per region; pack section is bordered container on Handoff — not a new chrome language. Platform chip + module chips sit above the slot list.
