"""Distill + tracker interop shape tests — offline (T-0012)."""

from __future__ import annotations

from unittest.mock import patch

from gomjobbar import ExperienceJournalDB, GomJobbar


def _jb_with_catches() -> GomJobbar:
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    jb.update_journal(
        "distill-user",
        {
            "name": "Test",
            "skills": [{"name": "Python"}],
            "experiences": [],
            "raw_catches": [
                {
                    "ts": "2026-07-01T00:00:00+00:00",
                    "message_id": "c1@example",
                    "subject": "setup ceph cluster for labs",
                    "body": "Configured 3-node Ceph. See also https://boards.greenhouse.io/acme/jobs/99",
                    "from": "me@example.com",
                },
                {
                    "ts": "2026-07-02T00:00:00+00:00",
                    "message_id": "c2@example",
                    "subject": "Fw: job",
                    "body": "Interesting role https://jobs.lever.co/co/xyz for platform",
                    "from": "me@example.com",
                },
            ],
        },
    )
    return jb


def test_distill_dry_run_extracts_job_leads_without_apply():
    jb = _jb_with_catches()
    # Avoid network if distill tries load_job_from_url
    with patch("gomjobbar.intelligence.load_job_from_url", side_effect=RuntimeError("offline")):
        report = jb.distill_catches("distill-user", dry_run=True, apply=False, limit=10)
    assert "proposed_job_leads" in report
    leads = report["proposed_job_leads"]
    urls = [lead.get("source_url", "") for lead in leads]
    assert any("greenhouse" in u for u in urls)
    assert any("lever.co" in u for u in urls)
    # dry-run must not mutate journal experiences
    j = jb.get_journal("distill-user")
    assert j is not None
    assert j.get("experiences") == []


def test_distill_apply_merges_and_dedupes_leads():
    jb = _jb_with_catches()
    with patch("gomjobbar.intelligence.load_job_from_url", side_effect=RuntimeError("offline")):
        r1 = jb.distill_catches("distill-user", dry_run=False, apply=True, limit=10)
        r2 = jb.distill_catches("distill-user", dry_run=False, apply=True, limit=10)
    assert r1.get("applied") is True
    assert r1.get("new_job_leads_added", 0) >= 1
    assert r1.get("job_leads_total", 0) >= 1
    j = jb.get_journal("distill-user")
    assert j is not None
    leads = j.get("job_leads") or []
    urls = [lead.get("source_url") for lead in leads]
    # no duplicate URLs after second apply
    assert len(urls) == len(set(urls))
    assert r2.get("applied") is True
    assert r2.get("new_job_leads_added") == 0
    assert r2.get("job_leads_total") == len(urls)


def test_tracker_addition_and_tsv_shape():
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    synthesis = {
        "job_id": "Platform Engineer",
        "assessment": {"overall_score": 77},
    }
    job = {"title": "Platform Engineer", "company": "Example Corp"}
    row = jb.to_career_ops_tracker_addition(synthesis, job, status="evaluated")
    assert row["company"] == "Example Corp"
    assert row["role"] == "Platform Engineer"
    assert row["status"] == "Evaluated"
    assert row["score"] == "77"
    assert row["date"]
    tsv = jb.format_tracker_addition_tsv(row)
    assert "Example Corp" in tsv
    assert "Platform Engineer" in tsv
    assert "\t" in tsv


def test_tracker_status_normalization():
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    row = jb.to_career_ops_tracker_addition(
        {"job_id": "R", "assessment": {}},
        {"title": "R", "company": "C"},
        status="applied",
    )
    assert row["status"] == "Applied"


def test_db_delete_and_missing_user():
    db = ExperienceJournalDB(":memory:")
    assert db.get("nope") is None
    db.insert_or_update("u", {"skills": ["a"]})
    db.delete("u")
    assert db.get("u") is None
