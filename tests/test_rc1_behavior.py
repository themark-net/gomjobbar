"""rc-1 behavior: fail closed, restricted answers, and clean store failures.

How this fails:
- One filled role still blocks tailor, or an achievement is ignored.
- Only the cover letter, an answer, or an outreach draft contains a banned term and tailor still writes.
- A salary or level phrase is drafted, or a saved pay answer is copied into the package.
- A string skills value is split into letters, or a banned skills note is stored.
- A bad database, a bad journal row, or a failed replace prints a traceback or drops the previous file.

Recovery: fix the draft or the journal, point GOMJOBBAR_DATA_DIR or JOURNAL_DB_PATH at a fresh
writable folder when the database is unusable, and run the command again. Nothing is submitted.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.db import ExperienceJournalDB
from gomjobbar.draft_sources import draft_context, first_role_needing_sentence, matching_answers
from gomjobbar.fact_sheet import build_fact_sheet, collect_facts, write_text_atomic
from gomjobbar.intelligence import GomJobbar, offline_resume_from_experiences
from gomjobbar.term_scan import BANNED, text_has_banned_term

USER = "fixture-user"
JOB = {
    "title": "Staff Platform Engineer",
    "company": "Example",
    "description": "Build Kubernetes platforms with Python. Observability required.",
    "url": "https://jobs.example.test/platform",
}


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")


def _seed(journal: dict) -> GomJobbar:
    jb = GomJobbar()
    jb.update_journal(USER, journal)
    return jb


def _cli(capsys: pytest.CaptureFixture[str], argv: list[str]) -> tuple[int, str]:
    code = main_cli(argv)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


@pytest.mark.parametrize(
    "text",
    [
        "TS/SCI",
        "TS-SCI",
        "Top Secret",
        "Public Trust",
        f"Secret {BANNED}",
        f"Confidential {BANNED}",
        f"Security {BANNED}",
        f"Q {BANNED}",
        f"L {BANNED}",
        "clearable",
        "polygraph",
        f"active {BANNED}",
        "CI poly",
        "FS poly",
        "lifestyle poly",
        "$150,000",
        "$150k",
        "$150K",
        "$120k-$150k",
        "$85/hr",
        "$85/hour",
        "USD 150,000",
        "150k salary",
        "base salary of 10",
        "total comp 10",
        "compensation: $10",
    ],
)
def test_restricted_categories_are_banned_terms(text: str) -> None:
    assert text_has_banned_term(text)


@pytest.mark.parametrize(
    "text",
    [
        "Use TypeScript and its secret key on port 8080.",
        "Version 1.2.3 shipped in 2019 - 2023. Count 12.",
        "The letter l and the letter q stand alone.",
        "Salary talk without an amount is not an amount.",
    ],
)
def test_ordinary_words_and_numbers_are_not_banned_terms(text: str) -> None:
    assert not text_has_banned_term(text)


def test_one_filled_role_does_not_block_the_other(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A sentence on any matching role passes the gate."""
    _offline(monkeypatch)
    journal = {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor",
                "description": "Owned the platform deploy path for the product fleet.",
                "achievements": [],
            },
            {
                "title": "Platform Engineer",
                "company": "Other",
                "description": "",
                "achievements": [],
            },
        ],
    }
    job = {
        "title": "Platform Engineer",
        "description": "Own the platform deploy path and the on-call rotation for the product.",
    }
    assert first_role_needing_sentence(journal, job) is None
    package = _seed(journal).generate_tailored_application(USER, job)
    assert package["status"] == "PASS"
    assert "Owned the platform deploy path" in package["targeted_resume_md"]


def test_an_achievement_is_enough_of_a_sentence(monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty description with an achievement is not a missing sentence."""
    _offline(monkeypatch)
    achievement = "Ran the platform on-call rotation for the product fleet."
    journal = {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor",
                "description": "",
                "achievements": [achievement],
            }
        ],
    }
    job = {
        "title": "Platform Engineer",
        "description": "Own the platform on-call rotation for the product fleet.",
    }
    assert first_role_needing_sentence(journal, job) is None
    package = _seed(journal).generate_tailored_application(USER, job)
    assert package["status"] == "PASS"
    assert achievement in package["targeted_resume_md"]


def test_only_the_cover_letter_blocks_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    import gomjobbar.intelligence as intel

    def _letter(journal, job=None):
        del journal, job
        return "Hello.\nThe posting asked for a " + BANNED + ".\n"

    monkeypatch.setattr(intel, "offline_cover_letter", _letter)
    journal = {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor",
                "description": "Owned the platform deploy path for the product fleet.",
                "achievements": [],
            }
        ],
    }
    jb = _seed(journal)
    package = jb.generate_tailored_application(USER, JOB)
    assert text_has_banned_term(package["cover_letter_draft"])
    assert not text_has_banned_term(package["targeted_resume_md"])
    assert package["status"] == "FAIL"
    out = tmp_path / "letter-only"
    code, printed = _cli(
        capsys,
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out), "--skip-preflight"],
    )
    assert code == 1
    assert not out.exists()
    assert "FAIL:" in printed
    assert "Recovery:" in printed
    assert not text_has_banned_term(printed)


def test_only_an_answer_blocks_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    import gomjobbar.intelligence as intel

    monkeypatch.setattr(
        intel,
        "draft_qa_answers",
        lambda journal, job: [{"question": "Why this team?", "answer": "Because of a " + BANNED + "."}],
    )
    journal = {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor",
                "description": "Owned the platform deploy path for the product fleet.",
                "achievements": [],
            }
        ],
    }
    package = _seed(journal).generate_tailored_application(USER, JOB)
    assert package["status"] == "FAIL"
    assert not text_has_banned_term(package["targeted_resume_md"])
    assert not text_has_banned_term(package["cover_letter_draft"])
    out = tmp_path / "qa-only"
    code, printed = _cli(
        capsys,
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out), "--skip-preflight"],
    )
    assert code == 1
    assert not out.exists()
    assert not text_has_banned_term(printed)


def test_only_outreach_blocks_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    import gomjobbar.intelligence as intel

    monkeypatch.setattr(
        intel,
        "draft_outreach_variants",
        lambda job, journal=None: [
            {
                "tone": "direct_technical",
                "subject": "hello",
                "body": "Ask about a " + BANNED + ".",
                "channel": "draft",
                "submitted": False,
            }
        ],
    )
    journal = {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor",
                "description": "Owned the platform deploy path for the product fleet.",
                "achievements": [],
            }
        ],
    }
    package = _seed(journal).generate_tailored_application(USER, JOB, generate_outreach=True)
    assert package["status"] == "FAIL"
    assert not text_has_banned_term(package["targeted_resume_md"])
    out = tmp_path / "outreach-only"
    code, printed = _cli(
        capsys,
        [
            "tailor",
            USER,
            "--job",
            json.dumps(JOB),
            "--output",
            str(out),
            "--outreach",
            "--skip-preflight",
        ],
    )
    assert code == 1
    assert not out.exists()
    assert "Nothing was sent" not in printed
    assert not text_has_banned_term(printed)


def test_saved_pay_and_level_answers_stay_out_of_drafts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Restricted saved answers are not resume lines and not model context."""
    _offline(monkeypatch)
    pay = "Salary / compensation expectations?"
    journal = {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor",
                "description": "Owned the platform deploy path for the product fleet.",
                "achievements": [],
            }
        ],
        "applications": [
            {
                "url": JOB["url"],
                "host": "jobs.example.test",
                "pages": [
                    {
                        "url": JOB["url"],
                        "fields": [
                            {"label": pay, "value": "negotiable"},
                            {"label": "Eligibility", "value": "cleared"},
                            {"label": "Notes", "value": "$150k"},
                            {"label": "Work setup", "value": "Remote desk"},
                        ],
                    }
                ],
            }
        ],
    }
    answers = matching_answers(journal, JOB)
    labels = [row["label"] for row in answers]
    assert labels == ["Work setup"]
    context = draft_context(journal, JOB)["text"]
    assert "Remote desk" in context
    assert "Salary" not in context
    assert "cleared" not in context
    assert "$150k" not in context
    resume = offline_resume_from_experiences(journal, JOB)
    assert "Remote desk" in resume
    assert "Salary" not in resume
    assert "cleared" not in resume.lower()
    sheet = build_fact_sheet(journal, JOB)
    assert "Salary" not in sheet
    assert "$150k" not in sheet
    package = _seed(journal).generate_tailored_application(USER, JOB)
    assert package["status"] == "PASS"
    assert "Salary" not in package["targeted_resume_md"]
    assert "Salary" not in package["cover_letter_draft"]
    assert "Salary" not in package["fact_sheet_draft"]


def test_a_compensation_amount_in_the_role_blocks_the_package(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _offline(monkeypatch)
    journal = {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor",
                "description": "Owned the platform deploy path. Base pay was $150,000.",
                "achievements": [],
            }
        ],
    }
    package = _seed(journal).generate_tailored_application(USER, JOB)
    assert package["status"] == "FAIL"
    assert "Recovery:" in package["recovery"]


def test_string_skills_are_not_split_and_skills_log_refuses_them(
    capsys: pytest.CaptureFixture[str],
) -> None:
    db = ExperienceJournalDB()
    db.insert_or_update(USER, {"skills": "python", "experiences": []})
    assert collect_facts({"skills": "python"}) == []
    code, out = _cli(capsys, ["skills", "list", USER])
    assert code == 1
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert "\np\n" not in out
    code, out = _cli(capsys, ["skills", "log", USER, "--skill", "Python", "--repo", "example/tools"])
    assert code == 1
    assert "FAIL:" in out
    stored = db.get(USER)
    assert stored is not None
    assert stored["skills"] == "python"


def test_skills_log_refuses_a_banned_context(capsys: pytest.CaptureFixture[str]) -> None:
    code, out = _cli(
        capsys,
        ["skills", "log", USER, "--skill", "Python", "--repo", "example/tools", "--context", f"noted a {BANNED}"],
    )
    assert code == 1
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert not text_has_banned_term(out)
    assert ExperienceJournalDB().get(USER) is None


def test_atomic_replace_keeps_the_previous_draft(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed replace leaves the previous file and no temp file."""
    path = tmp_path / "fact_sheet.md"
    path.write_text("kept\n", encoding="utf-8")

    def _boom(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", _boom)
    with pytest.raises(OSError):
        write_text_atomic(path, "new\n")
    assert path.read_text(encoding="utf-8") == "kept\n"
    leftovers = [
        item.name
        for item in tmp_path.iterdir()
        if item.name.startswith(".fact_sheet.md.") and item.suffix == ".tmp"
    ]
    assert leftovers == []


def test_corrupt_truncated_and_bad_json_fail_without_a_traceback(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = Path(CONFIG["db_path"])
    path.write_bytes(b"this is not a database")
    code, out = _cli(capsys, ["journal", USER, "--get"])
    assert code == 1
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert "GOMJOBBAR_DATA_DIR" in out
    assert "JOURNAL_DB_PATH" in out
    assert "Traceback" not in out

    path.unlink()
    ExperienceJournalDB(str(path)).insert_or_update(USER, {"name": "Alex"})
    raw = path.read_bytes()
    path.write_bytes(raw[:24])
    code, out = _cli(capsys, ["skills", "list", USER])
    assert code == 1
    assert "FAIL:" in out
    assert "Traceback" not in out

    fresh = tmp_path / "fresh.db"
    store = ExperienceJournalDB(str(fresh))
    store.insert_or_update(USER, {"name": "Alex"})
    with sqlite3.connect(fresh) as conn:
        conn.execute("UPDATE journals SET data = ?", ("{",))
    monkeypatch.setitem(CONFIG, "db_path", str(fresh))
    code, out = _cli(capsys, ["journal", USER, "--get"])
    assert code == 1
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert "Traceback" not in out

    blocked = tmp_path / "not-a-directory"
    blocked.write_text("x", encoding="utf-8")
    monkeypatch.setitem(CONFIG, "db_path", str(blocked / "journal.db"))
    code, out = _cli(capsys, ["role", "sentence", USER, "--title", "Engineer", "--sentence", "Owned the platform path."])
    assert code == 1
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert "Traceback" not in out


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses chmod")
def test_unwritable_output_dir_names_a_writable_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    _seed(
        {
            "name": "Alex Example",
            "experiences": [
                {
                    "title": "Platform Engineer",
                    "company": "Harbor",
                    "description": "Owned the platform deploy path for the product fleet.",
                    "achievements": [],
                }
            ],
        }
    )
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o500)
    try:
        code, out = _cli(
            capsys,
            ["tailor", USER, "--job", json.dumps(JOB), "--output", str(locked / "job"), "--skip-preflight"],
        )
    finally:
        locked.chmod(0o700)
    assert code == 1
    assert "FAIL:" in out
    assert "writable" in out
    assert "Traceback" not in out
    assert not (locked / "job").exists()
