# Phase C — Asks journey (operator)

**Status:** Design DoD 2026-09-16  
**Integrates into:** Fit → Tailor → Handoff (adjacent panels). Does **not** redesign the closed-loop shell.

Pain this fixes: app-site fields + behavioral prompts + repeated asks already answered on the resume — operator retypes or loses answers every job.

## Process delta (one application prep)

```
… Job pick ──► Fit (score + gap-driven Asks) ──► Tailor (artifacts + form/QA Asks)
                                                      │
                                                      ▼
                         Handoff (local consumables) ◄── sticky answers already filed
```

Journal maintenance rides this path. No standalone “polish the journal” chore required for C0.

## Stages

| Stage | Operator goal | System does | Human must | Exit → |
|-------|---------------|-------------|------------|--------|
| **Fit · Identify asks** | See what this job is missing from store | From score gaps + posting signals → candidate Asks list | Review list; dismiss false asks | Fill or create |
| **Fit · Fill / create** | Close gaps that block honest continue | Map ask → store fact; draft; or open create-once | Accept draft, edit, or create + categorize | Unlock Fit approve (keeps `gj_fit_approved` meaningful) |
| **Tailor · Form / QA asks** | Answer posting/form/behavioral prompts beside artifacts | Draft from sticky store + journal; show reuse chips | Edit drafts; approve filing | File sticky → durable store |
| **File sticky** | Answer survives this session | Persist StickyAnswer + Category into journal/store | Confirm categorize on create-once | Reuse next job |
| **Handoff** | Same as Phase A/B | Emit MD/TSV/seeds only | Merge in career-ops; **human submit** | Done — store already grew |

## Two surfaces, one Asks path

| Moment | UI (default) | CLI (first-class option) |
|--------|--------------|---------------------------|
| Identify | Fit Asks panel (inline) | `asks identify --job …` (or prepare-stage flag) |
| Fill from store | Reuse chip → draft in panel | `asks fill --from-store` |
| Create-once | Dialog: text + category/tags | `asks create --category …` then file |
| File sticky | Confirm on Tailor approve / File answer | `asks file` → journal/store write |
| List / reuse | Chip + “from store” label | `asks list` / dump sticky |

UI wireframes: [09-PHASE-C-WIREFRAMES.md](09-PHASE-C-WIREFRAMES.md). CLI stays documented + Advanced expander — do not remove.

## Trust moments

1. **Fit Asks appear** — tied to *this* job’s gaps, not a generic questionnaire wall.  
2. **Reuse chip** — operator sees the prior sticky answer before editing.  
3. **Create-once + categorize** — schema grows in the open; no silent dump into `raw_*`.  
4. **File confirmation** — durable write, not session-only `qa_answers`.  
5. **Handoff unchanged** — Jobbar prepares; career-ops owns PDF/tracker/submit; sacred RO.

## States (every Asks surface)

| State | UX |
|-------|-----|
| **Empty** | “No asks identified for this job yet.” CTA: Re-scan gaps / Identify asks. |
| **Loading** | Disable primary; “Identifying asks…” / “Filing sticky…” |
| **Error** | FAIL + next (retry / edit / skip-with-warning). Keep prior drafts. |
| **Needs judgment** | Ambiguous map ask→fact, thin store, or conflicting stickies — amber REVIEW; human picks. |

## Recovery

| Situation | UX |
|-----------|-----|
| Store miss | Create-once CTA; do not fake a draft |
| Category unknown | Suggest tags; allow new category (schema grows) |
| File write FAIL | FAIL + next; do not mark Tailor approved as if filed |
| Fit asks incomplete | Block or warn on Approve — `gj_fit_approved` stays meaningful |
| career-ops path missing | Handoff still emits local consumables; sticky file is local journal/store |

## Success (founder mid Fit/Tailor)

See identified asks for this job → fill from store or create-once with category → see sticky reuse → store grows → Handoff still local consumables → CLI parity path noted.

## Parked (not this journey)

Standalone Asks library as primary nav; auto-submit of filed answers to employer sites; scrapers inventing asks from ATS.
