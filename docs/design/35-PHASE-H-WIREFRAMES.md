# Phase H — Wireframes: Fill packs

**Status:** Design DoD 2026-09-18 PT  
**Issue:** #11  
**Maps to:** Streamlit Handoff (+ optional Tailor CTA). Not a new primary page chrome.

---

## 1. Handoff — Fill pack section (hero for H)

Shown after Tailor approve (existing gate). Existing “Write handoff files” remains; pack section sits **with** consumables.

```
┌─ Handoff to career-ops ─────────────────────────────────────┐
│ Jobbar prepares materials. You submit in career-ops or the  │
│ employer ATS. Never auto-submit.                            │
│                                                             │
│ ┌─ Fill pack ─────────────────────────────────────────────┐ │
│ │ Platform  [ Greenhouse ▾ ]   (suggested from job URL)   │ │
│ │ Modules   [core_contact] [work_auth] [ats_gh_basics] [+]│ │
│ │                                                         │ │
│ │ [ Assemble pack from store ]          ← primary when    │ │
│ │                                         no draft yet    │ │
│ │                                                         │ │
│ │ Slots (12) · required filled 9/10                       │ │
│ │  ✓ Email          sticky:contact_email                  │ │
│ │  ✓ Phone          sticky:phone                          │ │
│ │  ○ Visa status    MISS — [ Pick sticky ] [ Create once ]│ │
│ │  ~ Why us?        Near stickies — pick to bind          │ │
│ │     · sticky:why_co_a  [ Pick ]                         │ │
│ │     · sticky:why_co_b  [ Pick ]                         │ │
│ │  ✓ Summary        from tailor package                   │ │
│ │                                                         │ │
│ │ Status: REVIEW — 1 required open                        │ │
│ │ [ Continue with warnings ]  [ Re-assemble ]             │ │
│ └─────────────────────────────────────────────────────────┘ │
│                                                             │
│ Files written                                               │
│  • tracker_addition.tsv   [ Copy path ] [ Download ]        │
│  • report_seed.md         [ Copy path ]                     │
│  • tailored_resume.md     [ Copy path ]                     │
│  • fill_pack.json         [ Copy path ] [ Download ]  ← H   │
│  • fill_pack.md           [ Copy path ]               ← H   │
│                                                             │
│ ┌─ HITL submit gate ──────────────────────────────────────┐ │
│ │ There is no Submit / Apply-to-employer control here.    │ │
│ │ Next: merge TSV in career-ops · paste pack into ATS ·   │ │
│ │       you submit manually.                              │ │
│ └─────────────────────────────────────────────────────────┘ │
│                                                             │
│ Sacred career-ops files were not modified.                  │
│ [ Write / refresh consumables ]   [ Start another job ]     │
└─────────────────────────────────────────────────────────────┘
```

### Interaction rules (pack section)

1. One primary CTA: Assemble **or** Write consumables (when reviewed/ready) — not both fighting.  
2. Module **[+]** opens module picker (starter list + “custom slot list from this job’s asks”).  
3. Near strip uses Phase F Pick — never auto-bind.  
4. Continue-warn requires explicit confirm (Phase E pattern).  
5. No button may POST to an employer or “submit application.”

---

## 2. Module picker

```
┌─ Add pack modules ──────────────────────────────────────────┐
│ Starter                                                     │
│  ☐ core_contact                                             │
│  ☐ work_auth                                                │
│  ☐ experience_narrative                                     │
│  ☐ behavioral_star                                          │
│  ☐ ats_greenhouse_basics                                    │
│  ☐ ats_lever_basics                                         │
│  ☐ ats_generic_form  (slots from identified asks)           │
│                                                             │
│ Atlas emerges: modules you add later appear here.           │
│ No standalone atlas product in Phase H.                     │
│                                                             │
│ [ Apply modules ]          [ Cancel ]                       │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Pack review — slot row states

```
│ ✓ filled   │ “From store · Sticky · {preview}”              │
│ ○ miss     │ “Store: MISS” + Pick | Create once | Continue-warn │
│ ~ near     │ “Near stickies — pick one to bind (not auto).” │
│ ! conflict │ “REVIEW — two stickies match. Pick A/B.”       │
│ ◌ optional empty │ caption only; does not block Write       │
```

---

## 4. Empty / loading / error

### Empty (no pack, store thin)

```
┌─ Fill pack ─────────────────────────────────────────────────┐
│ Nothing to pack yet.                                        │
│ Land evidence in Capture, or File asks on Fit/Tailor,       │
│ then Assemble.                                              │
│ [ Go to Capture ]   [ Go to Fit Asks ]                      │
└─────────────────────────────────────────────────────────────┘
```

### Loading

```
│ Assembling pack from store…   (primary CTA disabled)        │
```

### FAIL assemble

```
│ FAIL — could not assemble pack.                             │
│ Next: retry · check journal path / Setup · re-identify asks.│
```

### FAIL write

```
│ FAIL — pack/handoff write.                                  │
│ Next: retry local artifacts path. Nothing was submitted.    │
```

### User-space home / compute

Reuse Phase F/G bolted copy: FAIL user-space home · FAIL store write · FAIL/REVIEW compute tier — Assemble disabled until READY.

---

## 5. Optional Tailor CTA (thin)

After artifacts approved:

```
│ Status: READY for handoff                                   │
│ [ Continue to handoff ]                                     │
│ [ Assemble fill pack on Handoff ]   ← secondary, same dest  │
```

Do **not** build a full pack UI on Tailor in H0 if Handoff section ships — avoid duplicate chrome.

---

## 6. CLI Advanced expander (parity note)

```
│ Advanced · CLI                                              │
│  packs assemble --job … --platform greenhouse \             │
│    --module core_contact --module ats_generic_form          │
│  packs show                                                 │
│  packs write --output artifacts/ui-handoff/<slug>/          │
│ Never auto-submit.                                          │
```

---

## Interaction rules (all Phase H surfaces)

1. One primary CTA per region.  
2. Destructive / mutating (Create sticky, Write files) confirm when needed.  
3. Loading: disable CTA + progress text.  
4. Errors: FAIL + next in-panel.  
5. HITL gate always visible on Handoff when pack/consumables shown.  
6. Product copy only — no owner ops drip.
