# Phase E — IA delta + ask↔sticky linkage

**Status:** Design DoD 2026-09-18 PT  
**Base IA:** Phase A [02](02-INFORMATION-ARCHITECTURE.md) · Phase C [08](08-PHASE-C-IA-AND-STORE.md) · Phase D [13](13-PHASE-D-IA-AND-SOURCES.md)  
**Do not** redesign shell; **do not** add a primary nav place.

## Placement lock (E0)

| Decision | Detail |
|----------|--------|
| **Asks stay INLINE** | Fit + Tailor panels only — Phase C lock preserved |
| **No new sidebar / nav** | Today / Setup / Journal / Catch / Jobs / Fit / Tailor / Handoff unchanged |
| **Miss-path lives in-row** | Pick / Create-once / Continue-warn are row + Fit-gate controls, not a new place |
| **Jobs empty routing** | When Asks has no job scope, CTA into **Jobs** (mailbox leads primary) and **Catch** |

```
┌─────────────────────────────────────────────────────────────┐
│ Gom-Jobbar     loop: Setup ▸ Seed ▸ Job ▸ Fit ▸ Tailor ▸ Handoff │
│                [never auto-submit]            user key · LM   │
├──────────┬──────────────────────────────────────────────────┤
│ …        │  Fit / Tailor INLINE Asks                         │
│ Jobs     │    · reuse chip (preserved sticky:id)             │
│ Fit  ●   │    · MISS row → Pick | Create-once | (warn)       │
│ Tailor   │    · re-identify does not wipe filed/drafted map  │
│ Handoff  │  Empty no-job → Catch → Distill → Jobs            │
└──────────┴──────────────────────────────────────────────────┘
```

---

## Linkage model (binding)

### Problem (tip `fb58857`)

`asks.identify` upserts candidates then runs `map_ask` on **all** non-dismissed scoped asks. `map_ask` rematches by **prompt fingerprint / Jaccard**, not by existing `mapped_fact_refs`. Dogfood: after fill-via-`--sticky-id` or create with divergent wording, **re-identify resets `map_status` to miss** even when draft/filed text remains — visual linkage dies.

Fuzzy expansion is **parked** (dogfood #5 / Product Idea Stress Test). Phase E fixes durability with **state + id**, not softer text match.

### Durable ask↔sticky map

Linkage is an **id map**, not a text guess:

| Field on Ask | Role |
|--------------|------|
| `id` | Stable ask id |
| `status` | `open` \| `drafted` \| `filed` \| `dismissed` |
| `mapped_fact_refs` | Prefer `sticky:{sticky_id}`; may include `experience:…` / `skill:…` for fact drafts |
| `map_status` | `reuse` \| `fact` \| `miss` \| `conflict` |
| `prompt_fingerprint` | Exact-reuse key for *new* open asks only |

| Field on StickyAnswer | Role |
|----------------------|------|
| `id` | Stable sticky id (the map target) |
| `prompt_fingerprint` | Set from ask prompt at create/file |
| `answer_text` / `category_id` | Display on chip + Pick list |

### Re-identify preserve rules

On `identify` / UI Re-scan, for each existing scoped ask:

1. If `status == dismissed` → leave alone (Phase C).  
2. If `status ∈ {filed, drafted}` **and** `mapped_fact_refs` contains a `sticky:{id}` **and** that sticky still exists in store → **preserve**: keep refs, set/keep `map_status=reuse`, refresh `map_note` from sticky preview; **do not** call destructive remap that clears refs.  
3. If `status ∈ {filed, drafted}` but sticky id **missing** → needs-judgment / FAIL+next: Pick or Create; do not silently invent.  
4. If `status == open` → existing `map_ask` (exact fingerprint first; Jaccard near only as today’s conflict/reuse — **no new fuzzy families** in E0).  
5. Upsert new candidates by `(job_id, prompt_fingerprint)` as today; never delete filed asks on re-identify.

Optional persistence (DevBot may keep refs on the ask only — no separate table required if round-trip safe):

```text
ask.mapped_fact_refs = ["sticky:<sticky_id>"]   # source of truth for linkage
# NOT: re-derive linkage from fuzzy(prompt_text, sticky.prompt_text) when filed/drafted
```

### Visual preserve

Across re-identify, operator must still see:

- Reuse chip / “Filed — durable…” when status filed  
- Draft text unchanged  
- Category caption when sticky resolves  

MISS flash after a successful file is a **FAIL** vs this DoD.

---

## Miss-path IA (controls)

| Control | When primary | Notes |
|---------|--------------|-------|
| **Pick sticky** | `map=miss` **and** `store.stickies > 0` | One primary CTA; opens picker by id |
| **Create once…** | `map=miss` **and** stickies empty (or operator prefers new) | Primary when no stickies; else secondary |
| **Dismiss ask** | Always secondary on open miss | Faces the ask for Fit gate |
| **Continue with warn** | Fit approve when open/miss remains | Not an in-row primary; gate-level explicit warn |

**One primary CTA** per miss row (and one primary on Fit approve strip). Do not present Pick + Create + Continue as three equal primaries.

---

## Empty / error routing (no lead/job)

| Condition | Copy pattern | Primary CTA |
|-----------|--------------|-------------|
| No `gj_current_job` / no job scope | “No job in scope. Load a mailbox lead first.” | **Go to Jobs** |
| Jobs empty (no leads) | (Jobs empty already Phase D) | Catch Poll→Distill |
| Asks panel opened with no job | Same as no job scope | Jobs → then Catch if empty |
| Identify FAIL | FAIL — could not map asks. Next: retry / continue with warning / check job | Retry |

Do **not** invent asks without a job. Do **not** send empty miss-path into Create-once for a phantom ask.

---

## Page → backend mapping (E delta)

| Place | Backend (add/change) |
|-------|----------------------|
| Fit / Tailor Asks row | Miss CTAs: Pick sticky · Create-once; wire to CLI-equivalent APIs |
| Fit approve | Continue-with-warn when open misses (already FitGate; make CTA copy + confirm explicit) |
| `asks.identify` | Preserve filed/drafted sticky id map (see rules above) |
| `asks fill --sticky-id` | Already binds by id — UI Pick must call this path |
| Tailor / CLI tailor offline | Stub non-empty `targeted_resume_md` / `tailored_resume.md` from journal experiences when LLM absent |
| Handoff | Unchanged consumables; never submit |

---

## States (binding copy)

| State | Copy pattern |
|-------|----------------|
| Empty (job ok) | “No asks identified for this job yet.” + Identify |
| Empty (no job) | “No job in scope. Go to Jobs (mailbox leads) — or Catch → Distill.” |
| Loading | “Identifying…” / “Linking sticky…” / “Filing sticky…” |
| Error | “FAIL — … Next: …” |
| Needs judgment | “REVIEW — pick a sticky id or create once.” |
| Miss | “Store: MISS” + one primary CTA |

## Visual system

Reuse [04-VISUAL-SYSTEM.md](04-VISUAL-SYSTEM.md): READY / FAIL / REVIEW chips; bordered Asks panel; one primary CTA.
