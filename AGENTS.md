# AGENTS.md: Gom Jobbar

**Critical:** Before you write, edit, refactor, or design *anything* in this repository, you must read:

1. `docs/DECISIONS.md` — authoritative architecture/process decisions and rejected alternatives (index: `docs/adr/README.md`).
2. `docs/ARCHITECTURE.md` — current package layout, pipeline, MVP boundary, career-ops relationship.
3. `docs/OPEN_QUESTIONS.md` — open/TBD items with priorities and interconnections (scan the index table at minimum).
4. `docs/TODO.md` — master actionable backlog (tasks mapped from OQs and architecture).

If you propose a change that would re-implement or re-debate anything marked **Accepted** (or still binding after a supersession note) in DECISIONS.md, you must first create a new decision entry that supersedes the old one and justifies why the context has changed. Prefer the portable **`/adr`** skill.

---

## Portable process skills (user-global)

| Skill | Invoke | Role |
|-------|--------|------|
| ADR | `/adr` | Record / supersede decisions in `docs/DECISIONS.md` (this repo’s store) |
| Open Questions | `/open-questions` or `/oq` | Track TBDs, priorities, graph edges in `docs/OPEN_QUESTIONS.md` |
| Docs | `/docs` | Operator + agent module docs under `docs/modules/`; architecture + runbooks |

Skills live under `~/.grok/skills/{adr,open-questions,docs}/` (Decision 0011). On-disk artifacts always land **in this repo**, not only in the skill folders.

---

## Project Overview

Gom-jobbar is a Python-native, DSPy + Grok-4 powered job application intelligence engine. Its goal is to be an excellent *complement* to the mature `career-ops/` reference system (not a duplicate of it).

Core principles (see DECISIONS.md for full rationale):

- Reuse before building (especially anything in `../career-ops/`).
- Human stays in the loop on every submission (Decision 0006).
- Pipeline is the product; UI is one Home + Admin surface (Decision 0022); CLI is first-class (Decision 0013).
- Browser field memory pre-fills company forms and never submits (Decision 0023). Asks/packs still do not Jaccard-bind (Decision 0018).
- The name implies rigorous, honest evaluation — not magic auto-apply.
- A cover letter is one or two stories (situation, action, outcome) from resume or public experience. It does not paste resume bullets or invent an outcome. Metrics stay on the CV. Journal and private experiences and projects stay out of drafts and model calls (Decision 0034). See `docs/modules/intelligence.md`.
- Raw-first journal; package layout post-0010 under `gomjobbar/`.

---

## Key External References

- **ai-job-search** (MIT, Mads Lorentzen, commit `0f6480d`): selected port under Decision 0025. Interview copies live in `docs/third_party/ai-job-search/` and are not wired. Notice: `THIRD_PARTY_NOTICES.md`.
- **career-ops/** (sibling directory)
  - `DATA_CONTRACT.md` — sacred user data vs system data
  - `CLAUDE.md` + `AGENTS.md` — never submit on the user’s behalf
  - Tracker merge / PDF / dashboard owned there
- **retired-code/** — extract patterns; do not resurrect dead architecture
- `RETIRED_VARIANTS_INVENTORY.md` — consolidation context
- **Module docs:** `docs/modules/*.md`
- **MVP runbook:** `docs/ops/runbook-mvp.md`

---

## Development Commands

```bash
# Setup
uv venv .venv && source .venv/bin/activate
uv pip install -e '.[documents,ui,pdf]'

# Graphical UI (recommended for operators)
./run.sh

# CLI
uv run gomjobbar --help
uv run gomjobbar journal <user> --get
uv run gomjobbar skills log <user> --skill Python --repo example/tools --commit abc1234 --context "Added a parser"
uv run gomjobbar skills list <user>
uv run gomjobbar catch --test
uv run gomjobbar catch <user> --poll
uv run gomjobbar capture land <user> --file ./note.pdf
uv run gomjobbar capture land <user> --file ./note.wav --source mobile-fixture --dedupe-key phone-1
uv run gomjobbar capture list <user>
uv run gomjobbar capture process <user> --id cap_01
uv run gomjobbar capture apply <user> --ids cap_01 --confirm
uv run gomjobbar capture serve <user>
uv run gomjobbar fills list <user>
uv run gomjobbar import <user> --file "$CAREER_OPS_PATH/cv.md" --format career-ops
uv run gomjobbar tailor <user> --job-url https://... --output ./artifacts/job --print-tracker
uv run gomjobbar fact-sheet <user> --job '{"title":"...","description":"..."}'
uv run gomjobbar prepare <user> --from-career-ops --artifacts-dir ./artifacts
uv run gomjobbar asks identify <user> --job '{"title":"...","description":"..."}'
uv run gomjobbar asks fill <user> --from-store --ask-id ASK --sticky-id STY
# near-only fill without --sticky-id FAILs (Decision 0018); exact fingerprint may omit it
uv run gomjobbar asks create <user> --category why-us --text "…"
uv run gomjobbar asks file <user> --ask-id ASK
uv run gomjobbar asks list <user>
uv run gomjobbar packs assemble <user> --job '{"title":"..."}' --platform greenhouse
uv run gomjobbar packs list <user>
uv run gomjobbar packs show <user>
uv run gomjobbar packs write <user> --output ./artifacts/job
uv run gomjobbar distill <user> --dry-run
uv run gomjobbar leads list <user>
uv run gomjobbar job load <user> --from-lead 0
uv run gomjobbar job load <user> --from-lead 0 --no-fetch   # stored fields only (sim dogfood)
uv run gomjobbar job intake <user> --html ./posting.html
uv run gomjobbar job intake <user> --html ./posting.html --track   # records the job; does not submit
./scripts/seed-sim-dogfood.sh          # dummy sim journal (no IMAP); see docs/ops/sim-dogfood-checklist.md
uv run gomjobbar discover --portal linkedin --query "platform engineer"
uv run gomjobbar discover --portal freehire --query "platform engineer" --to-leads <user>
uv run gomjobbar ats-audit <user> --job-url https://...
uv run gomjobbar ats-audit <user> --job '{"title":"...","description":"..."}' --pdf ./cv.pdf --markdown ./tailored_resume.md
uv run gomjobbar pdf <user> --artifacts ./artifacts/job --job '{"title":"...","description":"..."}'
uv run gomjobbar review <user> --artifacts ./artifacts/job --job '{"title":"...","description":"..."}'
uv run gomjobbar rank <user> --source mailbox
uv run gomjobbar rank <user> --write --limit 25
uv run gomjobbar gate <user> --job '{"title":"...","company":"...","location":"US, Remote","description":"..."}'
uv run gomjobbar gate <user> --pdf ./artifacts/job/cv.pdf --json
uv run gomjobbar tailor <user> --job '{"title":"...","description":"..."}' --output ./artifacts/job --review

pytest -q

# Prefer local CI before push (mirrors GitHub Actions; avoid burning runner minutes)
./scripts/ci-local.sh              # native .venv-ci
./scripts/ci-local.sh podman       # containerized Python 3.12
# See docs/ops/runbook-ci-local.md
```

When you add CLI verbs or change the public surface, update this section, README, `docs/modules/cli.md`, and the MVP runbook if the closed loop changes.

2026-10-19 commands from Decision 0025: `discover --portal`, `pdf`, `review`, `rank`. Interview-prep copies in `docs/third_party/ai-job-search/` are not a command. Handoff: `docs/ops/HANDOFF-ajs-port-2026-10-19.md`.

---

## Repo split and where tests live (owner, 2026-11-22)
- This repo is the clean, public-ready tool: code, a sample journal, template config, docs. No personal data, no real journal, no dogfood output.
- The owner's real data, dogfood runs and planning notes live in the private repo `themark-net/gomjobbar-ops` (never copy from it into here).
- Tests here are only built-in, unit and general "does the code work" tests on synthetic fixtures. Anything beyond that (dogfood, real-data or end-to-end runs with a real journal, Tester evidence) goes in gomjobbar-ops (`tests/` or `evals/`).
- Point the tool at a data folder with `GOMJOBBAR_DATA_DIR`. The journal database, capture blobs, artifacts, and application rows live there, and `<data-dir>/.env` is loaded when that variable is already set. `JOURNAL_DB_PATH` still wins for the database file. Blobs stay next to that file. When neither variable is set, the data folder is `${XDG_DATA_HOME:-$HOME/.local/share}/gomjobbar`.
- Dogfood and live opt-in tests live in the private `gomjobbar-ops` repo. This repo keeps general tests on synthetic fixtures.
- S1.5 skill tracking is implemented here. `gomjobbar skills log` / `skills list` append evidence on the journal skill record (date, repo, commit, link, context). The drop-in is `templates/skill-tracking/` (`AGENTS.md` snippet and `SKILL.md`). It uses `GOMJOBBAR_DATA_DIR` / `JOURNAL_DB_PATH` and does not submit.
- S5 on this branch turns a public ATS posting into a structured job (`gomjobbar job intake`, optional `--track` on the existing application list). It does not submit. Next is the release candidate. This slice does not start it. The longer plan stays in gomjobbar-ops.

## Testing standing rule
Prefer the Testing Trophy: mostly integration/E2E for product confidence. Unit tests only for shaky/non-obvious behavior. Forbidden: tautological tests and implementation-detail tests. Prefer sociable tests; doubles only at awkward boundaries + contract tests for externals. Every non-trivial change: How could this fail? How do we recover?

No tautological or implementation-detail unit sprawl as Done.

---

## When You Must Update Documentation

| Event | Update |
|-------|--------|
| New / superseding Decision | `/adr` → `docs/DECISIONS.md` + `docs/adr/README.md` index; fix stale comments |
| Architectural / pipeline change | `docs/ARCHITECTURE.md` + affected `docs/modules/*` |
| Parked question / TBD | `/open-questions` → `docs/OPEN_QUESTIONS.md` |
| Actionable task | `docs/TODO.md` (and OQ if it is a question) |
| New module or non-trivial code | `/docs` module doc (Operator + Agent + config table) |
| MVP operator path change | `docs/ops/runbook-mvp.md` |
| CI workflow change | `.github/workflows/ci.yml` **and** `scripts/ci-local.sh` |
| New agent behavior rule | This file |

Violating the “read DECISIONS + ARCHITECTURE + OPEN_QUESTIONS first” rule is the fastest way to have your suggestions rejected.

---

*Updated Decision 0011 (2026-07-10): portable ADR / OQ / Docs skills + bootstrap layout.*
