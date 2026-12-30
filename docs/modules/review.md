# Module: gomjobbar.review

**Architecture layer:** intelligence (after tailor, before a person sends anything)  
**Code:** `gomjobbar/review.py`  
**Related:** Decision 0006 (never submit), Decision 0025. Edit shape ported from Mads Lorentzen `.claude/commands/apply.md` Step 3 (ai-job-search, MIT, commit `0f6480d`). Company-site research is not in this PR.

## Operator

### What it does

After a tailored resume and cover letter exist, a reviewer reads them with a fresh model context (no drafter history). It writes exact edits and notes for a person. It does not submit, send, or click apply.

Part A edits are `{file, old_string, new_string, reason}` with `reason` one of `grounding`, `targeting`, or `style`. An edit is applied only when `old_string` appears exactly once, it does not add or alter a number, year, date, percentage, or employer unless the journal contains that fact, and the file still contains every journal-grounded number and date it had before. Anything else is listed as skipped. Part B is narrative suggestions in `review.md`.

Grounding means dates, employers, titles, and numbers in the drafts must be supported by candidate evidence: roles, role dates, achievements, skills, projects, education, and any situation, action, or outcome stored on a role or project. Records marked `journal` or `private` are not evidence (Decision 0034). A number or an employer that exists only on a hidden record is unsupported. Mailbox leads, raw catches, application rows, and timestamps are not evidence. With no LLM backend (CI, missing key, Ollama down, or `--heuristic`), the reviewer flags unsupported numbers and employers (`new_string` null, `applied` false), names missing required terms, and adds the cover-letter fact-list warnings below. A year is not flagged only when it reads as a date: after in, since, from, until, by, or during; inside a year range; or next to a month. Dates such as `2021-03` are not flagged. A phone number is not flagged only when it is a complete ten-digit number in a separated format, with an optional `+1` country code: `555-010-0199`, `(555) 010-0199`, `+1 555 010 0199`, or `555.010.0199`. Short phone numbers are no longer exempt, with or without phone wording, and are checked like any other number. Unseparated digit strings such as `5550100199` are also flagged. A phone match covers only that number on the same line, so a separate number before or after it, on the same line or the next, is still flagged. Occurrences inside exempt dates and phone numbers do not count when deciding whether another occurrence of the same number is unique. Quantities such as `Migrated 2019 servers` and `Supported 555-0199 users` are flagged. Currency amounts must match the recorded scale: a recorded `$400` does not support `saved $400k`. The abbreviations `k`, `m`, `mm` (million), `b`, and `bn` are case-insensitive and may follow an optional space, so `$2 bn` matches `$2B`. `2021%`, `$2021`, and `8x` still are, and a journal date does not ground those unit-tagged claims. An employer match stops at the end of the sentence and must equal a visible journal employer. The posting company is exempt only for explicit target-application phrasing such as `applying for the Staff Platform Engineer role at Example Corp`, `applying to the position at Example Corp`, or `considering me for the position at Example Corp`. A repeated company name is still flagged when any mention is a prior-employment claim. A nearby job title or a bare `role` / `position` is not enough. Past-tense or tenure cues such as `worked as`, `previous role`, `former`, `held a position`, or `2019-2022` always defeat that exemption. It does not rewrite the draft and it does not write `*.revised.md`.

On `cover_letter.md` only, the heuristic also warns when the letter reads as a fact list: a resume or journal bullet copied verbatim, a stock opener in the first sentence of the opening paragraph ("I am writing to apply", "I am writing about", "the lines below are copied"), four or more curated tools in a comma list or a run of short bullets, three or more metric numbers, or no outcome language. The same stock phrase later in the first paragraph is not an opener. Common abbreviations such as `Dr.` and `Mr.` do not end the first sentence. Years, dates such as `2021-03`, and phone-like digit groups are not metrics. The ordinary words security, monitoring, networking, chef, and react are not counted as a tool list. A result phrase such as "cleared within a week" or "became routine" counts as an outcome. The notes are suggestions. They do not change a PASS to FAIL, and they do not weaken number or employer grounding. A story letter that already states a result does not get those warnings.

Journal and private experiences and projects are not review evidence and are not put in the reviewer prompt. The revised resume is the filtered draft plus any applied edit. A hidden record that contains a restricted term still fails the review before a model call.

```bash
uv run gomjobbar review <user> --artifacts ./artifacts/job --job '{"title":"...","description":"..."}'
uv run gomjobbar review <user> --artifacts ./artifacts/job --job-url https://...
uv run gomjobbar tailor <user> --job '{"title":"...","description":"..."}' --output ./artifacts/job --review
```

`tailor --output` writes `cover_letter.md` from the package draft. `tailor --review` reviews that file. Originals stay. A revised file is written only when an edit applied. After the write, the reviewer re-reads that file and sets `verified` only when every applied `new_string` is present and the `old_string` is gone. `gomjobbar pdf` renders that revised file only when the file is `applied` and `verified`.

The report says `research: not run (Decision 0025)`. This PR does not fetch a company site. `review --job-url` is the posting URL the operator passed in. A future company-site option needs a Decision 0025 amendment first.

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| `FAIL` names `tailored_resume.md` or `cover_letter.md` | The artifacts directory has no draft | `gomjobbar tailor <user> --output ./artifacts/job --review`, or write `cover_letter.md` beside the resume |
| `FAIL: tailor --review needs --output` | `--review` without a directory | Rerun with `--output ./artifacts/job` |
| Log line `REVIEW: Ollama reviewer unavailable` and status `REVIEW` | `USE_OLLAMA=true` but Ollama did not answer | The heuristic reviewer already ran. Start Ollama, or set `USE_OLLAMA=false` for the heuristic only |
| Skipped edit `ambiguous: N matches` | `old_string` matched more than once | Edit that spot by hand. The file was not changed for that edit |
| Skipped edit `new text introduces …` | The proposed sentence added a number the journal does not contain | Keep the journal figure, or add the real figure to the journal first |
| `research: not run (Decision 0025)` | Company-site fetch is not part of this PR | Review the drafts from the journal and the posting. A company-site option needs a Decision 0025 amendment |

## Configuration / variables

| Variable | Default | Effect |
|----------|---------|--------|
| `OLLAMA_HOST` | `http://localhost:11434` | Probed at `/api/tags`. The reviewer posts to `{host}/api/generate` (litellm). A trailing `/v1` is removed. |
| `REVIEWER_OLLAMA_MODEL` | unset | Reviewer model. When unset, `OLLAMA_MODEL`, then `qwen2.5:14b`. Names ending in `:cloud` are skipped |
| `OLLAMA_MODEL` | `llama3.1:8b` | Fallback reviewer model when it is installed locally |
| `--heuristic` | off | Force the offline reviewer. Do not call Ollama |
| `--strict` | off | Exit 2 when the status is REVIEW. FAIL stays exit 1. Without this flag a REVIEW still exits 0 |
| `GROK_API_KEY` or `XAI_API_KEY` | unset | Ignored by the reviewer. `rank --cloud` is the only Grok path |
| `LITELLM_LOCAL_MODEL_COST_MAP` | `True` (set if unset) | Stops DSPy from fetching the model price map when a local LM is built |

No new pip extra. Review does not fetch the network.

## Agent

### Entry points

- `review_texts(*, cv, letter, journal, job, lm=None, research_note="", allow_live=False) -> dict`
- `review_artifacts(directory, *, job, journal, lm=None, heuristic=False, local_required=False) -> dict`
- `apply_edits(files, edits, journal) -> (files, skipped, applied)`
- CLI: `main_cli(["review", user, "--artifacts", dir, ...])`
- CLI: `tailor ... --output DIR --review`

### Invariants

- A `dspy.LM` reviewer runs inside `dspy.context(lm=that instance)`. The prompt contains only the job, journal, and drafts. Drafter history is not passed. The research note is the fixed string `research: not run (Decision 0025)`.
- Reasons outside `grounding|targeting|style` are dropped.
- `old_string` must match exactly once. Two matches are skipped, not applied.
- New text that introduces a number absent from the journal is skipped.
- `submitted` is false. Originals are not overwritten.
- `revision.verified` is not a copy of `applied`. After the revised file is written, it is re-read. `verified` is true only when every applied edit's new text is on disk and the old span is gone. A failed re-read deletes that revised file.
- Ollama down logs `REVIEW` and uses the heuristic. It does not raise.
- After a model reply, unsupported numbers and `at Employer` phrases that remain are still removed. That case is status `REVIEW`. Missing required terms are added to Part B and are not invented.
- The CLI exits 1 only when status is `FAIL`. `REVIEW` (Ollama down, heuristic used) exits 0 because the files are on disk for a person.

### How this fails

A missing draft is `FAIL` plus a recovery string, and no revised file is written. A bad edit is skipped and named in `review.md`. A dead Ollama is `REVIEW` plus the heuristic pass. A model exception is `REVIEW` and the heuristic, not `PASS`. An edit that drops a journal-grounded number or date is skipped and the draft stays as it was.
