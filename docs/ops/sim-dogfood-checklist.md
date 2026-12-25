# Checklist: simulation dogfood pack (no live IMAP)

**Goal:** Founder / Tester walks Home (auto-run latest inbound job) on **dummy data** without a live mailbox.  
**Pack:** `tests/fixtures/sim_dogfood_*.json` · seed: `./scripts/seed-sim-dogfood.sh`  
**User key:** `sim` (Home picks this; do not type it) · **DB:** `artifacts/sim-dogfood/journal.db` (not the operator `gomjobbar_journal.db`)  
**Decisions:** 0005 (career-ops sacred read-only) · 0006 (never submit) · 0022 (Home + Admin) · 0016 (mailbox `job_leads` primary)

Dummy person is **Alex Example** / `alex@example.com` only. Do not paste real PII into these fixtures.

## 0. Seed (required)

```bash
./scripts/seed-sim-dogfood.sh
# already present → no-op; replace with:
./scripts/seed-sim-dogfood.sh --force
```

Expect: user `sim` written with experiences, skills, education, raw_catches, `job_leads`, sticky categories + answers.

```bash
export JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db
uv run gomjobbar journal sim --get | head
uv run gomjobbar leads list sim
```

- [ ] Seed printed next steps and did **not** write `gomjobbar_journal.db`
- [ ] `leads list sim` shows Staff Platform Engineer @ Example Corp and Senior SRE @ Northwind Labs

## 1. Simulated Poll (IMAP optional SKIP)

Live Catchbox is **not required**. The pack already contains Catchbox-shaped `raw_catches` (accomplishment notes + job-forward emails with `example.com` / `example.org` dummy URLs).

- [ ] **SKIP** `catch --test` / `catch sim --poll` unless you *want* to exercise real GMX
- [ ] Optional: Home should already show the latest inbound job without opening a Capture page

If you do poll a real inbox, use a **different** user key and DB — do not overwrite this sim pack with live mail.

## 2. Distill (already applied; dry-run is optional)

`job_leads` are pre-populated as if Distill **Apply** already ran (`last_distill` set).

```bash
# Preview only — leads stay recorded; dummy URLs are not live postings
uv run gomjobbar distill sim --dry-run
```

- [ ] **SKIP** Distill Apply on the CLI unless you are testing `--confirm`. Home apply is automatic (Decision 0022).

## 3. Jobs (mailbox leads primary)

UI: `JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db ./run.sh` — Home should pick **`sim`** and run the latest lead.

```bash
uv run gomjobbar job load sim --from-lead 0
uv run gomjobbar job load sim --from-lead 0 --no-fetch
```

The sim leads already store a Fit-ready title and description, so `job load --from-lead 0` uses those saved fields and does not need a live GET. `--no-fetch` is the explicit offline flag. Dummy URLs are not live postings. If a lead is thin and a fetch fails, stored fields still run.

- [ ] Home does **not** ask you to pick a lead
- [ ] Stored title/description still run (paste only if body is thin)
- [ ] `job load --from-lead 0` remains on CLI; do **not** “fix” fetch by enabling scrapers

## 4. Fit (HITL + Asks)

CLI (offline JSON, no network):

```bash
uv run gomjobbar score sim --job "$(uv run python -m gomjobbar.sim_dogfood --print-role 0)"
uv run gomjobbar asks identify sim --job "$(uv run python -m gomjobbar.sim_dogfood --print-role 0)"
uv run gomjobbar asks list sim
```

UI: Home scores and tailors without an Approve click. Stickies already in the journal.

- [ ] Score/fit number appears (heuristic fallback is OK if no LLM)
- [ ] CLI `asks identify` still works for power users
- [ ] No Fit approve gate on Home

## 5. Tailor (HITL)

```bash
uv run gomjobbar tailor sim \
  --job "$(uv run python -m gomjobbar.sim_dogfood --print-role 0)" \
  --output ./artifacts/sim-dogfood/tailor \
  --print-tracker
uv run gomjobbar review sim --artifacts ./artifacts/sim-dogfood/tailor \
  --job "$(uv run python -m gomjobbar.sim_dogfood --print-role 0)" --heuristic
uv run gomjobbar gate sim \
  --job "$(uv run python -m gomjobbar.sim_dogfood --print-role 0)"
uv run gomjobbar packs assemble sim \
  --job "$(uv run python -m gomjobbar.sim_dogfood --print-role 0)" --platform greenhouse
uv run gomjobbar packs write sim --output ./artifacts/sim-dogfood/handoff \
  --job "$(uv run python -m gomjobbar.sim_dogfood --print-role 0)"
uv run gomjobbar applications track sim \
  --url https://example.com/jobs/sim-platform-001 --title "Staff Platform Engineer"
uv run gomjobbar applications list sim
```

Needs an LLM (Grok or `USE_OLLAMA=true`) for a full package; without one, heuristic/fallback still must not submit anything. `applications track` copies the mailbox-lead company when the URL matches.

- [ ] Artifacts under `artifacts/sim-dogfood/` (CLI) or `artifacts/ui-handoff/` (Home)
- [ ] File sticky / pack write is a **journal or local write**, not an application submit
- [ ] No Tailor approve gate on Home

## 6. Handoff — never submit

- [ ] Home writes **local** tracker TSV + seeds (+ fill pack JSON when assembled) (`artifacts/ui-handoff/`)
- [ ] **There is no Submit control.** Do not add one. Do not POST to an ATS.
- [ ] Human would merge tracker in career-ops later; this walk stops at local files

## 7. Sacred career-ops read-only

- [ ] Did **not** write `cv.md`, `profile.yml`, `_profile.md`, `article-digest.md`, or other sacred user-layer files
- [ ] Discover (tertiary) is a **read** of `pipeline.md` if a sibling checkout exists; skip Discover for this pack
- [ ] Scrapers / JobSpy / ATS-gap stay **frozen** — not part of this walk

## Out of this checklist

Live IMAP hardening, scraper expansion, auto-submit, Phase B/C/D shell redesign, mutating the operator `default` journal.

## When something fails

| Step | Fallback |
|------|----------|
| Seed refused `gomjobbar_journal.db` / user `default` | Use default `artifacts/sim-dogfood/journal.db` + `sim` (or `--force` only if you mean it) |
| Job URL fetch failed | Expected for a thin dummy URL. Sim leads already store Fit-ready fields; `--no-fetch` skips HTTP. Or use `--job` JSON from `--print-role` |
| LLM down | Heuristic score still walks Fit; skip quality judgment |
| Empty Jobs | Re-run seed `--force`; confirm `JOURNAL_DB_PATH` and UI user key `sim` |
| Unsure | `docs/DECISIONS.md` 0005/0006/0016; `docs/ops/runbook-mvp.md` |


## Fill / create-once (Phase C)

1. On Fit, run Identify (or CLI `asks identify`).
2. **Fill-from-store** should reuse seeded stickies for: Why this company? / Work authorization / Salary / Tell me about a time.
3. Gap asks like `Can you cite Go?` will **FAIL** with Store miss — **Create once** with the exact prompt text, categorize, File sticky.
4. Re-identify should map=reuse when fingerprints match.

Break detail: [sim-dogfood-BREAK-REPORT.md](sim-dogfood-BREAK-REPORT.md).
