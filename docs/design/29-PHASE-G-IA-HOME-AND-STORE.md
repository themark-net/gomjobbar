# Phase G — IA: Capture/Home + unified store

**Status:** Design DoD 2026-09-18 PT  
**Base IA:** Phase A–F (`02`, `08`, `13`, `19`, `24`)  
**Issue:** #9

## Placement lock (G0)

| Decision | Detail |
|----------|--------|
| **One Capture / Home place** | Primary nav: reshape **Catch** → **Capture** (title “Capture / Home”). Same url_path `catch` OK to avoid churn — product chrome says Capture. |
| **No second intake nav** | Do **not** add Import / Voice / Email as sibling primary places. |
| **Drop zone + inbox** | Main canvas = land controls + unified inbox list + consume (Distill/Apply). |
| **Asks stay INLINE** | Fit+Tailor (Phase C–F). Do not move Asks into Capture as primary. |
| **Jobs unchanged priority** | Mailbox leads → URL → Discover (Phase D). |
| **Shell chrome** | Today / Setup / Journal / **Capture** / Jobs / Fit / Tailor / Handoff — no new unrelated shell. |

```
┌─────────────────────────────────────────────────────────────┐
│ Gom-Jobbar   loop: Setup ▸ Seed ▸ Job ▸ Fit ▸ Tailor ▸ Handoff │
│              [never auto-submit]              user · LM chip  │
├──────────┬──────────────────────────────────────────────────┤
│ Today    │  CAPTURE / HOME                                  │
│ Setup    │  ┌─ Drop zone (voice · photo · PDF · file) ────┐ │
│ Journal  │  │ [ Poll email ]                              │ │
│ Capture● │  └─────────────────────────────────────────────┘ │
│ Jobs     │  Unified inbox (all kinds)                       │
│ Fit      │  · process (compute) · review · Apply → journal  │
│ Tailor   │  Downstream: Jobs leads · Fit/Tailor Asks (C–F)  │
│ Handoff  │                                                  │
└──────────┴──────────────────────────────────────────────────┘
```

### Demote / remove as silos

- Equal peer tabs **Import file | Catchbox | Distill** as three products.  
- Copy that says “go Import” vs “go Catchbox” as separate homes.  
- Session-only uploads that never hit the unified store.

Distill/Apply remains a **section or expander** on Capture (consume path), not a competing identity.

---

## Unified store model

### CaptureItem (inbox/store record)

| Field | Intent |
|-------|--------|
| `id` | Stable id |
| `kind` | `voice` \| `photo` \| `pdf` \| `file` \| `email` |
| `status` | `landed` \| `processing` \| `stored` \| `needs_judgment` \| `consumed` \| `failed` |
| `title` / `snippet` | Operator-facing list text |
| `blob_ref` / `path` | Raw bytes location (journal-adjacent or content-addressed — DevBot thin choice) |
| `text_extract` | Post-compute text (STT/OCR/PDF/importer) |
| `provenance` | source (upload / imap Message-ID / mic), timestamps, dedupe key |
| `compute_tier` | `full` \| `offline_stub` \| `blocked` + reason |
| `links` | Optional: `experience_ids`, `job_lead_urls`, `sticky_ids`, `ask_ids` after consume |
| `error` / `next_hint` | Operate-or-FAIL fields |

### Relationship to existing journal piles

| Existing | Phase G rule |
|----------|--------------|
| `raw_catches` | Email land writes CaptureItem(`email`) **and** may keep/bridge raw_catch row for distill compatibility — one inbox UX; no orphan Catchbox-only UI. |
| Import → experiences | File/PDF/photo/voice **Process** fills `text_extract`; **Apply** may mint experiences (same as distill apply) — not a separate Import product. |
| `job_leads` | Still produced by distill/apply from email (and eligible file text with URLs) — Phase D Jobs list unchanged. |
| Stickies / asks | Phase C–F store remains; Capture does not replace Asks panels. Optional link CaptureItem → sticky evidence by id. |
| User-space home | Journal DB path **is** the home root; Capture inbox lives there (or sibling key). Phase F FAIL copy becomes real gate. |

### Write path (binding)

1. **Land** → insert CaptureItem `landed` (durable).  
2. **Process** → compute tier → `stored` or `needs_judgment` / `failed`.  
3. **Apply / consume** → journal mutations (experiences, job_leads) + mark `consumed` + links.  
4. Any persistence miss → **FAIL store write**; do not claim stored/consumed.

---

## How each modality lands

| Modality | Land | Process | Consume |
|----------|------|---------|---------|
| Voice | Upload/record → blob | STT → `text_extract` | Apply → experience/raw note; optional sticky draft later |
| Photo | Image upload | OCR → `text_extract` | Same |
| PDF | File upload | Extract → `text_extract` | Same; CV import path folds in |
| Random file | Upload (MD/DOCX/…) | Existing importers → text/structured | Merge/replace rules stay HITL confirm |
| Email | Poll IMAP | Catch ingest + distill preview | Apply → experiences + job_leads (D) |

---

## Compute tier (capture→store)

Design defines operator-visible tiers — DevBot wires to job_control / existing extractors:

| Tier | When | Operator |
|------|------|----------|
| **Full** | LM/OCR/STT available; budget OK | Process → stored |
| **Offline / limited** | Text-layer PDF, local import, no LM | REVIEW honesty caption; allow stored with `compute_tier=offline_stub` |
| **Blocked** | Smoke, budget, timeout, missing tool | FAIL compute tier + Next (Setup) — item stays landed |

Reuse Phase F bolted copy patterns; extend to **capture→store**, not only Fit/Tailor score.

---

## Page → backend mapping (G delta)

| Place | Backend |
|-------|---------|
| Capture / Home | `capture.land_*` / upload handlers; list inbox; process; apply/consume |
| Catchbox poll | Same IMAP poll — writes unified inbox (+ bridge raw_catches) |
| Importers | Called from Process/Apply for file/pdf — not a separate page product |
| Distill | Preview/apply over selected inbox items (email-primary; extend safely) |
| Jobs | Unchanged leads read |
| Fit/Tailor Asks | Unchanged C–F; optional evidence link |
| Setup | User-space home path + compute tier Retest |
| CLI | `capture land|list|process|apply|status` (names flexible) + Advanced |

---

## Nav / Today deltas

| Place | Change |
|-------|--------|
| Today | Next CTA prefers “Land something in Capture” when inbox empty; “Review inbox / Apply” when stored>0; Jobs when leads>0 |
| Journal | Still seed readiness view — may show counts from unified store; not a second drop zone |
| Loop strip | Seed actionable via Capture home |

---

## States (binding copy)

| State | Copy pattern |
|-------|----------------|
| Empty inbox | “Nothing in your inbox yet. Drop … or Poll email.” |
| Landed | kind chip · landed · Process |
| Processing | “Processing capture (compute tier)…” |
| Stored | READY · review / Apply |
| Needs judgment | REVIEW — extraction thin/ambiguous. Edit or retry. |
| User-space home FAIL | FAIL — user-space home … Next: … |
| Store write FAIL | FAIL — store write … Next: … |
| Compute tier FAIL | FAIL/REVIEW — compute tier (capture→store) … Next: … |

## Visual system

Reuse `04-VISUAL-SYSTEM.md`: READY / FAIL / REVIEW; one primary CTA per region; drop zone is the hero — not three equal tabs.
