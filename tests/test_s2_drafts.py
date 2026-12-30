"""S2 drafts: role sentence, offline letter, and the banned-term block.

Sociable: real journal, real tailor/prepare. No LLM.

How this fails:
- Every matching role is empty and tailor still writes a passing resume.
- A saved sentence is ignored on the next generate.
- Offline tailor or prepare leaves cover_letter.md missing, empty, or equal to the summary.
- The offline letter pastes the saved sentence or an achievement bullet.
- A planted banned term still exits 0 or marks the package PASS.
- A clean draft is blocked.

Recovery: save the sentence with `gomjobbar role sentence` or the Home form, rewrite a blocked draft without the term, then run tailor or prepare again. Nothing is submitted.
"""

from __future__ import annotations

import json

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.intelligence import GomJobbar
from gomjobbar.term_scan import BANNED, text_has_banned_term

USER = "fixture-user"
JOB = {
    "title": "Staff Platform Engineer",
    "company": "Example",
    "description": "Build Kubernetes platforms with Python. Observability required.",
}
SENTENCE = "Owned the Kubernetes platform and the on-call rotation."


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")


def _seed(description: str, achievements: list[str] | None = None) -> GomJobbar:
    jb = GomJobbar()
    jb.update_journal(
        USER,
        {
            "name": "Alex Example",
            "experiences": [
                {
                    "title": "Staff Platform Engineer",
                    "company": "Example",
                    "description": description,
                    "achievements": achievements or [],
                }
            ],
        },
    )
    return jb


def test_generate_refuses_an_empty_role_until_the_sentence_is_saved(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    jb = _seed("")
    blocked = jb.generate_tailored_application(USER, JOB)
    assert blocked["status"] == "REVIEW"
    assert blocked["targeted_resume_md"] == ""
    assert blocked["cover_letter_draft"] == ""
    assert blocked["submitted"] is False
    assert "gomjobbar role sentence" in blocked["recovery"]
    assert "Home form" in blocked["recovery"]
    assert SENTENCE not in blocked["targeted_resume_md"]

    out = tmp_path / "blocked"
    code = main_cli(
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out), "--skip-preflight"]
    )
    assert code != 0
    assert not (out / "tailored_resume.md").exists()
    assert not (out / "cover_letter.md").exists()
    assert "gomjobbar role sentence" in capsys.readouterr().out

    short = main_cli(
        [
            "role",
            "sentence",
            USER,
            "--title",
            "Staff Platform Engineer",
            "--company",
            "Example",
            "--sentence",
            "short",
        ]
    )
    assert short != 0
    short_out = capsys.readouterr().out
    assert "FAIL:" in short_out
    assert "Recovery:" in short_out
    assert (jb.get_journal(USER) or {})["experiences"][0]["description"] == ""

    missing = main_cli(
        [
            "role",
            "sentence",
            USER,
            "--title",
            "Barista",
            "--company",
            "Cafe",
            "--sentence",
            "Pulled espresso for the morning rush.",
        ]
    )
    assert missing != 0
    missing_out = capsys.readouterr().out
    assert "FAIL:" in missing_out
    assert "Recovery:" in missing_out
    assert len((jb.get_journal(USER) or {})["experiences"]) == 1

    saved = main_cli(
        [
            "role",
            "sentence",
            USER,
            "--title",
            "Staff Platform Engineer",
            "--company",
            "Example",
            "--sentence",
            SENTENCE,
        ]
    )
    assert saved == 0, capsys.readouterr().out
    ready = main_cli(
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out), "--skip-preflight"]
    )
    ready_out = capsys.readouterr().out
    assert ready == 0, ready_out
    resume = (out / "tailored_resume.md").read_text(encoding="utf-8")
    letter = (out / "cover_letter.md").read_text(encoding="utf-8")
    assert SENTENCE in resume
    assert SENTENCE not in letter
    assert "no outcome" in letter.lower()
    assert "I am writing about" not in letter
    assert "offline stub" in letter.lower()
    package = json.loads((out / "synthesis.json").read_text(encoding="utf-8"))
    assert package["status"] == "PASS"
    assert package["submitted"] is False


def test_offline_tailor_and_prepare_write_a_real_letter(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    _seed(SENTENCE, ["Ran the on-call rotation"])
    out = tmp_path / "clean"
    code = main_cli(
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out), "--skip-preflight"]
    )
    assert code == 0, capsys.readouterr().out
    resume = (out / "tailored_resume.md").read_text(encoding="utf-8")
    letter = (out / "cover_letter.md").read_text(encoding="utf-8")
    package = json.loads((out / "synthesis.json").read_text(encoding="utf-8"))
    assert resume.strip()
    assert letter.strip()
    assert SENTENCE in resume
    assert "Ran the on-call rotation" in resume
    assert SENTENCE not in letter
    assert "Ran the on-call rotation" not in letter
    assert "no outcome" in letter.lower()
    assert "I am writing to apply" not in letter
    assert "I am writing about" not in letter
    assert "offline stub" in letter.lower()
    assert "no LLM" in letter
    assert letter.strip() != str(package.get("tailored_summary") or "").strip()
    assert package["status"] == "PASS"
    assert package["submitted"] is False
    assert not text_has_banned_term(resume)
    assert not text_has_banned_term(letter)

    art = tmp_path / "prepared"
    prepared = main_cli(
        [
            "prepare",
            USER,
            "--job",
            json.dumps(JOB),
            "--artifacts-dir",
            str(art),
        ]
    )
    assert prepared == 0, capsys.readouterr().out
    letters = list(art.rglob("cover_letter.md"))
    resumes = list(art.rglob("tailored_resume.md"))
    assert len(letters) == 1
    assert len(resumes) == 1
    prepared_letter = letters[0].read_text(encoding="utf-8")
    assert SENTENCE not in prepared_letter
    assert "Ran the on-call rotation" not in prepared_letter
    assert "no outcome" in prepared_letter.lower()
    assert "offline stub" in prepared_letter.lower()
    assert not text_has_banned_term(prepared_letter)


def test_banned_term_in_a_draft_is_not_a_passing_package(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A banned draft is FAIL, nothing is written, and the draft text is not printed.

    How this fails: tailor or prepare still creates the output directory or prints the package.
    Recovery: scan before any print or write, then rewrite the draft without the term.
    """
    _offline(monkeypatch)
    planted = f"Led the platform team after the posting asked for a {BANNED}."
    jb = _seed(planted, ["Ran Kubernetes for the product fleet"])
    package = jb.generate_tailored_application(USER, JOB)
    assert package["status"] == "FAIL"
    assert package["submitted"] is False
    assert "Recovery:" in package["recovery"]
    assert "Nothing was submitted." in package["recovery"]

    out = tmp_path / "flagged"
    code = main_cli(
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out), "--skip-preflight"]
    )
    printed = capsys.readouterr().out
    assert code == 1
    assert not out.exists()
    assert "FAIL:" in printed
    assert "Recovery:" in printed
    assert planted not in printed
    assert not text_has_banned_term(printed)
    for name in ("tailored_resume.md", "cover_letter.md", "fact_sheet.md", "synthesis.json"):
        assert not (out / name).exists()

    art = tmp_path / "prepared"
    prepared = main_cli(["prepare", USER, "--job", json.dumps(JOB), "--artifacts-dir", str(art)])
    prepared_out = capsys.readouterr().out
    assert prepared == 1
    assert not art.exists()
    assert "FAIL:" in prepared_out
    assert "Recovery:" in prepared_out
    assert "Status:" in prepared_out
    assert planted not in prepared_out
    assert not text_has_banned_term(prepared_out)
