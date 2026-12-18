# Skill tracking (paste into your agent file)

When you see this user actually demonstrate a CV-relevant skill, log it to their Gom Jobbar Experience Journal. Use the same user key as `gomjobbar journal USER --get`.

Run:

```bash
gomjobbar skills log USER --skill NAME --repo REPO --commit SHA --context "what they did"
gomjobbar skills list USER
```

Or call `record_observed_skill` in `gomjobbar.skill_match` with the journal database, the user key, the skill name, and the evidence fields.

Rules:

- Log only a skill you saw the user demonstrate (a change, a commit, a doc, or a link they produced).
- Do not invent skills from a job posting, a title, or a guessed resume.
- Include a date (`YYYY-MM-DD`; omit `--date` to use today in the local timezone) and at least one of `--repo`, `--commit`, or `--link`.
- `--context` is a short note of what was done. Do not put secrets, private keys, tokens, or personal contact details in context or in any other field.
- This writes the local journal only. Do not submit an application.
- The journal is the one selected by `GOMJOBBAR_DATA_DIR` and `JOURNAL_DB_PATH`. `JOURNAL_DB_PATH` wins for the database file when it is set. Do not create a second store.

A repeat of the same skill and the same evidence (commit if you have one, otherwise the link, otherwise repo + context + date) is safe. The tool keeps a single row.
