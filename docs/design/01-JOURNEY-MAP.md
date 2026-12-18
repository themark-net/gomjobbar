# Operator journey map — MVP closed loop

Maps ARCHITECTURE “In MVP” steps 1–5 into the **process**. UI is the default walk; CLI is a first-class alternate for the same stages.

## Process (one application prep)

```
Setup ──► Seed journal ──► Journal ready ──► Pick job ──► Score + evidence (HITL)
                                                              │
                                                              ▼
Handoff to career-ops ◄── Review tailor artifacts (HITL) ◄── Tailor
```

| Stage | Operator goal | System does | Human must | Exit → |
|-------|---------------|-------------|------------|--------|
| **0 Setup** | Process is runnable | Env/LLM/career-ops path health | Fix missing keys if FAIL | Seed |
| **1 Seed** | Journal has real experience | Import and/or Catchbox poll; optional distill | Confirm imports look right | Journal health |
| **2 Journal health** | Know if ready to score | Counts, gaps, last distill | Add more source or proceed | Job pick |
| **3 Job pick** | One target job | Discover from career-ops and/or load URL | Select the job | Score |
| **4 Fit review** | Decide if worth tailoring | `assess_job_fit` → score + evidence | Accept / reject / re-score | Tailor or back |
| **5 Tailor review** | Review materials | synthesize + tailor → artifacts | Edit judgment / approve | Handoff |
| **6 Handoff** | Get artifacts into career-ops | tracker_addition TSV + report_seed; show paths | Merge in career-ops; **human submit** | Done |

## Two surfaces, one process

| Stage | UI (default) | CLI (first-class option) |
|-------|--------------|---------------------------|
| Setup | Setup place + health chips | `.env` + preflight / smoke |
| Seed | Catch / Import places | `import`, `catch --poll` |
| Distill | Catch → Distill with preview | `distill --apply` |
| Job | Jobs place | discover / `--job-url` |
| Fit | Fit place + HITL approve | `score` / assess |
| Tailor | Tailor place + HITL approve | `tailor` / `prepare` |
| Handoff | Handoff place + paths | print tracker / write seeds |

UI wireframes optimize the default walk. CLI commands stay documented in runbook/modules — do not remove. Optional: Setup or Today shows “Advanced: same loop via CLI” with one-liner pointers (not a second product).

## Trust moments

1. **First open** — process position + one next CTA (not a button wall).  
2. **After import** — what landed, not raw JSON first.  
3. **Score** — evidence visible; “needs your judgment” when thin.  
4. **Tailor** — artifacts are the output of the process.  
5. **Handoff** — Jobbar prepares; career-ops owns PDF/tracker/submit.

## Recovery

| Situation | UX |
|-----------|-----|
| No LLM / bad `.env` | Setup FAIL + next; block Score/Tailor |
| Empty journal | Empty state → Seed CTA |
| Catchbox / URL fail | FAIL + next; keep prior state |
| Score thin evidence | Needs-judgment; proceed-with-warning or stop |
| Tailor partial | List partials; Retry; no silent success |
| career-ops path missing | Still emit local consumables; warn |

## Parked

Niche scrapers, JobSpy, ATS-gap, auto-apply, rebuilding career-ops PDF UI.
