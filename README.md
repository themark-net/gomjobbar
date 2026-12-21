# Gom Jobbar

**Tailored job-application drafts from your own experience journal. You review every draft and submit it yourself.**

Gom Jobbar is a local Python tool for people applying to technical jobs. It keeps an experience journal, scores a posting against that journal, and writes a tailored resume, cover letter, fact sheet, and fill pack for the application form. It stops there and never applies on your behalf (Decision 0006).

It uses DSPy with Grok (xAI), and falls back to a local Ollama model through litellm. It can read career-ops files such as `cv.md` and works alongside [career-ops](https://github.com/santifer/career-ops) (Decisions 0005, 0014).

## Where your data lives

This repository holds the tool and its docs. The test fixtures use made-up people. Your journal, capture files, drafts, application rows, and `.env` live in a data folder outside the repository. Set `GOMJOBBAR_DATA_DIR` to that folder. When the variable is set, the tool loads `$GOMJOBBAR_DATA_DIR/.env` if the file is there. `JOURNAL_DB_PATH` still selects the database file and wins when both are set. When neither is set, the data folder is `${XDG_DATA_HOME:-$HOME/.local/share}/gomjobbar`.

The author's own journal and dogfood runs live in a separate private repository, so nothing personal ships with the tool. Keep yours out of git the same way.

## Quick start

Requirements: Python 3.10 or newer, and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/themark-net/gomjobbar.git
cd gomjobbar
cp .env.example .env
# Set GROK_API_KEY, or set USE_OLLAMA=true with Ollama running.
./run.sh
```

`./run.sh` creates the uv environment, installs the `[ui]` extra, and opens the Streamlit UI.

Install every extra for imports and PDF output: `uv pip install -e '.[documents,ui,pdf]'`. See `pyproject.toml`.

### Command line from zero

`uv sync` installs the `gomjobbar` command into the project environment:

```bash
uv sync --frozen
uv run gomjobbar --help
```

Keep your data outside the repository:

```bash
export GOMJOBBAR_DATA_DIR="$HOME/.local/share/gomjobbar"
```

Then set up your own experience, rules, and first application. Replace `alex` with your own user key.

```bash
# 1. Write a blank starter document and fill in your skills and roles.
uv run gomjobbar experience init alex --name "Alex Example"
#    writes experience/alex.json

# 2. Check it, then store it as your journal.
uv run gomjobbar experience validate experience/alex.json
uv run gomjobbar experience load alex experience/alex.json

# 3. Set the eligibility rules the gate uses. Flags merge; the rest of the journal stays.
uv run gomjobbar experience eligibility alex --home-state WA --home-country US --remote-ok true

# 4. Check a posting, then track it.
uv run gomjobbar gate alex --job '{"title":"Platform Engineer","company":"Example Org","location":"US, Remote"}'
uv run gomjobbar job intake alex --job '{"title":"Platform Engineer","company":"Example Org","location":"US, Remote","url":"https://jobs.example.org/1","description":"Run Linux hosts, automate with Ansible, and support a small storage cluster."}' --track

# 5. Draft the package. You review it and submit it yourself.
uv run gomjobbar tailor alex --job '{"title":"Platform Engineer","company":"Example Org","description":"Run Linux hosts."}' --output ./artifacts/example-org

# 6. After you apply, record it. Follow-up reminders start 5 days later.
uv run gomjobbar applications stage alex --url https://jobs.example.org/1 --stage submitted
uv run gomjobbar applications follow-up alex

# 7. Record what happened. rejected and withdrawn stop the follow-up reminder.
uv run gomjobbar applications outcome alex --url https://jobs.example.org/1 --status rejected
uv run gomjobbar applications list alex
```

`applications stage` and `applications outcome` can select a row with `--id ID` (the id printed by `applications list`) instead of `--url URL`. `--db PATH` on `experience load`, `experience eligibility`, `applications`, or `gate` picks the journal database for that run and overrides `JOURNAL_DB_PATH`. `applications list` shows active applications by default; `--closed` shows only closed applications (rejected or withdrawn), and `--all` also shows rows whose stage is rejected or withdrawn.

`experience load` and `journal --merge` keep applications and eligibility already on the journal. `journal --set` replaces the whole journal. Both `journal --set` and `journal --merge` accept `@FILE` to read JSON from a file.

A filled example document is in [skills/experience-capture/fixtures/example.json](skills/experience-capture/fixtures/example.json).

### Try it with sample data

The offline walk seeds a dummy Alex Example journal and mailbox leads. It needs no IMAP login and writes `artifacts/sim-dogfood/journal.db` for user `sim`.

```bash
./scripts/seed-sim-dogfood.sh
export JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db
uv run gomjobbar leads list sim
# UI: JOURNAL_DB_PATH=./artifacts/sim-dogfood/journal.db ./run.sh
```

Checklist: [docs/ops/sim-dogfood-checklist.md](docs/ops/sim-dogfood-checklist.md).

## How it works

1. **Capture experience.** Add notes by voice, photo, PDF, file, or email. The Catchbox IMAP poll and the phone capture page land in the same inbox. Importers read a LinkedIn export, PDF, DOCX, TXT, or career-ops `cv.md`.
2. **Bring in a job.** Jobs come from mailbox leads, a saved posting page (`job intake --html`), a URL, or job JSON.
3. **Score and tailor.** DSPy `assess_job_fit` scores the posting against the journal, with a heuristic fallback. `tailor` writes the targeted resume, synthesis, and tracker row. `ats-audit` reports keyword coverage without a model.
4. **Review drafts.** `review` checks the resume and cover letter in a fresh model context. `pdf` renders them and verifies page counts.
5. **Fill the form.** Sticky asks save an answer once for reuse. Fill packs assemble answers per platform. The browser extension pre-fills saved fields on a company application page and records edits. It never submits.
6. **Track.** `applications` lists tracked applications and a 5-day follow-up reminder.

A privacy gate scans drafts and blocks restricted level terms and pay amounts before a package is written.

## Command line

The CLI runs the same stages as the UI.

```bash
uv run gomjobbar --help
uv run gomjobbar journal me@example.com --get
uv run gomjobbar import me@example.com --file ./cv.pdf
uv run gomjobbar experience validate ./experience.json
uv run gomjobbar leads list me@example.com
uv run gomjobbar job intake me@example.com --html ./posting.html --track
uv run gomjobbar tailor me@example.com --job '{"title":"...","description":"..."}' --output ./artifacts/job --review
uv run gomjobbar fact-sheet me@example.com --job '{"title":"...","description":"..."}'
uv run gomjobbar asks identify me@example.com --job-url https://...
uv run gomjobbar packs assemble me@example.com --job-url https://... --platform greenhouse
uv run gomjobbar ats-audit me@example.com --job-url https://...
uv run gomjobbar pdf me@example.com --artifacts ./artifacts/job --job '{"title":"...","description":"..."}'
uv run gomjobbar review me@example.com --artifacts ./artifacts/job --job '{"title":"...","description":"..."}'
uv run gomjobbar rank me@example.com --source mailbox
uv run gomjobbar gate me@example.com --job '{"title":"Platform Engineer","company":"Example Org","location":"US, Remote","description":"..."}'
uv run gomjobbar gate me@example.com --pdf ./artifacts/job/cv.pdf --json
uv run gomjobbar applications list me@example.com
uv run gomjobbar capture land me@example.com --file ./note.wav --source mobile-fixture --dedupe-key phone-1
```

Skill log (local journal only): [templates/skill-tracking/](templates/skill-tracking/) records a skill you demonstrated, with a date and evidence.

```bash
uv run gomjobbar skills log USER --skill Python --repo example/tools --commit abc1234 --context "Added a parser"
uv run gomjobbar skills list USER
```

Experience capture: [skills/experience-capture/](skills/experience-capture/) interviews you and writes a `gomjobbar.experience/v1` document that `experience validate` checks.

## Graphical UI

The UI is one Home column plus Admin (Decision 0022).

| Room | What you do |
|------|-------------|
| **Home** | Drop a note or check mail. The tool files experience and runs the latest inbound job. Paste a posting only if retrieval failed. |
| **Admin** | User key, model and IMAP retest, CLI snippets. |

## Scope

| Outside this project | Where it stands |
|----------------------|-----------------|
| Submitting applications for you | Out of scope by design (Decision 0006) |
| JobSpy, ATS-gap scoring, Remote In Tech, portal PDF | Waiting (T-0025 to T-0028) |
| Interview prep | Synthesis may mention themes. There is no interview screen. |
| The career-ops PDF generator and Go tracker | Left to career-ops (Decisions 0005, 0014) |

## Status

Active development, version 0.2.0. Phases B through I are in, along with the Home and Admin UI (Decision 0022) and browser field memory (Decision 0023). The backlog is in [docs/TODO.md](docs/TODO.md).

## Development

```bash
./scripts/ci-local.sh           # ruff + pyright + pytest (+ trufflehog via podman)
./scripts/ci-local.sh podman    # same checks inside python:3.12-bookworm
```

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): layout, pipeline, MVP boundary, career-ops relationship
- [docs/DECISIONS.md](docs/DECISIONS.md): architecture decision log
- [docs/adr/README.md](docs/adr/README.md): decision index
- [docs/TODO.md](docs/TODO.md): backlog
- [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md): open questions
- [docs/ops/runbook-mvp.md](docs/ops/runbook-mvp.md): operator closed loop
- [docs/ops/sim-dogfood-checklist.md](docs/ops/sim-dogfood-checklist.md): offline walk from mail poll to handoff
- [docs/ops/runbook-ci-local.md](docs/ops/runbook-ci-local.md): local CI
- [docs/modules/](docs/modules/): per-module docs
- [AGENTS.md](AGENTS.md): rules for coding agents
- [CHANGELOG.md](CHANGELOG.md): changes by date
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md): ai-job-search (MIT) attribution
- Parked strategy memos: [niche boards](docs/NICHE_REMOTE_PLATFORMS_STRATEGY.md), [GitHub tools landscape](docs/TOP_GITHUB_JOB_TOOLS_STRATEGY.md)
