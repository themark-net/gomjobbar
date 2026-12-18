# ATS keyword gap — journey (PR #1)

**Verdict:** FAIL Streamlit chrome as product. Lab bolt may keep the audit engine.
**PR:** https://github.com/themark-net/gomjobbar/pull/1
**Tip cited:** `0696966` (`06969665309318d8397ea59716e7e72358a90757`)
**Slice:** T-0026 present/missing lists next to the 0–100 score. Not scrapers.

## Operator job

On the job already in front of them, see Gom-Jabbar overall (unchanged) beside ATS coverage, then which posting terms are in the journal and which are not. Missing terms are a checklist, not words to invent into the resume.

## Happy path

1. Job is already loaded (title, company, posting). Do not ask for the user key or the URL again.
2. Scores sit together: Overall 0–100 and ATS 0–100. ATS never replaces overall.
3. **Present** is a list of terms with the journal evidence line.
4. **Missing** is a list of terms. Each row can Copy. Copy is the action; it does not write the term into the resume.
5. If the audit cannot run, the scores and lists show FAIL and the next step in this view.

## Empty and fail

| Condition | Paint | Next |
|-----------|-------|------|
| No lexicon terms in the posting | ATS — · no terms found | Paste the requirements that are already on the job, or open the posting |
| Journal empty | ATS — · journal empty | Import or open the journal that already exists for this operator |
| Audit throws | FAIL | Retry on this job |
| Copy fails | FAIL on that row | Retry copy |

Never paint a green 0. Never say unknown.
