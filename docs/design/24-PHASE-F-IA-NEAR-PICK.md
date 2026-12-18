# Phase F — IA delta: near candidates → Pick (not fuzzy auto)

**Status:** Design DoD 2026-09-18 PT  
**Base IA:** Phase A–E (`02`, `08`, `13`, `19`)  
**Do not** add a primary nav place; Asks stay INLINE on Fit+Tailor.

## Placement lock (F0)

| Decision | Detail |
|----------|--------|
| **Near lives in-row** | Near candidate strip is part of the miss/REVIEW row — not a new page |
| **Pick binds by id** | Same path as Phase E `asks fill --sticky-id` |
| **No fuzzy auto** | Near never writes `draft_text` / `mapped_fact_refs` / `map=reuse` without Pick or Create |
| **Exact auto OK** | Exact `prompt_fingerprint` match (single) may still map=reuse + optional draft prefill |
| **Preserve E** | filed/drafted + `sticky:{id}` skip remap |

```
┌─────────────────────────────────────────────────────────────┐
│ Fit / Tailor INLINE Asks                                    │
│  · exact → reuse chip                                       │
│  · near  → “Near stickies” strip → Pick id (not auto-fill)  │
│  · miss  → Pick sticky | Create once | Continue-warn (E)    │
│  · bolted FAIL: user-space home · store write · compute     │
└─────────────────────────────────────────────────────────────┘
```

## Map model (binding)

### Tip cliff (`023502a`)

`map_ask` today:

1. Collect `exact` (fp==) and `near` (Jaccard ≥ 0.6).  
2. `hits = exact or near`.  
3. If `len(hits)==1` → **auto** `map=reuse`, set `mapped_fact_refs`, **copy draft_text**.  
4. If none → `map=miss` with **empty** `map_candidates`.

Dogfood: templates vs sticky fingerprints → fill 2/5. Silent near fill is brittle; empty miss is a cliff.

### Phase F rules

On `map_ask` for **open** asks (filed/drafted still go through Phase E preserve first):

| Condition | map_status | mapped_fact_refs / draft | map_candidates | UI |
|-----------|------------|--------------------------|----------------|----|
| Exact fp, 1 sticky | `reuse` | May bind sticky:{id}; may prefill draft | optional single | Reuse chip |
| Exact fp, 2+ | `conflict` | clear / no auto draft | exact hits | REVIEW Pick A/B |
| No exact; near list non-empty | `miss` (or `conflict` if you prefer REVIEW chrome) | **empty refs; no draft from near** | ranked near stickies (id, preview, category, score) | Near strip + Pick |
| No exact; near empty; stickies exist | `miss` | empty | empty (full Pick dialog) | Phase E Pick sticky |
| No stickies | `miss` | empty | empty | Create once |
| Journal fact match (skill/exp) | `fact` | fact refs OK (not sticky auto) | — | existing fact draft path |

**Near definition (implementation guidance, not fuzzy Expansion):**

- Same token Jaccard band as today for *candidate inclusion* (e.g. ≥ 0.6), **or** top-K by Jaccard with floor ≥ ~0.35 so slight paraphrase still appears — DevBot picks one band + documents it in tests.  
- Ranking: higher Jaccard first; stable id tie-break. Cap ~3–5 candidates.  
- **Do not** ship alias-family / phrase-cue soft expansion (PARK — design 21 / 26).  
- Showing near for Pick ≠ auto-bind.

### Identify

Unchanged upsert by `(job_id, prompt_fingerprint)`. After preserve rules (E):

- Open asks call F-aware `map_ask`.  
- Never delete filed asks.  
- Never clear near candidates on re-identify for open misses unless remap recomputes them.

### Fill / Pick

- `fill_from_store` / UI Pick / CLI `--sticky-id` remain the **only** paths that bind near→reuse.  
- Calling fill **without** sticky-id must **not** promote a near-only candidate to reuse (if map_candidates present and no exact bind, FAIL + next: pass sticky-id or Pick).

## Bolted empty / error IA

| Surface | When | Copy pattern | Primary next |
|---------|------|--------------|--------------|
| **User-space home** | Journal DB path missing, not writable, or user key has no home blob and seed required | “FAIL — user-space home … Next: …” | Setup / fix `JOURNAL_DB_PATH` / permissions; or Seed |
| **Store writes** | `asks` create/file/identify/fill journal `insert_or_update` fails | “FAIL — could not write sticky/asks store. Next: retry / check disk / path.” | Retry; do not mark filed |
| **Compute tier** | Smoke mode, call budget, or timeout blocks score/tailor; or LM FAIL | “FAIL/REVIEW — compute tier … Next: Setup Retest / leave smoke / raise LLM_MAX_CALLS or timeout.” | Setup |

If Phase E already covers a case with equivalent operate-or-FAIL copy, **reuse** — do not duplicate chrome. Bolt only gaps.

## Page → backend mapping (F delta)

| Place | Backend change |
|-------|----------------|
| `asks.map_ask` | Split exact vs near; near → candidates only; stop single-near auto-reuse |
| `asks.identify` | Uses F `map_ask`; keep E preserve |
| `asks.fill_from_store` | Refuse near-promotion without sticky_id |
| Fit/Tailor Asks row | Near strip UI; Pick uses sticky id |
| Setup / Today / chrome | Bolted home / store / compute copy if missing |
| CLI `asks identify` / `list` | Surface near candidates in output |

## States (binding copy)

| State | Copy pattern |
|-------|----------------|
| Exact reuse | “From store · Sticky · …” |
| Near pending Pick | “Near stickies — pick one to bind (not auto-filled).” |
| Miss | “Store: MISS” + Phase E CTAs |
| Conflict | REVIEW — two+ exact matches |
| User-space home FAIL | FAIL — user-space home … Next: … |
| Store write FAIL | FAIL — store write … Next: … |
| Compute tier FAIL/REVIEW | FAIL/REVIEW — compute tier … Next: … |

## Visual system

Reuse `04-VISUAL-SYSTEM.md`: READY / FAIL / REVIEW chips; one primary CTA; near strip uses REVIEW tone until Pick.


## Acceptance example (Tester FAIL #7)

| Ask prompt (identify) | Sticky in store | Pre-F tip | Phase F |
|-----------------------|-----------------|-----------|---------|
| `Work authorization / visa?` | Only `Are you authorized to work remotely in the United States?` | miss, no bind | near candidate(s) or reachable Pick list → **explicit Pick** binds sticky:{id}; draft empty until Pick |

Near ranking may use token overlap / existing Jaccard **for candidate ranking only** — never to set map=reuse or draft_text without Pick.
