# Phase B handoff — DevBot

**Design PASS:** 2026-09-16 (rev b — pipeline-first clarification)  
**Implement against:** this folder + existing backend in `current/`  
**Do not** invent new intelligence features; wrap what exists.

## Product framing

- **Pipeline is the product.** UI is the default operator walk of that pipeline.  
- **CLI stays first-class** — keep parity tests green; do not rip out CLI; do not bury it as “deprecated.”

## DoD (UI reshape)

1. Multipage (or `st.navigation`) IA matching [02-INFORMATION-ARCHITECTURE.md](02-INFORMATION-ARCHITECTURE.md).  
2. Screens match [03-WIREFRAMES.md](03-WIREFRAMES.md): Today, Setup, Journal, Catch, Jobs, Fit, Tailor, Handoff.  
3. Closed loop completable in UI without runbook mid-flight.  
4. HITL gates on Fit approve and Tailor approve; Handoff never submits.  
5. career-ops sacred files read-only; write only consumable tracker/seeds.  
6. Empty / loading / error / needs-judgment states explicit.  
7. Visual system [04-VISUAL-SYSTEM.md](04-VISUAL-SYSTEM.md); respect [05-NON-GOALS.md](05-NON-GOALS.md).  
8. **CLI parity tests remain green**; thin UI over new models.

## Optional polish

- Setup or Today: short “Advanced — CLI” expander with equivalent commands for the current stage (power path, not primary chrome).

## Suggested build order

1. Shell + nav + Today + loop strip  
2. Setup health  
3. Catch + Journal  
4. Jobs  
5. Fit HITL  
6. Tailor HITL  
7. Handoff  

## Out of Phase B

Niche boards, JobSpy, ATS gap, PDF clone, auto-submit, deleting CLI.
