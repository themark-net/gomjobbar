# Phase F — Identify / map quality journey (operator)

**Status:** Design DoD 2026-09-18 PT  
**Issue:** gomjobbar #7  
**Integrates into:** Fit + Tailor inline Asks (Phase C) + miss-path (Phase E). Does **not** redesign shell or Jobs.  
**Tip researched:** `023502a` · `gomjobbar/asks.py` `map_ask` / `identify` · `gomjobbar/ui/asks_panel.py` · sim-dogfood fill 2/5.

Pain this closes:

1. **Fingerprint cliffs** — gap templates (`Can you cite Go?`) miss sticky prompts that a human would treat as the same ask; MISS shows no near candidates → operator must scroll a full Pick list or Create again.  
2. **Silent near auto-fill** — tip still treats a single Jaccard≥0.6 near hit as `map=reuse` and copies `draft_text` without Pick. That is soft auto-bind; Phase E parked it as the miss-path *fix*; Phase F **removes** silent near fill and replaces it with **near → explicit Pick**.  
3. **Bolted empty/error** — user-space home, store writes, compute tier still thin or inconsistent after Phase E.

## CRITICAL BOUNDARY vs Phase E

| Phase E (keep) | Phase F (add) | Still PARK |
|----------------|---------------|------------|
| Miss CTAs: Pick \| Create once \| Continue-warn | When exact fp miss: surface **near sticky candidates** for Pick | Soft Jaccard **auto-bind** / alias-family fuzzy Expansion |
| Preserve filed/drafted `sticky:{id}` on re-identify | Improve map so near display does **not** cliff into MISS with **zero** candidates when near stickies exist | Scrapers / JobSpy / ATS-gap |
| Exact fingerprint → reuse chip OK | Auto-fill still requires **sticky id bind (Pick)** or **Create once** — never silent fuzzy fill | New sidebar / career-ops PDF clone |

```
Identify / Re-identify
        │
        ├─ preserve sticky:{id} (filed/drafted)     → map=reuse   [Phase E]
        ├─ exact prompt_fingerprint match (1)       → map=reuse   [auto OK]
        ├─ exact match (2+)                         → map=conflict → Pick A/B
        ├─ no exact, near stickies ranked           → map=miss + near candidates
        │                                              primary: Pick near / Pick sticky
        │                                              NOT silent draft fill
        ├─ no exact, no near, stickies in store     → map=miss → Pick sticky (full list)
        └─ no stickies                              → map=miss → Create once
```

## Stages

| Stage | Operator goal | System does | Human must | Exit → |
|-------|---------------|-------------|------------|--------|
| **Exact reuse** | Trust same-prompt sticky | Exact fp → reuse chip; may prefill draft | Use this / Edit | Draft / File |
| **Near suggest** | See close stickies without false bind | Rank near stickies into `map_candidates`; caption “Near stickies — pick one”; keep map=miss (or REVIEW-near); **do not** set draft from near | Pick a candidate id **or** open full Pick **or** Create once | Drafted + sticky:{id} |
| **Miss cliff avoid** | Never stranded with empty actions when store has near/any stickies | If near empty but stickies>0 → primary Pick sticky (Phase E); if near non-empty → show near strip first | Choose | Linked ask |
| **Create once** | New sticky when none fit | Unchanged Phase C/E | Fill + categorize | Filed |
| **Continue-warn** | Proceed Fit with open miss | Unchanged Phase E | Acknowledge | Tailor |
| **Bolted empty/error** | Know home / write / compute failures | Explicit copy + Next (see wireframes) | Fix path / retry / Setup | Resume loop |

## Two surfaces, one map-quality path

| Moment | UI (default) | CLI (first-class) |
|--------|--------------|-------------------|
| Near after identify | Near candidate chips/buttons → `asks fill --sticky-id` | `asks identify` prints near candidates; fill still needs `--sticky-id` |
| Exact reuse | Chip + Use this (unchanged) | fill without sticky-id only when map=reuse from **exact** or preserved id |
| Miss + no near | Pick sticky / Create once (Phase E) | same |
| Re-identify | Preserve filed/drafted maps (Phase E) | same |
| Home / store / compute FAIL | Bolted FAIL + Next | CLI error + next hint |

## Trust moments

1. **Near is suggestion, not truth** — caption must say pick; never flash “From store” until after Pick.  
2. **Exact still automatic** — identical fingerprint is not fuzzy.  
3. **Filed work stays** — Phase E id map untouched.  
4. **HITL** — Pick/Create/Continue-warn; never submit.  
5. **Operate-or-FAIL** — store write / user-space home / compute tier failures show FAIL + next, not silent empty.

## Recovery

| Situation | UX |
|-----------|-----|
| Exact miss, near≥1 | Near strip + Pick; Create secondary |
| Exact miss, near=0, stickies>0 | Phase E Pick sticky (full list) |
| Exact miss, stickies=0 | Create once |
| Single near used to auto-fill (pre-F tip) | **Forbidden** in F — regress test |
| Journal path missing / unwritable | FAIL user-space home + Next: fix JOURNAL_DB_PATH / permissions |
| Sticky create/file write fails | FAIL store write + Next: retry / check disk |
| Smoke/budget/timeout blocks score/tailor | FAIL/REVIEW compute tier + Next: Setup Retest / raise budget / leave smoke |


## Tester residual folded (2026-09-18 dogfood @ `023502a`)

Scores: fill 4/5 · create-once 5/5 · identify 4/5 · handoff 5/5. Closed-loop PASS with residuals.
Method note: this pass used **library APIs the UI wraps** — not Streamlit GUI. Phase F DoD still covers the **GUI path**; UI-only prove remains Tester after implement.

### Concrete FAIL — work-auth paraphrase cliff

1. Seed sim pack; remove exact sticky `Work authorization / visa?`.
2. Keep only paraphrase sticky: `Are you authorized to work remotely in the United States?`
3. Identify on Staff Platform lead → ask `Work authorization / visa?` maps **miss** with **no near candidates** / fill does not bind paraphrase.
4. Fingerprints diverge (`work authorization visa` vs `are you authorized to work remotely…`).

**Phase F expected:** paraphrase sticky appears as a **near candidate** (or honest full Pick list entry is reachable without cliff); operator **explicit Pick** binds `sticky:{id}` → drafted/reuse. Auto-fill without Pick remains **forbidden**. Fuzzy Expansion stays **PARK**.

**Acceptance:** After F, this seed→identify path must not dead-end as bare MISS with zero candidates when the paraphrase sticky exists.

## Success (founder mid Fit)

Identify gap ask → see **near stickies** (or honest MISS with Pick) → **explicit Pick** binds id → draft shows → Re-identify keeps linkage → no silent fuzzy fill → CLI same → empty/error bolts don’t dead-end home/store/compute.
