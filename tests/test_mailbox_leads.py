"""Phase D mailbox job_leads → Jobs (Decision 0016). Offline."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from gomjobbar import ExperienceJournalDB, GomJobbar
from gomjobbar.cli import main_cli
from gomjobbar.intake import list_job_leads, resolve_job_from_lead
from gomjobbar.ui.loop import CLI_BY_PLACE, NAV_PLACES, refuse_sacred_write, write_consumables


_REPO_ROOT = Path(__file__).resolve().parents[1]

def _lead(**kwargs):
    base = {
        "source_url": "https://boards.greenhouse.io/acme/jobs/1",
        "title": "SRE",
        "company": "Acme",
        "description": "short",
        "source": "catchbox",
        "load_status": "success",
    }
    base.update(kwargs)
    return base


def test_list_job_leads_from_journal() -> None:
    journal = {"job_leads": [_lead(), "skip-me", {"title": "Staff"}]}
    leads = list_job_leads(journal)
    assert len(leads) == 2
    assert leads[0]["title"] == "SRE"
    assert list_job_leads({}) == []
    assert list_job_leads(None) == []
    assert list_job_leads({"job_leads": {"not": "a list"}}) == []


def test_saved_description_is_used_without_fetch() -> None:
    lead = _lead(description="On-call for Kubernetes platform reliability and incident leadership across clusters.")
    with patch("gomjobbar.intake.load_job_from_url") as load:
        result = resolve_job_from_lead(lead)
    load.assert_not_called()
    assert result["ok"] is True
    assert result["fetch_failed"] is False
    assert result["job"]["load_status"] == "saved"
    assert "Kubernetes" in result["job"]["description"]


def test_application_description_beats_a_refetch() -> None:
    url = "https://boards.greenhouse.io/acme/jobs/1"
    journal = {
        "applications": [
            {
                "url": url,
                "title": "Staff SRE",
                "description": "Saved from the application screen. Kubernetes, on-call, and incident leadership.",
                "stage": "filling",
            }
        ]
    }
    with patch("gomjobbar.intake.load_job_from_url") as load:
        result = resolve_job_from_lead(_lead(description="short"), journal=journal)
    load.assert_not_called()
    assert result["job"]["title"] == "Staff SRE"
    assert result["job"]["description"].startswith("Saved from the application screen")
    assert result["job"]["source"] == "saved"


def test_resolve_load_sets_current_job() -> None:
    fetched = {
        "title": "Staff SRE",
        "description": "Kubernetes, on-call, incident leadership for a large fleet.",
        "source_url": "https://boards.greenhouse.io/acme/jobs/1",
    }
    with patch("gomjobbar.intake.load_job_from_url", return_value=fetched) as load:
        result = resolve_job_from_lead(_lead())
    load.assert_called_once()
    assert result["ok"] is True
    assert result["fetch_failed"] is False
    assert result["job"]["title"] == "Staff SRE"
    assert result["job"]["from_mailbox_lead"] is True
    assert result["job"]["source_url"].endswith("/jobs/1")


def test_resolve_fetch_failed_still_sets_stored_fields() -> None:
    lead = _lead(load_status="fetch_failed", description="Stored from the catch body.")
    with patch("gomjobbar.intake.load_job_from_url", side_effect=RuntimeError("offline")):
        result = resolve_job_from_lead(lead)
    assert result["ok"] is False
    assert result["fetch_failed"] is True
    assert result["job"]["title"] == "SRE"
    assert result["job"]["company"] == "Acme"
    assert result["job"]["source_url"].endswith("/jobs/1")
    assert result["job"]["load_status"] == "fetch_failed"
    assert "offline" in (result["error"] or "")


def test_jobs_ui_lists_mailbox_leads_primary() -> None:
    src = (_REPO_ROOT / "gomjobbar/ui/simple.py").read_text(encoding="utf-8")
    auto = (_REPO_ROOT / "gomjobbar/ui/autorun.py").read_text(encoding="utf-8")
    assert "pick_latest_lead" in auto
    assert "load_latest_job" in auto
    assert "need_paste" in auto
    assert "Use this lead" not in src
    assert "Check mail" in src
    assert "leads list" in CLI_BY_PLACE["jobs"]
    assert "job load" in CLI_BY_PLACE["jobs"]
    assert "leads" not in NAV_PLACES
    assert "asks" not in NAV_PLACES


def test_empty_journal_helper_is_empty_state() -> None:
    assert list_job_leads({"experiences": [{"title": "SRE"}]}) == []
    src = (_REPO_ROOT / "gomjobbar/ui/simple.py").read_text(encoding="utf-8")
    assert "Nothing here yet" in src


def test_leads_list_cli(capsys) -> None:
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.get_journal.return_value = {"job_leads": [_lead()]}
        code = main_cli(["leads", "list", "u1"])
    assert code == 0
    out = capsys.readouterr().out
    assert "SRE" in out
    assert "Acme" in out
    assert "greenhouse" in out


def test_leads_list_cli_empty(capsys) -> None:
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.get_journal.return_value = {}
        code = main_cli(["leads", "list", "u1"])
    assert code == 0
    assert "No mailbox leads" in capsys.readouterr().out


def test_job_load_from_lead_sets_job(capsys) -> None:
    fetched = {
        "title": "Staff SRE",
        "description": "Kubernetes platform on-call and reliability work.",
        "source_url": "https://boards.greenhouse.io/acme/jobs/1",
    }
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.get_journal.return_value = {"job_leads": [_lead()]}
        with patch("gomjobbar.intake.load_job_from_url", return_value=fetched):
            code = main_cli(["job", "load", "u1", "--from-lead", "0"])
    assert code == 0
    out = capsys.readouterr().out
    data = json.loads(out[out.index("{") :])
    assert data["title"] == "Staff SRE"
    assert data["from_mailbox_lead"] is True


def test_job_load_no_fetch_uses_stored_fields_without_http(capsys) -> None:
    """`job load --from-lead 0` used to GET dummy example.com URLs. `--no-fetch`
    keeps stored Fit-ready fields and never calls load_job_from_url."""
    fit_ready = _lead(description="On-call for Kubernetes platform reliability.")
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.get_journal.return_value = {"job_leads": [fit_ready]}
        with patch(
            "gomjobbar.intake.load_job_from_url",
            side_effect=AssertionError("no HTTP"),
        ) as load:
            code = main_cli(["job", "load", "u1", "--from-lead", "0", "--no-fetch"])
    assert code == 0
    load.assert_not_called()
    out = capsys.readouterr().out
    assert "FAIL Job URL" not in out
    data = json.loads(out[out.index("{") :])
    assert data["title"] == "SRE"
    assert data["from_mailbox_lead"] is True
    assert "Kubernetes" in data["description"]


def test_job_load_from_lead_fetch_failed_still_operable(capsys) -> None:
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.get_journal.return_value = {"job_leads": [_lead()]}
        with patch("gomjobbar.intake.load_job_from_url", side_effect=RuntimeError("boom")):
            code = main_cli(["job", "load", "u1", "--from-lead", "0"])
    assert code == 0
    out = capsys.readouterr().out
    assert "FAIL" in out
    assert "SRE" in out
    assert "Next:" in out


def test_job_load_missing_index(capsys) -> None:
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.get_journal.return_value = {"job_leads": [_lead()]}
        code = main_cli(["job", "load", "u1", "--from-lead", "9"])
    assert code == 1
    assert "out of range" in capsys.readouterr().out


def test_handoff_still_non_submit() -> None:
    src = (_REPO_ROOT / "gomjobbar/ui/app.py").read_text(encoding="utf-8")
    assert "Never auto-submit" in src or "never auto-submit" in src
    assert 'st.button("Submit' not in src
    assert "auto_submit" not in src
    handoff = src.split("def page_handoff")[1]
    assert "There is no submit control here" in handoff


def test_mailbox_load_does_not_write_sacred(tmp_path: Path) -> None:
    cop = tmp_path / "career-ops"
    cop.mkdir()
    cv = cop / "cv.md"
    cv.write_text("# sacred\n", encoding="utf-8")
    err = refuse_sacred_write(cop / "reports", cop)
    assert err is not None
    with pytest.raises(PermissionError):
        write_consumables(
            {"targeted_resume_md": "x", "career_ops_report_seed": "y", "tracker_addition": {}},
            cop / "reports",
            career_ops_path=cop,
        )
    assert cv.read_text(encoding="utf-8") == "# sacred\n"
    with patch("gomjobbar.intake.load_job_from_url", side_effect=RuntimeError("offline")):
        result = resolve_job_from_lead(_lead())
    assert result["job"]["title"] == "SRE"
    assert cv.read_text(encoding="utf-8") == "# sacred\n"


def test_journal_job_leads_round_trip_for_jobs_helper() -> None:
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    jb.update_journal("u", {"experiences": [{"title": "SRE"}], "job_leads": [_lead()]})
    journal = jb.get_journal("u") or {}
    leads = list_job_leads(journal)
    assert len(leads) == 1
    assert leads[0]["title"] == "SRE"
    assert leads[0]["source_url"].endswith("/jobs/1")
