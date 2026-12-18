# Phase E — Wireframes (Asks miss-path)

**Status:** Design DoD 2026-09-18 PT  
**Base:** [09-PHASE-C-WIREFRAMES.md](09-PHASE-C-WIREFRAMES.md) — **extend miss rows + Fit gate**, do not replace shell.  
**Layout language unchanged:** page header · primary column · aside · advanced collapsed. Asks = bordered panel.

**Rule:** **One primary CTA** per miss row and on the Fit approve strip.

---

## 1. Fit — miss row (stickies exist) → Pick sticky primary

```
┌─ Fit review ─────────────────────────────────────────────────┐
│ Job: Senior SRE @ Acme                                       │
│ Score   78 / 100                                             │
│                                                              │
│ ┌─ Asks for this job (gap-driven) ─────────────────────────┐ │
│ │ Status: 1 open miss · 2 filed · Store: 4 stickies        │ │
│ │                                                          │ │
│ │ ○ Can you cite Go?                                       │ │
│ │   fit_gap · open · Store: MISS                           │ │
│ │   [ Pick sticky ]   [ Create once… ]   [ Dismiss ask ]   │ │
│ │     ▲ primary         secondary          secondary       │ │
│ │                                                          │ │
│ │ ○ Why this company?                                      │ │
│ │   [chip] From store · Sticky · “I care about …” · FILED  │ │
│ │   (preserved after Re-identify — sticky:sty_abc)         │ │
│ └──────────────────────────────────────────────────────────┘ │
│                                                              │
│ HITL  [ Approve & continue to tailor ]  ← clean if no open   │
│       or [ Continue with open asks ]  ← warn primary when    │
│          open miss remains (explicit acknowledge)            │
│ ▸ Advanced: CLI asks identify/fill --sticky-id/create/file   │
└──────────────────────────────────────────────────────────────┘
```

---

## 2. Fit — miss row (no stickies) → Create once primary

```
│ │ ○ Can you cite Go?                                       │ │
│ │   Store: MISS · Store: 0 stickies                        │ │
│ │   [ Create once… ]   [ Dismiss ask ]                     │ │
│ │     ▲ primary          secondary                         │ │
```

No Pick control when stickies=0 (avoids empty picker). Continue-with-warn stays on Fit approve strip only.

---

## 3. Pick sticky dialog

```
┌─ Pick sticky ────────────────────────────────────┐
│ Ask: “Can you cite Go?”                          │
│ Bind by sticky id — not fuzzy text match.        │
│                                                  │
│ ○ sty_a1  · leadership · “Led P1 bridge…”        │
│ ○ sty_b2  · cloud-cert · “AWS SAA …”             │
│ ○ sty_c3  · languages  · “Production Go …”       │
│                                                  │
│ [ Use selected sticky ]     [ Cancel ]           │
│   ▲ primary                                      │
│ FAIL: none selected — next: select or Create once│
└──────────────────────────────────────────────────┘
```

On success: `asks fill --sticky-id`; row → reuse chip; status drafted; `mapped_fact_refs=["sticky:…"]`.

---

## 4. Create once (+categorize) — unchanged chrome, miss entry

```
┌─ Create once ────────────────────────────────────┐
│ Ask: “Can you cite Go?”                          │
│                                                  │
│ Answer   [ multiline                          ]  │
│ Category [ languages ▾ ] or New: [________]      │
│ Tags     [ go ] [ backend ]                      │
│                                                  │
│ Files into durable career store (journal).       │
│ Not session-only. Not auto-submit.               │
│                                                  │
│ [ Save sticky ]     [ Cancel ]                   │
│ FAIL: write failed — next: retry / check path    │
└──────────────────────────────────────────────────┘
```

After save: status filed; map=reuse; fingerprint from this ask’s prompt so later exact identify hits.

---

## 5. Continue with warn (Fit approve strip)

```
│ ⚠ Open asks remain (1 miss). Approving continues │
│   with gaps faced via warning — not silent skip. │
│                                                  │
│ [ Continue with open asks ]  [ Stay on Fit ]     │
│   ▲ primary (warn style)       secondary         │
```

Clean approve stays primary when `FitGate.can_approve_clean`. Never auto-advance.

---

## 6. Tailor — miss beside artifacts

```
┌─ Tailor review ──────────────────────────────────────────────┐
│ ┌─ artifacts ──────────────┬─ Asks (form / behavioral) ────┐ │
│ │ Tabs: Resume | …         │ ○ Can you cite Go?            │ │
│ │                          │   Store: MISS                 │ │
│ │                          │   [ Pick sticky ]             │ │
│ │                          │   [ Create once… ]            │ │
│ │                          │                               │ │
│ │                          │ ○ Why this company? FILED     │ │
│ │                          │   [chip] sticky id preserved  │ │
│ └──────────────────────────┴───────────────────────────────┘ │
│ [ Approve artifacts ]  [ Re-run tailor ]  [ Back to fit ]    │
└──────────────────────────────────────────────────────────────┘
```

File sticky still durable journal write. Approve artifacts ≠ employer submit.

---

## 7. Re-identify — visual preserve

Before / after **Re-scan gaps / Identify asks**:

| Ask state | After re-identify (PASS) |
|-----------|---------------------------|
| Filed + sticky id | Same chip · FILED · map=reuse |
| Drafted + sticky id | Same draft · map=reuse |
| Open miss | Remap as today (exact fp / conflict / miss) |
| Open with exact fp sticky | map=reuse (Phase C) |

FAIL vs DoD: filed row flips to Store: MISS with empty refs.

---

## 8. Empty / loading / fail / needs-judgment

### Empty — job in scope

```
│ Empty: No asks identified for this job yet.                │
│ [ Identify asks ]   ← primary                              │
```

### Empty — no job / no lead

```
│ No job in scope.                                           │
│ Load a mailbox lead (Jobs) — or Poll→Distill on Catch.     │
│ [ Go to Jobs ]   [ Go to Catch ]                           │
│   ▲ primary        secondary                               │
```

### Loading

```
│ Identifying asks…     (Identify / Re-scan disabled)        │
│ Linking sticky…       (Pick save in flight)                │
│ Filing sticky…        (Create / File in flight)            │
```

### Fail

```
│ FAIL — could not map asks.                                 │
│ Next: retry / continue with warning / check job payload.   │
│ FAIL — could not link sticky. Next: retry Pick / Create.   │
│ FAIL — could not file sticky. Next: retry / check journal. │
```

### Needs-judgment

```
│ ⚠ REVIEW — two stickies match “scale story”                │
│   [ Pick A ] [ Pick B ] [ Create different… ]              │
│ (conflict path — Phase C; Pick sticky dialog also OK)      │
```

---

## 9. CLI Advanced expander (parity)

```
▸ Advanced — CLI (same miss path)
  asks identify --job <id>
  asks fill --ask-id <id> --sticky-id <id>    # Pick
  asks create --category <name> --ask-id …    # Create-once
  asks file
  asks list
```

---

## Interaction rules (Phase E add)

1. One primary CTA on miss rows (Pick **or** Create-once, never both primary).  
2. Continue-with-warn only on Fit gate — not a third in-row primary.  
3. Operate-or-FAIL on Pick / Create / Identify / File.  
4. Re-identify must not clear filed/drafted sticky id maps.  
5. Empty no-job routes Catch→Jobs — product copy only.  
6. Handoff screen unchanged; never submit.
