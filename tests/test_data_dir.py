"""Data folder resolution. Temp dirs and monkeypatched env only.

How this fails:
- The default journal is the working directory or a checkout path, so a run
  writes beside the source tree.
- ``JOURNAL_DB_PATH`` is ignored and the tool opens the data-dir database
  instead, or the opposite: blobs follow the data dir when the db was overridden.
- A data-folder ``.env`` is skipped, or it overrides variables the process
  already set.
- The data directory cannot be created or written, and the error does not say
  how to point the tool at a writable folder.

Recovery: set ``GOMJOBBAR_DATA_DIR`` to the operator data folder, or set
``JOURNAL_DB_PATH`` to the database file. Blobs stay next to that file.
Fix permissions when the folder is not writable. Do not point tests at a
real data folder.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from gomjobbar.applications import track_job
from gomjobbar.capture import land
from gomjobbar.config import CONFIG, artifacts_dir, data_dir, journal_db_path, load_config
from gomjobbar.db import ExperienceJournalDB


def _clear_location(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOMJOBBAR_DATA_DIR", raising=False)
    monkeypatch.delenv("JOURNAL_DB_PATH", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)


def _restore_dotenv_leaks(names: tuple[str, ...], before: dict[str, str | None]) -> None:
    for name in names:
        previous = before[name]
        if previous is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = previous


def test_data_dir_dotenv_fills_unset_vars_and_does_not_override_the_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A data-folder .env supplies the journal path. A variable already set wins."""
    data = tmp_path / "fresh" / "operator-data"
    other = tmp_path / "from-dotenv" / "journal.db"
    (data / ".env").parent.mkdir(parents=True)
    (data / ".env").write_text(
        f"JOURNAL_DB_PATH={other}\nOLLAMA_MODEL=from-data-env\n",
        encoding="utf-8",
    )
    leaked = ("JOURNAL_DB_PATH", "OLLAMA_MODEL")
    before = {name: os.environ.get(name) for name in leaked}
    monkeypatch.setenv("GOMJOBBAR_DATA_DIR", str(data))
    monkeypatch.delenv("JOURNAL_DB_PATH", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    try:
        cfg = load_config()
        assert cfg["db_path"] == str(other)
        assert cfg["ollama_model"] == "from-data-env"
        assert Path(cfg["data_dir"]) == data
        assert Path(cfg["artifacts_dir"]) == data / "artifacts"

        db = ExperienceJournalDB(cfg["db_path"])
        note = tmp_path / "note.txt"
        note.write_text("Shipped a pipeline.\n", encoding="utf-8")
        landed = land(db, "fixture-user", source_path=note, filename="note.txt")
        assert landed["ok"] is True, landed
        blobs = list((other.parent / "capture_blobs").rglob("*.txt"))
        assert blobs, "capture blob was not written beside the journal from .env"
        assert not (data / "capture_blobs").exists()

        # A variable already in the process wins over the data-folder .env.
        monkeypatch.setenv("JOURNAL_DB_PATH", str(tmp_path / "explicit.db"))
        monkeypatch.setenv("OLLAMA_MODEL", "already-set")
        again = load_config()
        assert again["db_path"] == str(tmp_path / "explicit.db")
        assert again["ollama_model"] == "already-set"
    finally:
        _restore_dotenv_leaks(leaked, before)


def test_data_dir_without_dotenv_stores_the_journal_and_an_application(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No .env: the database file is inside the data folder, and so are application rows."""
    data = tmp_path / "data"
    monkeypatch.setenv("GOMJOBBAR_DATA_DIR", str(data))
    monkeypatch.delenv("JOURNAL_DB_PATH", raising=False)
    cfg = load_config()
    db_path = Path(cfg["db_path"])
    assert db_path == data / "gomjobbar_journal.db"
    db = ExperienceJournalDB(str(db_path))
    tracked = track_job(
        db,
        "fixture-user",
        url="https://example.com/jobs/1",
        title="Platform Engineer",
    )
    assert tracked["ok"] is True
    stored = ExperienceJournalDB(str(db_path)).get("fixture-user") or {}
    assert stored["applications"][0]["title"] == "Platform Engineer"
    assert stored["applications"][0]["url"] == "https://example.com/jobs/1"


def test_journal_db_path_wins_and_blobs_stay_beside_that_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both settings: the db path wins. Blobs follow the db. Artifacts stay in the data folder."""
    data = tmp_path / "data"
    data.mkdir()
    db_path = tmp_path / "custom" / "notes.db"
    monkeypatch.setenv("GOMJOBBAR_DATA_DIR", str(data))
    monkeypatch.setenv("JOURNAL_DB_PATH", str(db_path))
    cfg = load_config()
    assert cfg["db_path"] == str(db_path)
    assert Path(cfg["artifacts_dir"]) == data / "artifacts"
    db = ExperienceJournalDB(cfg["db_path"])
    note = tmp_path / "note.txt"
    note.write_text("Kept a note.\n", encoding="utf-8")
    landed = land(db, "fixture-user", source_path=note, filename="note.txt")
    assert landed["ok"] is True, landed
    assert list((db_path.parent / "capture_blobs").rglob("*.txt"))
    assert not (data / "capture_blobs").exists()


def test_only_journal_db_path_does_not_move_blobs_under_xdg(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without GOMJOBBAR_DATA_DIR, blobs stay next to JOURNAL_DB_PATH."""
    _clear_location(monkeypatch)
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    db_path = tmp_path / "only-db" / "journal.db"
    monkeypatch.setenv("JOURNAL_DB_PATH", str(db_path))
    cfg = load_config()
    assert cfg["db_path"] == str(db_path)
    assert Path(cfg["data_dir"]) == home / ".local" / "share" / "gomjobbar"
    db = ExperienceJournalDB(cfg["db_path"])
    note = tmp_path / "note.txt"
    note.write_text("Beside the db.\n", encoding="utf-8")
    landed = land(db, "fixture-user", source_path=note, filename="note.txt")
    assert landed["ok"] is True, landed
    assert list((db_path.parent / "capture_blobs").rglob("*.txt"))
    assert not (home / ".local" / "share" / "gomjobbar" / "capture_blobs").exists()


def test_neither_env_uses_xdg_or_home_and_not_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unset means the user data dir. Never the cwd and never a checkout path."""
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    _clear_location(monkeypatch)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    cfg = load_config()
    expected = tmp_path / "xdg" / "gomjobbar" / "gomjobbar_journal.db"
    assert Path(cfg["db_path"]) == expected
    assert "DEVELOP" not in Path(cfg["db_path"]).parts
    db = ExperienceJournalDB(cfg["db_path"])
    tracked = track_job(db, "fixture-user", url="https://example.com/jobs/2", title="Engineer")
    assert tracked["ok"] is True
    stored = ExperienceJournalDB(str(expected)).get("fixture-user") or {}
    assert stored["applications"][0]["title"] == "Engineer"
    assert not (cwd / "gomjobbar_journal.db").exists()

    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    home_cfg = load_config()
    assert Path(home_cfg["db_path"]) == tmp_path / "home" / ".local" / "share" / "gomjobbar" / "gomjobbar_journal.db"
    assert data_dir() == tmp_path / "home" / ".local" / "share" / "gomjobbar"
    assert journal_db_path() == str(home_cfg["db_path"])


def test_xdg_dotenv_is_ignored_until_data_dir_is_set(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A .env under the default XDG folder is not loaded by surprise."""
    folder = tmp_path / "xdg" / "gomjobbar"
    folder.mkdir(parents=True)
    (folder / ".env").write_text("OLLAMA_MODEL=should-not-load\n", encoding="utf-8")
    before = os.environ.get("OLLAMA_MODEL")
    _clear_location(monkeypatch)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    try:
        cfg = load_config()
        assert cfg["ollama_model"] != "should-not-load"
        assert Path(cfg["db_path"]) == folder / "gomjobbar_journal.db"
    finally:
        if before is None:
            os.environ.pop("OLLAMA_MODEL", None)
        else:
            os.environ["OLLAMA_MODEL"] = before


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses chmod")
def test_unwritable_data_dir_fails_and_does_not_create_the_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A folder the operator cannot write names the recovery and leaves no db file."""
    data = tmp_path / "locked"
    data.mkdir()
    data.chmod(0o500)
    monkeypatch.setenv("GOMJOBBAR_DATA_DIR", str(data))
    monkeypatch.delenv("JOURNAL_DB_PATH", raising=False)
    path = journal_db_path()
    try:
        with pytest.raises(sqlite3.OperationalError) as caught:
            ExperienceJournalDB(path)
    finally:
        data.chmod(0o700)
    message = str(caught.value)
    assert "FAIL:" in message
    assert "Recovery:" in message
    assert "GOMJOBBAR_DATA_DIR" in message
    assert not (data / "gomjobbar_journal.db").exists()


def test_default_artifact_writes_go_to_the_data_dir_not_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Home handoff and prepare --artifacts-dir default land under the data folder."""
    data = tmp_path / "data"
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    monkeypatch.setenv("GOMJOBBAR_DATA_DIR", str(data))
    monkeypatch.delenv("JOURNAL_DB_PATH", raising=False)
    monkeypatch.setitem(CONFIG, "db_path", str(data / "gomjobbar_journal.db"))

    from gomjobbar.ui.autorun import write_home_artifacts
    from gomjobbar.intelligence import GomJobbar

    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    package = {
        "targeted_resume_md": "# CV",
        "career_ops_report_seed": "# seed",
        "tracker_addition": {"role": "Engineer", "company": "Example"},
    }
    job = {"title": "Engineer", "company": "Example", "description": "Python services."}
    written = write_home_artifacts(jb, "fixture-user", job, package)
    handoff = Path(written["tracker_addition.tsv"])
    assert handoff.is_file()
    assert data / "artifacts" in handoff.parents
    assert not (cwd / "artifacts").exists()

    def fake_generate(self, user, job, **kwargs):
        return {
            "job_id": "job-1",
            "targeted_resume_md": "# CV",
            "career_ops_report_seed": "# seed",
            "tracker_addition": {"role": "Engineer"},
            "assessment": {"overall_score": 1},
            "synthesis_method": "test",
        }

    monkeypatch.setattr(GomJobbar, "generate_tailored_application", fake_generate)
    from gomjobbar.cli import main_cli

    code = main_cli(["prepare", "fixture-user", "--job", '{"title":"Engineer","description":"Python services."}'])
    assert code == 0, capsys.readouterr()
    prepared = data / "artifacts" / "job-1" / "tailored_resume.md"
    assert prepared.is_file()
    assert prepared.read_text(encoding="utf-8") == "# CV"
    assert artifacts_dir() == data / "artifacts"
    assert not (cwd / "artifacts").exists()
