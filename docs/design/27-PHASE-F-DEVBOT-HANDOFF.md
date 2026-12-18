# Phase F handoff — DevBot

**Design PASS (DoD):** 2026-09-18 PT · **rev b** (Tester work-auth paraphrase FAIL folded)  
**Issue:** https://github.com/themark-net/gomjobbar/issues/7  
**Implement against:** this folder (Phase F docs `23`–`27`) + backend in `current/` @ tip **≥ `023502a`** (Phase E landed)  
**Do not** ship fuzzy Expansion; **do not** silent near auto-fill; **do not** invent scrapers/auto-submit.

Cite in PR/commit notes: `23`–`27` under `jobbar-master/design/`. Prefer Grok Build on the local build host.

---

## Product framing

- **Pipeline is the product.** Map quality rides Fit → Tailor Identify.  
- **Near stickies → explicit Pick** (or Create once). Exact fp auto-reuse OK.  
- **Auto-fill requires sticky id bind (Pick) or Create once** — not silent fuzzy fill.  
- Preserve Phase E: miss CTAs + filed/drafted `sticky:{id}` preserve.  
- Preserve Phase C inline Asks; Phase D mailbox leads.  
- **UI** default; **CLI** first-class.  
- Bolted empty/error: **user-space home**, **store writes**, **compute tier** (if still thin after E).  
- Product copy only — operate-or-FAIL.

---

## DoD (must all PASS)

### Map quality

1. **Stop silent near auto-bind** — `map_ask` must **not** set `map=reuse` / copy `draft_text` / write `sticky:{id}` solely because a single Jaccard/near hit exists. Exact fingerprint (1 hit) may still auto-reuse.  
2. **Near candidates on exact miss** — when near stickies exist, populate `map_candidates` (id, preview, category, optional score); UI shows near strip with caption that bind requires Pick. map stays miss (or REVIEW) until Pick. **Must cover Tester FAIL:** identify template `Work authorization / visa?` with only paraphrase sticky `Are you authorized to work remotely in the United States?` → near≥1 (or full Pick list includes it); never bare MISS cliff with zero candidates.  
3. **No empty cliff when near exists** — exact miss + near≥1 never presents MISS with zero candidates and only a dead end.  
4. **Pick binds by id** — near button / dialog confirm → same path as `asks fill --sticky-id` (drafted, map=reuse, sticky:{id}).  
5. **fill without sticky-id** — if only near candidates (no exact bind), FAIL + next: pass `--sticky-id` / Pick / Create. Do not promote near.  
6. **Preserve Phase E** — filed/drafted + valid sticky:{id} still skip destructive remap; miss CTAs Pick|Create|Continue-warn unchanged when no near.  
7. **Fact path** — existing journal skill/experience draft mapping may remain; it is not sticky fuzzy Expansion.

### Bolted empty / error (if still needed)

8. **User-space home** — missing/unwritable journal path → FAIL + Next (Setup / JOURNAL_DB_PATH / permissions).  
9. **Store writes** — create/file/identify/fill persistence FAIL → explicit store-write copy; ask not marked filed.  
10. **Compute tier** — smoke/budget/timeout/LM block on score/tailor → FAIL/REVIEW + Next (Setup Retest / leave smoke / raise limits); offline stub honesty caption when used.

### Locks / parity / tests

11. **HITL / never submit** — Decision 0006.  
12. **Sacred career-ops RO** — Decision 0005.  
13. **Operate-or-FAIL** — near Pick / Identify / File / Setup either work or FAIL + next.  
14. **CLI parity** — identify lists near candidates; fill requires sticky-id for near; Advanced expander note; parity tests green.  
15. **Respect non-goals** — [26-PHASE-F-NON-GOALS.md](26-PHASE-F-NON-GOALS.md).  
16. **Tests (minimum)**  
    - Single near sticky + divergent ask prompt → map=miss (or near-pending), candidates non-empty, **draft empty**, refs empty.
    - **Work-auth paraphrase cliff (issue #7):** ask `Work authorization / visa?` + sticky only `Are you authorized to work remotely in the United States?` → candidates include that sticky id; Pick binds; no silent auto-fill.  
    - After Pick sticky-id → drafted + reuse + sticky:{id}.  
    - Exact fp match still auto-reuse.  
    - Exact 2+ still conflict.  
    - fill without sticky-id with only near candidates → FAIL.  
    - Re-identify preserve filed/drafted sticky:{id} (Phase E regression).  
    - Optional: user-space / store-write / compute-tier FAIL copy helpers.  
    - `./scripts/ci-local.sh` green before push; no orphan GHA red.

---

## Suggested build order

1. Refactor `map_ask`: exact vs near; stop single-near auto-reuse; emit candidates (+ unit tests)  
2. `fill_from_store` guard for near-only  
3. Fit+Tailor near strip UI → Pick sticky-id  
4. CLI identify/fill messaging  
5. Bolted empty/error copy pass (home / store / compute) where gaps remain  
6. Full `./scripts/ci-local.sh`

---

## Out of Phase F

Fuzzy Expansion PARK; scrapers/JobSpy/ATS-gap; new Asks sidebar; career-ops PDF clone; shell redesign; demoting CLI; auto-submit; silent near fill.

---

## Success check (founder / Tester)

1. Sim dogfood seed @ tip ≥ `023502a` → Identify gap template ask.  
2. See **near stickies** (or honest full Pick) — **not** silent “From store” without Pick.  
3. Explicit **Pick** → chip + drafted; Re-identify keeps sticky:{id}.  
4. CLI: identify shows near; fill without `--sticky-id` fails; with id PASS.  
5. Trigger home/store/compute FAIL paths (or unit stubs) → bolted copy + Next.  
6. **GUI path:** Fit+Tailor near strip / Pick sticky must expose the same near candidates as library APIs (Tester dogfood was API-only; UI-only prove after implement is required).
7. UI-only closed-loop dogfood remains viable (issue #7 Tester track).
