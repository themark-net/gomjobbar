"""B-0001 sim-loop regressions on synthetic Alex Example data.

How this fails:
- heuristic review flags a journal start or end date as an unsupported number
- heuristic review treats the next sentence after "at Example Corp." as part of the employer
- ``applications track`` stores an empty company when the mailbox lead already names it,
  so the company-cap gate cannot count that row

Recovery: keep the journal dates, strip the employer match at the sentence, and copy
the lead company onto the tracked row. Nothing is submitted.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from gomjobbar.applications import track_job
from gomjobbar.cli import main_cli
from gomjobbar.db import ExperienceJournalDB
from gomjobbar.gates import evaluate_gates
from gomjobbar.review import review_artifacts
from gomjobbar.sim_dogfood import load_journal_fixture, load_roles, seed_sim_dogfood

TODAY = date(2026, 12, 25)


def _offline(monkeypatch) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.setitem(CONFIG, "grok_api_key", None)


def test_heuristic_review_keeps_journal_role_dates(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch)
    journal = load_journal_fixture()
    role = load_roles()[0]
    art = tmp_path / "art"
    art.mkdir()
    (art / "tailored_resume.md").write_text(
        "# Alex Example — Staff Platform Engineer @ Example Corp\n\n"
        "## Experience\n"
        "### Senior Platform Engineer · Acme Labs (2021-01 – present)\n"
        "Owned cluster platform and CI/CD for 50+ services.\n\n"
        "### Site Reliability Engineer · Northwind Labs (2018-03 – 2020-12)\n"
        "On-call for platform reliability.\n\n"
        "### Systems Engineer · Contoso Research (2016-06 – 2018-02)\n"
        "Linux systems and lab clusters.\n",
        encoding="utf-8",
    )
    (art / "cover_letter.md").write_text(
        "Hello,\n\nI am Alex Example. I am writing about Staff Platform Engineer at Example Corp.\n"
        "The lines below are copied from journal roles that match this posting.\n",
        encoding="utf-8",
    )
    report = review_artifacts(art, job=role, journal=journal, heuristic=True)
    flagged = {str(edit.get("old_string") or "") for edit in report.get("edits") or []}
    notes = (art / "review.md").read_text(encoding="utf-8")
    for token in ("2021", "2018", "2016", "2020", "03", "12", "06", "01", "02"):
        assert token not in flagged, flagged
        assert f"Flagged {token} " not in notes
    assert report["submitted"] is False
    # Posting text on job_leads is not journal evidence for a missing skill.
    assert "Required term Go is not in the draft or the journal" in notes
    assert "Go is in the journal" not in notes


def test_heuristic_review_stops_employer_at_sentence_end(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch)
    journal = load_journal_fixture()
    role = load_roles()[0]
    art = tmp_path / "art"
    art.mkdir()
    (art / "tailored_resume.md").write_text(
        "# Alex Example\n\nPython and Kubernetes at Acme Labs.\n",
        encoding="utf-8",
    )
    (art / "cover_letter.md").write_text(
        "I am writing about Staff Platform Engineer at Example Corp.\n"
        "The lines below are copied from journal roles that match this posting.\n",
        encoding="utf-8",
    )
    report = review_artifacts(art, job=role, journal=journal, heuristic=True)
    flagged = [str(edit.get("old_string") or "") for edit in report.get("edits") or []]
    notes = (art / "review.md").read_text(encoding="utf-8")
    assert not any("\n" in name for name in flagged), flagged
    assert "Example Corp.\nThe" not in flagged
    assert "Example Corp.\nThe" not in notes
    assert "Example Corp" not in flagged
    assert "Acme Labs" not in flagged
    # A fabricated employer still flags. Rewrite drafts for that check.
    (art / "cover_letter.md").write_text(
        "I shipped the queue at Invented Robotics.\n",
        encoding="utf-8",
    )
    invented = review_artifacts(art, job=role, journal=journal, heuristic=True)
    invented_names = {str(edit.get("old_string") or "") for edit in invented.get("edits") or []}
    assert "Invented Robotics" in invented_names
    assert invented["submitted"] is False
    assert report["submitted"] is False


def test_applications_track_copies_company_from_mailbox_lead(tmp_path: Path, monkeypatch, capsys) -> None:
    _offline(monkeypatch)
    db_path = tmp_path / "journal.db"
    seed_sim_dogfood(db_path, "sim", force=True)
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "db_path", str(db_path))
    monkeypatch.setenv("JOURNAL_DB_PATH", str(db_path))
    url = "https://example.org/jobs/sim-sre-002"
    code = main_cli(["applications", "track", "sim", "--url", url, "--title", "Senior Site Reliability Engineer"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "Nothing was submitted." in out
    journal = ExperienceJournalDB(str(db_path)).get("sim") or {}
    rows = [row for row in (journal.get("applications") or []) if isinstance(row, dict)]
    match = next(row for row in rows if row.get("url") == url)
    assert match.get("company") == "Northwind Labs"
    other = {
        "title": "Senior Site Reliability Engineer",
        "company": "Northwind Labs",
        "url": "https://example.org/jobs/other-sre",
        "description": "On-call for Kubernetes platform reliability at Northwind Labs with Python and Linux.",
    }
    report = evaluate_gates(journal, other, today=TODAY)
    cap = next(check for check in report["checks"] if check["id"] == "company_cap")
    assert cap["parsed"]["count"] == 1
    assert "Northwind Labs" in cap["detail"]


def test_track_job_keeps_an_explicit_company(tmp_path: Path) -> None:
    db = ExperienceJournalDB(str(tmp_path / "journal.db"))
    db.insert_or_update(
        "sim",
        {
            "job_leads": [
                {
                    "source_url": "https://example.com/jobs/sim-platform-001",
                    "url": "https://example.com/jobs/sim-platform-001",
                    "title": "Staff Platform Engineer",
                    "company": "Example Corp",
                    "description": "Build Kubernetes platforms for Example Corp.",
                }
            ]
        },
    )
    tracked = track_job(
        db,
        "sim",
        url="https://example.com/jobs/sim-platform-001",
        title="Staff Platform Engineer",
        company="Example Corp",
    )
    assert tracked["ok"] is True
    stored = (db.get("sim") or {}).get("applications") or []
    assert stored[0]["company"] == "Example Corp"
