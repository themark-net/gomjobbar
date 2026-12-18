"""Core package tests — offline only (no live LLM). See also test_intelligence_offline.py."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from gomjobbar import (
    ExperienceJournalDB,
    GomJobbar,
    TailoredApplication,
    load_journal_from,
)


@pytest.fixture
def db():
    db = ExperienceJournalDB(":memory:")
    yield db


def test_db_operations(db):
    """Basic test for Experience Journal DB (Decision 0002 raw round-trip)."""
    data = {"skills": ["Python"], "experiences": []}
    db.insert_or_update("test_user", data)
    retrieved = db.get("test_user")
    assert retrieved is not None
    assert retrieved["skills"] == ["Python"]


def test_text_resume_importer_basic():
    sample = """Jane Doe
Senior Engineer

Experience
Senior Engineer at Acme - 2021-Present
Built great things.

Education
BSc, Somewhere University

Skills
Python, Go, Leadership
"""
    data = load_journal_from(sample)
    assert data.get("name") == "Jane Doe"
    assert len(data.get("experiences", [])) >= 1
    assert len(data.get("skills", [])) >= 3


def test_import_journal_via_gomjobbar():
    sample = (
        "Test User\n\nExperience\nEngineer at TestCo - 2020-Present\nDid stuff.\n\n"
        "Skills\nTesting, Python"
    )
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))

    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "t.txt"
        p.write_text(sample)
        jb.import_journal("importer-test-user", p)
        j = jb.get_journal("importer-test-user")
        assert j is not None
        assert "Test User" in str(j) or any(
            "Engineer" in str(e) for e in j.get("experiences", [])
        )


def test_tailored_application_shape_fallback_offline():
    """Package shape without mocking DSPy — uses fallbacks when LM path fails."""
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    jb.update_journal("shape-test", {"name": "T", "skills": [], "experiences": []})
    # Pre-set fake lm so configure_llm is never called; Predict will still fail → fallback
    jb._lm = object()
    pkg = jb.generate_tailored_application(
        "shape-test",
        {"title": "Role", "description": "desc", "requirements": ""},
    )
    ta = TailoredApplication(
        **{k: v for k, v in pkg.items() if k in TailoredApplication.model_fields}
    )
    assert ta.job_id
    assert isinstance(ta.targeted_resume_md, str)
    assert ta.tracker_addition is not None
    assert isinstance(ta.career_ops_report_seed, str)
    assert "Gom-Jabbar" in ta.career_ops_report_seed or len(ta.career_ops_report_seed) > 50


def test_distill_catches_basic():
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    report = jb.distill_catches("distill-test", limit=3, dry_run=True, apply=False)
    assert "proposed_new_experiences" in report
    assert "proposed_job_leads" in report
    assert isinstance(report["proposed_new_experiences"], list)
