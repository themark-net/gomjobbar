"""Importer shape tests — offline, no network (T-0012)."""

from __future__ import annotations

from pathlib import Path

import pytest

from gomjobbar import ExperienceJournalDB, GomJobbar, load_journal_from
from gomjobbar.importers import _parse_text_resume, _split_sections

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_markdown_heading_sections_split():
    lines = (FIXTURES / "sample_cv.md").read_text().splitlines()
    sections = _split_sections(lines)
    assert "experience" in sections or "skills" in sections
    # ### / ## headings normalized
    assert "skills" in sections
    assert any("Python" in ln or "Kubernetes" in ln for ln in sections["skills"])


def test_load_sample_cv_md_file():
    data = load_journal_from(FIXTURES / "sample_cv.md", format_hint="md")
    assert data.get("name") == "Ada Lovelace"
    assert data.get("raw_text")
    skills = data.get("skills") or []
    assert len(skills) >= 3
    skill_names = " ".join(s.get("name", "") if isinstance(s, dict) else str(s) for s in skills)
    assert "Python" in skill_names or "Kubernetes" in skill_names
    # experiences best-effort from heuristics
    assert isinstance(data.get("experiences", []), list)


def test_parse_text_resume_plain():
    text = """Bob Builder
Engineer

Experience
Builder at ConstructCo - 2020-Present
Built things.

Skills
Go, Rust, C
"""
    data = _parse_text_resume(text)
    assert data["name"] == "Bob Builder"
    assert len(data.get("experiences", [])) >= 1
    assert data["experiences"][0]["title"]
    assert len(data.get("skills", [])) >= 2


def test_import_merge_preserves_raw_catches(tmp_path: Path):
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    jb.update_journal(
        "merge-user",
        {
            "name": "Old",
            "skills": [{"name": "Existing"}],
            "raw_catches": [{"message_id": "m1", "subject": "note", "body": "did stuff"}],
        },
    )
    p = tmp_path / "cv.md"
    p.write_text((FIXTURES / "sample_cv.md").read_text(), encoding="utf-8")
    jb.import_journal("merge-user", p, format="md", merge=True)
    j = jb.get_journal("merge-user")
    assert j is not None
    assert j.get("raw_catches") and j["raw_catches"][0]["message_id"] == "m1"
    # new import content present
    assert j.get("name") == "Ada Lovelace" or "Ada" in str(j.get("raw_text", ""))


def test_import_replace_clears_previous(tmp_path: Path):
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    jb.update_journal("rep-user", {"name": "Old", "skills": ["X"], "raw_catches": [{"id": 1}]})
    p = tmp_path / "cv.md"
    p.write_text("# New Name\n\nSkills\nPython\n", encoding="utf-8")
    jb.import_journal("rep-user", p, format="md", merge=False)
    j = jb.get_journal("rep-user")
    assert j is not None
    # replace path should not keep old raw_catches unless importer re-adds them
    assert j.get("raw_catches") in (None, [],) or "id" not in str(j.get("raw_catches"))


def test_load_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_journal_from("/nonexistent/path/resume.md", format_hint="md")


def test_career_ops_style_markdown_experience_titles_and_companies():
    """T-0021: **Title** / *Company* | location | dates must parse correctly."""
    data = load_journal_from(FIXTURES / "career_ops_style_cv.md", format_hint="md")
    assert data.get("name") == "Jane Smith"
    skills = data.get("skills") or []
    names = [s.get("name") if isinstance(s, dict) else s for s in skills]
    # no leading "- " on skill names
    assert all(not str(n).startswith("-") for n in names)
    assert any("Python" in str(n) for n in names)
    assert any("MLOps" in str(n) for n in names)

    exps = data.get("experiences") or []
    assert len(exps) >= 2
    titles = [e.get("title") for e in exps]
    companies = [e.get("company") for e in exps]
    assert "AI Solutions Lead" in titles
    assert "ML Engineer" in titles
    assert "Tech Innovations Inc." in companies
    assert "Startup Ventures" in companies
    # first role current / dates
    lead = next(e for e in exps if e.get("title") == "AI Solutions Lead")
    assert lead.get("current") is True
    assert "2022" in str(lead.get("start_date", ""))
    assert lead.get("achievements") and len(lead["achievements"]) >= 1
    assert "40%" in lead["achievements"][0] or "40%" in lead.get("description", "")

    edus = data.get("education") or []
    assert len(edus) >= 2
    degrees = [e.get("degree") for e in edus]
    institutions = [e.get("institution") for e in edus]
    assert any(d and "Computer Science" in d for d in degrees)
    assert any(i and "Stanford" in i for i in institutions)


def test_sample_cv_staff_platform_role_parsed():
    data = load_journal_from(FIXTURES / "sample_cv.md", format_hint="md")
    exps = data.get("experiences") or []
    assert any(e.get("title") == "Staff Platform Engineer" for e in exps)
    assert any(e.get("company") == "Acme Cloud" for e in exps)


def test_skills_dedupe_and_comma_split():
    from gomjobbar.importers import _parse_skills_section

    skills = _parse_skills_section(
        ["- Python, PyTorch, TensorFlow", "- Python", "• Kubernetes"]
    )
    names = [s["name"] for s in skills]
    assert names.count("Python") == 1
    assert "PyTorch" in names
    assert "Kubernetes" in names
