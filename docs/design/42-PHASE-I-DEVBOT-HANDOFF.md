# Phase I handoff — DevBot

**Design PASS (DoD):** 2026-09-19 PT  
**Issue:** https://github.com/themark-net/gomjobbar/issues/13  
**Implement against:** this folder (Phase I docs `38`–`42`) + backend in `current/` @ tip **≥ `ba5dd5c6a8e06189cc98f1affa05c922c49a6333`** (Phase H SHIP — Decision 0020 Fill packs)  
**Do not** ship scrapers, fuzzy Expansion, auto-submit, a second nav world, or Flutter career-system resurrection.  
**Do not** delete Capture/Home, Fill packs, closed loop, or Phase C–F Asks/Jobs mailbox/near→Pick.  
**Do not** invent a mobile-only journal.

Cite in PR/commit notes: `38`–`42` under `jobbar-master/design/`. Prefer Grok Build on the local build host.

---

## Product framing

- **Pipeline is the product.** Phone is the primary **capture modality** into Phase G store.  
- **One-path Catch→Jobs** — land → Process → Distill/Apply → Jobs(leads) → Fit → Tailor → Handoff(+packs).  
- **Streamlit = lab/operator shell** — not the finished phone product.  
- **Thin client** — recommend **PWA** (or thin native companion if media capture blocks dogfood); posts into land API / shared store.  
- **HITL / never submit** — Decision 0006.  
- **Sacred career-ops RO** — Decision 0005.  
- **CLI** first-class land/list/process/apply (Decision 0013).  
- **Operate-or-FAIL** — Land / auth / sync / peek either work or FAIL + next.  
- Product copy only.

---

## DoD (must all PASS)

### Same store + land path

1. **Phone land → CaptureItem** — voice, photo, PDF, file create durable inbox records (`kind`, `status=landed`, provenance including `mobile_*`, optional dedupe_key).  
2. **Same Phase G store** — Streamlit Capture/Home lists mobile-landed items beside upload/email; no parallel mobile journal.  
3. **Land API or companion write** — thin HTTPS land (or local companion that writes the same persistence). DevBot chooses mechanism; must be testable without a physical phone (fixture POST / CLI).  
4. **Auth gate** — unauthenticated / unpaired → FAIL auth; land refused.  
5. **Home / store FAIL** — unwritable journal/store → FAIL user-space home or FAIL store write; **not** marked landed.  
6. **Retry / dedupe** — repeat land with same client dedupe_key does not silently double-insert (return existing or REVIEW).  
7. **Offline honesty** — if queue exists: UI says queued locally — **not** landed until ACK.

### One-path / no second nav

8. **Phone UI is capture-thin** — capture controls + land + optional read-only peek. **No** primary Jobs / Fit / Tailor / Handoff / Packs / Asks nav.  
9. **Catch→Jobs unchanged** — Process → Apply → Continue to Jobs → Fit→Tailor→Handoff(+packs) still works from lab; mailbox leads primary.  
10. **Streamlit Capture still works** — drop zone + Poll email + inbox review (lab).  
11. **Copy lock** — land PASS caption points operator to lab Process→Apply→Jobs; does not open a phone Fit.

### Preserve G + H + C–F

12. **Capture/Home + compute tier** — Process FAIL/offline honesty unchanged (G).  
13. **Fill packs** — Handoff packs still assemble/write (H); not on phone.  
14. **Asks** — Fit+Tailor inline; near→Pick; miss CTAs.  
15. **Jobs** — mailbox leads remain primary.

### Locks / parity / tests

16. **HITL / never submit** — Decision 0006.  
17. **Sacred career-ops RO** — Decision 0005.  
18. **CLI / API parity** — `capture land` (fixture equivalent to phone payload) / list / process / apply with same semantics; Advanced expander; parity tests green.  
19. **Respect non-goals** — [41-PHASE-I-NON-GOALS.md](41-PHASE-I-NON-GOALS.md).  
20. **Client choice documented** — PR notes PWA vs thin companion and why.  
21. **Tests (minimum)**  
    - Fixture land voice-bytes / image / PDF → inbox list shows kinds + mobile provenance (or `source=mobile_fixture`).  
    - Streamlit (or list API) sees same ids as land response.  
    - Auth missing → FAIL; no CaptureItem created.  
    - Store/home unwritable → FAIL; not landed.  
    - Dedupe_key retry → no duplicate row (or explicit REVIEW).  
    - Process → stored (or honest compute FAIL) on mobile-landed item.  
    - Apply email/stored path → job_leads still visible (Phase D regression).  
    - Packs assemble/write still pass (Phase H regression).  
    - Asks near→Pick + miss CTAs still pass (E/F regression).  
    - Grep/guard: phone surface has no Jobs/Fit/Packs primary routes (or architectural assert).  
    - CLI land/list/process/apply parity.  
    - `./scripts/ci-local.sh` green before push; no orphan GHA red; no owner ops dump in PR.

---

## Suggested build order

1. Land endpoint / companion writer → CaptureItem persistence + provenance + dedupe  
2. Auth/pairing thin + FAIL states  
3. Phone PWA (or companion) capture UI — land + optional peek  
4. Streamlit inbox provenance chip + empty-copy delta (“or land from your phone”)  
5. CLI fixture land + Advanced; Setup Retest chip optional  
6. Regression suite (G/H/C–F/D) + full `./scripts/ci-local.sh`

---

## Out of Phase I

Second nav world; mobile Jobs/Fit; Flutter career-system product; replacing Streamlit metaphor; scrapers/JobSpy/ATS-gap; fuzzy Expansion; auto-submit; auto-Process-on-land; routine-vs-judgment compute; packs/Asks on phone; demoting CLI; deleting G store or H packs; multi-tenant SaaS.

---

## Success check (founder / Tester)

1. Tip ≥ `ba5dd5c` with G store + H packs present.  
2. From phone (or PWA on phone browser): land voice + photo + PDF → appear in lab Capture inbox.  
3. Lab Process → Apply → Jobs → Fit→Tailor→Handoff(+pack write) still works.  
4. Confirm phone has no Jobs/Fit/Packs primary nav; never-submit intact.  
5. CLI/API fixture land round-trip.  
6. Design `38`–`42` cited; GHA green; no owner ops dump.
