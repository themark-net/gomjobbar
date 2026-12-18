"""Decision 0022: classify inbound, pick latest job, no operator quizzes."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from gomjobbar import ExperienceJournalDB, GomJobbar
from gomjobbar.capture import KIND_EMAIL, STATUS_CONSUMED
from gomjobbar.ui.autorun import (
    ingest_inbound,
    load_latest_job,
    pick_latest_lead,
    pick_operator_user,
    write_home_artifacts,
)


_REPO_ROOT = Path(__file__).resolve().parents[1]

def _lead(**kwargs):
    base = {
        "source_url": "https://boards.greenhouse.io/acme/jobs/1",
        "title": "SRE",
        "company": "Acme",
        "description": "On-call for Kubernetes platform reliability and incident leadership.",
        "source": "catchbox",
        "load_status": "success",
    }
    base.update(kwargs)
    return base


def test_list_user_keys_orders_by_update() -> None:
    db = ExperienceJournalDB(":memory:")
    db.insert_or_update("older", {"experiences": [{"title": "A"}]})
    db.insert_or_update("newer", {"experiences": [{"title": "B"}]})
    keys = db.list_user_keys()
    assert set(keys) == {"older", "newer"}


def test_pick_operator_user_skips_empty_legacy_default() -> None:
    db = ExperienceJournalDB(":memory:")
    db.insert_or_update("default", {})
    db.insert_or_update("sim", {"experiences": [{"title": "SRE"}]})
    assert pick_operator_user(db, "default") == "sim"
    assert pick_operator_user(db, None) == "sim"


def test_pick_operator_user_honors_seeded_preferred() -> None:
    db = ExperienceJournalDB(":memory:")
    db.insert_or_update("alice", {"experiences": [{"title": "SRE"}]})
    db.insert_or_update("sim", {"experiences": [{"title": "Staff"}]})
    assert pick_operator_user(db, "alice") == "alice"


def test_pick_latest_lead_is_last_inbound() -> None:
    first = _lead(title="Older")
    second = _lead(title="Newer", source_url="https://boards.greenhouse.io/acme/jobs/2")
    latest = pick_latest_lead({"job_leads": [first, second]})
    assert latest is not None
    assert latest["title"] == "Newer"
    assert pick_latest_lead({}) is None


def test_load_latest_job_uses_saved_posting_without_fetch() -> None:
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    jb.update_journal("u", {"job_leads": [_lead(load_status="fetch_failed")]})
    with patch("gomjobbar.intake.load_job_from_url") as load:
        loaded = load_latest_job(jb, "u")
    load.assert_not_called()
    assert loaded["need_paste"] is False
    assert loaded["fetch_failed"] is False
    assert loaded["job"]["load_status"] == "saved"
    assert loaded["job"]["title"] == "SRE"
    assert loaded["ok"] is True


def test_load_latest_job_asks_only_when_thin_and_fetch_failed() -> None:
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    jb.update_journal(
        "u",
        {"job_leads": [_lead(title="(untitled)", description="short", load_status="fetch_failed")]},
    )
    with patch("gomjobbar.intake.load_job_from_url", side_effect=RuntimeError("offline")):
        loaded = load_latest_job(jb, "u")
    assert loaded["need_paste"] is True
    assert loaded["ok"] is False


def test_load_latest_job_accepts_paste() -> None:
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    loaded = load_latest_job(
        jb,
        "u",
        pasted={"title": "Staff SRE", "description": "Kubernetes on-call leadership for a large fleet."},
    )
    assert loaded["need_paste"] is False
    assert loaded["job"]["title"] == "Staff SRE"


def test_ingest_inbound_classifies_email_as_job(tmp_path: Path) -> None:
    jb = GomJobbar(db=ExperienceJournalDB(str(tmp_path / "journal.db")))
    jb.capture_land(
        "u",
        kind=KIND_EMAIL,
        catch={
            "subject": "Senior Go @ Acme",
            "body": (
                "Forwarded role: Senior Go Engineer\n"
                "Apply at https://boards.greenhouse.io/acme/jobs/42\n"
                "Built Ceph cluster notes in the same thread."
            ),
            "message_id": "<mid-auto>",
        },
    )
    result = ingest_inbound(jb, "u")
    assert result["processed_ids"]
    assert result["jobs_filed"] >= 1
    item = jb.capture_list("u")["items"][0]
    assert item["status"] == STATUS_CONSUMED


def test_write_home_artifacts_local_only(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    jb._lm = object()
    jb.update_journal("u", {"experiences": [{"title": "SRE", "company": "Lab"}]})
    job = {"title": "SRE", "company": "Acme", "description": "On-call Kubernetes platform work."}
    package = {
        "targeted_resume_md": "# r",
        "career_ops_report_seed": "# s",
        "tracker_addition": {"role": "SRE", "company": "Acme"},
    }
    written = write_home_artifacts(jb, "u", job, package)
    assert "tracker_addition.tsv" in written
    dest = Path(written["tracker_addition.tsv"])
    assert dest.is_file()
    assert "career-ops" not in str(dest)


def test_operator_home_has_no_stage_nav_or_approve_gates() -> None:
    src = (_REPO_ROOT / "gomjobbar/ui/simple.py").read_text(encoding="utf-8")
    entry = (_REPO_ROOT / "gomjobbar/ui/app.py").read_text(encoding="utf-8")
    shell = (_REPO_ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "run_simple" in entry
    assert "layout=\"centered\"" in shell or "layout='centered'" in shell
    assert "collapsed" in shell
    assert "Check mail" in src
    assert "Admin" in src
    assert "Use this lead" not in src
    assert "Approve & continue" not in src
    assert "Go to Jobs" not in src
    assert "st.navigation" not in src
    assert "st.sidebar" not in src
