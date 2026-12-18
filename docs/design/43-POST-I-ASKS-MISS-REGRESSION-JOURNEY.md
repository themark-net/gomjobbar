# Post–Phase I — Asks miss-path regression journey (thin)

**Status:** Design DoD 2026-09-19 PT  
**Slice title:** Post–Phase I — Asks miss-path regression (thin)  
**Not a Phase letter** — PM may assign a letter later; do **not** brand as “Phase J.”  
**Cites:** Phase E `18`–`22` (Asks miss-path); sim-dogfood REPORT fill/create-once cliffs; Phase I tip ≥ `a5a9621`  
**Integrates into:** Fit + Tailor inline Asks (Phase C/E). Does **not** redesign shell, Jobs, Capture, or packs.

## Why this slice (evidence)

Sim-dogfood REPORT (CLI path) scored:

| Area | Score | Cliff |
|------|-------|-------|
| Fill auto | 2/5 | Identify templates (`Work authorization / visa?`) Jaccard-miss seeded stickies (paraphrase wording) |
| Create-once | 3/5 | Sticks only on **fingerprint equality**; re-identify after fill-via-sticky-id can reset **map=miss** |
| Identify | 4/5 | Works offline; does not invent fuzzy hits |

Phase E already designed the operator miss-path (Pick · Create-once · Continue-warn · re-identify preserve). This slice **locks that path with regression** so Phase I capture/land work does not silently break Asks miss UX.

## What’s broken in dogfood → what operator sees after lock

| Dogfood breakage | After this slice |
|------------------|------------------|
| Auto fill from store → `Store miss — no sticky to fill from` | Operator still sees honest **Store: MISS** (no fuzzy lie). Primary CTA: **Pick sticky** (by id) when stickies exist, else **Create once…** |
| Create with mismatched fp → re-identify still miss | Create-once uses **exact** identified prompt text → re-identify shows **map=reuse** + chip |
| Fill `--sticky-id` then re-identify → map resets miss | Re-identify **preserves** filed/drafted `mapped_fact_refs=["sticky:{id}"]` → still reuse chip (Phase E § Re-identify preserve) |
| Operator unsure what to do on MISS | Minimal product copy on miss row matches Phase E wireframes (`20`): one primary CTA |

## Process (regression target — unchanged from Phase E)

```
Identify / Re-identify
        │
        ├─ map=reuse (exact fp OR preserved sticky:id) → chip → Use / Edit / File
        ├─ map=conflict → REVIEW Pick A/B
        └─ map=miss ──► MISS PATH
                          ├─ [Pick sticky]       (primary when store has stickies)
                          ├─ [Create once…]      (primary when store empty for ask)
                          └─ [Continue with warn] (Fit gate secondary; never silent)
```

Happy-path exact-fp reuse stays Phase C. Near stickies stay Phase F (**Pick**, not silent bind). **Fuzzy Expansion stays PARK.**

## Operator walk (lab shell — one Catch→Jobs path)

1. Job in scope (mailbox lead or URL) — Phase D path unchanged.  
2. Fit → **Identify asks** → at least one row **Store: MISS** (templated prompt vs paraphrased sticky is OK to miss).  
3. **Pick sticky** *or* **Create once…** (exact prompt) → draft/file → reuse chip.  
4. **Re-identify / Re-scan** → filed/drafted row still linked — **not** a MISS flash.  
5. Optional Fit **Continue with open asks** remains explicit warn.  
6. Continue Tailor → Handoff on the same closed loop (no second nav).

CLI first-class: `asks identify` · `asks fill --sticky-id` · `asks create --ask-id` · `asks file` · re-`identify` preserve.

## Trust moments (locked)

1. **MISS is honest** — never hallucinate a sticky or soft-force paraphrase fill.  
2. **Pick binds by id** — durable `sticky:{id}`.  
3. **Create-once categorizes** — fingerprint from *this* ask prompt.  
4. **Re-identify does not steal filed work** — Phase E preserve rules.  
5. **Never submit** — Decision 0006. Filing ≠ apply.

## Success (this journey)

Founder (or Tester) hits Store:MISS → Pick or Create-once → re-identify still reuse → automated regression fails the build if preserve or miss CTAs regress. Scrapers untouched. No Phase letter invented.

## Parked (not this journey)

Fuzzy Expansion; why-us identify surfacing; offline tailor stub polish; full sim-dogfood pack green-on-main as product scope; Jobs UI dogfood pack; scrapers/JobSpy; second Asks home; inventing Phase J.
