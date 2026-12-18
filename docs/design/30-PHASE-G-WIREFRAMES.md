# Phase G — Wireframes (Capture/Home · unified inbox · compute)

**Status:** Design DoD 2026-09-18 PT  
**Streamlit-mappable.** Reshape `page_catch` into Capture/Home. No new sidebar sibling for Import/Voice.

---

## 1. Capture / Home — empty

```
┌─ Capture / Home ────────────────────────────────────────────┐
│ Land anything here — one inbox for the closed loop.         │
│                                                             │
│ ┌─ Drop zone ─────────────────────────────────────────────┐ │
│ │  Drop voice · photo · PDF · file                        │ │
│ │  or click to choose                                     │ │
│ └─────────────────────────────────────────────────────────┘ │
│ [ Poll email ]   Advanced: CLI capture …                    │
│                                                             │
│ Inbox                                                       │
│ Nothing in your inbox yet. Drop a voice note, photo, PDF,   │
│ or file — or Poll email.                                    │
└─────────────────────────────────────────────────────────────┘
```

Primary affordance = drop zone. Poll is secondary, same page — not a rival tab product.

---

## 2. Home — after land (mixed kinds)

```
┌─ Capture / Home ────────────────────────────────────────────┐
│ ┌─ Drop zone ─────────────────────────────────────────────┐ │
│ │  Drop more…                                             │ │
│ └─────────────────────────────────────────────────────────┘ │
│ [ Poll email ]                                              │
│                                                             │
│ Inbox · 4 items                                             │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ 🎤 voice  landed   “standup note.m4a”     [ Process ]   │ │
│ │ 🖼 photo  stored   “offer letter crop”    [ Review ]    │ │
│ │ 📄 pdf    stored   “resume.pdf”           [ Apply… ]    │ │
│ │ ✉ email  stored   “Senior Go @ …”        [ Apply… ]    │ │
│ └─────────────────────────────────────────────────────────┘ │
│ [ Preview apply selected ]←primary when ≥1 stored           │
└─────────────────────────────────────────────────────────────┘
```

Kind chips required. Status chips: landed / processing / stored / needs_judgment / consumed / failed.

---

## 3. Compute tier — processing

```
│ 🎤 voice  processing   “standup note.m4a”                   │
│ Processing capture (compute tier)…                          │
│ [ Process ] disabled                                        │
```

---

## 4. Compute tier — FAIL

```
│ FAIL compute tier — capture→store blocked (smoke mode /     │
│ budget / timeout / missing STT|OCR).                        │
│ Next: Setup → Retest; unset GOMJOBBAR_SMOKE / raise         │
│       LLM_MAX_CALLS or LLM_TIMEOUT_SEC; retry Process.      │
│ Item left landed — not marked stored.                       │
│ [ Open Setup ]←primary   [ Retry Process ]                  │
```

---

## 5. Offline / limited extract (honesty)

```
│ 📄 pdf  stored · offline stub                               │
│ REVIEW — offline / compute-limited extract — not full LM    │
│ quality. Text layer used.                                   │
│ [ Apply… ]  [ Reprocess with full tier ]                    │
```

---

## 6. Needs judgment

```
│ 🖼 photo  needs_judgment                                    │
│ REVIEW — OCR thin / ambiguous. Edit extract or retry.       │
│ ┌ extract ────────────────────────────────────────────────┐ │
│ │ (editable text)                                         │ │
│ └─────────────────────────────────────────────────────────┘ │
│ [ Save extract ]←primary   [ Retry Process ]  [ Dismiss ]   │
```

---

## 7. Preview apply (consume → journal / leads)

```
┌─ Apply from inbox ──────────────────────────────────────────┐
│ Selected: resume.pdf · email “Senior Go @ …”                │
│ Proposed: 2 experiences · 1 job lead                        │
│  · Lead: Senior Go Engineer → https://…  [load_status]      │
│ ☐ I reviewed this preview (required)                        │
│ [ Apply to journal ]←primary   [ Cancel ]                   │
└─────────────────────────────────────────────────────────────┘
```

After PASS with L>0:

```
│ PASS · experiences added · 1 mailbox lead ready on Jobs.    │
│ [ Continue to Jobs ]←primary                                │
```

---

## 8. User-space home FAIL

```
│ FAIL user-space home — cannot open journal/store at <path>. │
│ Next: fix JOURNAL_DB_PATH or permissions, then Retest on    │
│       Setup. Prior drafts elsewhere are unchanged.          │
│ [ Open Setup ]←primary                                      │
│ Drop zone disabled until home READY.                        │
```

---

## 9. Store write FAIL

```
│ FAIL store write — could not save capture to unified inbox. │
│ Next: retry; check disk space and journal path; item not    │
│       marked stored/consumed.                               │
│ [ Retry ]←primary                                           │
```

---

## 10. Loading states

| Action | Copy |
|--------|------|
| Land upload | “Landing in inbox…” |
| Poll | “Polling inbox…” |
| Process | “Processing capture (compute tier)…” |
| Apply | “Applying to journal…” |

CTA disabled while loading. Operate-or-FAIL on completion.

---

## 11. Today card (delta)

```
│ Next: Land a capture in Capture / Home — or Poll email.     │
│ [ Go to Capture ]←primary                                   │
```

When stored>0:

```
│ Next: Review inbox and Apply — N items ready.               │
│ [ Go to Capture ]←primary                                   │
```

When leads>0 (unchanged D spirit):

```
│ Next: Pick a mailbox lead on Jobs.                          │
│ [ Go to Jobs ]←primary                                      │
```

---

## 12. Jobs empty (preserve D; Capture naming)

```
│ No mailbox leads yet. Land email in Capture (Poll) and      │
│ Apply — or load a URL / Discover from career-ops.           │
│ [ Go to Capture ]←primary   secondary URL / Discover        │
```

---

## 13. Asks no-job (Phase E — naming only)

```
│ No job in scope. Load a mailbox lead (Jobs) — or Poll→Apply │
│ on Capture.                                                 │
│ [ Go to Jobs ]←primary   [ Go to Capture ]                  │
```

---

## 14. CLI parity sketches

```text
$ uv run gomjobbar capture land USER --file ./note.pdf
PASS  cap_01  pdf  landed

$ uv run gomjobbar capture list USER
cap_01  pdf    stored   note.pdf
cap_02  email  stored   Senior Go @ …

$ uv run gomjobbar capture process USER --id cap_01
PASS  stored  compute=full

$ uv run gomjobbar capture process USER --id cap_99
FAIL  compute tier — … Next: Setup Retest / …

$ uv run gomjobbar capture apply USER --ids cap_01,cap_02 --confirm
PASS  experiences+=2  job_leads+=1
```

Advanced expander on Capture cites the same commands.

---

## Binding UI rules

1. **One** drop zone home — not Import vs Catchbox vs Distill peer tabs.  
2. Poll email lives on the same page.  
3. Distill/Apply is consume of inbox, not a separate product identity.  
4. Empty / loading / error / needs-judgment explicit.  
5. One primary CTA per region.  
6. Product copy only — operate-or-FAIL.  
7. Preserve Fit+Tailor Asks chrome (C–F); do not relocate Asks here.
