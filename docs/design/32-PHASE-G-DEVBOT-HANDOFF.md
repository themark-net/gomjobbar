# Phase G handoff — DevBot

**Design PASS (DoD):** 2026-09-18 PT  
**Issue:** https://github.com/themark-net/gomjobbar/issues/9  
**Implement against:** this folder (Phase G docs `28`–`32`) + backend in `current/` @ tip **≥ `abf7396`** (Phase F shipped)  
**Do not** ship scrapers, fuzzy Expansion, auto-submit, or ATS atlas.  
**Do not** delete closed loop or Phase C–F Asks/Jobs mailbox/near→Pick.

Cite in PR/commit notes: `28`–`32` under `jobbar-master/design/`. Prefer Grok Build on the local build host.

---

## Product framing

- **Pipeline is the product.** Unified capture is the intake reshape.  
- **One Capture/Home** — voice / photo / PDF / file / email → **one inbox/store**.  
- **UI** default; **CLI** first-class.  
- **HITL / never submit** — Decision 0006.  
- **Sacred career-ops RO** — Decision 0005.  
- **Operate-or-FAIL** — Land / Poll / Process / Apply / Setup either work or FAIL + next.  
- Product copy only.

---

## DoD (must all PASS)

### User-space home + unified inbox

1. **One Capture/Home surface** — reshape Catch page: drop zone + inbox list + Poll email on the **same** page. Retire Import|Catchbox|Distill as three peer product tabs (Distill/Apply may remain a section/expander).  
2. **Land writes CaptureItem** — voice, photo, PDF, file, email each create a durable inbox record (`kind`, `status=landed`, provenance).  
3. **No silo dead-ends** — operator never told to “use Import vs Catchbox” as separate homes; one inbox lists all kinds.  
4. **User-space home gate** — missing/unwritable journal/store path → FAIL user-space home + Next (Setup); drop zone disabled until READY.

### Store writes

5. **Process persists extract** — success → `stored` (or `needs_judgment` with editable extract); persistence miss → FAIL store write; not marked stored.  
6. **Apply/consume persists journal side effects** — experiences and/or `job_leads` with confirm gate; failure → FAIL store write; item not marked `consumed`.  
7. **Bridge compatibility** — email path keeps Phase D mailbox leads working (raw_catches bridge OK if inbox UX is unified).

### Compute tier (capture→store)

8. **Process invokes compute tier** — STT/OCR/PDF extract/importer/distill-prep as applicable.  
9. **Blocked tier** — smoke/budget/timeout/missing tool → FAIL compute tier + Next; item stays landed.  
10. **Offline stub honesty** — text-layer/local extract allowed with REVIEW caption; `compute_tier=offline_stub` — not silent full tier.

### Preserve closed loop + C–F

11. **Jobs** — mailbox leads remain primary; After Apply L>0 → Continue to Jobs.  
12. **Asks** — Fit+Tailor inline; near→Pick (F); miss CTAs (E); no fuzzy auto.  
13. **Handoff** — never submit.  
14. **Today / empty CTAs** — point at Capture (naming), not obsolete Import silo copy.

### Locks / parity / tests

15. **HITL / never submit** — Decision 0006.  
16. **Sacred career-ops RO** — Decision 0005.  
17. **CLI parity** — land / list / process / apply (or equivalent) with same semantics; Advanced expander; parity tests green.  
18. **Respect non-goals** — [31-PHASE-G-NON-GOALS.md](31-PHASE-G-NON-GOALS.md).  
19. **Tests (minimum)**  
    - Land PDF (and at least one other kind: file or email fixture) → inbox list shows both.  
    - Process success → status stored + text_extract non-empty (or honest offline stub flag).  
    - Process with smoke/budget block → FAIL compute tier; status not stored.  
    - Store write failure path (inject/mock) → FAIL store write; not consumed.  
    - User-space home unwritable/missing → FAIL home; land refused.  
    - Apply email/stored item with job URL → job_leads visible to Jobs (Phase D regression).  
    - Asks near→Pick + miss CTAs still pass (Phase E/F regression).  
    - CLI land/list/process/apply parity.  
    - `./scripts/ci-local.sh` green before push; no orphan GHA red; no owner ops dump in PR.

---

## Suggested build order

1. CaptureItem model + journal/store persistence + list API  
2. Reshape UI: drop zone + inbox; fold upload + poll onto one page  
3. Process pipeline + compute tier FAIL/offline honesty  
4. Apply/consume → experiences / job_leads (preserve D)  
5. CLI + Advanced; Today/Jobs/Asks copy naming  
6. Full `./scripts/ci-local.sh`

---

## Out of Phase G

ATS atlas (→ H); scrapers/JobSpy/ATS-gap; fuzzy Expansion; auto-submit; new shell; demoting CLI; deleting Asks/Jobs mailbox; silent full-tier claims for stub extract.

---

## Success check (founder / Tester)

1. Open Capture/Home — one drop zone; Poll email on same page.  
2. Land PDF + Poll (or fixture email) — **one inbox**, two kinds.  
3. Process → stored (or honest FAIL compute / offline REVIEW).  
4. Apply → Jobs shows mailbox lead; Fit→Tailor→Handoff still works; Asks near→Pick intact.  
5. CLI land/list/process round-trip.  
6. Tip GHA green; Design artifacts cited; no owner ops dump.
