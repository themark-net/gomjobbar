# Phase G — Operator journey: Unified capture

**Status:** Design DoD 2026-09-18 PT  
**Issue:** https://github.com/themark-net/gomjobbar/issues/9  
**Tip base:** ≥ `abf7396` (Phase F shipped — Decision 0018)  
**Supersedes:** prior “one-path Catch→Jobs only” framing for *this* phase — mailbox→Jobs stays; intake becomes **one home → one store**.

**Goal:** Voice notes, photos of docs, PDFs, random files, and email land in **one inbox/store** from a **user-space home** inside the closed loop. Downstream stages consume that store — no Catch vs Import vs Asks intake silos.

---

## Binding thesis (carry forward)

| Lock | Detail |
|------|--------|
| Pipeline is the product | `Poll → Distill → Jobs(leads) → Fit → Tailor → Handoff` |
| UI default | Operator walks the process in Streamlit |
| CLI first-class | Same stages; Advanced + parity tests |
| HITL | Never auto-submit (Decision 0006) |
| career-ops sacred RO | Write only consumable tracker/seeds (Decision 0005) |
| Preserve C–F | Inline Asks; near→Pick; mailbox leads primary on Jobs |

**Phase G owns:** reshape **intake** into unified capture home + store + capture→store compute. **Do not** delete the closed loop.

---

## Happy path (UI default)

| Step | Place | Operator sees | Control | PASS | FAIL |
|------|-------|---------------|---------|------|------|
| 1 | **Capture / Home** | Drop zone + inbox list | Drop / upload / record / **Poll email** | Item appears in **unified inbox** (`kind` chip; status `landed`) | FAIL + next (path / permissions / IMAP / format). Prior store unchanged. |
| 2 | Capture / Home | Inbox row ready for compute | **Process** (or auto-queue when compute READY) | Status → `processing` → `stored` (text/blob extracted into store record) | FAIL compute tier + next (Setup Retest / leave smoke / raise limits / retry). Item stays `landed` or `needs_judgment`. |
| 3 | Capture → Distill consume | Review gate for job-forward / experience extract | Confirm + **Apply to journal** | Experiences and/or `job_leads` land; inbox item `consumed` (or linked). CTA **Continue to Jobs** when L>0 | FAIL if not confirmed / write failed — store write FAIL copy; item not marked consumed |
| 4 | Jobs | Mailbox leads primary (Phase D) | Use this lead | Current job set; Fit unlocked | Unchanged D behavior |
| 5 | Fit → Tailor → Handoff | Asks / near Pick / handoff (C–F) | existing | Stickies may cite capture evidence ids — never auto-submit | — |

CLI remains first-class for land / list / process / apply / status (Advanced expander + tests).

---

## Capture kinds (one place)

| Kind | How it lands | Compute → store |
|------|--------------|-----------------|
| **voice** | Mic / audio file drop | STT → text blob + audio ref |
| **photo** | Image drop (doc photo) | OCR → text blob + image ref |
| **pdf** | PDF drop | Extract text (+ page notes) |
| **file** | Random file (MD/DOCX/txt/…) | Importer path → text / structured seed |
| **email** | Poll Catchbox (IMAP) | Existing catch ingest → raw + distill path |

All become **CaptureItems** in the same inbox/store. Product copy: “Landed in inbox” — not “Imported to Import silo” vs “Caught in Catchbox silo.”

---

## Empty / loading / error / needs-judgment

### Capture / Home — drop zone

| State | Copy / behavior |
|-------|-----------------|
| **Empty** | “Nothing in your inbox yet. Drop a voice note, photo, PDF, or file — or Poll email.” Primary: drop zone focus; secondary **Poll email**. |
| **Loading (land)** | “Landing in inbox…” |
| **Error (land)** | FAIL — could not land capture. Next: check path / format / size / IMAP. |
| **User-space home FAIL** | FAIL user-space home — cannot open journal/store at `<path>`. Next: Setup / `JOURNAL_DB_PATH` / permissions. |

### Inbox list

| State | Copy / behavior |
|-------|-----------------|
| **Empty** | Same as home empty — one message, not three tab empties. |
| **landed** | Kind chip + title/snippet + **Process** (if compute needed). |
| **processing** | “Processing capture (compute tier)…” — CTA disabled. |
| **stored** | READY to review / Apply toward journal or Jobs. |
| **needs_judgment** | REVIEW — extraction thin / ambiguous; edit text or retry compute. |
| **consumed** | Linked to journal experiences / job_leads / sticky evidence; still browsable. |
| **Store write FAIL** | FAIL store write — could not save capture to unified store. Next: retry; check disk/path; item not marked stored. |

### Compute tier (capture→store)

| State | Copy / behavior |
|-------|-----------------|
| **READY** | Process enabled; LM/OCR/STT path available. |
| **Smoke / budget / timeout** | FAIL compute tier — capture→store blocked (smoke / budget / timeout). Next: Setup → Retest; unset `GOMJOBBAR_SMOKE` / raise `LLM_MAX_CALLS` or `LLM_TIMEOUT_SEC`; or use offline extract where allowed (PDF text layer / no-LM path). |
| **Offline stub honesty** | If text-layer PDF / local extract works without LM: REVIEW caption “offline / compute-limited extract — not full LM quality” — do not silent-pass as full tier. |

### Distill / Apply (consume inbox → closed loop)

| State | Copy / behavior |
|-------|-----------------|
| **No stored items** | “Inbox has nothing ready to apply. Land + Process first.” |
| **Preview** | Show proposed experiences + job_leads from selected/stored items (email path retains Phase D lead list). |
| **After Apply L>0** | “**L mailbox leads ready on Jobs.**” Primary: **Continue to Jobs**. |
| **Asks path** | Creating/filing stickies unchanged on Fit+Tailor; optional “attach capture evidence” later — not required to block G if store ids exist. |

---

## What this replaces (mental model)

| Before (silos) | After (unified) |
|----------------|-----------------|
| Catch → Import file tab | Drop zone kind=`file`/`pdf` |
| Catch → Catchbox tab | Poll email → kind=`email` in same inbox |
| Catch → Distill tab as separate identity | **Consume** action on inbox (preview + Apply) |
| Asks store as unrelated pile | Same user-space store family; Asks remain inline C–F; capture evidence can link |
| Phase F bolted FAIL captions only | Real home + store writes + capture compute tier |

---

## Natural loop strip reading

Loop stays Setup ▸ Seed ▸ Job ▸ Fit ▸ Tailor ▸ Handoff. **Seed / intake** is satisfied by unified Capture home — not “must Import XOR Poll.” Job stage still fed by mailbox leads first (Phase D).

---

## Success check (founder)

1. From **one** Capture/Home place: land a PDF, a photo (or stub), a file, and Poll email — all appear in **one inbox**.  
2. Process → store (compute tier operate-or-FAIL).  
3. Apply distill from inbox → mailbox leads on Jobs (Phase D path intact).  
4. Fit → Tailor → Handoff still works; Asks near→Pick preserved; never auto-submit.  
5. CLI can land/list/process the same items.
