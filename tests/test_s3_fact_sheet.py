"""S3 fact sheet: journal bullets, gaps, and the banned-term block.

Sociable: real journal, real tailor/prepare/fact-sheet. No LLM.

How this fails:
- The sheet names an employer, skill, or achievement that was never in the journal.
- A posting requirement with no journal overlap shows up as a matching fact.
- tailor or prepare writes the resume and letter and skips fact_sheet.md.
- A banned term only in the sheet still exits 0.
- tailor writes a passing fact sheet while the role sentence is missing.
- fact-sheet invents that sentence, or refuses to write from journal facts.

Recovery: fix the journal fact, run fact-sheet or tailor again, and edit the
file. Nothing is submitted.
"""

from __future__ import annotations

import json
import re

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG, artifacts_dir
from gomjobbar.fact_sheet import build_fact_sheet
from gomjobbar.intelligence import GomJobbar
from gomjobbar.term_scan import BANNED, text_has_banned_term

USER = "fixture-user"
ACHIEVEMENT = "Cut deploy time from 40 minutes to 6"
SKILL = "Python"
EVIDENCE_REPO = "fixture/widgets"
EVIDENCE_COMMIT = "abc123def"
EVIDENCE_CONTEXT = "shipped the queue worker"
DECOY_EMPLOYER = "Acme Fabrication"
DECOY_SKILL = "COBOL"
DECOY_FACT = "GraphQL federation for the payments desk"
JOB = {
    "title": "Staff Platform Engineer",
    "company": "Northwind",
    "url": "https://jobs.example.test/platform",
    "description": "Build Kubernetes platforms with Python.",
    "requirements": "- Cut deploy time\n- Rust\n- Observability",
}


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")


def _journal(*, context: str = EVIDENCE_CONTEXT, description: str = "Kept the deploy pipeline healthy for the product fleet.") -> dict:
    return {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor Labs",
                "description": description,
                "achievements": [ACHIEVEMENT],
            }
        ],
        "skills": [
            {
                "name": SKILL,
                "aliases": [],
                "evidence": [
                    {
                        "date": "2026-02-01",
                        "repo": EVIDENCE_REPO,
                        "commit": EVIDENCE_COMMIT,
                        "link": "https://example.test/widgets",
                        "context": context,
                    }
                ],
            },
            {"name": DECOY_SKILL, "evidence": []},
        ],
    }


def _seed(journal: dict) -> GomJobbar:
    jb = GomJobbar()
    jb.update_journal(USER, journal)
    return jb


def _sections(md: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for chunk in re.split(r"(?m)^## ", md)[1:]:
        heading, _, body = chunk.partition("\n")
        found[heading.strip()] = body
    return found


def _bullets(body: str) -> list[str]:
    return [line[2:].strip() for line in body.splitlines() if line.startswith("- ")]


def test_fact_sheet_help_names_the_default_directory(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        main_cli(["fact-sheet", "--help"])
    assert caught.value.code == 0
    text = " ".join(capsys.readouterr().out.split())
    assert "fact_sheet.md" in text
    assert "<data-dir>/artifacts/<slug>/" in text
    assert "Does not require a role sentence" in text
    assert "Nothing is submitted" in text


def test_fact_sheet_uses_journal_wording_and_records_gaps(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    _seed(_journal())
    out = tmp_path / "sheet"
    code = main_cli(["fact-sheet", USER, "--job", json.dumps(JOB), "--output", str(out)])
    assert code == 0, capsys.readouterr().out
    md = (out / "fact_sheet.md").read_text(encoding="utf-8")
    assert "_offline stub: built from the journal and this posting (no LLM)._" in md
    order = [md.index("## " + name) for name in ("Job", "Requirements", "Matching facts", "Gaps")]
    assert order == sorted(order)
    sections = _sections(md)
    job_bullets = _bullets(sections["Job"])
    matching = _bullets(sections["Matching facts"])
    gaps = _bullets(sections["Gaps"])
    requirements = _bullets(sections["Requirements"])
    assert "Title: Staff Platform Engineer" in job_bullets
    assert "Company: Northwind" in job_bullets
    assert "URL: https://jobs.example.test/platform" in job_bullets
    assert "Northwind" not in "\n".join(matching)
    assert ACHIEVEMENT in matching
    assert SKILL in matching
    assert EVIDENCE_REPO in "\n".join(matching)
    assert EVIDENCE_COMMIT in "\n".join(matching)
    assert EVIDENCE_CONTEXT in "\n".join(matching)
    assert "Rust" in requirements
    assert "Rust" in gaps
    assert "Observability" in gaps
    assert not any("Rust" in item or "Observability" in item for item in matching)
    assert DECOY_EMPLOYER not in md
    assert DECOY_SKILL not in md
    assert DECOY_FACT not in md
    assert "Harbor Labs" not in md
    assert "I am writing about" not in md
    assert not text_has_banned_term(md)

    tailored = tmp_path / "tailored"
    tailor = main_cli(
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(tailored), "--skip-preflight"]
    )
    tailor_out = capsys.readouterr().out
    assert tailor == 0, tailor_out
    assert (tailored / "tailored_resume.md").is_file()
    assert (tailored / "cover_letter.md").is_file()
    sheet = (tailored / "fact_sheet.md").read_text(encoding="utf-8")
    assert ACHIEVEMENT in sheet
    assert DECOY_SKILL not in sheet
    package = json.loads((tailored / "synthesis.json").read_text(encoding="utf-8"))
    assert package["status"] == "PASS"
    assert package["submitted"] is False
    assert ACHIEVEMENT in package["fact_sheet_draft"]

    art = tmp_path / "prepared"
    prepared = main_cli(["prepare", USER, "--job", json.dumps(JOB), "--artifacts-dir", str(art)])
    assert prepared == 0, capsys.readouterr().out
    sheets = list(art.rglob("fact_sheet.md"))
    resumes = list(art.rglob("tailored_resume.md"))
    letters = list(art.rglob("cover_letter.md"))
    assert len(sheets) == 1
    assert len(resumes) == 1
    assert len(letters) == 1
    assert sheets[0].parent == resumes[0].parent == letters[0].parent
    assert ACHIEVEMENT in sheets[0].read_text(encoding="utf-8")

    printed = main_cli(["fact-sheet", USER, "--job", json.dumps(JOB)])
    printed_out = capsys.readouterr().out
    assert printed == 0, printed_out
    found = list(artifacts_dir().rglob("fact_sheet.md"))
    assert len(found) == 1
    assert str(found[0]) in printed_out
    assert ACHIEVEMENT in found[0].read_text(encoding="utf-8")


def test_fact_sheet_cli_fails_without_a_journal_or_a_readable_job(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    missing = main_cli(["fact-sheet", USER, "--job", json.dumps(JOB)])
    missing_out = capsys.readouterr().out
    assert missing != 0
    assert "FAIL:" in missing_out
    assert "Recovery:" in missing_out
    assert "journal" in missing_out.lower()
    assert "Nothing was submitted." in missing_out

    _seed(_journal())
    absent = main_cli(["fact-sheet", USER])
    absent_out = capsys.readouterr().out
    assert absent != 0
    assert "Recovery:" in absent_out
    assert "Nothing was submitted." in absent_out

    bad = main_cli(["fact-sheet", USER, "--job", "{"])
    bad_out = capsys.readouterr().out
    assert bad != 0
    assert "Bad --job JSON" in bad_out
    assert "Recovery:" in bad_out
    assert "Nothing was submitted." in bad_out


def test_banned_term_in_the_fact_sheet_is_not_a_passing_package(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A fact sheet that hits is not written and is not printed.

    How this fails: fact-sheet, tailor, or prepare creates fact_sheet.md or prints the sheet.
    Recovery: scan the sheet before mkdir, and do not write a blocked package.
    """
    _offline(monkeypatch)
    jb = _seed(_journal(context=f"noted a {BANNED} in the lab book"))
    journal = jb.get_journal(USER) or {}
    sheet = build_fact_sheet(journal, JOB)
    assert text_has_banned_term(sheet)
    out = tmp_path / "flagged"
    code = main_cli(["fact-sheet", USER, "--job", json.dumps(JOB), "--output", str(out)])
    flagged = capsys.readouterr().out
    assert code == 1
    assert not out.exists()
    assert "FAIL:" in flagged
    assert "Recovery:" in flagged
    assert "Nothing was submitted." in flagged
    assert not text_has_banned_term(flagged)
    assert str(out) not in flagged

    package = jb.generate_tailored_application(USER, JOB)
    assert package["status"] == "FAIL"
    assert package["submitted"] is False
    assert text_has_banned_term(package["fact_sheet_draft"])
    assert not text_has_banned_term(package["targeted_resume_md"])
    assert not text_has_banned_term(package["cover_letter_draft"])
    assert "Nothing was submitted." in package["recovery"]

    tailored = tmp_path / "tailored"
    tailor = main_cli(
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(tailored), "--skip-preflight"]
    )
    tailor_out = capsys.readouterr().out
    assert tailor == 1
    assert not tailored.exists()
    assert "FAIL:" in tailor_out
    assert "Nothing was submitted." in tailor_out
    assert not text_has_banned_term(tailor_out)

    art = tmp_path / "prepared"
    prepared = main_cli(["prepare", USER, "--job", json.dumps(JOB), "--artifacts-dir", str(art)])
    prepared_out = capsys.readouterr().out
    assert prepared == 1
    assert not art.exists()
    assert "FAIL:" in prepared_out
    assert "Nothing was submitted." in prepared_out


def test_role_sentence_review_writes_no_fact_sheet_but_the_command_still_can(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    jb = _seed(
        {
            "name": "Alex Example",
            "experiences": [
                {
                    "title": "Staff Platform Engineer",
                    "company": "Example",
                    "description": "",
                    "achievements": [],
                }
            ],
            "skills": [
                {
                    "name": SKILL,
                    "evidence": [
                        {
                            "date": "2026-02-01",
                            "repo": EVIDENCE_REPO,
                            "commit": "",
                            "link": "",
                            "context": "",
                        }
                    ],
                }
            ],
        }
    )
    job = {
        "title": "Staff Platform Engineer",
        "company": "Example",
        "description": "Python services.",
        "requirements": "- Rust",
    }
    out = tmp_path / "blocked"
    blocked = main_cli(
        ["tailor", USER, "--job", json.dumps(job), "--output", str(out), "--skip-preflight"]
    )
    blocked_out = capsys.readouterr().out
    assert blocked != 0
    assert "REVIEW:" in blocked_out
    assert "Recovery:" in blocked_out
    assert "fact_sheet_draft" not in blocked_out
    assert not (out / "fact_sheet.md").exists()
    assert not (out / "tailored_resume.md").exists()
    assert not (out / "cover_letter.md").exists()
    assert (jb.get_journal(USER) or {})["experiences"][0]["description"] == ""

    sheet_dir = tmp_path / "from-facts"
    wrote = main_cli(["fact-sheet", USER, "--job", json.dumps(job), "--output", str(sheet_dir)])
    wrote_out = capsys.readouterr().out
    assert wrote == 0, wrote_out
    md = (sheet_dir / "fact_sheet.md").read_text(encoding="utf-8")
    sections = _sections(md)
    matching = _bullets(sections["Matching facts"])
    gaps = _bullets(sections["Gaps"])
    assert SKILL in matching
    assert EVIDENCE_REPO in "\n".join(matching)
    assert any("Rust" in item for item in gaps)
    assert "Owned the Kubernetes platform" not in md
    assert (jb.get_journal(USER) or {})["experiences"][0]["description"] == ""
    assert (jb.get_journal(USER) or {})["experiences"][0]["achievements"] == []
