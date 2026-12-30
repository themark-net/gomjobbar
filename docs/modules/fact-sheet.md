# Module: gomjobbar.fact_sheet

**Architecture layer:** Intelligence / drafts
**Code:** `gomjobbar/fact_sheet.py`
**Related:** Decision 0006 (never auto-submit). The bullet-sheet shape is reversible.

## Operator

### What it does

Writes `fact_sheet.md` for one posting. It is a bullet sheet the operator edits while writing application materials. It is not a polished resume or cover letter. Those stay `tailored_resume.md` and `cover_letter.md`. Nothing is submitted.

Headings, in order: Job, Requirements, Matching facts, Gaps.

- Job bullets are the posting title, company, and URL. An empty field is skipped.
- Requirements are phrases already in the posting title, description, or requirements. None are invented.
- Matching facts are visible experience text (including situation, action, and outcome), visible project name, summary, and story parts, skill names, and skill evidence (date, repo, commit, link, context) when those fields are present. The wording is the journal's. Experiences and projects marked `journal` or `private` are not facts. Unset visibility stays. A journal with no visibility fields still contributes project name, summary, and story text when those strings share words with the posting.
- Gaps are posting requirements with no matching journal fact.

The sheet is always the offline heuristic. A one-line italic note says so. There is no LLM writer. A missing model still returns this sheet.

### How to run

```bash
uv run gomjobbar fact-sheet USER --job '{"title":"...","description":"...","requirements":"..."}'
uv run gomjobbar fact-sheet USER --job-url https://example.test/jobs/1 --output ./artifacts/job
```

Without `--output`, the command writes `<data-dir>/artifacts/<slug>/fact_sheet.md` and prints that path. `--output DIR` creates the directory if needed and writes `fact_sheet.md` there.

`tailor --output` and `prepare` write the same file when they write the resume and the letter. Home writes it when the package includes `fact_sheet_draft`.

This command does not require a role sentence. `tailor` and `prepare` still return REVIEW and write no passing package, including no passing fact sheet, when every matching role is empty.

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| `FAIL` and no file, text says no journal | That user has no journal | `gomjobbar import USER --file resume.md` or `gomjobbar journal USER --set '{...}'`, then run fact-sheet again |
| `FAIL` after `Bad --job JSON` or a URL error | The job was missing or unreadable | Pass `--job` JSON or a `--job-url` this command can read |
| `FAIL` and no new file | A banned term is in a journal fact that landed on the sheet | The command writes nothing and does not create the output directory. An older file from a previous success is left as it was. Remove that term from the journal fact and run the command again. Nothing was submitted |
| `tailor` exits non-zero and writes no `fact_sheet.md` | Every matching role has no description and no achievement | Save a sentence with `gomjobbar role sentence` or the Home form. `fact-sheet` can still write from skills and other journal facts |

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| `GOMJOBBAR_DATA_DIR` | environment | Default artifacts live in `<data-dir>/artifacts/<slug>/` when `--output` is omitted |
| `--output` | `fact-sheet`, `tailor` | Directory for `fact_sheet.md` |
| `--artifacts-dir` | `prepare` | Base directory. Each job gets a subdirectory that includes `fact_sheet.md` |

No new journal key. Application-row links are a later slice.

## Agent

### Entry points

- `build_fact_sheet(journal, job) -> str`
- `write_fact_sheet_file(directory, markdown) -> Path` (atomic replace via `write_text_atomic`)
- `artifact_slug(job) -> str`
- CLI: `gomjobbar fact-sheet USER --job JSON|--job-url URL [--output DIR]`
- `generate_tailored_application` sets `fact_sheet_draft` on a PASS or FAIL package. The role-sentence REVIEW package sets it to an empty string.
- `write_home_artifacts` writes `fact_sheet.md` when `fact_sheet_draft` is non-empty.

### Data shapes

Markdown file `fact_sheet.md`. Package field `fact_sheet_draft` (string). Not a journal key.

### Callers / callees

- `gomjobbar/cli.py` (`fact-sheet`, `tailor`, `prepare`)
- `gomjobbar/intelligence.py` (`generate_tailored_application`)
- `gomjobbar/ui/autorun.py` (`write_home_artifacts`)
- Scan: `gomjobbar/term_scan.py` before `fact-sheet` creates a directory. `Job`, `Requirements`, and `Gaps` are posting text and are not a hit. Matching facts still are. `tailor` and `prepare` scan the resume, letter, sheet, answers, outreach, synthesis, report seed, tracker row, and ATS audit before any write (Decision 0027, Decision 0029)

### Invariants

- A matching-fact bullet is traceable to journal text. The sheet does not invent an employer, skill, or achievement.
- A gap is a posting requirement, not a fabricated fact.
- Offline label stays. Do not claim LLM quality for this file.
- A restricted term in a journal fact is status FAIL. Nothing new is written. `submitted` stays false. Restricted saved answers are not sheet bullets. A level or pay range that is only in the posting sections is not a hit.
- Role-sentence REVIEW does not write a passing fact sheet. `fact-sheet` does not invent the missing sentence.

### Do not

- Do not submit.
- Do not add a journal key for the sheet in this slice.
- Do not rewrite the tailor, PDF, or review stack to produce this file.
