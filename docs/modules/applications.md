# Module: gomjobbar.applications

**Architecture layer:** Domain helper, journal store
**Code:** `gomjobbar/applications.py` · CLI `gomjobbar applications` · peek and `/jobs/*` in `gomjobbar/land_api.py`
**Related:** Decision 0006 (never auto-submit). The follow-up shape is reversible (ops D-0007).

## Operator

### What it does

Tracks job URLs on the journal key `applications`. Stages stay `tracked`, `filling`, `ready`, `submitted`, and `dismissed`. Fill-page snapshots stay on the same row.

Marking a row `submitted` records that you already applied. It stores `submitted_at` and `follow_up_due`. The due value is the local calendar date of `submitted_at` plus 5 days, written as an ISO date. A submitted row that is missing that date shows the same computed date when listed. The list does not write the computed date back. `submitted_at` stays a UTC timestamp (Decision 0029).

`followed_up_at` starts empty. Recording a follow-up sets it to the current UTC time, leaves the stage as `submitted`, and does not send mail. Marking the row `submitted` again sets `followed_up_at` to empty so the new submission starts a new follow-up cycle (Decision 0027).

A follow-up is due when the stage is `submitted`, `submitted_at` is set, `followed_up_at` is empty, and today's local date is on or after `follow_up_due`. Dismissed rows, rows that are not submitted, and rows already followed up are not due.

A rejected or withdrawn application is never due. A row is closed when its stage is `rejected` or `withdrawn`, or when it stays `submitted` and carries an `outcome` whose `status` is `rejected` or `withdrawn` (case and surrounding spaces are ignored; a plain string `outcome` is read the same way). Other outcomes, such as `no_response`, leave the row due. A closed row with an unreadable `submitted_at` does not block the follow-up list. Submitted rows closed by a rejected or withdrawn outcome still appear in `applications list`, but without `follow_up_due`. Rows whose stage is `rejected` or `withdrawn` are hidden from the default list. `stage` and `outcome` select a row by `--url` or by `--id`.

`applications list USER` by default shows rows in the tracked, filling, ready, or submitted stages. Rows whose stage is `rejected` or `withdrawn` are hidden, but submitted rows closed by a rejected or withdrawn outcome still appear, without `follow_up_due`. `--closed` shows only closed applications: rows whose stage is `rejected` or `withdrawn`, and rows closed by a rejected or withdrawn outcome. Each row prints its `id`, `stage`, and `outcome` when it has one. When there are no closed rows it prints `No closed applications.` `--all` shows the default rows plus rows whose stage is `rejected` or `withdrawn`. Dismissed rows are never listed. `--closed` and `--all` together exit non-zero with a recovery line and write nothing (B-0012).

Nothing is submitted. No reminder is emailed. Career-ops is not the store for this list.

### How to run

```bash
gomjobbar applications list USER
gomjobbar applications list USER --closed   # only closed applications
gomjobbar applications list USER --all      # default rows plus rejected or withdrawn stages
gomjobbar applications track USER --url https://jobs.example.test/1 --title "Staff role"
# If that URL is already a mailbox lead, track copies the lead company and description.
# Lead matching ignores a trailing slash and scheme/host case.
# The Python `track_job(..., company=...)` argument wins over the lead company.
gomjobbar applications stage USER --url https://jobs.example.test/1 --stage submitted
gomjobbar applications follow-up USER
gomjobbar applications follow-up USER --due
gomjobbar applications followed-up USER --url https://jobs.example.test/1
```

`list` prints active rows (not dismissed): id, title, stage, and url, plus any of submitted_at, follow_up_due, and followed_up_at that are set. Empty stamps are omitted. Those three stamps print in local time with a short zone label such as PST or the local `%Z` name. A date-only due date keeps the stored calendar day and adds the zone label. Stored values stay UTC. `follow-up` prints the same fields for due rows. `--due` is the default filter. An empty follow-up list exits 0. A non-empty `submitted_at` that is not a date exits 1 on `list` and `follow-up`.

The journal comes from `GOMJOBBAR_DATA_DIR` or `JOURNAL_DB_PATH`, same as every other command. When `GOMJOBBAR_DATA_DIR` points at a gomjobbar-ops `data/` directory, these rows are in that journal.

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| `FAIL` and "no journal" | That user has no journal | `gomjobbar import USER --file resume.md` or `gomjobbar journal USER --set '{...}'`, then run the command again |
| `track`, `stage`, or `followed-up` rejects the URL | The URL is not http or https with a host | Pass a job page URL. `ftp://`, `file://`, and `http:foo` are refused. Nothing was submitted |
| `stage` says to track the job first | The URL is not on the list yet | `gomjobbar applications track USER --url URL`, then set the stage |
| `stage` says the stage is unknown | The stage is not one of the five names | Use tracked, filling, ready, submitted, or dismissed. submitted only records that you already applied |
| `followed-up` refuses | The row is missing, or it is not submitted | Track it, mark it submitted after you apply, then record the follow-up. This command does not submit |
| `follow-up` prints "No follow-ups due." | Nothing is waiting, today is before the due date, or every waiting row is rejected or withdrawn | Exit 0. Run it again on or after `follow_up_due` |
| `list` or `follow-up` says `submitted_at` is not a date | The stored stamp is not `YYYY-MM-DD` or an ISO timestamp | Set `submitted_at` to one of those forms, then run the command again. An empty `submitted_at` is not this error |

## Configuration / variables

| Name | Where | Purpose |
|------|--------|---------|
| Journal key `applications` | Same SQLite journal as the rest of Gom Jobbar | The only store for these rows |
| `follow_up_due` | On the row, ISO date | Local calendar date of `submitted_at` plus 5 days. Stored when the stage becomes submitted. `submitted_at` itself stays UTC |
| `followed_up_at` | On the row, UTC timestamp | Set by `followed-up`. Empty until then |
| `GOMJOBBAR_DATA_DIR` | Environment | Data folder for the journal. See `gomjobbar/config.py` |
| `JOURNAL_DB_PATH` | Environment | Overrides the database file |

There is no follow-up interval setting. Five days is the rule until a later slice changes it.

## Agent

### Entry points

- `list_applications`, `track_job`, `dismiss_job`, `set_stage`, `record_fill_page` (existing)
- `list_due_follow_ups`, `record_follow_up`, `is_follow_up_due`
- `utc_now` is the clock. Tests replace it. Do not sleep.
- CLI: `_cmd_applications` in `gomjobbar/cli.py`
- Land API `/jobs/track`, `/jobs/stage`, `/jobs/dismiss`, `/jobs/pages`, and `/peek` call the same helpers. Peek rows include `follow_up_due` and `followed_up_at`.

### Data shape

One object in `journal["applications"]`: `id`, `url`, `host`, `title`, `company` (when intake or `track_job` was given one), `description`, `stage`, `pages`, `created_at`, `updated_at`, `submitted_at`, and, once submitted or followed up, `follow_up_due` and `followed_up_at`. The company cap in Decision 0033 counts active rows with the same normalized company name.

`set_stage(..., "submitted")` refreshes `submitted_at` and `follow_up_due` and sets `followed_up_at` to `""` (Decision 0027). URL checks use `http_job_url` (http or https, and a host). `record_fill_page` is unchanged.

### Callers / callees

CLI and `land_api._dispatch_journal` call this module. `capture.inbox` uses `hidden_job_urls` so a tracked, filling, ready, submitted, or dismissed URL leaves the inbox. This module reads and writes the journal through `ExperienceJournalDB`. It does not read career-ops.

### Invariants

- One journal key. No second application store.
- `submitted` is a local record. Nothing is posted to a job site.
- `followed-up` does not change the stage and does not send mail.
- Due means submitted, `submitted_at` set, `followed_up_at` empty, and today's local date is on or after the due date.
- A stored `follow_up_due` is shown as stored. Listing fills a missing one only in the output.
- Dismissed rows stay out of `list_applications`.

### Extension points

A later slice can change the 5-day gap. Do that in a new decision. Decision 0027 already clears `followed_up_at` when a row is marked submitted again. Do not add a second store. CLI display uses `format_operator_stamp`. Due checks use the local calendar (Decision 0029).

### Do not

- Do not submit an application or send a reminder.
- Do not use career-ops as the source of truth for this list.
- Do not rewrite stages, land API routes, or fill-page snapshots. Extend them.
