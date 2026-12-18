# Minimal visual system (Streamlit-first)

Intentional enough to feel like a product; small enough to implement with Streamlit theme + light CSS.

## Principles

0. **Process over chrome** — screens express pipeline stages; CLI is a peer capability, not a rival religion.

1. **Hierarchy over chrome** — page title, then status, then primary CTA.  
2. **Honest color** — READY / SKIP / FAIL / needs-judgment; never decorative green.  
3. **Calm density** — default Streamlit spacing; avoid packing five pipeline buttons in one row.  
4. **Quiet persistence** — shell + loop strip always available; no modal maze.

## Type

| Role | Streamlit | Notes |
|------|-----------|-------|
| App title | `st.title` sparingly; prefer `st.header` per page | “Gom-Jobbar” in shell only |
| Page title | `st.header` | One per place |
| Section | `st.subheader` | |
| Body | default | |
| Meta / paths | `st.caption` / code | Paths in `st.code` |

Avoid emoji-as-architecture in headers (optional one icon in page_config only).

## Color semantics (chips)

| State | Meaning | Use |
|-------|---------|-----|
| READY | Verified usable | green-ish success token |
| SKIP | Not configured / not needed | muted |
| FAIL | Blocked | red / error |
| REVIEW | Needs human judgment | amber |
| IDLE | Not started | muted |

Implement via `st.success` / `warning` / `error` / `info` + short chip labels in markdown if needed.

## Layout

- **Sidebar:** nav places only (+ user key + LM chip). No duplicate pipeline.  
- **Main:** max readable width; two-column only for Job pick / Setup.  
- **Primary button:** one `type="primary"` per view.  
- **HITL panel:** `st.container` + border or `st.warning` for review-required.

## Components to standardize

| Component | Pattern |
|-----------|---------|
| Status row | Label · chip · optional next |
| Next card | “What’s next” + primary CTA |
| Evidence list | Scrollable; quote ↔ requirement |
| Artifact tabs | `st.tabs` |
| Path handoff | code + copy button |

## Streamlit theme hints (`config.toml`)

- Base: light  
- Primary: restrained blue/teal (action, not success)  
- Success/warning/error: semantic only  

## Do not

- Dashboard-card soup  
- Confetti / gamification  
- Fake progress on failed LLM calls  
