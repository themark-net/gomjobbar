# Wireframes — Streamlit-mappable

**Framing:** These screens are how an operator walks the **pipeline**. CLI remains a first-class option for the same stages (see journey map / Advanced expander)—not removed, not primary chrome.

Layout language: **page header** (title + where am I) · **primary column** · **aside** (what’s next / gates) · **advanced** collapsed.

Density: comfortable; one primary CTA per screen. HITL gates use a distinct “Review required” panel — never a silent proceed.

---


## 1. Today (home)

```
┌─ Today ──────────────────────────────────────────┐
│ Where you are: Job selected · Fit not run yet    │
│                                                  │
│ Next: Run fit score for “Senior SRE @ …”         │
│ [ Run fit review ]     secondary: Change job     │
│                                                  │
│ Loop  Setup✓ Seed✓ Job✓ Fit○ Tailor○ Handoff○   │
│                                                  │
│ Journal  128 experiences · last import 2h ago    │
│ LM       Grok ready                              │
│ career-ops path  connected / missing             │
└──────────────────────────────────────────────────┘
```

Empty (nothing seeded): CTA **Set up & seed journal** only.

---

## 2. Setup / env check

```
┌─ Setup ────────────────────┬─ What’s next ───────┐
│ Environment                  │ Fix any FAIL before │
│ LLM     READY  Grok          │ seeding.            │
│ Ollama  SKIP   not used      │                     │
│ Catchbox TEST  READY / FAIL  │ [ Retest all ]      │
│ career-ops path READY / FAIL │                     │
│ User key  [ default     ]    │                     │
│                              │                     │
│ FAIL Catchbox — auth · next: │                     │
│ edit .env IMAP_* then Retest │                     │
└──────────────────────────────┴─────────────────────┘
```

Product copy: status chips READY / SKIP / FAIL + next. No adapter lectures.

---

## 3. Journal health

```
┌─ Journal ────────────────────────────────────────┐
│ Ready to score?  YES / NOT YET                   │
│ Experiences 128   Raw catches 40   Last distill …│
│ Gaps: sparse leadership bullets (hint only)      │
│                                                  │
│ [ View recent experiences ]                      │
│ [ Go to Catch / Import ]   [ Continue to Jobs ]  │
│                                                  │
│ ▸ Advanced: raw JSON                             │
└──────────────────────────────────────────────────┘
```

Empty: illustration-free empty state + **Import or poll Catchbox**.

---

## 4. Catch / Import

```
┌─ Catch & Import ─────────────────────────────────┐
│ Tabs:  Import file  |  Catchbox  |  Distill       │
│                                                  │
│ Import: [drop zone]  Format [auto ▾]  [ Import ] │
│ Result: PASS · 12 experiences added              │
│                                                  │
│ Catchbox: [ Poll inbox ] [ View state ] [ Test ] │
│ Last poll: 3 new · 0 dupes                       │
│                                                  │
│ Distill: [ Distill into journal ]                │
│ Preview list before apply; confirm HITL          │
└──────────────────────────────────────────────────┘
```

Distill is a **review gate** if it mutates journal structure — show preview + Apply.

---

## 5. Job pick

```
┌─ Jobs ──────────────────────┬─ Current job ──────┐
│ Discover from career-ops     │ (none) / title     │
│ [ Refresh pipeline ]         │ company · url      │
│ ○ SRE @ Acme   pending       │ [ Clear ]          │
│ ○ …                          │                    │
│                              │ Or load URL:       │
│                              │ [https://…    ]    │
│                              │ [ Load job ]       │
│                              │                    │
│                              │ [ Use this job → ] │
└──────────────────────────────┴────────────────────┘
```

Error on URL: FAIL + next (retry / paste). Keep list selection.

---

## 6. Fit — score + evidence review (HITL)

```
┌─ Fit review ─────────────────────────────────────┐
│ Job: Senior SRE @ Acme                           │
│                                                  │
│ Score   78 / 100     confidence  medium          │
│ Dimensions  (bars or chips — honest, not fake)   │
│                                                  │
│ Evidence (must scroll)                           │
│  • “Led on-call …” ↔ req: incident leadership    │
│  • Gap: no public cloud cert cited               │
│                                                  │
│ ⚠ Needs your judgment — thin evidence on X       │
│                                                  │
│ [ Approve & continue to tailor ]                 │
│ [ Re-run score ]   [ Pick another job ]          │
│ ▸ Advanced: raw score JSON                       │
└──────────────────────────────────────────────────┘
```

**No auto-advance to Tailor.** Primary CTA only after human approve (or explicit “continue anyway” with warning).

---

## 7. Tailor — artifact review (HITL)

```
┌─ Tailor review ──────────────────────────────────┐
│ Artifacts for Senior SRE @ Acme                  │
│                                                  │
│ Tabs: Resume MD | Synthesis | Cover draft | QA   │
│                                                  │
│ [preview markdown]                               │
│                                                  │
│ Status: READY for handoff / FAIL partial         │
│                                                  │
│ [ Approve artifacts ]                            │
│ [ Re-run tailor ]   [ Back to fit ]              │
└──────────────────────────────────────────────────┘
```

---

## 8. Handoff / export

```
┌─ Handoff to career-ops ──────────────────────────┐
│ Jobbar prepares materials. You submit in         │
│ career-ops. Never auto-submit.                   │
│                                                  │
│ Files written                                    │
│  • tracker_addition.tsv   [ Copy path ] [ Open ] │
│  • report_seed.md         [ Copy path ]          │
│  • tailored_resume.md     [ Copy path ]          │
│                                                  │
│ Next in career-ops                               │
│  1. Merge tracker TSV (merge-tracker.mjs)        │
│  2. Generate PDF / final review there            │
│  3. You submit manually                          │
│                                                  │
│ Sacred career-ops files were not modified.       │
│                                                  │
│ [ Start another job ]                            │
└──────────────────────────────────────────────────┘
```

---

## Interaction rules (all screens)

1. One primary CTA.  
2. Destructive / mutating actions confirm.  
3. Loading: disable CTA + progress text (“Scoring…”).  
4. Errors: FAIL + next in-panel, not toast-only.  
5. Advanced/raw always secondary.  
