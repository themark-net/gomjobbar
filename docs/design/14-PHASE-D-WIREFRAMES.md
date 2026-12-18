# Phase D — Wireframes (Streamlit-mappable)

**Scope:** Jobs + Catch distill handoff only. Preserve Phase B shell chrome and Phase C Asks panels.

Layout language unchanged: page header · primary column · aside · Advanced collapsed.

---

## 1. Jobs — mailbox leads primary

```
┌─ Jobs ─────────────────────────────┬─ Current job ──────────┐
│ Mailbox leads (from Catch distill) │ (none) / title @ co    │
│ 3 leads · last distill 10:42       │ url                    │
│                                    │ [ Clear ]              │
│ ○ SRE @ Acme · catchbox · OK       │                        │
│ ○ Staff Platform · fetch_failed    │ Or load URL            │
│ ○ …                                │ [https://…        ]    │
│                                    │ [ Load job ]           │
│ [ Use this lead → ]   primary      │ ▸ Paste job JSON       │
│                                    │                        │
│ ─── Secondary ───                  │ [ Continue to Fit ]    │
│ ▸ Discover from career-ops (tertiary when expanded)         │
│   [ Refresh pipeline ]  ○ …                                 │
│                                                             │
│ ▸ Advanced: CLI                                             │
│   jobbar leads list | jobbar job load --from-lead N         │
└─────────────────────────────────────────────────────────────┘
```

**Behavior**

- Radio/list default = mailbox leads when any exist.  
- **Use this lead** — operate-or-FAIL: load `source_url` when present; on fetch_failed keep title/url from lead and set current (operator can paste JSON).  
- Discover demoted below fold or expander labeled tertiary.  
- Do not remove Discover or URL — only demote.

### Jobs empty

```
┌─ Jobs ──────────────────────────────────────────────────────┐
│ No mailbox leads yet.                                       │
│ Poll Catchbox and Apply distill — or load a URL.            │
│ [ Go to Catch ]     [ Load URL instead ]                    │
│ ▸ Discover from career-ops (tertiary)                       │
└─────────────────────────────────────────────────────────────┘
```

### Jobs loading / error

- Loading: spinner on Use-this-lead / Load job / Refresh.  
- Error: FAIL panel “Job URL” / “Discover” + next (retry · paste JSON · pick another lead). List selection kept.

---

## 2. Catch — empty / after-poll / after-distill

### Catchbox empty

```
┌─ Catch & Import · Catchbox ─────────────────────────────────┐
│ Catchbox  READY  you***@example.com                            │
│ [ Poll inbox ]  [ View state ]  [ Test ]                    │
│                                                             │
│ No catches ingested yet. Poll inbox, or import a file.      │
└─────────────────────────────────────────────────────────────┘
```

### After poll

```
│ Last poll: 3 new · 1 dupe                                   │
│ Stored raw_catches: 41                                      │
│ [0] 2026-09-15 · Fw: Senior SRE — Acme                      │
│ [1] …                                                       │
│ Next: Distill tab to extract experiences + job leads.       │
```

### Distill preview (leads visible)

```
┌─ Catch & Import · Distill ──────────────────────────────────┐
│ [ Preview distill ]   catches [15]  □ reprocess             │
│                                                             │
│ Preview: 2 proposed experiences · 3 job leads               │
│ - experience …                                              │
│ - lead: Senior SRE @ Acme → https://…                       │
│ - lead: Staff Platform → https://…  (fetch_failed)          │
│                                                             │
│ □ I reviewed the preview — apply to journal                 │
│ [ Apply distill ]                                           │
└─────────────────────────────────────────────────────────────┘
```

### After Apply (leads > 0) — required handoff chrome

```
│ PASS · 2 experiences added · 3 mailbox leads ready on Jobs. │
│ [ Continue to Jobs ]   primary                              │
│ secondary: Stay on Catch                                    │
```

Optional (nice-to-have, not DoD-blocking): **Poll & distill** composite on Catchbox tab that polls then jumps to Distill with preview kicked off.

---

## 3. Use-this-lead CTA (detail)

On Jobs, primary button label: **Use this lead →**  
Disabled when no lead selected and no current job.  
When only current job exists (already loaded): button may read **Continue to Fit** (existing) — keep both paths clear.

---

## 4. URL secondary · Discover tertiary

Wireframe order on Jobs left column:

1. Mailbox leads + Use this lead  
2. Divider “Or load URL” (right column is fine — already there)  
3. Expander or lower block “Discover from career-ops (optional)”

---

## 5. CLI Advanced (Jobs)

```
▸ Advanced: CLI
  # list mailbox leads for user
  gom-jobbar … leads list --user default
  # load lead into current job (parity with UI)
  gom-jobbar … job load --user default --from-lead 0
```

Exact flags follow existing CLI style in `gomjobbar/cli.py`; implementer matches project conventions. Tests prove list + load parity.
