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
        "Hello,\n\nI am Alex Example. I am applying for the Staff Platform Engineer role at Example Corp.\n"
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
        "I am applying for the Staff Platform Engineer role at Example Corp.\n"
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


def _review_flags(tmp_path: Path, journal: dict, job: dict, *, cv: str, letter: str) -> set[str]:
    art = tmp_path / "art"
    art.mkdir(exist_ok=True)
    (art / "tailored_resume.md").write_text(cv, encoding="utf-8")
    (art / "cover_letter.md").write_text(letter, encoding="utf-8")
    report = review_artifacts(art, job=job, journal=journal, heuristic=True)
    assert report["submitted"] is False
    return {str(edit.get("old_string") or "") for edit in report.get("edits") or []}


def _candidate_journal() -> dict:
    journal = load_journal_fixture()
    journal["job_leads"] = list(journal.get("job_leads") or []) + [
        {
            "title": "Staff Platform Engineer",
            "company": "Zeta Posting",
            "url": "https://example.net/jobs/zeta",
            "source_url": "https://example.net/jobs/zeta",
            "description": (
                "Zeta Posting ran 777 clusters, cut cost 63%, grew 73%, saved $4.6M, "
                "and served 880 tenants."
            ),
            "caught_ts": "2026-09-10T08:15:00+00:00",
        }
    ]
    journal["applications"] = [
        {
            "id": "app_sim_1",
            "url": "https://example.com/jobs/sim-platform-001",
            "company": "Example Corp",
            "description": "Improved reliability 64% after the last release.",
            "stage": "tracked",
        }
    ]
    journal["raw_catches"] = list(journal.get("raw_catches") or [])
    return journal


def test_heuristic_review_flags_lead_application_and_timestamp_numbers(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch)
    journal = _candidate_journal()
    job = load_roles()[0]
    cv = (
        "# Alex Example\n\n"
        "Ran 777 clusters and cut cost 63%.\n"
        "Grew throughput 73% and saved $4.6M across 880 tenants.\n"
        "Improved reliability 64%.\n"
        "Brought 15 years of platform work in 2026.\n"
    )
    flagged = _review_flags(tmp_path, journal, job, cv=cv, letter="Hello.\n")
    for token in ("777", "63%", "73%", "4.6", "880", "64%", "15"):
        assert token in flagged, (token, flagged)
    # 2026 is a year. Years are not grounding flags, even when no journal date contains them.
    assert "2026" not in flagged


def test_heuristic_review_flags_unit_mismatch_on_role_dates_and_skill_years(
    tmp_path: Path, monkeypatch
) -> None:
    _offline(monkeypatch)
    journal = _candidate_journal()
    job = load_roles()[0]
    dates = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\n### Senior Platform Engineer · Acme Labs (2021-01 – present)\n",
        letter="Hello.\n",
    )
    assert "2021" not in dates, dates
    percent = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nImproved deploy speed 2021%.\n",
        letter="Hello.\n",
    )
    assert "2021%" in percent, percent
    currency = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nHeld a $2021 budget.\n",
        letter="Hello.\n",
    )
    assert "2021" in currency, currency
    multiplier = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nCut pages 8x.\n",
        letter="Hello.\n",
    )
    assert "8" in multiplier, multiplier


def test_heuristic_review_flags_prior_employment_at_posting_or_lead_company(
    tmp_path: Path, monkeypatch
) -> None:
    _offline(monkeypatch)
    journal = _candidate_journal()
    job = load_roles()[0]
    lead_only = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter="I worked at Zeta Posting.\n",
    )
    assert "Zeta Posting" in lead_only, lead_only
    prior_posting = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter="I previously worked at Example Corp for three years.\n",
    )
    assert "Example Corp" in prior_posting, prior_posting
    target = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter="I am applying for the Senior Infrastructure Engineer role at Example Corp.\n",
    )
    assert "Example Corp" not in target, target


_PRIOR_POSTING_CLAIMS = (
    "I worked as Staff Platform Engineer at Example Corp for three years.",
    "I was a Staff Platform Engineer at Example Corp.",
    "In my previous role at Example Corp, I led the platform team.",
    "I held a position at Example Corp from 2019 to 2022.",
    "Former Staff Platform Engineer at Example Corp.",
    "Ex-Staff Platform Engineer at Example Corp, I built CI/CD.",
    "While serving as Staff Platform Engineer at Example Corp, I led CI/CD.",
    "Staff Platform Engineer at Example Corp, 2019-2022",
)


def test_heuristic_review_flags_residual_prior_employment_at_posting_company(
    tmp_path: Path, monkeypatch
) -> None:
    _offline(monkeypatch)
    journal = _candidate_journal()
    job = load_roles()[0]
    for claim in _PRIOR_POSTING_CLAIMS:
        flagged = _review_flags(
            tmp_path,
            journal,
            job,
            cv="# Alex Example\n\nPython at Acme Labs.\n",
            letter=claim + "\n",
        )
        assert "Example Corp" in flagged, (claim, flagged)
    applying = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter="I am applying for the Staff Platform Engineer role at Example Corp.\n",
    )
    assert "Example Corp" not in applying, applying
    considering = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter="Thank you for considering me for the position at Example Corp.\n",
    )
    assert "Example Corp" not in considering, considering
    applying_to = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter="I am applying to the position at Example Corp.\n",
    )
    assert "Example Corp" not in applying_to, applying_to
    for claim in (
        "I was Staff Platform Engineer at Example Corp.",
        "The role at Example Corp is the next step.",
        "This position at Example Corp is open.",
    ):
        flagged = _review_flags(
            tmp_path,
            journal,
            job,
            cv="# Alex Example\n\nPython at Acme Labs.\n",
            letter=claim + "\n",
        )
        assert "Example Corp" in flagged, (claim, flagged)


def test_heuristic_review_flags_repeated_posting_or_invented_employer(
    tmp_path: Path, monkeypatch
) -> None:
    _offline(monkeypatch)
    journal = _candidate_journal()
    job = load_roles()[0]
    for letter in (
        "I am excited about the role at Example Corp. I was a Staff Platform Engineer at Example Corp.\n",
        "I am excited about applying to the Staff Platform Engineer role at Example Corp, where I previously worked at Example Corp.\n",
    ):
        flagged = _review_flags(
            tmp_path,
            journal,
            job,
            cv="# Alex Example\n\nPython at Acme Labs.\n",
            letter=letter,
        )
        assert "Example Corp" in flagged, (letter, flagged)
    invented = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Candidate\n\nPython at Acme Labs.\n",
        letter="I shipped the queue at Invented Robotics. I later worked at Invented Robotics.\n",
    )
    assert "Invented Robotics" in invented, invented


def test_prior_employment_cues_defeat_target_application_exemption(
    tmp_path: Path, monkeypatch
) -> None:
    _offline(monkeypatch)
    journal = _candidate_journal()
    job = load_roles()[0]
    letter = (
        "I am applying for the Staff Platform Engineer role at Example Corp, "
        "where I previously worked for three years.\n"
    )
    flagged = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter=letter,
    )
    assert "Example Corp" in flagged, flagged
    import re

    from gomjobbar import review as review_mod

    monkeypatch.setattr(review_mod, "_PRIOR_EMPLOYMENT", re.compile(r"(?!x)x"))
    unflagged = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter=letter,
    )
    assert "Example Corp" not in unflagged, unflagged


def test_heuristic_review_does_not_ground_employer_substrings(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch)
    journal = _candidate_journal()
    job = load_roles()[0]
    flagged = _review_flags(
        tmp_path,
        journal,
        job,
        cv=(
            "# Candidate\n\n"
            "Shipped a queue at Example.\n"
            "Shipped a queue at Labs.\n"
            "Shipped a queue at Contoso.\n"
            "Shipped a queue at Research.\n"
        ),
        letter="Hello.\n",
    )
    for name in ("Example", "Labs", "Contoso", "Research"):
        assert name in flagged, (name, flagged)


def test_heuristic_review_flags_newline_employer_and_stops_same_line_sentence(
    tmp_path: Path, monkeypatch
) -> None:
    _offline(monkeypatch)
    journal = _candidate_journal()
    job = load_roles()[0]
    flagged = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter="I shipped the queue at\nInvented Robotics.\n",
    )
    assert "Invented Robotics" in flagged, flagged
    spaced = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter="I shipped the queue at \nInvented Robotics.\n",
    )
    assert "Invented Robotics" in spaced, spaced
    same_line = _review_flags(
        tmp_path,
        journal,
        job,
        cv="# Alex Example\n\nPython at Acme Labs.\n",
        letter="I am applying for the Staff Platform Engineer role at Example Corp. The lines below stay local.\n",
    )
    assert "Example Corp.\nThe" not in same_line
    assert "Example Corp. The" not in same_line
    assert not any("The" == name or name.endswith(" The") for name in same_line), same_line


def test_track_job_normalizes_url_and_keeps_explicit_company_and_backfills_description(
    tmp_path: Path,
) -> None:
    db = ExperienceJournalDB(str(tmp_path / "journal.db"))
    db.insert_or_update(
        "sim",
        {
            "job_leads": [
                {
                    "source_url": "https://example.com/jobs/sim-platform-001/",
                    "url": "https://example.com/jobs/sim-platform-001/",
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
        url="HTTPS://Example.COM/jobs/sim-platform-001",
        title="Staff Platform Engineer",
        company="Other Org",
    )
    assert tracked["ok"] is True
    stored = (db.get("sim") or {}).get("applications") or []
    assert stored[0]["company"] == "Other Org"
    assert stored[0]["description"] == "Build Kubernetes platforms for Example Corp."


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
