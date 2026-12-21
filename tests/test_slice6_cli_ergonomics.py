"""Slice 6: CLI ergonomics and null guards.

Covers B-0014 (no follow_up_due on closed rows in `applications list`),
B-0015 (`--id` on `applications stage` and `applications outcome`),
`--db PATH` on experience, applications, and gate commands, explicit null
raw_catches/raw_linkedin on `experience load`, the user_key mismatch warning
order and stored user_key, and the `/experience/` .gitignore anchor.

Runs the real CLI in a subprocess against temporary databases. Synthetic data only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from gomjobbar.applications import list_applications, set_stage
from gomjobbar.db import ExperienceJournalDB
from gomjobbar.experience_schema import validate_experience_document
from gomjobbar.experience_setup import merged_journal

USER = "fixture-user"
REPO = Path(__file__).resolve().parents[1]


class Cli:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("JOURNAL_DB_PATH", "GOMJOBBAR_DATA_DIR", "GOMJOBBAR_LOG_LEVEL")
        }
        self.env["GOMJOBBAR_DATA_DIR"] = str(root / "default-data")
        self.env["XDG_DATA_HOME"] = str(root / "xdg")
        self.env["HOME"] = str(root / "home")

    def run(self, *args: str, db: Path | None = None) -> subprocess.CompletedProcess[str]:
        env = dict(self.env)
        if db is not None:
            env["JOURNAL_DB_PATH"] = str(db)
        return subprocess.run(
            [sys.executable, "-m", "gomjobbar", *args],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )


@pytest.fixture()
def cli(tmp_path: Path) -> Cli:
    work = tmp_path / "work"
    work.mkdir()
    (tmp_path / "home").mkdir()
    return Cli(work)


def out_of(proc: subprocess.CompletedProcess[str]) -> str:
    return proc.stdout + proc.stderr


def ok(proc: subprocess.CompletedProcess[str]) -> str:
    assert proc.returncode == 0, out_of(proc)
    return proc.stdout


def block(text: str, url_or_title: str) -> str:
    """The printed block that contains the given text."""
    for chunk in text.split("\n\n"):
        if url_or_title in chunk:
            return chunk
    raise AssertionError(f"{url_or_title!r} not printed in:\n{text}")


def row(name: str, **extra: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": f"app_{name}",
        "url": f"https://jobs.example.test/{name}",
        "title": f"Example role {name}",
        "stage": "submitted",
        "submitted_at": "2026-01-30T15:00:00+00:00",
        "follow_up_due": "2026-02-04",
        "followed_up_at": "",
        "updated_at": "2026-01-30T15:00:00+00:00",
    }
    base.update(extra)
    return base


def seed(cli: Cli, rows: list[dict[str, object]], db: Path | None = None, **journal: object) -> None:
    ok(cli.run("journal", USER, "--set", json.dumps({"applications": rows, **journal}), db=db))


def journal_of(cli: Cli, db: Path | None = None) -> dict:
    return json.loads(ok(cli.run("journal", USER, "--get", db=db)))


# --- B-0014 -----------------------------------------------------------------


def test_unit_list_applications_blanks_due_date_on_closed_rows_only() -> None:
    rows = [
        row("active"),
        row("rejected", outcome={"status": "rejected"}),
        row("withdrawn", outcome=" Withdrawn "),
        row("noresponse", outcome={"status": "no_response"}),
    ]
    listed = {r["id"]: r for r in list_applications({"applications": rows})}
    assert listed["app_active"]["follow_up_due"] == "2026-02-04"
    assert listed["app_noresponse"]["follow_up_due"] == "2026-02-04"
    assert listed["app_rejected"]["follow_up_due"] == ""
    assert listed["app_withdrawn"]["follow_up_due"] == ""


def test_cli_list_omits_follow_up_due_on_rows_closed_by_outcome(cli: Cli) -> None:
    seed(
        cli,
        [
            row("active"),
            row("rejected", outcome={"status": "rejected", "date": "2026-02-02"}),
            row("withdrawn", outcome={"status": "withdrawn", "date": "2026-02-01"}),
        ],
    )
    out = ok(cli.run("applications", "list", USER))
    assert "follow_up_due:" in block(out, "/active")
    for name in ("rejected", "withdrawn"):
        closed = block(out, f"/{name}")
        assert "follow_up_due" not in closed, closed
        assert f"outcome: {name}" in closed
    # The stored due date is left alone; only the listing hides it.
    stored = {r["id"]: r for r in journal_of(cli)["applications"]}
    assert stored["app_rejected"]["follow_up_due"] == "2026-02-04"


def test_cli_outcome_rejected_then_list_hides_due_date(cli: Cli) -> None:
    url = "https://jobs.example.test/live"
    ok(cli.run("journal", USER, "--set", "{}"))
    ok(cli.run("applications", "track", USER, "--url", url, "--title", "Live role"))
    ok(cli.run("applications", "stage", USER, "--url", url, "--stage", "submitted"))
    assert "follow_up_due:" in ok(cli.run("applications", "list", USER))
    ok(cli.run("applications", "outcome", USER, "--url", url, "--status", "rejected"))
    assert "follow_up_due:" not in ok(cli.run("applications", "list", USER))


# --- B-0015 -----------------------------------------------------------------

NO_URL = {
    "id": "app_nourl",
    "url": "",
    "title": "Lead without a URL",
    "stage": "tracked",
    "updated_at": "2026-01-02T00:00:00+00:00",
}


def test_cli_list_prints_row_ids(cli: Cli) -> None:
    seed(cli, [row("active"), dict(NO_URL)])
    out = ok(cli.run("applications", "list", USER))
    assert "id: app_active" in out
    assert "id: app_nourl" in out


def test_cli_stage_and_outcome_by_id_update_row_without_url(cli: Cli) -> None:
    seed(cli, [row("active"), dict(NO_URL)])
    out = ok(cli.run("applications", "stage", USER, "--id", "app_nourl", "--stage", "ready"))
    assert "id: app_nourl" in out
    stored = {r["id"]: r for r in journal_of(cli)["applications"]}
    assert stored["app_nourl"]["stage"] == "ready"
    assert stored["app_active"]["stage"] == "submitted"

    ok(cli.run("applications", "outcome", USER, "--id", "app_nourl", "--status", "interview"))
    stored = {r["id"]: r for r in journal_of(cli)["applications"]}
    assert stored["app_nourl"]["outcome"]["status"] == "interview"
    assert stored["app_nourl"]["stage"] == "ready"


def test_cli_stage_and_outcome_by_id_match_url_rows(cli: Cli) -> None:
    seed(cli, [row("active", stage="tracked", submitted_at="", follow_up_due="")])
    ok(cli.run("applications", "stage", USER, "--id", "app_active", "--stage", "submitted"))
    ok(cli.run("applications", "outcome", USER, "--id", "app_active", "--status", "withdrawn"))
    stored = journal_of(cli)["applications"][0]
    assert stored["stage"] == "submitted"
    assert stored["outcome"]["status"] == "withdrawn"
    assert "follow_up_due" not in ok(cli.run("applications", "list", USER))


def test_unit_set_stage_by_unknown_id_reports_id(tmp_path: Path) -> None:
    db = ExperienceJournalDB(str(tmp_path / "unit.db"))
    db.insert_or_update(USER, {"applications": [dict(NO_URL)]})
    result = set_stage(db, USER, "", "ready", app_id="app_missing")
    assert result["ok"] is False
    assert result["reason"] == "id"
    assert (db.get(USER) or {})["applications"][0]["stage"] == "tracked"


@pytest.mark.parametrize("command", ["stage", "outcome"])
@pytest.mark.parametrize(
    ("selector", "message"),
    [
        (["--id", "app_missing"], "No application has id app_missing."),
        (["--id", "app_active", "--url", "https://jobs.example.test/active"], "takes --url or --id, not both"),
        ([], "needs --url or --id"),
        (["--id", ""], "--id is empty"),
    ],
)
def test_cli_id_selector_errors_are_nonzero_and_write_nothing(
    cli: Cli, command: str, selector: list[str], message: str
) -> None:
    seed(cli, [row("active"), dict(NO_URL)])
    before = journal_of(cli)
    tail = ["--stage", "ready"] if command == "stage" else ["--status", "rejected"]
    proc = cli.run("applications", command, USER, *selector, *tail)
    assert proc.returncode != 0, out_of(proc)
    assert message in out_of(proc)
    assert "Recovery:" in out_of(proc)
    assert journal_of(cli) == before


def test_cli_url_selection_still_works(cli: Cli) -> None:
    seed(cli, [row("active", stage="tracked")])
    ok(cli.run("applications", "stage", USER, "--url", "https://jobs.example.test/active", "--stage", "ready"))
    ok(cli.run("applications", "outcome", USER, "--url", "https://jobs.example.test/active", "--status", "pending"))
    stored = journal_of(cli)["applications"][0]
    assert stored["stage"] == "ready"
    assert stored["outcome"]["status"] == "pending"


# --- --db --------------------------------------------------------------------


def test_cli_db_flag_selects_database_without_env(cli: Cli) -> None:
    other = cli.root / "elsewhere" / "other.db"
    seed(cli, [row("active")], db=other)
    default_db = cli.root / "default-data" / "gomjobbar_journal.db"

    for args in (
        ["--db", str(other), "applications", "list", USER],
        ["applications", "list", USER, "--db", str(other)],
        ["applications", "--db", str(other), "list", USER],
        ["experience", "--db", str(other), "eligibility", USER],
    ):
        out = ok(cli.run(*args))
        if args[0] == "experience":
            assert '"eligibility"' in out, args
        else:
            assert "/active" in out, args
    assert not default_db.exists()

    proc = cli.run("applications", "list", USER)
    assert proc.returncode == 1
    assert "no journal" in proc.stdout


def test_cli_db_flag_on_experience_and_gate(cli: Cli) -> None:
    other = cli.root / "elsewhere" / "exp.db"
    other.parent.mkdir()
    ok(cli.run("experience", "init", USER))
    ok(cli.run("experience", "load", USER, f"experience/{USER}.json", "--db", str(other)))
    out = ok(cli.run("experience", "eligibility", USER, "--home-state", "WA", "--db", str(other)))
    assert '"home_state": "WA"' in out
    stored = journal_of(cli, db=other)
    assert stored["eligibility"]["home_state"] == "WA"

    proc = cli.run(
        "gate",
        USER,
        "--job",
        json.dumps({"title": "Platform Engineer", "description": "Run Linux hosts and automate with Ansible."}),
        "--db",
        str(other),
    )
    assert "no journal" not in out_of(proc), out_of(proc)
    missing = cli.run("gate", USER, "--job", json.dumps({"title": "x", "description": "y"}))
    assert "no journal" in out_of(missing)

    for sub in ("follow-up",):
        ok(cli.run("applications", sub, USER, "--db", str(other)))
    proc = cli.run("--db", "", "applications", "list", USER)
    assert proc.returncode == 1
    assert "--db needs a database file path" in proc.stdout


def test_cli_db_flag_wins_over_journal_db_path(cli: Cli) -> None:
    env_db = cli.root / "env.db"
    flag_db = cli.root / "flag.db"
    seed(cli, [row("envrow")], db=env_db)
    seed(cli, [row("flagrow")], db=flag_db)
    out = ok(cli.run("applications", "list", USER, "--db", str(flag_db), db=env_db))
    assert "/flagrow" in out
    assert "/envrow" not in out


# --- null raw_catches / raw_linkedin ------------------------------------------

CATCHES = [{"message_id": "<one@example.org>", "subject": "Notes"}]


@pytest.mark.parametrize(
    "document",
    [
        {"raw_catches": None, "raw_linkedin": None},
        {"raw_catches": None},
        {"raw_linkedin": None},
    ],
)
def test_unit_merged_journal_treats_null_like_empty(document: dict) -> None:
    stored = {"raw_catches": CATCHES, "raw_catches_count": 1, "raw_linkedin": "Profile text"}
    merged = merged_journal(stored, {"schema": "gomjobbar.experience/v1", **document})
    assert merged["raw_catches"] == CATCHES
    assert merged["raw_catches_count"] == 1
    assert merged["raw_linkedin"] == "Profile text"


def test_unit_merged_journal_null_without_stored_values_does_not_keep_null() -> None:
    merged = merged_journal(None, {"schema": "gomjobbar.experience/v1", "raw_catches": None, "raw_linkedin": None})
    assert merged["raw_catches"] == []
    assert merged["raw_linkedin"] == {}
    stale = merged_journal({"raw_catches_count": 4}, {"raw_catches": None})
    assert stale["raw_catches"] == []
    assert stale["raw_catches_count"] == 0


def test_validate_accepts_null_raw_sources_like_omitted() -> None:
    base = {"schema": "gomjobbar.experience/v1", "user_key": USER}
    assert validate_experience_document(base)["ok"]
    assert validate_experience_document({**base, "raw_catches": None, "raw_linkedin": None})["ok"]


def test_cli_load_null_raw_sources_keeps_stored(cli: Cli) -> None:
    ok(cli.run("experience", "init", USER))
    path = cli.root / f"experience/{USER}.json"
    ok(cli.run("experience", "load", USER, str(path)))
    ok(
        cli.run(
            "journal",
            USER,
            "--merge",
            json.dumps({"raw_catches": CATCHES, "raw_catches_count": 1, "raw_linkedin": {"text": "Profile"}}),
        )
    )
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["raw_catches"] = None
    doc["raw_linkedin"] = None
    path.write_text(json.dumps(doc), encoding="utf-8")
    ok(cli.run("experience", "validate", str(path)))
    ok(cli.run("experience", "load", USER, str(path)))
    stored = journal_of(cli)
    assert stored["raw_catches"] == CATCHES
    assert stored["raw_catches_count"] == 1
    assert stored["raw_linkedin"] == {"text": "Profile"}


# --- user_key mismatch --------------------------------------------------------


def test_cli_load_user_key_mismatch_warns_before_write_and_stores_target(cli: Cli) -> None:
    ok(cli.run("experience", "init", "other-user"))
    out = ok(cli.run("experience", "load", USER, "experience/other-user.json"))
    lines = out.splitlines()
    warn = next(i for i, line in enumerate(lines) if line.startswith("Warning:"))
    loaded = next(i for i, line in enumerate(lines) if line.startswith("Loaded "))
    assert warn < loaded, out
    assert journal_of(cli)["user_key"] == USER


def test_cli_load_matching_user_key_is_unchanged(cli: Cli) -> None:
    ok(cli.run("experience", "init", USER))
    out = ok(cli.run("experience", "load", USER, f"experience/{USER}.json"))
    assert "Warning:" not in out
    assert journal_of(cli)["user_key"] == USER


# --- .gitignore anchor --------------------------------------------------------


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_gitignore_experience_anchor_only_matches_repo_root(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "experience").mkdir(parents=True)
    (repo / "sub" / "experience").mkdir(parents=True)
    shutil.copy(REPO / ".gitignore", repo / ".gitignore")
    (repo / "experience" / "foo.json").write_text("{}", encoding="utf-8")
    (repo / "sub" / "experience" / "foo.json").write_text("{}", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)

    def ignored(rel: str) -> bool:
        proc = subprocess.run(["git", "check-ignore", "-q", rel], cwd=repo, capture_output=True)
        assert proc.returncode in (0, 1), proc.stderr
        return proc.returncode == 0

    assert ignored("experience/foo.json")
    assert not ignored("sub/experience/foo.json")
