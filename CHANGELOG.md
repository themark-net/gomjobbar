# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased] (visibility follow-ups)

### Fixed

- Review grounding exempts only complete, separated phone numbers on a single line, such as `555-010-0199`, `(555) 010-0199`, `+1 555 010 0199`, and `555.010.0199`. Short phone numbers are no longer exempt, even next to a word such as `phone`, and neither are unseparated digit strings. A separate number before or after a phone number is still flagged, including when it repeats digits from that phone number or from a date.
- Review grounding exempts a year only in a date context. Quantities such as `Migrated 2019 servers` and `Supported 555-0199 users` are flagged again.
- Review grounding compares currency scales, so `$400k` needs evidence of the same scale. Scale abbreviations may follow the amount directly or after a space, so `$2 bn` matches `$2B`, and `mm` means million.
- Heuristic review counts numbers in one precomputed pass, avoiding quadratic work on long drafts with repeated numbers.
- The stock-opener check does not end the first sentence at common abbreviations such as `Dr.`.
- Matching roles drop `journal` and `private` experiences before the six-role cap. A hidden role can no longer push a visible role out of `tailored_resume.md`, model context, `matched_roles`, or `draft_roles`. The restricted-input scan still reads every matching hidden role and project.
- Review grounding does not treat a number or an employer that exists only on a `journal` or `private` record as evidence. A year used as a date, a date part, or a phone number is not flagged as an unsupported metric. `2021%`, `$2021`, and `8x` still are.
- The stock-opener warning looks at the first sentence of the opening paragraph. The same phrase later in that paragraph is not an opener.
- "became routine" counts as an outcome, along with "cleared within a week".
- `experience load` stores visibility the same way as `journal --set`: ` Public ` becomes `public`, and an unknown or non-string value is refused without writing.
- Removed the unused journal serializer `_serialize_journal_for_assessment`. Tailor and review already build model context from the visible matching roles.

### Changed

- A journal with no visibility fields now gets a `## Projects` section in `tailored_resume.md` when a project matches the posting, and that project's name, summary, and story text in `fact_sheet.md` when they share words with the posting. Unset visibility stays visible (Decision 0034).

## [Unreleased] (story-shaped cover letters)

### Changed

- Offline `cover_letter.md` is no longer a paste of matching role descriptions and achievement bullets. It tells one or two stories (situation, action, outcome) from experiences or projects whose visibility is `resume`, `public`, or unset. A story with no outcome is skipped and named as a question. The letter does not invent that outcome, list skills, or open with "I am writing to apply" or "I am writing about".
- The targeted-materials prompt asks the model for the same story shape on the cover letter. The resume still carries the facts and the metrics. Model context leaves out `journal` and `private` records and includes matching resume or public projects. Missing-part notes appear only when no complete story was told.
- Review warns on `cover_letter.md` when the letter reads as a fact list (copied bullets, a stock opener, many skill names, several numbers, or no outcome language). Those notes stay suggestions. They do not turn a passing review into FAIL, and number and employer grounding is unchanged. Years, dates such as `2021-03`, and phone-like digit groups are not counted as metrics. The skill warning counts curated tools inside a comma list or a run of short bullets, and it skips the ordinary words security, monitoring, networking, chef, and react. The stock-opener warning looks at the opening paragraph. A result phrase such as "cleared within a week" counts as an outcome.
- Experiences and projects marked `journal` or `private` stay in the journal and stay out of drafts: tailored resume, cover letter, fact sheet, ATS evidence, synthesis `matched_roles` and `draft_roles`, review evidence, the revised resume, and tailor or review model calls. Unset visibility stays visible. The restricted-input scan still reads hidden matching roles and projects, so a private record with a restricted term exits before any model call. `journal --set` and `--merge` store visibility in lowercase, and they refuse an unknown or non-string value without writing. A non-string visibility already on a record is treated as hidden.

### Added

- Optional `situation`, `action`, and `outcome` strings on experiences and projects, and optional `visibility` on experiences (the same closed list as skills and projects). No new top-level journal key. Old documents still validate. See `docs/modules/experience.md`.
- `tests/test_story_letters.py` covers the offline tailor letter, a story with no outcome, journal and private text left out of the letter, and review warnings on a fact-list letter.

## [Unreleased] (B-0001 sim-dogfood loop)

### Fixed

- Heuristic review no longer flags journal role dates such as `2021-01` as unsupported numbers. Grounding reads those dates from candidate evidence only: roles, role dates, achievements, skills, projects, and education. Mailbox leads, raw catches, application rows, and timestamps are not evidence. A bare date or skill year does not ground `2021%`, `$2021`, or `8x`.
- Heuristic review stops an employer match at the end of the sentence, including a same-line `at Example Corp. The ...`. A newline between `at` and the company, including a space before the newline, still flags an unknown employer. Employer names must equal a journal role company. The posting company is exempt only for explicit target-application phrasing, including `applying to`. A nearby job title is not enough, and past-tense or tenure cues always defeat the exemption. A company named twice is still flagged when any mention is ungrounded.
- `applications track` copies company, title, and description from a matching mailbox lead when those fields were not passed, so the company-cap gate can count the row. Lead URL matching ignores a trailing slash and scheme/host case. An explicit company wins.

### Changed

- `docs/ops/sim-dogfood-checklist.md` now records that sim leads already store Fit-ready fields, documents `job load --no-fetch`, and lists the offline review, gate, packs, and applications steps used on the B-0001 walk.

### Added

- `tests/test_b0001_sim_loop.py` covers the B-0001 regressions on synthetic Alex Example fixtures, including lead-only numbers, unit-mismatched dates, prior-employment claims, employer substrings, and track URL normalization.

## [Unreleased] (CLI and closed-view follow-up polish)

### Fixed

- `applications list --closed` now excludes rows whose stage is `dismissed` even when they carry a `rejected` or `withdrawn` outcome (B-0016).
- `gate --artifacts` no longer repeats "not a regular file" when `fill_pack.json` is a FIFO or other non-regular file (B-0017).
- Duplicate `--db` checks now compare resolved paths (`expanduser().resolve()`), so equivalent paths such as `a.db` and `./a.db` are accepted while different resolved paths remain rejected (B-0019).

### Added

- Regression tests in `tests/test_slice8_closed_view_and_polish.py` covering dismissed rows in `--closed`, the non-repeated FIFO error message, same-position duplicate `--db` flags with different paths, and equivalent relative `--db` paths (B-0016, B-0017, B-0018, B-0019).

## [Unreleased] (closed applications view and polish)

### Added

- `applications list USER --closed` prints only closed applications: rows whose stage is `rejected` or `withdrawn`, and rows closed by a `rejected` or `withdrawn` outcome. Each row prints its `id`, `stage`, and `outcome` when it has one. When there are none it prints `No closed applications.`
- `applications list USER --all` prints the default rows plus rows whose stage is `rejected` or `withdrawn`. Dismissed rows are never listed.
- `applications list --closed --all` exits non-zero with a recovery line and writes nothing. The default `applications list` output is unchanged (B-0012).
- tests/test_slice8_closed_view_and_polish.py covers the closed and all list views, the `--db` checks, cross-user `--id` isolation, the `user_key` mismatch warning, and the fill_pack.json file-type messages.

### Fixed

- `--db PATH` passed more than once with different paths exits non-zero with a recovery line and writes nothing. Repeating the same path is fine.
- `--db PATH` whose parent folder does not exist exits non-zero with a recovery line and creates no folder and no database file.
- The `experience load` warning for a `user_key` that differs from USER is printed before the write and no longer says the document "was loaded" before the write runs.
- `gate --artifacts` reports a fill_pack.json that is a FIFO or another non-regular file as "is not a regular file". Directories still say "is a directory", and broken symlinks still say "dangling symlink".
- The hybrid and onsite location check no longer falls back to the user's home country when reading a structured posting country.

## [Unreleased] (gate hardening)

### Fixed

- Negative numeric eligibility settings (company_cap, company_window_days, posting_warn_days, posting_fail_days, pack_warn_days, pack_fail_days) are treated as malformed: the documented default is used and a setting_notes entry is added. 0 stays valid (B-0003).
- Structured locations such as {"city": "Austin", "state": "TX"}, {"state": "CA"}, JSON-LD address objects, and lists containing dicts are read and evaluated by the location check. A structured location that cannot be read fails the location check instead of skipping it (B-0004).
- Remote roles restricted to a non-US country or region (Remote - Canada, Remote (EMEA), Remote, United Kingdom, Remote - EU, Remote - India, and similar), and non-remote locations naming a non-US country (Canada, Toronto, Canada), fail the location check for a US home country. They warn when no location preference is configured. Remote, Remote (US), US Remote, Remote - WA, and Remote - US or Canada still pass (B-0005). Remote postings that name the US together with another country or region (for example Remote - Canada or US) stay US-eligible, and hybrid or onsite postings naming a non-US country with no US state also fail for a US home country.
- gate --artifacts fails closed when fill_pack.json is a directory or a dangling symlink instead of treating it as absent. Bad setting values echoed in setting_notes are truncated to 100 characters plus ... (B-0008).

### Added

- tests/test_gate_hardening.py covers the fixes above and checks that intake --track, tailor, prepare, and packs write block an ineligible posting and continue only with --override (B-0006).

## [Unreleased] (CLI ergonomics and null guards)

### Added

- `--db PATH` selects the journal database for one run of `experience load`, `experience eligibility`, every `applications` subcommand, and `gate`. It can go before the command, after `experience` or `applications`, or after the subcommand. It overrides `JOURNAL_DB_PATH`, which stays the default when `--db` is not passed.
- `applications stage` and `applications outcome` accept `--id ID` (the row id printed by `applications list`) instead of `--url URL`, so rows without a URL can be updated. Passing both, neither, an empty `--id`, or an unknown id exits non-zero with a recovery line and writes nothing.
- `applications list` prints each row's `id`.

### Fixed

- `applications list` no longer prints `follow_up_due` on rows closed by a `rejected` or `withdrawn` outcome. The stored due date is unchanged.
- `experience load` treats an explicit `"raw_catches": null` or `"raw_linkedin": null` like an empty value, so stored captures and LinkedIn text are kept and `raw_catches_count` stays in sync.
- When the document's `user_key` differs from USER, `experience load USER PATH` prints the warning before writing and stores USER as the journal's `user_key`.

### Tests

- A test checks that `.gitignore` ignores `experience/` at the repository root but not `sub/experience/`.

## [Unreleased] (packaging and polish)

### Fixed

- `uv sync` installs the `gomjobbar` command in a fresh clone. `pyproject.toml` now has a `[build-system]` (setuptools), and `uv.lock` records the project as editable and adds the `pdf` extra that was missing from the lock. `uv sync --frozen` followed by `uv run gomjobbar --help` works and leaves the working tree clean.
- README and `docs/modules/cli.md` install steps no longer use `uv pip install -e .` or `uv run --with-editable .`.
- The missing-`@FILE` error for `journal --set` and `--merge` prints `Recovery:` on its own line instead of a literal `\n`.
- `.gitignore` ignores only the top-level `/experience/` directory.
- `experience load` no longer wipes stored `raw_catches` or `raw_linkedin` when the loaded document leaves them out or has an empty `raw_catches` (`[]`) or an empty `raw_linkedin` (`{}`). The stored values are kept, and `raw_catches_count` is kept in sync with the stored catches.

### Changed

- `experience load USER PATH` prints a warning, and still loads, when the document's `user_key` differs from `USER`.

## [Unreleased] (fresh-user onboarding)

### Fixed

- README "Command line from zero" step 4 used a job description under the 40-character minimum, so `job intake --track` failed and steps 6 and 7 then failed. The example description is longer now, and a test runs README steps 1 to 7 verbatim.
- `job intake` says when a `--job` description is under 40 characters.
- A missing or unreadable `@FILE` (or a bare `@`) for `journal --set` or `--merge` names the file instead of suggesting the database is corrupt.
- A non-UTF-8 file passed to `experience validate`, `experience load`, or `@FILE` prints a FAIL line instead of a traceback.
- `import` also refuses experience documents saved with a UTF-8 BOM.
- `experience/` is in `.gitignore`, so starter experience documents are not committed by accident.

### Added

- `gomjobbar experience init USER` writes a blank, valid starter `experience/USER.json`. It refuses to overwrite an existing file unless `--force` is passed.
- `gomjobbar experience load USER PATH` validates an experience document and stores it as the journal, keeping applications, eligibility, and other journal-only keys already there.
- `gomjobbar experience eligibility USER` shows the eligibility rules, and flags such as `--home-state`, `--remote-ok`, `--deny-terms`, and `--company-cap` change them without replacing the journal.
- `gomjobbar applications outcome USER --url URL --status STATUS` records a local outcome (`pending`, `interview`, `offer`, `no_response`, `rejected`, `withdrawn`) and leaves the stage alone. `rejected` and `withdrawn` stop follow-up reminders. `applications list` prints the outcome when a row has one.
- `gomjobbar journal USER --merge JSON` merges top-level keys into the journal. `journal --set` and `journal --merge` accept `@FILE`.
- README section "Command line from zero" walks a new user from install to outcome. `tests/test_fresh_user_e2e.py` runs that walk from an empty directory.

### Fixed

- The missing-journal error now points at `experience init` and `experience load`.
- Bad JSON passed to `journal --set` no longer suggests the database is corrupt.
- `experience validate` on a missing file suggests checking the path or running `experience init`.
- `import` refuses a `gomjobbar.experience/v1` document instead of silently turning it into a mangled "LinkedIn Import" journal. It points at `experience load`.
- `job intake --job` with no description no longer tells you to "paste the posting with --job JSON" when you already did.
- Debug and info log lines (`config loaded`, `journal upserted`) are hidden by default. Set `GOMJOBBAR_LOG_LEVEL=info` or `debug` to see them.

## [Unreleased] (follow-up skips closed applications)

### Fixed

- `gomjobbar applications follow-up` no longer lists rejected or withdrawn applications. A row counts as closed when its stage is `rejected` or `withdrawn`, or when it stays `submitted` with an `outcome` whose `status` is `rejected` or `withdrawn`. Active submitted rows past the follow-up window are still listed. A closed row with an unreadable `submitted_at` no longer blocks the follow-up list. See `docs/modules/applications.md`.

## [Unreleased] (2026-12-18 public cleanup)

### Changed

- README rewritten for the public repository: what the tool does, where personal data lives, quick start, and a sample-data walk.
- Removed the personal resume PDFs under `cvs/` from the current tree and added `cvs/` to `.gitignore`. Copies remain in git history.
- Removed personal details from the parked niche boards strategy memo and one employer reference from the GitHub tools memo.
- Replaced local host names and local home-directory paths in docs with generic wording.

## [Unreleased] (2026-11-25 experience capture)

### Added

- Optional experience-graph fields on the journal: layers, depths with years, scope, integration role, adjacency, visibility, plus projects and contexts. Existing journals still load.
- `gomjobbar experience validate FILE` checks the schema and runs the frozen privacy scan. It does not write and does not submit.
- Skill `skills/experience-capture/` interviews a user, writes schema-valid JSON, and validates before saving. The fixture uses fake data only.

## [Unreleased] (2026-11-24 rc-1 fix)

### Fixed

- `tailor`, `prepare`, and `fact-sheet` scan drafts before any package print or file write. Status FAIL or REVIEW writes nothing and exits 1. The command prints only the status and Recovery.
- Draft scans also reject level wording and compensation amounts. Saved pay and level answers are not copied into the resume, letter, fact sheet, or model context.
- Year spans are not phones. An opening parenthesis on a phone is kept.
- `skills log` refuses a banned term in the skill, repo, or context and writes nothing. A string `skills` value is an error, not a list of letters.
- Follow-up stamps show local time with a short zone label. An unparseable submitted date is an error. Marking a row submitted again clears `followed_up_at`.
- Job URL checks use `http_job_url`. A non-UTF-8 `--html` file, an unwritable directory, a corrupt database, or a corrupt journal row exits 1 with Recovery and no traceback.
- Draft files are replaced atomically. The UI operator fallback is `default`.
- Job intake keeps login-wall body text so a page with a real title is still refused as a wall, not as an empty description.

### Deferred

- Redirect and private-address checks on `load_job_from_url` (Decision 0028).
- Personal `cvs/` files and the seed journal stay tracked until the public-repo decision.

## [Unreleased] (2026-11-24 S5)

### Added

- `parse_job_posting` turns posting HTML and a URL into a job dict. It does no I/O. `load_job_from_url` fetches with the existing loader, then uses that parser.
- JSON-LD `JobPosting` stays the preferred extract. Public HTML fallbacks cover Greenhouse, Lever, and Ashby posting pages. A Workday public posting is read when the saved HTML already contains `jobPostingInfo`. No login. No apply automation.
- `gomjobbar job intake USER` takes exactly one of `--job-url`, `--html FILE`, or `--job JSON`. `--html` does not open the network. `--track` records the job on the existing application list. Nothing is submitted. No second store.
- A non-http URL, an authwall or empty page, an untitled or boilerplate title, or a thin or script-only description exits non-zero. Recovery is to paste `--job` JSON or pass `--html` of a saved posting.
- Branch `bot/s5-1124`. Next is the release candidate. This slice does not start it.

## [Unreleased] (2026-11-24 S4)

### Added

- `gomjobbar applications list USER` prints active rows from the journal key `applications` (not dismissed): title, stage, url, submitted_at, follow_up_due, followed_up_at.
- `gomjobbar applications track USER --url URL [--title TITLE]` and `gomjobbar applications stage USER --url URL --stage STAGE` call the existing helpers. `stage submitted` records that the operator already applied. It stores `submitted_at` and `follow_up_due` (the UTC date of `submitted_at` plus 5 calendar days). It does not submit.
- `gomjobbar applications follow-up USER [--due]` lists submitted rows that are due: `followed_up_at` is empty and today's UTC date is on or after `follow_up_due`. An empty list exits 0. `--due` is the default.
- `gomjobbar applications followed-up USER --url URL` sets `followed_up_at` to now. The stage stays submitted. Nothing is sent.
- A submitted row that is missing `follow_up_due` shows the same 5-day UTC date when listed. A stored due date is left as stored. Dismissed and not-yet-submitted rows are not due.
- A missing journal, a bad URL, an unknown stage, a stage change for a job that is not tracked, or a follow-up on a missing or unsubmitted row exits non-zero with a recovery hint.
- Branch `bot/s4-1124`. Next public slice is S5.

## [Unreleased] (2026-11-24 S3)

### Added

- `fact_sheet.md` for one posting, next to `tailored_resume.md` and `cover_letter.md`. Headings are Job, Requirements, Matching facts, and Gaps. Bullets only, plus a one-line title and an offline italic label. Facts are journal wording. Gaps are posting requirements with no journal match. Nothing is submitted. No new journal key.
- `gomjobbar fact-sheet USER --job JSON|--job-url URL [--output DIR]`. Without `--output`, the file is written under `<data-dir>/artifacts/<slug>/` and the path is printed. A missing journal or an unreadable job exits non-zero with a recovery hint. Does not require a role sentence and does not invent one.
- `tailor --output` and `prepare` write `fact_sheet.md` when they write the other drafts. Home writes it when the package has `fact_sheet_draft`. A role-sentence REVIEW still writes no passing package, including no passing fact sheet.
- The fact sheet is included in the same banned-term scan as the resume and the letter. A hit is status FAIL. The command exits non-zero. The file may stay so it can be rewritten. Nothing is submitted.
- Branch `bot/s3-1124`. Next public slice is S4.

## [Unreleased] (2026-11-24 S2)

### Added

- `gomjobbar role sentence USER --title TITLE [--company COMPANY] --sentence TEXT` saves one sentence on that journal role. A sentence shorter than 8 characters, or a role that is not on the journal, exits non-zero with a recovery hint. Nothing is submitted.
- Home shows the role-sentence form only when every matching role lacks a description and an achievement.
- When that form is still empty, `generate_tailored_application`, `tailor`, and `prepare` return REVIEW, do not invent a sentence, and do not write a passing package. The recovery hint names `gomjobbar role sentence` and the Home form.
- Offline tailor and prepare write both `tailored_resume.md` and `cover_letter.md`. The letter is an offline stub built from the journal and the job. It does not claim LLM quality. Nothing is submitted.
- After drafts are written, both texts are scanned with `gomjobbar/term_scan.py` (the same literal, letter-separated, and join rules as the repo guard). A hit is status FAIL. The command exits non-zero. The draft files may stay so they can be rewritten. Nothing is submitted.

### Fixed

- `Skill` keeps `aliases` and `evidence` (`date`, `repo`, `commit`, `link`, `context`) through `JournalData.from_dict` and `model_dump` / `to_dict`. The database still stores raw JSON (D-0004).

## [Unreleased] (2026-11-24 S1.5)

### Added

- `gomjobbar skills log USER` appends evidence for a demonstrated skill on that user's journal skill record. `gomjobbar skills list USER` prints the skills and their evidence. Local write only. Nothing is submitted.
- Evidence is a list on the skill (`date`, `repo`, `commit`, `link`, `context`). The same skill and evidence key (commit, else link, else repo + context + date) does not create a second row.
- Drop-in for agent files: `templates/skill-tracking/AGENTS.md` and `templates/skill-tracking/SKILL.md`.
- Branch `bot/s1p5-1124`. Next public slice is S2.

## [Unreleased] (2026-11-24 S1)

### Added

- `GOMJOBBAR_DATA_DIR` selects the data folder for the journal, capture blobs, artifacts, and application rows. When that variable is already set, `$GOMJOBBAR_DATA_DIR/.env` is loaded if present. `JOURNAL_DB_PATH` still wins for the database file. The default folder is `${XDG_DATA_HOME:-$HOME/.local/share}/gomjobbar`.
- `review --strict` exits 2 when the status is REVIEW. FAIL stays exit 1.

### Fixed

- PDF display text drops heading hash marks and leading bullet markers. Page placement still uses `new_x=LMARGIN`.
- A year span such as 2019-2023 is not treated as a phone. A later phone number is kept.
- The local reviewer posts to Ollama `/api/generate` (litellm). A host that ends in `/v1` is normalized first.
- Rank sorts ties by title, then job key. `rank --fetch` does not repeat a detail already stored for that URL, and a freehire error envelope is not stored as the description.
- Niche fetch with no `--limit` asks for 20 listings.

### Changed

- `tests/test_sim_dogfood.py` and the two `GOMJOBBAR_LIVE` smokes moved to the private gomjobbar-ops repo. General tests stay here.
- The podman path in `scripts/ci-local.sh` installs `poppler-utils`, matching GitHub Actions.

## [Unreleased] (2026-10-19 ajs-port)

Selected port from [ai-job-search](https://github.com/MadsLorentzen/ai-job-search) by Mads Lorentzen (MIT, Copyright (c) 2026 Mads Lorentzen, upstream commit `0f6480d`). File-by-file attribution is in `THIRD_PARTY_NOTICES.md`. Nothing in this port submits an application, sends mail, or clicks apply (Decision 0006).

### Added

- Decision 0025 (Accepted). It narrows the scraper freeze only for two read-only portal searches and a local CV/letter PDF check. Playwright, JobSpy, logins, apply/submit, Remote In Tech, and auto-bind stay rejected.
- `THIRD_PARTY_NOTICES.md` plus verbatim interview-prep copies under `docs/third_party/ai-job-search/` (attribution header, not wired).
- `gomjobbar pdf`: render `tailored_resume.md` and `cover_letter.md` with fpdf2, verify page counts, and cut the lowest-relevance bullet when a draft is too long. Short drafts are `REVIEW` and are not padded.
- `ats-audit --pdf`: text-layer check in `gomjobbar/ats.py` (contact, section order, keyword drift versus the markdown audit).
- `gomjobbar review` and `tailor --review`: fresh-context reviewer, heuristic grounding when no LLM is configured, revised drafts beside the originals. No company-site research (Decision 0025).
- `discover --portal linkedin|freehire`: read-only remote-by-default search into `job_leads`. No cookies, no login.
- `gomjobbar rank`: batch `assess_job_fit` over stored leads. `--write` stores `job_rank`. Unchanged keys are skipped. Past `LLM_MAX_CALLS`, remaining rows are labeled heuristic. No tailor and no apply.

### Fixed

- Company-site research is not in this PR. Decision 0025 does not authorise it. A later option needs a Decision 0025 amendment first.
- PDF lines stay inside the page. Page fit does not cut a bullet that holds a required job term or the only copy of a lexicon term.
- LinkedIn guest search that parses zero leads is FAIL. Lead rows reject non-http URLs, script text in titles, and non-string freehire fields.
- `rank --fetch` loads only the LinkedIn guest detail endpoint and the freehire API. Other hosts are skipped and nothing is requested. A failed detail still waits the gap before the next GET.
- Rank scores on local Ollama inside `dspy.context` when that model is installed. A heuristic fallback does not keep the LLM charge.
- `rank --fetch` calls the LinkedIn guest detail endpoint with the gom-jabbar user-agent and does not request the public job-view URL.
- Review and default rank stay on local Ollama or the heuristic. Grok scoring is `rank --cloud` only.
- The heuristic reviewer flags unsupported facts and does not rewrite drafts. PDF render uses a revised file only when `review.json` records that file as applied and verified.
- The banned-term guard rejects letter-separated forms and scans `docs/build-dropins/`.
- Handoff records PR #36 and this fix round.
- LinkedIn `--details` fetches descriptions only for kept leads, at most `--limit`. `Retry-After` accepts an HTTP date and is capped at 60 seconds.
