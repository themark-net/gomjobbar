# Phase E — Asks miss-path journey (operator)

**Status:** Design DoD 2026-09-18 PT  
**Integrates into:** Fit + Tailor inline Asks (Phase C). Does **not** redesign the closed-loop shell or Phase D Jobs.  
**Tip researched:** `fb58857` · `gomjobbar/asks.py` · `gomjobbar/ui/asks_panel.py` · dogfood #5 break notes.

Pain this fixes:

1. **Store miss** — gap ask / no sticky → today only weak Create-once + Dismiss; no clear Pick or Continue-warn as a miss-path.  
2. **Re-identify loses linkage** — after file/draft (or fill via `--sticky-id`), remapping by fingerprint can reset `map_status` to miss and drop visual reuse even though the sticky id still exists.  
3. **Empty job context** — Asks empty when there is no lead/job should route the operator back through Catch→Distill→Jobs, not a dead-end Identify.

---

## Process delta (miss only)

Happy-path reuse (fingerprint exact → chip → Use this) stays Phase C. Phase E owns the **MISS / remapped-miss** fork:

```
Identify / Re-identify
        │
        ├─ map=reuse (exact fp or preserved sticky:id) → chip → Use / Edit / File
        ├─ map=conflict → REVIEW Pick A/B (needs-judgment)
        └─ map=miss ──► MISS PATH
                          ├─ [Pick sticky]      (primary when store has stickies)
                          ├─ [Create once…]     (primary when store empty for this ask)
                          └─ [Continue with warn] (secondary; Fit gate only; never silent)
```

Journal maintenance still rides the application path. Filing sticky ≠ submit.

---

## Stages

| Stage | Operator goal | System does | Human must | Exit → |
|-------|---------------|-------------|------------|--------|
| **Detect miss** | Know this ask has no durable link | `map_status=miss` or remapped without sticky ref; caption `Store: MISS` | Choose a miss CTA | Pick / Create / Continue-warn |
| **Pick sticky** | Bind an existing sticky by **id** | Show sticky picker (id + preview + category); write `mapped_fact_refs=["sticky:{id}"]`, status drafted | Confirm pick | Draft / File |
| **Create once** | Mint sticky + category | Dialog: answer + category (+tags); durable journal write; link ask↔sticky by id | Fill + Save sticky | Filed + reuse chip |
| **Continue with warn** | Proceed Fit despite open miss | Explicit warning; set continue-with-open-asks; keep `gj_fit_approved` meaningful | Acknowledge warn | Tailor (asks still open) |
| **Re-identify preserve** | Not lose prior work | On identify: if ask status ∈ {filed, drafted} **and** sticky ref valid → **skip remap**; keep map=reuse | None (automatic) | Same visual linkage |
| **No job / no lead** | Get a job into scope | Empty Asks copy points Catch→Distill→Jobs | Go pick/load a lead | Jobs → Fit |

---

## Two surfaces, one miss path

| Moment | UI (default) | CLI (first-class) |
|--------|--------------|-------------------|
| Miss row | One **primary** CTA (Pick *or* Create-once); Continue-warn secondary on Fit approve | `asks fill --sticky-id …` · `asks create …` · Fit continue already has warn flag |
| Pick sticky | Picker dialog / expander listing stickies by id | `asks fill --ask-id … --sticky-id …` |
| Create-once | Existing dialog (Phase C) | `asks create --category … --ask-id …` |
| Re-identify | Same **Re-scan / Identify** buttons; linkage preserved | `asks identify` must not wipe filed/drafted sticky refs |
| No job | Empty panel → Catch / Jobs CTAs | CLI: refuse identify without job; next = load lead |

---

## Trust moments

1. **MISS is honest** — never hallucinate a sticky or fuzzy-force a near paraphrase.  
2. **Pick binds by id** — operator sees which sticky; map is durable.  
3. **Create-once categorizes** — schema grows; fingerprint set from *this* ask’s prompt so future exact reuse works.  
4. **Continue-warn is visible** — Fit approve with open misses requires explicit acknowledgment.  
5. **Re-identify does not steal filed work** — filed/drafted + sticky id survive remap.  
6. **Handoff unchanged** — local consumables; never submit; career-ops sacred RO.

---

## States (miss surfaces)

| State | UX |
|-------|-----|
| **Empty (no asks, job present)** | “No asks identified for this job yet.” Primary: **Identify asks**. |
| **Empty (no job / no lead)** | “No job in scope. Load a mailbox lead (or URL) first.” Primary: **Go to Jobs**. Secondary: **Go to Catch** (Poll→Distill). |
| **Loading** | “Identifying asks…” / “Filing sticky…” / “Linking sticky…” — disable dependent CTAs. |
| **Error** | FAIL + next (retry / Pick / Create / continue with warning). Keep prior drafts + sticky refs. |
| **Needs judgment** | Conflict or ambiguous Pick list — amber REVIEW; human picks sticky id. |
| **Miss (store empty)** | Primary: **Create once…**. Secondary: Dismiss. Continue-warn only at Fit approve. |
| **Miss (stickies exist)** | Primary: **Pick sticky**. Secondary: Create once… / Dismiss. |

---

## Recovery

| Situation | UX |
|-----------|-----|
| Store miss, stickies in journal | Pick sticky by id (not fuzzy suggest-as-fact) |
| Store miss, no stickies | Create once + categorize |
| Re-identify after filed | Keep map=reuse + sticky chip; do not flash MISS |
| Sticky id deleted / missing | FAIL + next: Pick another or Create once; clear stale ref only after human action |
| Fit approve with open miss | Block clean approve; show **Continue with open asks** warn CTA |
| No lead/job | Route Catch→Distill→Jobs; do not pretend Identify works |
| Offline tailor no LLM | Non-empty `tailored_resume.md` stub from journal experiences (see handoff) |

---

## Success (founder mid Fit/Tailor)

Hit a Store MISS → **Pick** an existing sticky *or* **Create once** with category → see linkage chip → **Re-identify** still shows filed/reuse → optional Continue-with-warn is explicit → Handoff still local → CLI same path.

## Parked (not this journey)

Fuzzy/near-paraphrase auto-fill expansion; scrapers inventing asks; new Asks sidebar; career-ops PDF clone; auto-submit of filed answers.
