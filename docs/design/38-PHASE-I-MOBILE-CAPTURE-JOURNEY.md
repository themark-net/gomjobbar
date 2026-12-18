# Phase I — Operator journey: Mobile-first capture

**Status:** Design DoD 2026-09-19 PT  
**Issue:** https://github.com/themark-net/gomjobbar/issues/13  
**Tip base:** ≥ `ba5dd5c6a8e06189cc98f1affa05c922c49a6333` (Phase H SHIP — Decision 0020 Fill packs)  
**Extends:** Phase G unified capture store — phone is a **land modality**, not a second product.

**Goal:** Phone as **primary client** for voice notes, photos of docs, and PDFs into the Phase G unified capture store. After land, operator continues on the **one** Catch→Jobs path (Process → Distill/Apply → mailbox leads → Jobs what’s-next). Does **not** create a second navigation world.

---

## Binding thesis (carry forward)

| Lock | Detail |
|------|--------|
| Pipeline is the product | `Capture(land) → Process → Distill/Apply → Jobs(leads) → Fit → Tailor → Handoff` (+ packs) |
| Phone | Primary **capture** modality — land CaptureItems into same store |
| Streamlit | **Lab / operator shell** — Poll, review inbox, Distill/Apply, Jobs, Fit, Tailor, Handoff, packs |
| CLI | First-class land/list/process/apply (+ packs); Advanced + parity |
| HITL | Never auto-submit (Decision 0006) |
| career-ops sacred RO | Decision 0005 |
| Preserve G + H + C–F | Unified store; Fill packs; Asks/near→Pick; mailbox Jobs |
| Scrapers / fuzzy | Frozen / PARK |
| One-path | Mobile **feeds** Catch→Jobs — does not fork it |
| Operate-or-FAIL | Land / auth / sync either work or FAIL + next |

**Phase I owns:** mobile capture journey, one-path IA lock, thin client recommendation, DevBot handoff. **Do not** ship a second Jobs/Fit app, scrapers, fuzzy, auto-submit, or Flutter career-system resurrection.

---

## Happy path (phone → store → Catch→Jobs)

| Step | Place | Operator sees | Control | PASS | FAIL |
|------|-------|---------------|---------|------|------|
| 1 | **Phone — Capture** | Record / camera / file pick | Capture voice · photo · PDF · file | Local staging READY (or direct upload) | FAIL device permission / format / size — next: grant mic/camera or pick smaller file |
| 2 | **Phone — Land** | “Landing in inbox…” | **Land** (POST to land API / write shared store) | CaptureItem `landed` in **same** Phase G store; kind chip; provenance=`mobile` | FAIL land — auth / network / home unwritable / store write. Item **not** claimed landed. Prior store unchanged. |
| 3 | **Phone — Confirm (thin)** | “Landed. Continue in Jobbar lab to Process → Jobs.” | Optional thin **inbox peek** (last N landed) — **not** a Jobs home | Operator knows land succeeded; CTA points to lab path, not a second Fit | Peek FAIL (offline) → still show land PASS if write confirmed; peek is secondary |
| 4 | **Streamlit Capture/Home** (lab) | Same unified inbox — mobile item appears with other kinds | **Process** (compute tier) | `stored` / `needs_judgment` / honest offline stub | Unchanged G: FAIL compute tier; item stays landed |
| 5 | Capture — Distill/Apply | Preview experiences + job_leads | Confirm + **Apply to journal** | Experiences and/or `job_leads`; item `consumed`; **Continue to Jobs** when L>0 | Unchanged G consume FAIL |
| 6 | Jobs → Fit → Tailor → Handoff (+ packs) | One-path closed loop (D–H) | existing | Never auto-submit; packs extend Handoff | Unchanged |

CLI remains first-class: `capture land` from file (fixture parity with phone land payload) + list/process/apply.

---

## One-path lock table (binding)

| Claim | PASS means | FAIL / forbidden |
|-------|------------|------------------|
| **Same store** | Phone land creates CaptureItem with same schema (`kind`, `status=landed`, provenance) as desktop drop | Parallel “mobile journal” or phone-only inbox |
| **Same inbox UX** | Streamlit Capture/Home lists mobile-landed items beside email/pdf/file | Separate “Mobile” product tab as rival home |
| **One Catch→Jobs** | After land, Process → Distill/Apply → Jobs leads is the only what’s-next for closed loop | Phone screen titled Jobs / Fit / Tailor / Handoff / Packs as primary nav |
| **Streamlit = lab shell** | Copy and IA treat Streamlit as operator lab for review + closed loop — not “the phone app” | Framing Streamlit as finished mobile product |
| **Thin client** | PWA or companion whose job is **land** (+ optional peek) | Full second app with its own nav world |
| **HITL** | Land ≠ Process ≠ Apply ≠ Submit | Auto-process / auto-apply / auto-submit from phone |
| **Preserve H packs** | Packs still assemble on Handoff in lab | Packs UI resurrected on phone in Phase I |

---

## Capture kinds from phone

| Kind | How it lands on phone | Store effect |
|------|----------------------|--------------|
| **voice** | Mic record or audio pick | CaptureItem `kind=voice`, blob_ref, provenance mobile |
| **photo** | Camera or gallery (doc photo) | `kind=photo` |
| **pdf** | Files / share sheet | `kind=pdf` |
| **file** | Files / share (MD/DOCX/…) | `kind=file` |
| **email** | **Not** primary on phone in I | Still Poll email in Streamlit lab (G) |

All become the **same** CaptureItems Phase G defined. Product copy: “Landed in inbox” — not “Saved to mobile journal.”

---

## Auth / sync (operator journey — DevBot picks thin mechanism)

Design specifies **journey + FAIL states**, not the wire protocol. Acceptable thin mechanisms (DevBot chooses one):

1. **HTTPS land API** on the operator host (token / shared secret / mutual local-only)  
2. **Same journal store** via local companion on LAN / tailnet / USB-adjacent path  
3. **Local companion daemon** that receives phone POST and writes CaptureItem

| State | Operator sees | Next |
|-------|---------------|------|
| **READY** | Connected / Land enabled | Capture → Land |
| **Auth FAIL** | FAIL auth — cannot land to Jobbar store | Re-pair / paste token / open companion; Land disabled |
| **Network FAIL** | FAIL land — unreachable host | Check VPN/LAN/companion; retry; optional local queue **only if** durable retry is honest (do not claim landed) |
| **Home FAIL** | FAIL user-space home — journal/store unwritable on host | Open Setup on lab; fix `JOURNAL_DB_PATH` / permissions |
| **Store write FAIL** | FAIL store write — not marked landed | Retry; check disk; do not duplicate-claim |
| **Conflict / duplicate** | REVIEW — same provenance/dedupe key already landed | Show existing id; do not double-insert silently |

**Queue honesty:** If phone queues offline, status must say **queued locally — not landed** until host ACK writes CaptureItem. Never show “Landed in inbox” for unacked queue.

---

## Empty / loading / error / needs-judgment

### Phone — capture home

| State | Copy / behavior |
|-------|-----------------|
| **Empty** | “Capture to your Jobbar inbox. Voice, photo, PDF, or file.” Primary: capture controls. Secondary: connection status chip. |
| **Loading (land)** | “Landing in inbox…” — Land disabled until done |
| **Error (land)** | FAIL land — … Next: … Item not claimed landed. |
| **PASS land** | “Landed in inbox.” Caption: “Continue in Jobbar lab: Process → Apply → Jobs.” Optional peek of last lands. |
| **Auth / offline** | FAIL or REVIEW connection — Land disabled or queue-honest |

### Streamlit Capture/Home (unchanged spine + mobile provenance)

| State | Copy / behavior |
|-------|-----------------|
| Inbox row from phone | Kind chip + `mobile` provenance + same status machine as G |
| Empty | Unchanged G empty copy |
| Process / needs_judgment | Unchanged G |

Phone does **not** own Process/Apply in Phase I (may show “open lab” only). Optional later: thin Process trigger — **not** required for I DoD; if shipped, must use same compute tier FAIL honesty.

---

## What this replaces (mental model)

| Before | After (Phase I) |
|--------|-----------------|
| Capture only via Streamlit drop / Poll | Phone is primary **land** modality; Streamlit still lands + Polls |
| Risk of “mobile Jobs app” | Capture-only thin client → one store → one Catch→Jobs path |
| Streamlit = implied finished product | Streamlit = **lab/operator shell** |
| Flutter career-system as mobile vision | **Rejected** as product framing; thin PWA/companion only |

---

## Natural loop strip reading

Loop stays Setup ▸ Seed ▸ Job ▸ Fit ▸ Tailor ▸ Handoff. **Seed / intake** satisfied by Capture land from **phone or lab**. Job stage still fed by mailbox leads first (Phase D). Phone does not rebrand the loop strip.

---

## Success check (founder)

1. From phone: land a voice note, a doc photo, and a PDF — all appear in Streamlit Capture/Home **one inbox** with mobile provenance.  
2. In lab: Process → Apply → Jobs shows leads when applicable; Fit→Tailor→Handoff(+packs) still works.  
3. Phone has **no** Jobs/Fit/Tailor/Packs primary nav.  
4. Auth/network FAIL shows FAIL + next; never false “landed.”  
5. CLI can land equivalent fixture with same store semantics.  
6. Never auto-submit; scrapers/fuzzy still frozen.
