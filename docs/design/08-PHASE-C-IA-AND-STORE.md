# Phase C — IA delta + store growth

**Status:** Design DoD 2026-09-16  
**Base IA:** [02-INFORMATION-ARCHITECTURE.md](02-INFORMATION-ARCHITECTURE.md) — **do not redesign shell**.

## Placement lock (C0)

| Decision | Detail |
|----------|--------|
| **Asks live INLINE** | Panels on **Fit** and **Tailor** main canvas — not a new primary sidebar place |
| **No new top-level nav in C0** | Today / Setup / Journal / Catch / Jobs / Fit / Tailor / Handoff unchanged |
| **Optional later** | “Career data / Asks library” under **Journal** (browse/edit stickies offline the loop) — out of C0 chrome |

```
┌─────────────────────────────────────────────────────────────┐
│ Gom-Jobbar     loop: Setup ▸ Seed ▸ Job ▸ Fit ▸ Tailor ▸ Handoff │
│                [never auto-submit]            user key · LM   │
├──────────┬──────────────────────────────────────────────────┤
│ Today    │  Fit canvas: score + evidence                     │
│ Setup    │            + INLINE Asks panel (gap-driven)       │
│ Journal  │  ── or ──                                         │
│ Catch    │  Tailor canvas: artifact tabs                     │
│ Jobs     │            + INLINE Asks panel (form/behavioral)  │
│ Fit  ●   │                                                   │
│ Tailor   │  Handoff: unchanged consumables                   │
│ Handoff  │                                                   │
└──────────┴──────────────────────────────────────────────────┘
```

### Fit panel role

Gap-driven asks → fill-from-store or create-once → **unlock continue**. Keeps `gj_fit_approved` meaningful: approve means gaps/asks were faced, not skipped silently.

### Tailor panel role

Form / behavioral / QA asks **beside** artifact tabs → draft from store → edit → **file sticky** into durable store. MD/TSV handoff remains consumable export only — not the home of answers.

### Demote / do not add in C0

- Primary nav item “Asks” or “Forms”.  
- Separate full-screen Asks product.  
- Hiding Asks only inside Advanced/raw JSON.

## Existing store gaps (fact)

| Today | Gap |
|-------|-----|
| `JournalData` | skills / experiences / education / raw_* — **no durable sticky prompt answers** |
| `TailoredApplication.qa_answers` | **Ephemeral** per tailor package — session/artifact draft, not reuse store |

Phase C closes the gap: sticky answers live with the journal/store; tailor QA drafts may still exist as working copy, then **file** into durable entities.

## Store growth model

Entities (logical; persistence may be journal JSON keys or sibling tables — DevBot chooses thin, durable, round-trip safe per Decision 0002 spirit):

### Ask

| Field | Intent |
|-------|--------|
| `id` | Stable id |
| `job_id` / posting ref | Scoped to this application when identified |
| `prompt_text` | What the form/posting/gap asked |
| `source` | `fit_gap` \| `posting_form` \| `behavioral` \| `operator` |
| `status` | `open` \| `drafted` \| `filed` \| `dismissed` |
| `mapped_fact_refs` | Links to experience/skill/education/sticky ids |

### StickyAnswer

| Field | Intent |
|-------|--------|
| `id` | Stable id |
| `prompt_fingerprint` / normalized ask text | Reuse key across jobs |
| `answer_text` | Operator-approved wording |
| `category_id` / tags | Growing schema |
| `source_ask_ids` | Provenance |
| `updated_at` | Maintenance along path |

### Category / tags

| Field | Intent |
|-------|--------|
| `id` / `name` | e.g. leadership, on-call, visa, salary-band, “why us” |
| `created_from` | First create-once that minted it |
| Schema **grows** | New category allowed at create-once — no fixed enum wall |

### Map ask → fact

1. Match sticky by fingerprint / semantic near-match → **reuse chip**.  
2. Else match journal experience/skill/education → draft from fact.  
3. Else **empty → create-once** (no hallucinated sticky).  
4. Ambiguous → **needs-judgment**.

## Page → backend mapping (C delta)

| Place | Backend (add) |
|-------|----------------|
| Fit | identify asks from gaps; map→store; gate approve on faced asks |
| Tailor | list form/QA asks; draft; **durable file** sticky into journal/store |
| Journal (later) | browse stickies / categories — optional, not C0 required chrome |
| Handoff | unchanged consumables; may *include* filed answers in seed text if already in package — still never submit |
| CLI | identify / fill / create / file / list — Advanced expander |

## States (binding)

| State | Copy pattern |
|-------|----------------|
| Empty | “No asks for this job.” + Identify CTA |
| Loading | “Identifying…” / “Filing sticky…” — CTA disabled |
| Error | “FAIL — could not file sticky. Next: retry / check journal write.” |
| Needs judgment | “REVIEW — two stickies match this ask. Pick one or edit.” |

## Visual system

Reuse [04-VISUAL-SYSTEM.md](04-VISUAL-SYSTEM.md): READY / FAIL / REVIEW chips; one primary CTA; Asks panel is a bordered container, not a new page chrome language.
