---
name: gomjobbar-skill-tracking
description: Log a CV-relevant skill the user actually demonstrated into their Gom Jobbar Experience Journal, with a date and evidence.
---

# Gom Jobbar skill tracking

Use this when an agent should record a skill into the user's Gom Jobbar Experience Journal.

## Rules

- Log only a skill you saw the user demonstrate. Do not invent skills from a posting, a title, or a guessed resume.
- Each entry needs the skill name, a date, evidence, and a short context note.
- Evidence is at least one of a repository, a commit, or a link.
- Context is what was done. Do not put secrets, private keys, tokens, or personal contact details in context or in any other field.
- Write the local journal only. Never submit an application.
- Use the journal already selected by `GOMJOBBAR_DATA_DIR` and `JOURNAL_DB_PATH`. When `JOURNAL_DB_PATH` is set, that file is the database. Do not create a second store.
- The same skill plus the same evidence key is one row. The key is the commit when you have one, otherwise the link, otherwise repo + context + date.

The date is `YYYY-MM-DD`. If you omit it, the tool uses today in the local timezone.

The user key is the same key as `gomjobbar journal USER --get`.

## CLI

```bash
gomjobbar skills log USER --skill NAME [--date YYYY-MM-DD] [--repo REPO] [--commit SHA] [--link URL] [--context TEXT]
gomjobbar skills list USER
```

Examples:

```bash
gomjobbar skills log USER --skill Python --repo example/tools --commit abc1234 --context "Added a parser"
gomjobbar skills log USER --skill SQL --date 2026-11-01 --link https://example.com/notes/sql --context "Wrote the migration notes"
gomjobbar skills list USER
```

`log` prints JSON and exits 0 when the row is stored or already present (`created` is false on a retry). It exits non-zero when the skill name is blank, no evidence was given, the date is not `YYYY-MM-DD`, or the journal folder cannot be written. The failure JSON includes a `recovery` hint.

## API

```python
from gomjobbar.skill_match import list_observed_skills, record_observed_skill

record_observed_skill(
    db,
    user_key,
    "Python",
    repo="example/tools",
    commit="abc1234",
    context="Added a parser",
)
list_observed_skills(db, user_key)
```

Evidence is stored on that skill in the journal (`evidence` list of date, repo, commit, link, context). `gomjobbar journal USER --get` shows it.
