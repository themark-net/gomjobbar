"""Simulation dogfood pack — dummy journal + roles for offline Poll→Handoff.

Writes a dedicated sim DB (default ``artifacts/sim-dogfood/journal.db``), never
the operator ``gomjobbar_journal.db`` / user ``default`` unless ``--force``.
No IMAP, scrapers, or career-ops writes. Dummy names only (Alex Example).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .asks import fingerprint
from .db import ExperienceJournalDB
from .intake import list_job_leads

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_JOURNAL = REPO_ROOT / "tests" / "fixtures" / "sim_dogfood_journal.json"
FIXTURE_ROLES = REPO_ROOT / "tests" / "fixtures" / "sim_dogfood_roles.json"
DEFAULT_USER_KEY = "sim"
# Alias accepted by seed --user (PM / Stress Test pack uses sim-founder)
ALIAS_USER_KEYS = frozenset({"sim", "sim-founder"})
DEFAULT_DB_PATH = REPO_ROOT / "artifacts" / "sim-dogfood" / "journal.db"
PRODUCTION_DB_NAMES = frozenset({"gomjobbar_journal.db"})
PRODUCTION_USER_KEYS = frozenset({"default"})


def load_roles() -> list[dict[str, Any]]:
    data = json.loads(FIXTURE_ROLES.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{FIXTURE_ROLES} must be a JSON list of job postings")
    return [row for row in data if isinstance(row, dict)]


def load_journal_fixture() -> dict[str, Any]:
    """Journal blob with fingerprints normalized to ``asks.fingerprint``."""
    journal = json.loads(FIXTURE_JOURNAL.read_text(encoding="utf-8"))
    if not isinstance(journal, dict):
        raise ValueError(f"{FIXTURE_JOURNAL} must be a JSON object")
    for row in list(journal.get("sticky_answers") or []) + list(journal.get("asks") or []):
        if isinstance(row, dict) and row.get("prompt_text"):
            row["prompt_fingerprint"] = fingerprint(str(row["prompt_text"]))
    return journal


def journal_counts(journal: dict[str, Any] | None) -> dict[str, int]:
    j = journal or {}
    def _n(key: str) -> int:
        val = j.get(key) or []
        return len(val) if isinstance(val, list) else 0

    return {
        "experiences": _n("experiences"),
        "skills": _n("skills"),
        "education": _n("education"),
        "raw_catches": _n("raw_catches"),
        "job_leads": len(list_job_leads(j)),
        "asks": _n("asks"),
        "sticky_answers": _n("sticky_answers"),
        "sticky_categories": _n("sticky_categories"),
    }


def _production_guard(db_path: Path, user_key: str) -> str | None:
    if db_path.name in PRODUCTION_DB_NAMES:
        return f"refusing operator DB {db_path.name} (sim pack uses artifacts/sim-dogfood/; pass --force to override)"
    if user_key.strip().lower() in PRODUCTION_USER_KEYS:
        return f"refusing user key {user_key!r} (sim pack uses {DEFAULT_USER_KEY!r}; pass --force to override)"
    return None


def _payload_equal(a: dict[str, Any] | None, b: dict[str, Any]) -> bool:
    if not a:
        return False
    return json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)


def seed_sim_dogfood(
    db_path: str | Path | None = None,
    user_key: str = DEFAULT_USER_KEY,
    *,
    force: bool = False,
) -> dict[str, Any]:
    """Idempotent seed. ``force`` replaces an existing row (and production-path guard)."""
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    key = (user_key or DEFAULT_USER_KEY).strip() or DEFAULT_USER_KEY
    payload = load_journal_fixture()
    counts = journal_counts(payload)
    guard = _production_guard(path, key)
    if guard and not force:
        return {
            "ok": False,
            "wrote": False,
            "skipped": True,
            "reason": guard,
            "db_path": str(path),
            "user_key": key,
            "counts": counts,
        }

    path.parent.mkdir(parents=True, exist_ok=True)
    db = ExperienceJournalDB(str(path))
    existing = db.get(key)
    if existing is not None and not force:
        if _payload_equal(existing, payload):
            reason = "already seeded (identical payload)"
        else:
            reason = "user already has a journal (pass --force to replace)"
        return {
            "ok": True,
            "wrote": False,
            "skipped": True,
            "reason": reason,
            "db_path": str(path),
            "user_key": key,
            "counts": journal_counts(existing),
        }

    db.insert_or_update(key, payload)
    stored = db.get(key) or {}
    return {
        "ok": True,
        "wrote": True,
        "skipped": False,
        "reason": "replaced" if existing is not None else "seeded",
        "db_path": str(path),
        "user_key": key,
        "counts": journal_counts(stored),
        "warned": guard,
    }


def next_steps(db_path: Path | str, user_key: str) -> str:
    db = str(db_path)
    u = user_key
    return f"""IMAP Poll is optional SKIP — raw_catches + job_leads are pre-applied.

Next (CLI):
  export JOURNAL_DB_PATH={db}
  uv run gomjobbar journal {u} --get
  uv run gomjobbar leads list {u}
  uv run gomjobbar job load {u} --from-lead 0 --no-fetch
      # stored title/description are Fit-ready; skip dummy example.com GET
  uv run gomjobbar score {u} --job "$(uv run python -m gomjobbar.sim_dogfood --print-role 0)"
  uv run gomjobbar asks list {u}

Next (UI):
  JOURNAL_DB_PATH={db} ./run.sh
  Setup: set User key to `{u}`
  Capture: skip Poll (IMAP optional). Distill dry-run is optional (leads already applied).
  Jobs → Use this lead → Fit → Tailor → Handoff
  career-ops sacred files stay read-only. Handoff never submits.

Checklist: docs/ops/sim-dogfood-checklist.md
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m gomjobbar.sim_dogfood",
        description="Seed the simulation dogfood journal (dummy data, no IMAP).",
    )
    parser.add_argument("--user", default=DEFAULT_USER_KEY, help=f"journal user key (default {DEFAULT_USER_KEY})")
    parser.add_argument(
        "--db",
        default=str(DEFAULT_DB_PATH),
        help="SQLite path (default artifacts/sim-dogfood/journal.db — not the operator journal)",
    )
    parser.add_argument("--force", action="store_true", help="replace existing journal row / override production-path guard")
    parser.add_argument(
        "--print-role",
        type=int,
        metavar="N",
        help="print roles.json[N] as JSON and exit (no DB write); for score/tailor --job",
    )
    args = parser.parse_args(argv)

    if args.print_role is not None:
        roles = load_roles()
        if args.print_role < 0 or args.print_role >= len(roles):
            print(f"FAIL --print-role {args.print_role} out of range (0..{len(roles) - 1})")
            return 1
        print(json.dumps(roles[args.print_role], indent=2))
        return 0

    result = seed_sim_dogfood(args.db, args.user, force=args.force)
    counts = result.get("counts") or {}
    action = "Wrote" if result.get("wrote") else "Skipped"
    print(
        f"{action} user {result.get('user_key')!r} → {result.get('db_path')} "
        f"({result.get('reason')})"
    )
    print(
        "  counts: "
        + ", ".join(f"{k}={v}" for k, v in counts.items())
    )
    if result.get("warned"):
        print(f"  warning: {result['warned']}")
    if not result.get("ok"):
        print("Next: use --db artifacts/sim-dogfood/journal.db --user sim (or pass --force).")
        return 1
    print()
    print(next_steps(result["db_path"], str(result["user_key"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
