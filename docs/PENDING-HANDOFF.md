# Gom Jobbar: pending handoff (branch `build/ajs-port`, 2026-10-19)

**Purpose:** Keep queue freeze + design map accurate so another model/harness can take over without bot chat history.

## 2026-11-25 GB-9 experience schema and capture skill

Decision 0032 adds an optional experience graph on the existing journal: skills, projects, and contexts, with layer, depth and years, scope, integration role, evidence, adjacency, and visibility. `gomjobbar experience validate FILE` checks the schema and runs the frozen B2 privacy scan. It does not submit. The in-repo skill is `skills/experience-capture/` (generic prompt, fake fixture only). Personal experience records belong in gomjobbar-ops, not in this public repo. Existing journals without the new fields remain valid. Nothing is submitted.

## 2026-11-24 privacy gate frozen at rc-10

The owner froze the Decision 0030 privacy gate at `32ad3b331d3ad368011c1510efcf0a52ef275ad3`. No more rcs and no more scanner work. The reason is that the wording edge cases had gone too deep for a v1 safety check. Decision 0031 records the freeze and the low-priority leftovers. v1 work now moves to five real applications. Nothing is submitted.

Low-priority leftovers: TypeScript-sense "prior TS"; "tier 3 background jobs" over-block; rows/records ranges warn; bare 185k-ish, 180k/200k, and "180k or 200k" are silent; "cleared by the <agency>" only warns; warning spans show a folded dash; mutants M4, M5, M14, M19. A GitHub issue is not filed; a form for that is pending with the owner.

## 2026-11-24 rc-10 on `bot/rc10-1124`

rc-10 is on `bot/rc10-1124`, based on `16fe153`. Decision 0030 rc-10: Reviewer B1 (Secret tooling and Q&A) plus Tester's 5 post-freeze blockers on the same pin. The frozen 219-case bar was already met; these are regressions and exact terms. Lead's pass bar is unchanged. This pin is not a Tester or Reviewer pass yet.

- Secret: no-article form is holds/held only; have/with/obtained need an article; tooling nouns after secret are excluded. Class test: every verb x article x tooling noun.
- hourly is pay for a bare amount, not before a quantity plus a storage or job unit.
- Q/L: skip Q&A and Q/A; the letter must end the phrase or be followed by a level word. `current Q roadmap` and `holds Q items` pass.
- Investigation tiers: fold Roman and spelled-out forms to digits once, then one pattern. `tier 3 background jobs` is a known over-block, filed as a follow-up, not fixed.
- `cleared by` plus a dotted agency acronym hard-blocks after dots are folded out.
- Mutants killed: optional article, dropped Q&A guard, M1, N7, N8.
- Still open: Decision 0028 redirect and private-address checks, tracked `cvs/` and seed journal (owner decision), capture serve legacy user fallback, and full posting-blanking in distill beyond keeping the job lead. Commit `8061915` on main keeps its `wip:` title. Tester rc-8 survivors M4, M5, M14, and M19 stay follow-ups, along with the T0 issue listing the non-blocking should-fixes. Nothing is submitted.

## 2026-11-24 rc-9 on `bot/rc9-1124`

rc-9 is on `bot/rc9-1124`, based on `0a54031`. Decision 0030 rc-9 is Lead's call after Reviewer and Tester both failed rc-8. The pass bar is frozen at Tester's 219-case held-out corpus: 0 silent leaks and 0 must-pass false positives. This pin is not a Tester or Reviewer pass yet. Later Tester probes may only block for exact level terms, pay with context, bare amounts in non-numeric answers, or regressions; anything else is a follow-up issue.

- Non-negotiable: Build may never downgrade an exact level term to a warning. "prior TS" style and Tier 3-5 plus investigation, background, or BI hard-block. "Tier 3 role/position/level" still warn.
- "cleared for Q" / "cleared for a Q" and the other Q/L status-verb forms hard-block. Bare "Q" or "L" in ordinary text still passes.
- "cleared by DCSA/DOD/DOE" and post-verb "cleared DOD/DOE" hard-block, closing the baseline silent leak.
- Range separators (Unicode dashes, through/thru, tilde) and decimal bounds are not silent. Storage, bandwidth, and capacity units, allowlisted located/based postal codes, and `t3.medium` next to an ordinary engineering role stay clean.
- Heuristic review records warnings in the report and `review.md`. `_dspy_call` returns warnings per call. The three-class corpus test locks each line's class; a reclassification must edit the fixture.
- Small follow-ups done: "holds Secret" without an article, "hourly 120". `Degree: 12,000 hours` stays rejected (conservative, not a leak).
- Still open: Decision 0028 redirect and private-address checks, tracked `cvs/` and seed journal (owner decision), capture serve legacy user fallback, and full posting-blanking in distill beyond keeping the job lead. Commit `8061915` on main keeps its `wip:` title. Nothing is submitted.

## 2026-11-24 rc-8 on `bot/rc8-1124`

rc-8 is on `bot/rc8-1124`, based on `3e7565b`. Decision 0030 rc-8 (Reviewer B1 and B2, Tester must-pass FPs and silent range shapes). Lead's pass bar is unchanged: 0 silent leaks and 0 must-pass false positives. This pin is not a Tester or Reviewer pass yet.

- Reviewer B1: `require_clear_for_model` returns REVIEW warnings, and `apply_banned_draft_status` records them on every write. `review`, `tailor --review`, `prepare`, `score`, and `distill` print the REVIEW line naming the span, exit 0, and keep the warnings in the package or report. UI tailor views caption the same lines. A mutant that drops warning surfacing at the chokepoint is killed. A test enumerates model call sites and asserts each one goes through the guard, and that `_complete` records the returned warnings.
- Tester must-pass FPs reconciled with B1: warn only when a level or status qualifier is nearby. Must not warn or block: `Tier 1-5 support`, `t3.medium` / `t3-medium`, and `cleared` plus work nouns (`tickets`, `alerts`, `backlog`, `blockers`). Must warn: `Tier 3 role/position/level/investigation`, `cleared prior to joining Acme`, `prior TS`. Those lists are in `tests/fixtures/must-pass.txt` and `tests/fixtures/must-warn.txt`.
- Follow-ups: `DCSA cleared` is an exact term and FAILs. `prior TS` warns. `prior TS/SCI` FAILs because TS and SCI supply level context for each other.
- Reviewer B2: grouped amounts under 100k and ungrouped 5+ digit integers are amounts in a non-numeric category. `Degree: 99,500`, `85,000`, `50k`, and `185000` are rejected. Years, zips, short counts, and `401k` stay allowed. The `>= 100_000` threshold is removed; tests kill the scale, grouping, 5+ digit, and `_amount_skipped` (401k) mutants, plus the Tier 5 support lookahead.
- Range detector: any two-number range joined by `to`, `-`, or `and` after `between`, with k, thousand, or a 6+ digit bound, blocks with pay context and warns without. Throughput and latency units do not warn. This closes `180 to 200k`, `180k-200k`, `between 180 and 200 thousand`, and `180,000 to 200,000`.
- Should-fix: a review Recovery line on a restricted CV or letter names `targeted_resume_md` or `cover_letter_draft`, not the journal. `Years of experience` is an allowlisted numeric category (`10` allowed, `185k` rejected).
- Still open: Decision 0028 redirect and private-address checks, tracked `cvs/` and seed journal (owner decision), capture serve legacy user fallback, and full posting-blanking in distill beyond keeping the job lead. Commit `8061915` on main keeps its `wip:` title. Nothing is submitted.

## 2026-11-24 rc-7 on `bot/rc7-1124`

rc-7 is on `bot/rc7-1124`, based on `0155d53`. Lead's call (Decision 0030 rc-7): stop widening exact-match regexes. The pass bar is 0 silent leaks and 0 must-pass false positives. A must-pass false positive is a block or a warning on a clean infra line. This pin is not a Tester or Reviewer pass yet.

- Saved answers: a non-numeric allowlisted category that holds a bare number-shaped amount is rejected. `Degree: 185k` and `Education: 185k` are restricted. `Education: 2019`, `Location: 94107`, and `Start date: 2 weeks` stay allowed.
- Exact level terms still FAIL (`cleared previously`, `Holds T-5`, `Holds Tier 3`, `acme/t5_tools`). Ambiguous level vocabulary is a non-blocking REVIEW warning that names the span, exits 0, and still writes: status-first wording with a short gap (`cleared in a prior role`), support-tier (`Tier 1 support`, `Tier 3 support`), instance-family names (`t3.medium`, `t3-medium`), and `cleared` plus an ordinary noun (`cleared the backlog`). An ambiguous hit counts as warned, not leaked, and must never silently pass.
- Worded ranges (`180 to 200 thousand`, `180k to 200k`, `between 180k-200k`) FAIL when there is pay context and warn when there is not. `between 180k and 200k req/s` and `180 to 200 thousand requests` do not warn. `between 180k and 200k users` still warns. No deferrals.
- Reviewer B1 tests: a restricted CV or letter, with a clean journal, FAILs review with 0 model calls. W3, W4, and a replace-whole-list mutant are killed. W2 (drop journal) stays equivalent. W5 (drop research note) stays moot while research is off (Decision 0025).
- Still open: Decision 0028 redirect and private-address checks, tracked `cvs/` and seed journal (owner decision), capture serve legacy user fallback, full posting-blanking in distill beyond keeping the job lead, and the review recovery line that still names the journal when the hit is in a draft. Commit `8061915` on main keeps its `wip:` title. Nothing is submitted.

## 2026-11-24 rc-6 on `bot/rc6-1124`

rc-6 is on `bot/rc6-1124`, based on `8281915`. Decision 0030 amendment (Reviewer B1: scan journal-derived review texts, not the whole prompt that embeds the posting; Tester class closures for `between Nk and Mk`, standalone T-5, hyphen-folded level phrases, and cleared-first prior status). This pin is not a Tester or Reviewer pass yet.

- Model-backed review still sends the full prompt, including job JSON, to the model. The pre-model scan covers the cv, letter, journal context, and research note only. A clean journal plus a posting that names `$160,000 to $200,000 per year` and a level is PASS and the model is called once. A dirty journal with the same posting is FAIL and the model is not called. Tailor, assess, and prepare already omit posting text from scan inputs. Distill still records a LinkedIn job lead extracted before the scan when a forward quotes a range; status is FAIL and experience distill does not copy the range.
- The non-blocking REVIEW warning also fires for bare `between <N>k and <M>k`. `between <N> and <M>k` and `low/high Ns` already warned. Pay-word variants still FAIL.
- Standalone investigation-tier tokens, including `T-5` / `T5`, match without a trailing background word. `_level_text` folds `-`. Level phrases use the shared separator class. Prior-status wording matches `cleared previously` and `cleared-previously`. `t3.medium`, `Tier 1 support`, `cleared the backlog`, and `Cleared 2,000 tickets` still pass. `skills log --repo` rejects a hyphen-joined level slug.
- ATS JSON evidence uses `_snippet_covered_by_clean_context`, matching the markdown audit, so `Cut AWS spend by $400k` does not fail when a quoted snippet drops the cost wording.
- UI tests resolve repo files from `Path(__file__)`, so they pass when pytest is run outside the repo root.
- Small false-positive exemptions: `$10M/day` throughput, `99.9 SLO`, and `ctc of 50 pods`.
- Mutant notes (focused suite of 499 review/scan tests, plus the full native gate on the unmutated tree): a whole-prompt review scan, a no-op `_fold_amount_letters` (K2, leading homoglyph `Base salary I0k at Harbor.`), dropping the PASS gate before `package["warnings"]` (W5), dropping the standalone T-5 token, dropping the optional `k` on the first bound of `between Nk and Mk`, dropping cleared-first prior-status wording, and using the weaker cover helper on ATS JSON evidence are all killed. A5 / A2 (the ASCII-label check) remains equivalent while allowlist anchors are exact; the allowlist is not weakened. Dropping the hyphen fold in `_level_text` alone is also equivalent, because `{_SEP}` already matches `-`; the fold is still kept. Commit `8061915` on main keeps its `wip:` title.
- Still open: Decision 0028 redirect and private-address checks, tracked `cvs/` and seed journal (owner decision), capture serve legacy user fallback, allowed-label bare values such as `Degree: 185k`, `180 to 200 thousand` and a bare `S3cret` (Decision 0030 context), and full posting-blanking in distill beyond keeping the job lead. Nothing is submitted.

## 2026-11-24 rc-5 on `bot/rc5-1124`

rc-5 is on `bot/rc5-1124`, based on `793fca0`. Decision 0030 amendment (Lead: no carve-out for distill or review; exact allowlist; non-blocking REVIEW warning). This pin is not a Tester or Reviewer pass yet.

- Allowlist prefixes match whole labels exactly. A trailing `.*` on relocate or right-to-work is not present. Deny words win over the allowlist. Education stays allowed and is backup-scanned.
- `distill_catches` and the review path run the same pre-model scan as tailor. Review prompts use `draft_context` only (matching roles and allowlisted answers). A hit is FAIL, no model POST, and a recovery line. Restricted catches are skipped; the heuristic fallback does not copy their raw text. Autorun does not crash. The CLI exits 1 when any catch is blocked.
- Every `_dspy_call` must pass `inputs`. `review._complete` calls `require_clear_for_model`. A test enumerates those call sites.
- Held-out leak classes are closed by class (currency quotes, approx magnitude, spelled six figures, equity grant, Tier 3-5, SF-86 / e-QIP / NBIS, prior-cleared, dotted S.C.I., hyphen or underscore level phrases, combining accents, digit-letter swaps). Tester still owns the held-out corpus; Build did not see it.
- An ATS evidence snippet that is a substring of a longer clean resume, letter, or fact-sheet sentence is not a pre-write hit. `Cut AWS spend by $400k` stays consistent across the role scan and the package scan.
- Lead: a bare `between X and Y k` or `low/high Ns` phrase with no pay word or unit is a non-blocking REVIEW warning. The warning names the span, the command exits 0, and writes go ahead. `salary in the low 190s` remains a FAIL.
- `applications list` still prints clean rows first, then FAIL, and exits 1 when a submit time is unparseable.
- Mutants (49 runs including baseline, full suite minus the git banned-term scan, 6 workers): 45 killed, 3 equivalent survivors, baseline survived. Survivors: the ASCII-label check (equivalent while allowlist anchors are exact; not weakened), allowlist `.search` instead of `.match` (equivalent because the pattern is already `^...$`), and dropping the old T-5-only alternation (equivalent because Tier 3-5 and `t-[3-5] background` remain). Commit `8061915` on main keeps its `wip:` title.
- Still open: Decision 0028 redirect and private-address checks, tracked `cvs/` and seed journal (owner decision), capture serve legacy user fallback, allowed-label bare values such as `Degree: 185k`. Nothing is submitted.

## 2026-11-24 rc-4 on `bot/rc3fix-1124`

rc-4 is on `bot/rc3fix-1124`, based on `b783cae`. Decision 0030 (structural B2; denylist kept only as a backstop). Lead's rc-4 DoD is the same design.

- Saved answers are default-deny. Only allowlisted label categories are sourced (work authorization, location, relocation, start date, links, work setup, education). Free text, snake_case pay labels, and non-English labels are never sourced.
- Journal text that matches a posting is scanned before any model call. A hit is FAIL at `model_input`, no model call, and zero files.
- Pay needs context (pay word, pay unit, currency, or an adjacent qualifier). Bare metrics such as `12,000 nodes` and `50k users` pass. Level wording needs level context. `JS to TS` and `Languages: Go, Python, TS` pass.
- `synthesis.json` extra fields are scanned before write. Fact sheet bullets are one line each. `applications list` shows no due date for an unparseable `submitted_at`. A date-only due date shows the zone in effect on that day (PDT or PST).
- `scripts/ci-local.sh` fails on any `fatal:` line or git error line from trufflehog, and handles an empty mounts array on bash older than 4.4.
- Commit `8061915` on main keeps its `wip:` title. Main history is not rewritten.
- Still open: Decision 0028 redirect and private-address checks, tracked `cvs/` and seed journal (owner decision), capture serve legacy user fallback. Nothing is submitted.

## 2026-11-24 rc-3 on `bot/rc2fix-1124`

rc-3 fixes are on `bot/rc2fix-1124`, based on `f5fa4ed`. Decision 0029. Decision 0028 behavior is unchanged (`load_job_from_url` still has no redirect or private-address block). `cvs/` and `data/journal_seed_<user>.json` were not touched.

- Draft scans normalize with NFKC, strip format characters, fold Cyrillic and Greek lookalikes, and collapse separators. The repo-wide guard stays the literal banned word. Compensation is a value shape. `401k`, a bare `4k` display, `$5,000 budget`, and `Saved $2M in cloud costs` pass. Hourly rates stay restricted. `Secret management with Vault`, `TypeScript (TS)`, `TS/JS`, `SCSS`, and `Cleared the backlog` pass.
- Saved answers are restricted by question category or value shape. `Work authorization` / `US citizen` stays available. There is no label allowlist.
- Before any write, `tailor` and `prepare` scan the resume, letter, fact sheet journal sections, answers, outreach, synthesis fields, report seed, tracker row, and ATS audit. A hit is FAIL and zero files. Recovery names the artifact. Fact sheet `Job`, `Requirements`, and `Gaps`, plus posting-only ATS echoes, do not fail a clean journal.
- `follow_up_due` is the local calendar day of `submitted_at` plus 5 days. `submitted_at` storage stays UTC. `applications list` prints an unparseable `submitted_at` once.
- `_phone_from` masks a year span first, so `555 123 4567 2019 - 2023` returns the phone. `skills log` uses the same draft scan on `--skill`, `--repo`, and `--context`.
- `scripts/ci-local.sh` runs trufflehog in git mode only. A git error fails the step. A worktree mounts the git common dir read-only at the host path, without `:Z` on that mount.
- Nothing is submitted.

## 2026-11-24 rc-1 on `bot/rc1fix-1124`

rc-1 fixes are on `bot/rc1fix-1124`, based on `origin/main` `d4986e103f346948fe7f255c55f3011cc2062f76`. Decisions 0027 and 0028.

- `tailor`, `prepare`, and `fact-sheet` scan before any package print and before any write. FAIL or REVIEW creates no output directory and no files, prints only the status line and Recovery, and exits 1. The scan covers the resume, cover letter, fact sheet, answers, and outreach text. Home does not write those statuses either.
- Draft scans reject the literal banned word, level wording, and compensation amounts. The repo-wide guard stays the literal word so existing docs that mention pay are unchanged. Saved answers on pay prompts, level wording, or any other banned term stay out of Saved answers and out of model draft context.
- Application CLI stamps show local time with a short zone label. Storage stays UTC. A date-only due date keeps that day. An unparseable non-empty `submitted_at` is FAIL plus Recovery on `list` and `follow-up`. Marking a row `submitted` again clears `followed_up_at`.
- `http_job_url` is the URL check for track, dismiss, stage, and follow-up. `ftp://host/x`, `file://host/x`, and `http:foo` are refused.
- Draft writes are atomic (`tempfile` in the same directory, then `os.replace`). A bad database, a truncated database, a corrupt journal JSON row, or an unwritable directory prints FAIL and Recovery and does not print a traceback. Point `GOMJOBBAR_DATA_DIR` or `JOURNAL_DB_PATH` at a fresh writable folder when the database cannot be used.
- The UI fallback operator key is `default`. Decision 0022 still yields an empty seeded operator to sim.
- **Deferred (Decision 0028):** do not add redirect or private-address blocking in `load_job_from_url` until a later decision names the ranges and the redirect rule. `http_job_url` still requires http or https and a host.
- `cvs/` and `data/journal_seed_<user>.json` were not touched. Nothing is submitted.

## 2026-11-24 S5 on `bot/s5-1124`

S5 (intake from applicant tracking systems) landed on `origin/main` at `225c529` on 2026-11-24 (America/Los_Angeles).

- `parse_job_posting` turns HTML and a URL into a job dict. No I/O. `load_job_from_url` fetches, then uses that parser. `gomjobbar job intake --html FILE` uses the same parser, so a saved page needs no network.
- JSON-LD `JobPosting` is preferred. Public posting HTML fallbacks cover Greenhouse, Lever, and Ashby. A Workday public posting is read only when the saved HTML already contains `jobPostingInfo`. No login. No apply automation. No Playwright, no JobSpy, no ATS atlas.
- CLI: `gomjobbar job intake USER` with exactly one of `--job-url`, `--html FILE`, or `--job JSON`. `--track` calls the existing `track_job` on the journal key `applications`. Nothing is submitted. No second store. No career-ops write.
- A non-http URL, an authwall or empty page, an untitled or boilerplate title, or a thin or script-only description exits non-zero. Recovery: paste `--job` JSON or pass `--html` of a saved posting. A missing journal exits non-zero with a recovery hint.
- The shape is reversible (ops D-0008). Decision 0006 still holds. HTML scrapers stay HOLD.
- Next is the release candidate. This slice does not start it.

## 2026-11-24 S4 on `bot/s4-1124`

The due-date bullets below describe the S4 landing. Decision 0029 counts those five days on the local calendar. `submitted_at` storage stays UTC.

S4 (an application list with a 5-day follow-up) landed on `origin/main` at `aafcf09` on 2026-11-24 (America/Los_Angeles).

- The journal key stays `applications`. There is no second store. Career-ops is not the source of truth for this list.
- Marking a row submitted keeps `submitted_at` and stores `follow_up_due` as the UTC date of `submitted_at` plus 5 calendar days. A submitted row that is missing the due date shows that same date when listed. A stored due date stays as stored.
- `followed_up_at` starts empty. `gomjobbar applications followed-up USER --url URL` sets it to now. The stage stays submitted. Nothing is sent.
- A follow-up is due when the stage is `submitted`, `submitted_at` is set, `followed_up_at` is empty, and today's UTC date is on or after `follow_up_due`. Dismissed rows, rows that are not submitted, and rows already followed up are not due.
- CLI: `applications list`, `track`, `stage`, `follow-up` (`--due` is the default), and `followed-up`. A missing journal, a bad URL, an unknown stage, or a stage change for a job that is not tracked exits non-zero with a recovery hint. An empty follow-up list exits 0.
- `stage submitted` is a local record that the operator already applied. Nothing is submitted. No reminder is emailed.
- The follow-up shape is reversible (ops D-0007). An artifact path on the row was skipped.
- Next is S5 (intake from applicant tracking systems).

## 2026-11-24 S3 on `bot/s3-1124`

S3 (a fact sheet for each job posting) landed on `origin/main` at `6e43157` on 2026-11-24 (America/Los_Angeles).

- Artifact: `fact_sheet.md` next to `tailored_resume.md` and `cover_letter.md`. No new journal key. Application-row links stay S4.
- Headings: Job, Requirements, Matching facts, Gaps. Bullets only, plus a one-line title and an offline italic label. Facts are journal wording. Gaps are posting requirements with no journal match. Nothing is submitted.
- `tailor --output` and `prepare` write the sheet when they write the other drafts. `gomjobbar fact-sheet USER --job JSON|--job-url URL [--output DIR]` writes it without a role sentence. Without `--output`, the file goes under `<data-dir>/artifacts/<slug>/` and the command prints the path.
- A role-sentence REVIEW still writes no passing package, including no passing fact sheet.
- The sheet is scanned with `gomjobbar/term_scan.py` together with the resume and the letter. A hit is status FAIL. The command exits non-zero. The file may stay. Nothing is submitted.
- Next is S4 (an application list with a 5-day follow-up).

## 2026-11-24 S2 on `bot/s2-1124`

S2 (resume and cover letter, the role-sentence form, and a banned-term block on those drafts) landed on `origin/main` at `d3275c8` on 2026-11-24 (America/Los_Angeles).

- Role sentence: `role_needs_sentence`, `first_role_needing_sentence`, `set_role_sentence`. Home form when every matching role is empty. CLI: `gomjobbar role sentence USER --title TITLE [--company COMPANY] --sentence TEXT`.
- `generate_tailored_application`, `tailor`, and `prepare` do not invent that sentence. Status REVIEW, exit non-zero, no passing package. Recovery names the CLI and the Home form.
- Offline tailor and prepare write `tailored_resume.md` and a real `cover_letter.md` stub from the journal and the job. Nothing is submitted.
- Both drafts are scanned with `gomjobbar/term_scan.py`. A hit is status FAIL, exit non-zero. Draft files may remain. Nothing is submitted.
- D-0004: `Skill` evidence and aliases survive a `JournalData` round-trip. Persistence stays raw JSON.
- Next is S3 (a fact sheet for each job posting).

## 2026-11-24 S1.5 on `bot/s1p5-1124`

S1.5 (skill tracking) landed on `origin/main` at `5898d60` on 2026-11-24 (America/Los_Angeles).

- API: `record_observed_skill` and `list_observed_skills` in `gomjobbar/skill_match.py`.
- CLI: `gomjobbar skills log USER --skill NAME [--date YYYY-MM-DD] [--repo REPO] [--commit SHA] [--link URL] [--context TEXT]` and `gomjobbar skills list USER`.
- Evidence lives on the journal skill record (`evidence` list). `journal --get` shows it. No second store. Nothing is submitted.
- Drop-in: `templates/skill-tracking/AGENTS.md` and `templates/skill-tracking/SKILL.md`.
- Next is S2 (resume and cover letter generation, with the role-sentence form and a banned-term block).

## 2026-11-24 S1 on `bot/s1-1124`

S1 landed on `origin/main` at `6d44d04` on 2026-11-24 (America/Los_Angeles).

- `GOMJOBBAR_DATA_DIR` is the data folder (journal database, capture blobs, artifacts, application rows, and `.env` when that variable is already set). `JOURNAL_DB_PATH` still wins for the database file. Blobs stay next to that file. With neither variable set, the folder is `${XDG_DATA_HOME:-$HOME/.local/share}/gomjobbar`.
- Probe fixes ported from `bot/gom36-probe-1031` without merging that branch: PDF display drops heading hashes and bullet markers, a year span is not a phone, `review --strict` exits 2 on REVIEW and FAIL stays 1, the reviewer posts to the native Ollama generate route, rank ties break on title then job key, `rank --fetch` skips a lead already loaded for that URL, a freehire error envelope is not cached, and niche fetch defaults to 20. The user-agent stays `themark-net/gomjobbar`.
- Moved to gomjobbar-ops: `tests/test_sim_dogfood.py` and the two `GOMJOBBAR_LIVE` smokes (`test_live_ollama_smoke_skipped_unless_opt_in`, `test_live_portal_smoke_skipped_unless_opt_in`). `gomjobbar.sim_dogfood` and the synthetic fixtures stay here.
- Podman `./scripts/ci-local.sh` installs `poppler-utils`. GitHub Actions already installs it.
- At the S1 landing, S1.5 was not in this repo. It is implemented on `bot/s1p5-1124`. See the section above. Next after that branch lands is S2.
- Personal files under `cvs/` and `data/journal_seed_<user>.json` are still tracked. Moving them, and any history rewrite, stays a later pre-public decision.

## 2026-11-22 M0: repo split (gomjobbar + private gomjobbar-ops)

- Canonical checkout is now `~/DEVELOP/gomjobbar` (themark-net/gomjobbar). `~/DEVELOP/jobbar-master` was archived to `~/DEVELOP/archive/2026-11/jobbar-master` after its data was copied and checksummed.
- The owner's real journal db, capture_blobs, old artifacts and .env now live in private `themark-net/gomjobbar-ops` under `data/`.
- Run against it today: `JOURNAL_DB_PATH=~/DEVELOP/gomjobbar-ops/data/gomjobbar_journal.db` (blobs found next to the db; source `data/.env` yourself, `load_dotenv()` will not find it).
- Local role-sentence edits from jobbar-master were byte-identical to branch `wip/role-sentence-form-0925`; nothing else to save.
- M0 verify at `48d63a7`: `./scripts/ci-local.sh native` exit 0 (ruff clean, pyright 0, 358 passed / 2 skipped, trufflehog 0/0). Plain `uv run pytest -q` fails because pytest is not a project dependency; use ci-local.
- Standing rule (owner, 2026-11-22): tests here are built-in/unit/general only; dogfood, real-data and Tester evidence go in gomjobbar-ops.
- Decisions (owner, 2026-11-22): track applications inside Gom Jobbar (not career-ops); Grok writes, local Ollama fallback; finish role-sentence form in v1; mail threading (`bot/gom-dogfood-1031`) after v1; follow-up default 5 days.

S1 first items: (1) `GOMJOBBAR_DATA_DIR` setting; (2) move personal data out of tracked files (cvs/ resumes with name and email, `data/journal_seed_<user>.json`, name hits in docs) and decide on history rewrite before any public release; (3) move dogfood-flavored tests and fixtures to gomjobbar-ops where they use real data.

## 2026-10-19 tip

Branch `build/ajs-port` off `origin/main` `edb3c44`. Decision **0025** (Accepted) narrows the scraper freeze from 0020 / 0022 / 0023 only for (a) read-only LinkedIn guest and freehire search into `job_leads` and (b) a local CV/letter PDF render + verify. Career-ops still owns the tracker and its own PDFs (0005 / 0014). Still rejected: Playwright, JobSpy, logins/cookies, apply/submit, Remote In Tech (T-0027), auto-bind. Nothing submits (Decision 0006). Draft PR #33 was not touched. This is not a Feature GO. Detail: `docs/ops/HANDOFF-ajs-port-2026-10-19.md`.

## 2026-10-09 tip

Branch `build/gom-1009` off `origin/main` `00faa55`. This slice refreshes the handoff and adds two offline tests: `tests/test_home_smoke.py` (Streamlit Home on a seeded sim journal, no LLM) and `tests/test_cli_entry.py` (`python -m gomjobbar --help`, plus the console script beside `sys.executable`). No `gomjobbar/` product change. Not a Feature GO. Draft PR #33 stays do-not-touch.

**Main tip (origin):** `00faa55` — PR #34 squash-merged 2026-10-06 (reconcile 09-25 UI / browser / fit Home stack + design pack 51). Pull 32 tip `f572791` and pull 31 tip `a5a379c` are ancestors.

**Reconcile tip:** PR [#34](https://github.com/themark-net/gomjobbar/pull/34) squash-merged 2026-10-06 at `00faa55` (branch was `bot/reconcile-0925-ui`). 09-25 UI / browser / draft_sources / fit Home stack cherry-picked onto origin/main. Preserves the babysit product previously visible on drafts #33/#28/#22. **Design pack 51** (`docs/design/51-HOME-BROWSER-FIT-AMEND.md`, landed at `7106404b8b9d802d5496a759010353beeeddb444`) authorizes that Home + Admin / browser fills / fit-matched-roles chrome (Decisions **0022** / **0023**); broader shell redesign and scraper chrome stay frozen. **Merged. Not a Feature GO.**

**Org posture:** Feature **STAND BY**. **Not a Feature GO.** HTML scrapers, Playwright, JobSpy, journal ROI, T-0025, T-0027, and T-0028 stay frozen. Never auto-submit (Decision 0006). Jobbar HTML scrapers **HOLD** / JobSpy **HOLD** / pfy catalog **HOLD** / **LIVE_HARD_OFF**. **Standing rule:** every work slice ends with a handoff doc in-repo (`docs/PENDING-HANDOFF.md` and/or `docs/design/`).

## Reconcile 2026-10-06 — 09-25 UI onto origin/main

Squash-merged to main as `00faa55` (PR #34, 2026-10-06). Branch `bot/reconcile-0925-ui` started from `origin/main` (`f572791`). Cherry-picked the nine local-main commits (merge-base `a5c81848` → `2d266309`) in order:

1. HITL docs rollup
2. Home auto-run + advisory resume send-check (Decision 0022)
3. Browser fills / skill pins / tracked applications (Decision 0023)
4. Intake score/tailor from saved posting
5. Tailor draft from matching roles + answers (`draft_sources`)
6. Fills dropdown label fix
7. Fit score from matching roles only
8. Matched roles under fit score (UI)
9. Add a role from Home when none match

**Kept from origin:** ATS T-0026, niche catalog tier / S/A boost / outreach (pulls 25/29), T-0049 offline CLI fixes (pull 30), heuristic identify skill gaps (pull 31), handoff tip currency (pull 32).

**Left out:** the owner's uncommitted WIP in `current` (`draft_sources.py` / `ui/simple.py` / `test_draft_sources.py`) — not copied. Do not force-push the owner's dirty tree or `main`.

**Docs note:** Local HITL public-copy OQ renumbered to **OQ-0014** (origin already used OQ-0013 for ATS). T-0024 dual intent kept (local Decision 0023 browser memory + origin niche catalog).

## On main — pulls 29, 30, and 31

| Pull | Tip | What shipped |
|------|-----|----------------|
| 29 | `b1808e8` | Catalog `source_platform` / `tier` on niche postings, S/A fit boost (+3 / +2 only when the unboosted score is already >= 50), and `tailor --outreach` drafts. Nothing is sent. `submitted` stays false (Decision 0006). |
| 30 | `75e337c` | T-0049 offline dogfood CLI fixes: structlog on stderr, skip DSPy when no LLM keys (no-keys hang), and `job load --from-lead --no-fetch`. T-0049 is not declared passed. |
| 31 | `a5a379c` | Heuristic identify emits required skill gaps such as `Can you cite Go?` when no LLM is configured. The journal is not written. |

Pull 25 (`d246612`) already had the niche board seed and the one read-only Remotive GET. HTML scrapers are still not started.

## Heuristic identify skill gaps (pull 31, `a5a379c`)

With no LLM backend, `assess_job_fit` still uses `_heuristic_assess`. That path used to set `missing_skills=[]`, so `asks identify` never emitted `Can you cite Go?` even when the ATS audit already reported required **Go** missing from the sim journal.

`_with_ats` now copies T-0026 required misses (`required_skill_gaps`: posting display text, weight `required` only) onto the heuristic assessment. Preferred-only misses are not gap asks. Terms the journal already evidences stay in `matched` and are not listed. The journal skills, experiences, catches, and raw text are not modified, and no evidence is invented. DSPy `missing_skills` is left as the model returned it.

Seeded sim role 0 (`Staff Platform Engineer`) emits exactly one cite-gap: `Can you cite Go?`. Python, Kubernetes, Linux, and the other journal skills do not become gap asks.

```bash
uv run pytest -q tests/test_sim_dogfood.py::test_identify_without_llm_emits_go_gap_on_sim_role
```

**Still open:** Streamlit Today/Setup/Jobs/Fit/Tailor/Handoff was not exercised. `capture serve` stays unpaired without `GOMJOBBAR_LAND_TOKEN` (expected). Gap-skill fill still needs a create-once sticky.

**Hard limits still hold:** no HTML scrapers, no Playwright, no JobSpy, no journal ROI, no T-0025, no T-0027, no T-0028, no auto-submit (Decision 0006). Home/browser/fit chrome landed on main in PR #34 (`00faa55`) and is **authorized by design pack 51** (Decisions 0022/0023) — not a blanket UI freeze; broader shell redesign and scraper chrome stay frozen. Reusing `gomjobbar/ats.py` for this list is not an ATS-gap feature unfreeze.

---

## T-0049 offline dogfood pass (pull 30, `75e337c`)

Walked on `bot/t0049-sim-dogfood` from `d246612`, then landed on main. Today → Setup → Capture (phone land `--source mobile-fixture`) → Jobs → Fit → Tailor → Handoff(+packs) on a **temp sim journal** (`tmp/t0049-dogfood/journal.db`, user `sim`). No real journal. No Streamlit. No live HTTP. No LLM keys. This walk does not declare T-0049 passed.

**Found and fixed (non-UI), on main since pull 30:**

| Break | As found | Fix |
|-------|----------|-----|
| Documented `score --job "$(python -m gomjobbar.sim_dogfood --print-role 0)"` | `Bad --job JSON: Extra data: line 1 column 5` (structlog `config loaded` on stdout) | structlog → stderr |
| Score / tailor / distill with no GROK and `USE_OLLAMA=false` | Still built `dspy.LM(xai/grok-4)` and hit/waited on network | `_llm_backend_ready()` skips DSPy → heuristic / offline stub. Distill uses `_dspy_call`. |
| `job load --from-lead 0` | Always GET dummy `example.com` URLs | `--no-fetch` uses stored Fit-ready fields |

**Recorded, still open after that walk:** Streamlit Today/Setup/Jobs/Fit/Tailor/Handoff. `capture serve` unpaired without `GOMJOBBAR_LAND_TOKEN`. Heuristic identify left `missing_skills=[]` on that walk (no “Can you cite Go?”). Pull 31 fixed that gap on main — see the section above. UI and `capture serve` are still open. Gap-skill fill still needs a create-once sticky.

**Pull 29 (`b1808e8`) is on main:** catalog tier on niche postings, S/A fit boost (+3 / +2 only when the unboosted score is already >= 50), and `tailor --outreach` drafts. The walk that started at `d246612` recorded `--outreach` as missing. That command shipped in pull 29. Nothing is sent. `submitted` stays false (Decision 0006).

Break log: `docs/ops/sim-dogfood-BREAK-REPORT.md` § 2026-10-04.

**Hard limits still hold:** no HTML scrapers, no Playwright, no JobSpy, no journal ROI, no T-0025, no T-0027, no T-0028, no auto-submit (Decision 0006). Pack 51 authorizes the Home/browser/fit stack that landed on main in PR #34 (`00faa55`); new shell redesign beyond that stays frozen.

---

**Previous CEO daily touch:** 2026-10-02. **Repo tip then:** `a5c81848` — docs: AGENTS.md Testing standing rule (Trophy / no tautology), 2026-09-25 11:01am PT. Parent: `f298992` (PR #17 handoff + design pack 01–45).

**Canonical paths:**
- Code: `themark-net/gomjobbar` (local checkout: `~/DEVELOP/jobbar-master/current`)
- Product/docs workspace (local build host, not all in git): `~/DEVELOP/jobbar-master/` (`DIRECTION-PM.md`, `ROADMAP.md`, `design/`)

## Issue #24 — catalog tier, fit boost, outreach drafts

On main via pull 25 (`d246612`, seed + read-only Remotive GET) and pull 29 (`b1808e8`, tier, boost, outreach drafts). Cite issue #24 only. Not a Feature GO.

Already on main before pull 29: `data/niche_job_boards.json` (30 boards). Tiers S/A/B/C/D follow `docs/NICHE_REMOTE_PLATFORMS_STRATEGY.md`. Remote Work Hub, Remote Jobs Club, and The Muse stay **untiered**. `discover --niche` is offline. `discover --niche --fetch --board remotive` is one read-only GET. Every other board fails closed.

Pull 29 adds the non-scraper remainder:

- A posting that names a catalog id, or a job returned by the Remotive fetch, gets `source_platform` and `tier` from the seed. Fetch re-reads the seed by id. A caller-supplied tier is ignored. Unknown ids are not added.
- `assess_job_fit` adds **+3** for tier S and **+2** for tier A when the unboosted score is already **>= 50**. The boost is on the assessment (`platform_boost`, `base_score`, `fit_read`). `synthesize_for_job` keeps that score and does not add it again. Below 50 the points are withheld (`platform_boost_withheld`) and `fit_read` stays `fail` (a 49 does not become a 52). Untiered, unknown, missing, and tiers B/C/D do not boost. A catalog that cannot be read is `platform_read=fail` and does not boost.
- `tailor --outreach` writes three draft texts and, with `--output`, `outreach_variants.md`. Nothing is sent. `submitted` stays false (Decision 0006).

Still not started: HTML scrapers, Playwright, Streamlit controls, journal ROI, JobSpy, Remote In Tech, career-ops interop. PR #1 merged earlier at `32da6f1`. Drafts #22, #26, #27, and #28 are closed unmerged.

Type-check included in pull 29: pyright 1.1.414 failed on `gomjobbar/niche_sources.py` because `apply_platform_boost` passed `overall_score` (`Any | None` from `dict.get`) to `float()`. The guard now sets a missing score to 0 before `float()`. A value `float()` rejects still becomes base 0. An int or float still gets +3 for tier S and +2 for tier A only when the unboosted score is already >= 50. Withheld points stay visible. Outreach drafts stay `submitted` false. This is not a Feature GO.

```bash
uv run pytest -q tests/test_platform_tier.py tests/test_niche_seed_fetch.py tests/test_intelligence_offline.py tests/test_ats.py
```

| How this fails | Recovery |
|----------------|----------|
| Catalog missing or schema/tier drift | Restore the JSON. Do not invent boards. `tests/test_niche_seed_fetch.py` compares ids to the strategy tier table. |
| `--fetch` on a board with no public feed | Exit 1 before any HTTP call. Paste one job URL into `tailor --job-url` or `job load --job-url`. |
| Remotive payload missing `jobs`, or `job-count` != len(jobs), or HTTP/JSON error | Exit 1 (operate-or-FAIL). Retry later or paste one URL. Do not scrape HTML and do not treat silence as an empty board. |
| `--fetch` without exactly one `--board` | Exit 1, no requests. Prevents a multi-board spray. |
| Feed method is not GET, or the URL looks like apply/submit | Refused before the request (Decision 0006). |
| Caller tier disagrees with the seed, or the platform is unknown / untiered / missing | Boost 0, or the seed tier's +3/+2 only. `platform_read` is `unknown`, `untiered`, or `missing`. Do not invent a tier. |
| Catalog cannot be read while scoring | `platform_read=fail`, boost 0, fit score unchanged. Restore `data/niche_job_boards.json`. |
| Tier S score is more than 3 above the same posting with no platform | Boost ran twice. Synthesize must reuse the assess score. |
| Unboosted score under 50 and `fit_read` is `pass` | Withhold the boost. 49 stays 49. The tier is not an approval. |
| `tailor --outreach` sent mail or `submitted` is true | Delete the send path. Drafts only. The human sends the text. |


---

## Source of truth

| Kind | Where |
|------|--------|
| Work items | GitHub issues (this repo) + `docs/TODO.md` (T-NNNN) |
| Decisions / ADRs | `docs/DECISIONS.md` (index: `docs/adr/README.md`) |
| Module how-tos | `docs/modules/` |
| Designs | `docs/design/` (exported pack 01–45 incl. 27b) |
| Ops / dogfood | `docs/ops/` (`sim-dogfood-checklist.md`, `runbook-mvp.md`) |
| Phase ship reports | `PHASE_{E,F,G,H,I}_REPORT.md` at repo root |
| Roadmap / backlog | **`docs/TODO.md`** (in-repo). The local build host also has `ROADMAP.md` under `jobbar-master/` (not on GitHub main). |

---

## Open GitHub issues

None. Issue #24 is closed. Niche seed, the read-only Remotive fetch, catalog tier, S/A fit boost, and outreach drafts from that issue are on main (pulls 25 and 29). HTML scrapers and journal ROI stay HOLD. Phase B–I + #15 closed completed.

## Open PRs (do not auto-start / do not Feature-merge)

| PR | Head | Note |
|----|------|------|
| [#33](https://github.com/themark-net/gomjobbar/pull/33) | founder-build-babysit 2026-10-05 (owner) | **DRAFT**. Do not touch. Do not merge. |

## Closed PRs (orientation, 2026-10-09)

| PR | Tip | Note |
|----|-----|------|
| [#34](https://github.com/themark-net/gomjobbar/pull/34) | `00faa55` | Squash-merged 2026-10-06. Reconcile 09-25 UI/browser/fit + design pack 51. Not a Feature GO. |
| [#32](https://github.com/themark-net/gomjobbar/pull/32) | `f572791` | Merged. Handoff tip after pulls 29–31. |
| [#31](https://github.com/themark-net/gomjobbar/pull/31) | `a5a379c` | Merged. Heuristic identify skill gaps. |
| [#30](https://github.com/themark-net/gomjobbar/pull/30) | `75e337c` | Merged. T-0049 offline CLI fixes. |
| [#29](https://github.com/themark-net/gomjobbar/pull/29) | `b1808e8` | Merged. Catalog tier, S/A boost, outreach drafts. |
| [#25](https://github.com/themark-net/gomjobbar/pull/25) | `d246612` | Merged. Niche board seed + read-only Remotive GET. |
| [#1](https://github.com/themark-net/gomjobbar/pull/1) | `32da6f1` | Merged earlier. Keyword-gap report. Do not reopen. |
| #22, #26, #27, #28 | — | Drafts closed unmerged. |

---

## Pending work (not issues — from `docs/TODO.md`)

### P0 — do next

No open GitHub P0. `docs/TODO.md` already marks **T-0049 done** (Home assumed daily-usable 2026-09-25; iterate only if a break shows up). The row stays so the freeze is visible. This docs+tests slice is not a new dogfood pass and not a Feature GO.

| ID | Task | Notes |
|----|------|-------|
| **T-0049** | **Daily-use the shipped closed loop until the UI is declared daily-usable** | Walk Today → Setup → Capture (incl. phone land) → Jobs → Fit → Tailor → Handoff(+packs) on a **real** journal; record breaks. Offline: `./scripts/seed-sim-dogfood.sh`. This gate still freezes HTML scrapers, JobSpy, T-0025, T-0027, and T-0028 — do **not** implement those first. The T-0024 catalog tier, S/A boost, and outreach drafts are already on main. |

### Frozen until T-0049

Issue #24 is closed. HTML scrapers and journal ROI stay HOLD (not started). The seed, Remotive GET, catalog tier, S/A boost, and outreach drafts are on main. T-0025 JobSpy · T-0026 ATS-gap (merged earlier at `32da6f1`; do not reopen) · T-0027 Remote In Tech · T-0028 Career-Ops interop stay frozen. Fuzzy Expansion **PARK**. Auto-submit **never**. No Feature GO.

### After daily-use (P2 polish if dogfood blocks)

T-0020 tailored-resume checklist · T-0022 Job URL / ATS failure inventory · T-0023 distill DSPy (optional).

---

## Activity since 2026-09-25 (orientation)

| When (PT) | What | Evidence |
|-----------|------|----------|
| 2026-09-25 ~10:08am | PR #17 squash-merged — PENDING-HANDOFF + `docs/design/` 01–45 | merge `f298992` |
| 2026-09-25 ~11:01am | PR #19 docs-only — AGENTS Testing standing rule | tip `a5c81848` |
| 2026-09-25–28 | Founder Build babysit drafts #18→#22 (visibility only) | draft **#22** was do-not-merge; CI red. Closed unmerged. |
| 2026-10-02 | CEO daily touch — park comments on #1/#22; this handoff refresh | docs-only |
| 2026-10-03 | T-0026 keyword gap report merged | #1 @ `32da6f1`. The stale branch had been parked do-not-merge; PR #1 is merged and closed. |
| 2026-10-04 | Pull 29 — catalog tier, S/A boost, outreach drafts, pyright narrow of `overall_score`. No Feature GO. | `b1808e8` |
| 2026-10-04 | Pull 30 — T-0049 offline CLI fixes and break report. T-0049 not declared passed. No Feature GO. | `75e337c` |
| 2026-10-04 | Pull 31 — heuristic identify emits required skill gaps (`Can you cite Go?`). No Feature GO. | `a5a379c` |
| 2026-10-04 | Babysit draft #28, same tip as #22 (`2d266309`) | Was **DRAFT**. Closed unmerged. |
| 2026-10-06 | Reconcile 09-25 UI onto origin/main (`bot/reconcile-0925-ui`) | Preserves babysit stack from #33/#28/#22; not Feature GO |
| 2026-10-06 | Design pack 51 — authorize Home/browser/fit chrome (0022/0023); PENDING-HANDOFF tip + UI language aligned to the then PR #34 head | pack 51 @ `7106404`; that day's handoff tip was the PR head, before the squash-merge |
| 2026-10-06 | PR #34 squash-merged @ `00faa55` | Reconcile 09-25 UI/browser/fit Home stack + design pack 51 on main. Not a Feature GO. |
| 2026-10-09 | `build/gom-1009` — handoff refresh, Home smoke test, `python -m gomjobbar --help` test | Docs + tests only. Draft #33 untouched. Not a Feature GO. |

**Main tip is `00faa55` (PR #34).** Draft #33 stays off main (**DRAFT**, do not touch, do not merge). Drafts #22, #26, #27, and #28 are closed unmerged.

---

## Shipped recently (orientation)

| When | What | Tip / evidence |
|------|------|----------------|
| 2026-09-16 | Phase B UI closed loop | Decision 0013 |
| 2026-09-16 | Phase C asks/store | #3 / Decision 0015 |
| 2026-09-16 | Phase D mailbox→Jobs | Decision 0016 |
| 2026-09-18 | Phase E Asks miss-path | #6 @ `023502a` / Decision 0017 |
| 2026-09-18 | Phase F map quality | #7 / Decision 0018; designs 23–27 + 27b |
| 2026-09-18 | Phase G unified capture | #9 @ `547be91` / Decision 0019; designs 28–32 |
| 2026-09-18 | Phase H fill packs | #11 @ `ba5dd5c` / Decision 0020; designs 33–37 |
| 2026-09-19 | Phase I mobile-first capture | #13 @ `a5a9621` / Decision 0021; designs 38–42 |
| 2026-09-21 | Post–I Asks miss regression | #15 @ `6a13938`; designs 43–45 |
| 2026-09-25 | Pause handoff + design export | #17 @ `f298992` |
| 2026-09-25 | AGENTS Testing standing rule | #19 @ `a5c81848` |
| 2026-10-02 | PENDING-HANDOFF CEO touch | #23 @ `57a5abd` |
| 2026-10-03 | T-0026 keyword gap report | #1 @ `32da6f1` |
| 2026-10-04 | Niche board seed + read-only Remotive GET | #25 @ `d246612` |
| 2026-10-04 | Catalog tier, S/A fit boost, outreach drafts | #29 @ `b1808e8` |
| 2026-10-04 | T-0049 offline CLI fixes + break report | #30 @ `75e337c` |
| 2026-10-04 | Heuristic identify required skill gaps | #31 @ `a5a379c` |
| 2026-10-06 | Reconcile 09-25 UI/browser/fit + design pack 51 | #34 @ `00faa55` |

---

## Design export map (`docs/design/`)

Full pack **01–45** + README; reconcile amend **51** (Home/browser/fit, Decisions 0022/0023) landed on main with PR #34 (`00faa55`). Index: [design/README.md](design/README.md).

| Range | Slice |
|-------|--------|
| 01–06 | Phase A closed-loop shell |
| 07–11 | Phase C asks/store |
| 12–17 | Phase D mailbox→Jobs |
| 18–22 | Phase E Asks miss-path |
| 23–27b | Phase F map quality |
| 28–32 | Phase G unified capture |
| 33–37 | Phase H fill packs |
| 38–42 | Phase I mobile capture |
| 43–45 | Post–I Asks miss regression |

**Thesis (binding):** pipeline is the product — `Capture → Process → Jobs → Fit → Tailor → Handoff` (+ packs). UI default for operators; CLI first-class (Decision 0013). One Catch→Jobs path. Scrapers/fuzzy frozen.

---

## Dogfood (owner / next harness)

```bash
# on the local build host
cd ~/DEVELOP/jobbar-master/current
git fetch && git checkout main && git pull
./run.sh   # Streamlit operator shell
# offline sim:
./scripts/seed-sim-dogfood.sh
# checklist: docs/ops/sim-dogfood-checklist.md
```

Success for T-0049: one real application prep via default UI **without CLI mid-flight**.

---

## Explicit non-goals

- Auto-submit applications
- Mutating career-ops sacred user layer
- HTML scrapers / JobSpy / ATS-gap feature work. The #24 work on main is the seeded catalog, one read-only Remotive GET, catalog tier on those postings, the S/A fit boost, and outreach drafts — not a scraper unfreeze.
- Fuzzy Expansion
- Inventing Phase J without founder naming a slice
- Demoting CLI in favor of UI-only
- Merging founder-build babysit drafts under STAND BY
