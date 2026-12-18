"""Skill evidence log. Sociable: real journal db under the temp data dir.

How this fails:
- A second log of the same commit adds another evidence row, or a new commit
  replaces the first.
- A blank name, a note with no repo/commit/link, or a bad date still writes a row.
- The write misses GOMJOBBAR_DATA_DIR, or an unwritable folder dumps a traceback
  instead of the existing FAIL + Recovery line.
- pin_skill drops the evidence list when it adds an alias, or a match stops
  seeing the skill name.

Recovery: fix the log, then run it again. Point GOMJOBBAR_DATA_DIR or
JOURNAL_DB_PATH at a writable folder. Do not start a second store.
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.db import ExperienceJournalDB
from gomjobbar.skill_match import journal_skill_match, list_observed_skills, pin_skill, record_observed_skill

USER = "fixture-user"


def test_commit_log_shows_on_journal_get_and_does_not_duplicate(capsys: pytest.CaptureFixture[str]) -> None:
    db = ExperienceJournalDB()
    first = record_observed_skill(
        db,
        USER,
        "Python",
        repo="example/tools",
        commit="abc1234",
        link="https://example.com/tools/commit/abc1234",
        context="Shipped a parser",
    )
    assert first["ok"] is True
    assert first["created"] is True
    assert first["evidence"]["date"] == date.today().isoformat()
    retry = record_observed_skill(
        db,
        USER,
        "Python",
        repo="example/other",
        commit="ABC1234",
        context="Different note must not add a row",
    )
    assert retry["ok"] is True
    assert retry["created"] is False
    assert retry["evidence"]["context"] == "Shipped a parser"

    assert main_cli(["journal", USER, "--get"]) == 0
    journal = json.loads(capsys.readouterr().out)
    skill = journal["skills"][0]
    assert skill["name"] == "Python"
    assert skill["category"] == "technical"
    assert skill["proficiency"] == "intermediate"
    assert len(skill["evidence"]) == 1
    assert skill["evidence"][0]["commit"] == "abc1234"
    assert skill["evidence"][0]["repo"] == "example/tools"


def test_evidence_and_aliases_survive_journaldata_round_trip() -> None:
    """D-0004: a skill written by the log still has evidence after JournalData.

    How this fails: from_dict or model_dump drops evidence or aliases, and the
    write-back stores a skill with neither. Recovery: keep both fields on Skill
    and write the dumped skill list back. The database stays raw JSON.
    """
    from gomjobbar.models import JournalData

    db = ExperienceJournalDB()
    created = pin_skill(db, USER, "Kubernetes")
    assert created["ok"] is True
    alias = pin_skill(db, USER, "k8s", same_as="Kubernetes")
    assert alias.get("alias") == "k8s"
    logged = record_observed_skill(
        db,
        USER,
        "k8s",
        repo="example/platform",
        commit="abc1234",
        link="https://example.com/c/abc1234",
        context="Shipped a parser",
    )
    assert logged["ok"] is True
    journal = db.get(USER)
    assert journal is not None
    restored = JournalData.from_dict(USER, journal).to_dict()
    skill = restored["skills"][0]
    assert skill["name"] == "Kubernetes"
    assert "k8s" in skill["aliases"]
    row = skill["evidence"][0]
    assert row["commit"] == "abc1234"
    assert row["repo"] == "example/platform"
    assert row["link"] == "https://example.com/c/abc1234"
    assert row["context"] == "Shipped a parser"
    assert row["date"]
    journal["skills"] = restored["skills"]
    db.insert_or_update(USER, journal)
    again = JournalData.from_dict(USER, db.get(USER) or {}).model_dump()
    assert again["skills"][0]["evidence"][0]["commit"] == "abc1234"
    assert again["skills"][0]["evidence"][0]["context"] == "Shipped a parser"
    assert "k8s" in again["skills"][0]["aliases"]


def test_second_commit_appends_and_keeps_existing_skill_fields() -> None:
    db = ExperienceJournalDB()
    db.insert_or_update(
        USER,
        {
            "skills": [
                {
                    "name": "Python",
                    "category": "language",
                    "proficiency": "expert",
                    "years_used": 3,
                    "aliases": ["py"],
                }
            ]
        },
    )
    first = record_observed_skill(db, USER, "py", commit="aaa1111", repo="example/tools")
    second = record_observed_skill(
        db,
        USER,
        "Python",
        commit="bbb2222",
        repo="example/tools",
        link="https://example.com/b",
    )
    assert first["created"] is True
    assert first["skill"] == "Python"
    assert second["created"] is True
    other = record_observed_skill(db, USER, "Rust", commit="aaa1111", repo="example/tools")
    assert other["created"] is True
    stored = db.get(USER) or {}
    python = stored["skills"][0]
    assert python["category"] == "language"
    assert python["proficiency"] == "expert"
    assert python["years_used"] == 3
    assert [row["commit"] for row in python["evidence"]] == ["aaa1111", "bbb2222"]
    assert [skill["name"] for skill in stored["skills"]] == ["Python", "Rust"]


def test_link_and_repo_context_date_do_not_duplicate() -> None:
    db = ExperienceJournalDB()
    day = "2026-11-01"
    linked = record_observed_skill(
        db,
        USER,
        "SQL",
        date=day,
        link="https://example.com/sql",
        repo="example/sql",
    )
    same_link = record_observed_skill(
        db,
        USER,
        "SQL",
        date="2026-11-02",
        link="https://example.com/sql",
        context="again",
    )
    assert linked["created"] is True
    assert same_link["created"] is False
    via_repo = record_observed_skill(
        db,
        USER,
        "SQL",
        date=day,
        repo="example/sql",
        context="Added a migration",
    )
    same_repo = record_observed_skill(
        db,
        USER,
        "SQL",
        date=day,
        repo="example/sql",
        context="Added a migration",
    )
    changed = record_observed_skill(
        db,
        USER,
        "SQL",
        date=day,
        repo="example/sql",
        context="Added an index",
    )
    assert via_repo["created"] is True
    assert same_repo["created"] is False
    assert changed["created"] is True
    rows = (db.get(USER) or {})["skills"][0]["evidence"]
    assert len(rows) == 3
    assert rows[1]["commit"] == ""
    assert rows[1]["link"] == ""


def test_missing_name_or_evidence_does_not_write(capsys: pytest.CaptureFixture[str]) -> None:
    db = ExperienceJournalDB()
    original = {"skills": [{"name": "Go", "category": "technical", "proficiency": "intermediate"}]}
    db.insert_or_update(USER, original)
    blank = record_observed_skill(db, USER, "   ", repo="example/tools")
    empty = record_observed_skill(db, USER, "Go", context="looked at it")
    assert blank["ok"] is False
    assert empty["ok"] is False
    assert "Recovery:" in blank["recovery"]
    assert "Recovery:" in empty["recovery"]
    assert db.get(USER) == original

    code = main_cli(["skills", "log", USER, "--skill", "Python", "--context", "note only"])
    assert code == 1
    logged = capsys.readouterr().out
    assert "FAIL:" in logged
    assert "Recovery:" in logged
    assert "Traceback" not in logged
    assert db.get(USER) == original


def test_invalid_date_does_not_write(capsys: pytest.CaptureFixture[str]) -> None:
    db = ExperienceJournalDB()
    bad = record_observed_skill(db, USER, "Go", date="2026-02-31", commit="abc1234")
    us = record_observed_skill(db, USER, "Go", date="11/24/2026", repo="example/tools")
    assert bad["ok"] is False
    assert us["ok"] is False
    assert "YYYY-MM-DD" in bad["recovery"]
    assert db.get(USER) is None

    code = main_cli(["skills", "log", USER, "--skill", "Go", "--date", "2026-13-01", "--repo", "example/tools"])
    assert code == 1
    logged = capsys.readouterr().out
    assert "FAIL:" in logged
    assert "Recovery:" in logged
    assert "YYYY-MM-DD" in logged
    assert db.get(USER) is None


def test_log_writes_the_database_under_gomjobbar_data_dir() -> None:
    data = Path(os.environ["GOMJOBBAR_DATA_DIR"])
    db = ExperienceJournalDB()
    result = record_observed_skill(db, USER, "Python", repo="example/tools", commit="abc1234")
    assert result["ok"] is True
    db_file = data / "gomjobbar_journal.db"
    assert db_file.is_file()
    assert db_file.resolve().is_relative_to(data.resolve())
    assert Path(CONFIG["db_path"]).resolve() == db_file.resolve()
    stored = ExperienceJournalDB(str(db_file)).get(USER) or {}
    assert stored["skills"][0]["evidence"][0]["commit"] == "abc1234"
    listed = list_observed_skills(ExperienceJournalDB(str(db_file)), USER)
    assert listed["skills"][0]["name"] == "Python"
    assert listed["skills"][0]["evidence"][0]["repo"] == "example/tools"


def test_cli_log_and_list(capsys: pytest.CaptureFixture[str]) -> None:
    code = main_cli(
        [
            "skills",
            "log",
            USER,
            "--skill",
            "Terraform",
            "--repo",
            "example/infra",
            "--commit",
            "cafebabe",
            "--context",
            "Added a module",
        ]
    )
    assert code == 0
    logged = capsys.readouterr().out
    assert "Logged Terraform for fixture-user." in logged
    assert "commit: cafebabe" in logged
    assert "Nothing was submitted." in logged
    assert "link:" not in logged

    assert main_cli(["skills", "list", USER]) == 0
    listed = capsys.readouterr().out
    assert "Terraform" in listed
    assert "commit: cafebabe" in listed
    assert "context: Added a module" in listed

    with pytest.raises(SystemExit) as exc:
        main_cli(["skills", "--help"])
    assert exc.value.code == 0
    help_out = capsys.readouterr().out
    assert "log" in help_out
    assert "list" in help_out


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses chmod")
def test_unwritable_data_dir_prints_recovery_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data = tmp_path / "locked"
    data.mkdir()
    data.chmod(0o500)
    monkeypatch.setenv("GOMJOBBAR_DATA_DIR", str(data))
    monkeypatch.delenv("JOURNAL_DB_PATH", raising=False)
    monkeypatch.setitem(CONFIG, "db_path", str(data / "gomjobbar_journal.db"))
    try:
        code = main_cli(
            ["skills", "log", USER, "--skill", "Python", "--repo", "example/tools"]
        )
        captured = capsys.readouterr()
    finally:
        data.chmod(0o700)
    assert code == 1
    text = captured.out + captured.err
    assert "Traceback" not in text
    assert "FAIL:" in text
    assert "Recovery:" in text
    assert "GOMJOBBAR_DATA_DIR" in text
    assert "JOURNAL_DB_PATH" in text
    assert not (data / "gomjobbar_journal.db").exists()


def test_logged_evidence_stays_when_a_pin_adds_an_alias() -> None:
    db = ExperienceJournalDB()
    recorded = record_observed_skill(
        db,
        USER,
        "Kubernetes",
        commit="aaa1111",
        repo="example/platform",
        context="Ran a cluster",
    )
    assert recorded["ok"] is True
    pinned = pin_skill(db, USER, "Kubernetes administration")
    assert pinned["ok"] is True
    assert pinned["created"] is False
    assert pinned["alias"] == "Kubernetes administration"
    skill = (db.get(USER) or {})["skills"][0]
    assert skill["name"] == "Kubernetes"
    assert skill["aliases"] == ["Kubernetes administration"]
    assert skill["evidence"][0]["commit"] == "aaa1111"
    assert skill["evidence"][0]["context"] == "Ran a cluster"
    match = journal_skill_match(db.get(USER), "Kubernetes administration required.")
    assert match["matched_count"] == 1
    assert match["pins"][0]["name"] == "Kubernetes"
    assert match["pins"][0]["pinned"] == "yes"
