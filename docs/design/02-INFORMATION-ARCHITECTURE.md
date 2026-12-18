# Information architecture

**Not one infinite page.** Multipage Streamlit (`pages/` or `st.navigation`) with a persistent shell that expresses the **process stages**.

UI = default walk of the pipeline. CLI = first-class option for the same stages (see journey map). Do not remove CLI affordances from the product system—even if they live mainly in docs/runbook plus an optional Advanced expander.

## Shell (every screen)

```
┌─────────────────────────────────────────────────────────────┐
│ Gom-Jobbar          loop: Setup ▸ Seed ▸ Job ▸ Fit ▸ Tailor ▸ Handoff │
│                     [never auto-submit]     user key · LM chip │
├──────────┬──────────────────────────────────────────────────┤
│ Today    │                                                  │
│ Setup    │              MAIN CANVAS                         │
│ Journal  │         where am I · what’s next · review        │
│ Catch    │                                                  │
│ Jobs     │                                                  │
│ Fit      │                                                  │
│ Tailor   │                                                  │
│ Handoff  │                                                  │
└──────────┴──────────────────────────────────────────────────┘
```

### Nav places (primary)

| Place | Process stage |
|-------|---------------|
| **Today** | Orientation + single next CTA |
| **Setup** | Make the process runnable |
| **Journal** | Seed readiness |
| **Catch** | Capture / import / distill |
| **Jobs** | Job intake |
| **Fit** | Score + evidence (HITL) |
| **Tailor** | Artifacts (HITL) |
| **Handoff** | career-ops consumables (not submit) |

### Demote from primary chrome

- Equal peer “pipeline stage buttons” with no process position.  
- Raw JSON as default.  
- Sidebar duplicating every action.

### Loop strip

Progress through the closed process. Locked stages show why.

### Optional Advanced

Setup or Today may include **Advanced: CLI** — same-stage commands for power users. First-class path, secondary chrome.

## Page → backend mapping

| Place | Backend |
|-------|---------|
| Setup | config / catchbox test / path checks |
| Catch | import, poll, distill |
| Journal | load/view journal |
| Jobs | discover, URL, current job |
| Fit | assess / score |
| Tailor | synthesize, tailor, prepare |
| Handoff | tracker_addition, report_seed |
