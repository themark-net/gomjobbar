# Phase C — Wireframes (Streamlit-mappable)

**Status:** Design DoD 2026-09-16  
**Base:** [03-WIREFRAMES.md](03-WIREFRAMES.md) Fit + Tailor screens — **extend in place**, do not replace shell.

Layout language unchanged: page header · primary column · aside · advanced collapsed.  
Asks = bordered panel / column, not a new primary place.

---

## 1. Fit — score + INLINE Asks panel

```
┌─ Fit review ─────────────────────────────────────────────────┐
│ Job: Senior SRE @ Acme                                       │
│                                                              │
│ Score   78 / 100     confidence  medium                      │
│ Evidence (scroll) …                                          │
│                                                              │
│ ┌─ Asks for this job (gap-driven) ─────────────────────────┐ │
│ │ Status: 2 open · 1 filled from store · 0 needs judgment  │ │
│ │                                                          │ │
│ │ ○ Public cloud cert cited?                               │ │
│ │   Store: MISS                                            │ │
│ │   [ Create once… ]   [ Dismiss ask ]                     │ │
│ │                                                          │ │
│ │ ○ Incident leadership example                            │ │
│ │   [chip] From store · Sticky · “Led on-call …”           │ │
│ │   [ Use this ] [ Edit draft ] [ Create different… ]      │ │
│ │                                                          │ │
│ │ ⚠ REVIEW — two stickies match “scale story”              │ │
│ │   [ Pick A ] [ Pick B ] [ Edit ]                         │ │
│ │                                                          │ │
│ │ Empty: No asks identified. [ Identify asks ]             │ │
│ │ Loading: Identifying asks…                               │ │
│ │ FAIL: Could not map asks. Next: retry / continue w/ warn │ │
│ └──────────────────────────────────────────────────────────┘ │
│                                                              │
│ HITL  [ Approve & continue to tailor ]  ← gated if opens    │
│       [ Re-run score ]  [ Pick another job ]                 │
│ ▸ Advanced: raw score JSON · CLI asks identify/fill          │
└──────────────────────────────────────────────────────────────┘
```

**Rules**

- Primary Approve stays HITL. Open gap-asks → block or explicit “continue with open asks” warning so `gj_fit_approved` stays meaningful.  
- One primary CTA. Create-once opens dialog (below).  
- Reuse chip always shows source label (“From store”).

---

## 2. Tailor — artifacts + INLINE Asks panel

```
┌─ Tailor review ──────────────────────────────────────────────┐
│ Artifacts for Senior SRE @ Acme                              │
│                                                              │
│ ┌─ left / main ──────────────┬─ Asks (form / behavioral) ──┐ │
│ │ Tabs: Resume MD | Synth    │ Status: 3 asks · 1 sticky   │ │
│ │       Cover | QA drafts    │                              │ │
│ │                            │ ○ Why this company?          │ │
│ │ [markdown preview]         │   [chip] Sticky · cat: why-us│ │
│ │                            │   draft box (editable)       │ │
│ │                            │   [ File sticky ] [ Revert ] │ │
│ │                            │                              │ │
│ │                            │ ○ Tell me about a conflict   │ │
│ │                            │   Store: MISS                │ │
│ │                            │   [ Create once… ]           │ │
│ │                            │                              │ │
│ │                            │ ○ Years with Kubernetes      │ │
│ │                            │   Draft from Experience · …  │ │
│ │                            │   [ Use ] [ Edit ] [ File ]  │ │
│ └────────────────────────────┴──────────────────────────────┘ │
│                                                              │
│ Status: READY for handoff / FAIL partial / REVIEW asks       │
│ [ Approve artifacts ]  [ Re-run tailor ]  [ Back to fit ]    │
│ ▸ Advanced: raw package JSON · CLI asks file/list            │
└──────────────────────────────────────────────────────────────┘
```

**Rules**

- Asks sit **beside** artifact tabs (two-column when width allows; stacked on narrow).  
- `qa_answers` in package = working drafts. **File sticky** = durable journal/store write.  
- Approve artifacts does not imply employer submit. Filing sticky ≠ submit.  
- MD/TSV handoff remains export-only.

---

## 3. Create-once + categorize dialog

```
┌─ Create once ────────────────────────────────────┐
│ Ask: “Public cloud cert cited?”                  │
│                                                  │
│ Answer                                           │
│ [ multiline                                   ]  │
│                                                  │
│ Category  [ cloud-cert ▾ ]  or New: [________]   │
│ Tags      [ aws ] [ exam ]                       │
│                                                  │
│ Files into durable career store (journal).       │
│ Not session-only. Not auto-submit.               │
│                                                  │
│ [ Save sticky ]     [ Cancel ]                   │
│ FAIL: write failed — next: retry / check path    │
└──────────────────────────────────────────────────┘
```

Schema grows: New category is first-class. No “dump to raw_text only” as the happy path.

---

## 4. Sticky reuse chip (component)

```
┌ chip ──────────────────────────────────────────┐
│ From store · Sticky · leadership               │
│ “Led P1 incident bridge for 14h; RCA owned…”   │
│ Used on: 2 prior asks · updated 2026-09-10 PT  │
└────────────────────────────────────────────────┘
```

States: default · selected · stale-hint (optional caption) · conflict → escalate to REVIEW.

---

## 5. Maintenance along path (not a separate chore)

Operator never leaves Fit/Tailor to “go update the journal” for C0:

| Action | Where |
|--------|--------|
| Create + categorize | Create-once dialog from Fit or Tailor |
| Edit sticky wording | Draft box → File sticky |
| Dismiss false ask | Fit Asks row |
| See growth | Caption: “Store: N stickies · M categories” on Tailor Asks header |

Optional later (Journal): library browse — not drawn as primary C0 chrome.

---

## 6. CLI Advanced expander (first-class, secondary chrome)

On Fit and/or Tailor (and Setup/Today if already present):

```
▸ Advanced — CLI (same Asks path)
  asks identify --job <id>
  asks fill --from-store
  asks create --category <name> --text "…"
  asks file
  asks list
```

Do not demote CLI. Do not make CLI the only way to file stickies.

---

## Interaction rules (Phase C add)

1. Operate-or-FAIL on Identify / File / Create — no dead buttons.  
2. Loading disables File / Approve that depend on the in-flight write.  
3. Errors in-panel with next — not toast-only.  
4. Needs-judgment uses REVIEW chip (amber), never silent pick.  
5. Handoff screen unchanged from Phase A/B wireframe 8.
