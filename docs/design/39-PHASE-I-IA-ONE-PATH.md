# Phase I — IA: One-path mobile capture (no second nav)

**Status:** Design DoD 2026-09-19 PT  
**Base IA:** Phase A–H (`02`, `08`, `13`, `19`, `24`, `29`, `34`)  
**Issue:** #13

## Placement lock (I0)

| Decision | Detail |
|----------|--------|
| **Phone = capture modality** | Not a parallel shell. Purpose: land CaptureItems into Phase G store. |
| **Same store** | `CaptureItem` schema unchanged (`voice`\|`photo`\|`pdf`\|`file`\|`email`); mobile adds provenance, not a new pile. |
| **No second nav world** | Phone must **not** expose Jobs / Fit / Tailor / Handoff / Packs / Asks as primary places. |
| **Streamlit = lab/operator shell** | Capture/Home review, Poll email, Distill/Apply, Jobs, Fit, Tailor, Handoff, packs remain here. |
| **Catch→Jobs one path** | Land → (lab) Process → Distill/Apply → Jobs(leads) → Fit… Unambiguous. |
| **Optional thin peek** | Last N landed items on phone — read-only status. Not a second inbox product. |
| **Preserve H packs + C–F** | Packs stay on Handoff spine; Asks stay inline Fit+Tailor. |
| **Shell chrome (Streamlit)** | Today / Setup / Journal / Capture / Jobs / Fit / Tailor / Handoff — **no** new “Mobile” primary place. |

```
┌─ PHONE (thin) ─────────────┐     ┌─ STREAMLIT LAB (operator shell) ──────────────┐
│ Capture                    │     │ Today · Setup · Journal · Capture● · Jobs ·   │
│  · Voice / Photo / PDF     │land │ Fit · Tailor · Handoff                        │
│  · Land → G store          │────▶│ Capture/Home: drop + Poll + **same inbox**    │
│  · Peek last lands (opt)   │     │ Process · Apply → Jobs → Fit → Tailor → packs │
│  NO Jobs/Fit/Packs nav     │     │ CLI Advanced parity                           │
└────────────────────────────┘     └───────────────────────────────────────────────┘
```

### Demote / forbid

- Phone “Jobs home” or “Today closed loop” as Phase I product.  
- Separate mobile-only journal DB.  
- Flutter/FastAPI/TS career-system resurrection as framing.  
- Equal peer: “Mobile app” vs “Streamlit app” as two products.  
- Auto-process / auto-apply after land.

---

## Recommended client approach (pick one)

| Option | Trade-offs | Recommendation |
|--------|------------|----------------|
| **A. Progressive Web App (PWA)** | Fast to ship; share-target / media capture varies by browser; installable; single HTTPS origin to land API | **Lean default** — one deployable surface; no app-store framing |
| **B. Thin native companion** | Better mic/camera/share sheet; still **only** land+peek; posts to same land API | OK if PWA media gaps block dogfood — must stay capture-thin |
| **C. Full Flutter career-system** | Second nav world; resurrects retired vision | **Rejected** for Phase I product framing |

**Design recommendation: A (PWA)** as default; DevBot may choose B if founder dogfood on device requires native capture — document choice in PR. Either way: **same land API / shared store contract**; no second nav.

---

## How phone relates to Capture / Home / Jobs

| Place | Phone | Streamlit lab |
|-------|-------|---------------|
| **Capture land** | Primary | Still works (drop / Poll) |
| **Inbox list** | Optional peek (thin) | Canonical review + Process |
| **Process / compute** | Out of I scope (or later thin trigger with G FAIL honesty) | Canonical |
| **Distill / Apply** | No | Canonical → Continue to Jobs |
| **Jobs** | No | Mailbox leads primary (D) |
| **Fit / Tailor / Asks** | No | C–F preserved |
| **Handoff / packs** | No | H preserved |

Today (lab) CTA when recent mobile lands exist: “Review mobile captures in Capture” / “Process inbox” — not “Open mobile Jobs.”

---

## Land API / store contract (IA-level)

Design-level contract (DevBot names routes):

| Action | Intent | Result |
|--------|--------|--------|
| `land` | Accept blob + kind + provenance | CaptureItem `landed` or FAIL |
| `list` (optional peek) | Last N items for operator | Read-only; same store |
| `status` / health | Auth + home + store reachable | READY or FAIL + reason |

Must be **CLI-parity-capable**: fixture file → same `land` semantics as phone POST.

Provenance fields (extend G):

| Field | Mobile intent |
|-------|---------------|
| `provenance.source` | `mobile_pwa` \| `mobile_companion` \| `upload` \| `imap` \| … |
| `provenance.device` | Optional short label |
| `provenance.dedupe_key` | Stable client id to prevent double land on retry |

---

## Auth model (journey, not crypto)

| Operator step | IA |
|---------------|----|
| Pair once | Obtain token / pair companion to lab host |
| Status chip | READY / Auth FAIL / Offline |
| Land | Requires READY; else FAIL auth |

No product requirement for multi-user SaaS in Phase I — founder single-operator is enough. Sacred career-ops remains RO.

---

## Page / surface → backend mapping (I delta)

| Surface | Backend |
|---------|---------|
| Phone land | `capture.land_*` over HTTPS or companion write — **same** persistence as G upload |
| Phone peek | `capture.list` filtered/limited |
| Streamlit Capture/Home | Unchanged G + show mobile provenance chips |
| Jobs / Fit / Tailor / Handoff | Unchanged D–H |
| CLI | `capture land --source mobile-fixture` (or equivalent) + existing process/apply |
| Setup | Optional “Mobile land endpoint READY” chip / Retest — operate-or-FAIL |

---

## States (binding copy)

| State | Copy pattern |
|-------|----------------|
| Phone empty | “Capture to your Jobbar inbox…” |
| Landing | “Landing in inbox…” |
| Land PASS | “Landed in inbox. Continue in Jobbar lab: Process → Apply → Jobs.” |
| Auth FAIL | FAIL auth — cannot land … Next: re-pair / companion … |
| Network FAIL | FAIL land — unreachable … Next: … |
| Home FAIL | FAIL user-space home … (host) |
| Store write FAIL | FAIL store write — not marked landed |
| Queued offline | “Queued locally — **not** landed until host confirms.” |
| Lab inbox | Same G status chips; provenance `mobile` |

## Visual system

Reuse `04-VISUAL-SYSTEM.md`: READY / FAIL / REVIEW; one primary CTA per region. Phone hero = capture controls, not a mini closed-loop strip.
