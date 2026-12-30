"""Heuristic review must not rewrite drafts. LLM revisions stay verified.

Imports of gomjobbar stay inside each test.
"""

from __future__ import annotations

import json
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "review"
JOURNAL = {
    "name": "Ada Example",
    "experiences": [
        {
            "title": "Platform Engineer",
            "company": "Example Org",
            "description": "Operated the platform services.",
        }
    ],
}
JOB = {
    "title": "Platform Engineer",
    "company": "Example Org",
    "description": "Required: Linux services.",
}


def _drafts(directory: Path) -> tuple[str, str]:
    resume = (FIXTURES / "resume_metric_year.md").read_text(encoding="utf-8")
    letter = (FIXTURES / "letter_year.md").read_text(encoding="utf-8")
    (directory / "tailored_resume.md").write_text(resume, encoding="utf-8")
    (directory / "cover_letter.md").write_text(letter, encoding="utf-8")
    return resume, letter


def test_heuristic_review_leaves_metric_and_year_byte_identical(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.review import review_artifacts

    art = tmp_path / "art"
    art.mkdir()
    resume, letter = _drafts(art)
    report = review_artifacts(art, job=JOB, journal=JOURNAL)
    assert (art / "tailored_resume.md").read_bytes() == resume.encode("utf-8")
    assert (art / "cover_letter.md").read_bytes() == letter.encode("utf-8")
    assert not (art / "tailored_resume.revised.md").exists()
    assert not (art / "cover_letter.revised.md").exists()
    assert "a measured gain" not in (art / "tailored_resume.md").read_text(encoding="utf-8")
    assert "12+ services" in resume
    assert "2019" in resume and "2019" in letter
    flags = [edit for edit in report["edits"] if edit.get("applied") is False]
    assert flags
    assert all(edit.get("new_string") is None for edit in flags)
    blob = json.dumps(flags)
    assert "12" in blob
    # A bare year is not an unsupported metric. 12+ still is.
    assert "2019" not in blob
    revision = report["revision"]
    assert revision["applied"] is False
    assert revision["verified"] is False
    assert revision["edits_applied"] == 0


def test_llm_edit_that_changes_a_year_absent_from_the_journal_is_skipped() -> None:
    from gomjobbar.review import review_texts

    resume = (FIXTURES / "resume_metric_year.md").read_text(encoding="utf-8")
    letter = (FIXTURES / "letter_year.md").read_text(encoding="utf-8")

    class Scripted:
        def complete(self, prompt: str) -> str:
            return json.dumps(
                {
                    "edits": [
                        {
                            "file": "tailored_resume.md",
                            "old_string": "Led the migration in 2019.",
                            "new_string": "Led the migration in a measured gain.",
                            "reason": "grounding",
                        }
                    ],
                    "suggestions": ["Check the year."],
                }
            )

    report = review_texts(cv=resume, letter=letter, journal=JOURNAL, job=JOB, lm=Scripted())
    assert report["revised_cv"] == resume
    assert "a measured gain" not in report["revised_cv"]
    assert report["skipped"]
    assert any("2019" in item["reason"] for item in report["skipped"])
    assert report["revision"]["edits_applied"] == 0
    assert report["revision"]["verified"] is False


def test_edit_that_splits_off_a_journal_date_is_skipped() -> None:
    from gomjobbar.review import apply_edits

    cv = "# Ada Example\n\n## Experience\nJoined Jan 2019 and ran the platform.\n"
    letter = "Ada Example\n\nI kept the same dates.\n"
    journal = {"name": "Ada Example", "experiences": [{"description": "Joined Jan 2019"}]}
    updated, skipped, applied = apply_edits(
        {"tailored_resume.md": cv, "cover_letter.md": letter},
        [
            {
                "file": "tailored_resume.md",
                "old_string": "Jan ",
                "new_string": "the ",
                "reason": "style",
            }
        ],
        journal,
    )
    assert applied == []
    assert updated["tailored_resume.md"] == cv
    assert any("journal-grounded" in item["reason"] for item in skipped)


def test_applied_edit_is_verified_by_rereading_the_revised_file(tmp_path: Path, monkeypatch) -> None:
    from gomjobbar.review import review_artifacts

    art = tmp_path / "art"
    art.mkdir()
    resume, letter = _drafts(art)

    class Scripted:
        def complete(self, _prompt: str) -> str:
            return json.dumps(
                {
                    "edits": [
                        {
                            "file": "tailored_resume.md",
                            "old_string": "Operated the platform for 12+ services.",
                            "new_string": "Ran the platform for 12+ services.",
                            "reason": "style",
                        }
                    ],
                    "suggestions": ["Wording only."],
                }
            )

    report = review_artifacts(art, job=JOB, journal=JOURNAL, lm=Scripted())
    revised = art / "tailored_resume.revised.md"
    assert revised.is_file()
    disk = revised.read_text(encoding="utf-8")
    assert "Ran the platform for 12+ services." in disk
    assert "Operated the platform for 12+ services." not in disk
    assert (art / "tailored_resume.md").read_text(encoding="utf-8") == resume
    assert (art / "cover_letter.md").read_text(encoding="utf-8") == letter
    assert report["revision"]["files"]["tailored_resume.md"]["verified"] is True
    assert report["revision"]["verified"] is True
    assert report["submitted"] is False

    art2 = tmp_path / "bad"
    art2.mkdir()
    _drafts(art2)
    real_write = type(art2 / "x").write_text

    def write_corrupt(
        self: Path,
        data: str,
        encoding: str | None = None,
        errors: str | None = None,
        newline: str | None = None,
    ) -> int:
        if self.name.endswith(".revised.md"):
            data = "not the edit\n"
        return real_write(self, data, encoding=encoding, errors=errors, newline=newline)

    monkeypatch.setattr(Path, "write_text", write_corrupt)
    bad = review_artifacts(art2, job=JOB, journal=JOURNAL, lm=Scripted())
    assert bad["revision"]["files"]["tailored_resume.md"]["applied"] is True
    assert bad["revision"]["files"]["tailored_resume.md"]["verified"] is False
    assert bad["revision"]["verified"] is False
    assert not (art2 / "tailored_resume.revised.md").exists()


def test_pdf_render_uses_the_original_when_revision_is_not_verified(tmp_path: Path, caplog) -> None:
    import logging

    from gomjobbar.pdf_render import render_artifacts

    art = tmp_path / "art"
    art.mkdir()
    resume, letter = _drafts(art)
    (art / "tailored_resume.revised.md").write_text("STALE revised resume\n", encoding="utf-8")
    (art / "cover_letter.revised.md").write_text("STALE revised letter\n", encoding="utf-8")
    (art / "review.json").write_text(
        json.dumps({"revision": {"applied": False, "verified": False, "edits_applied": 0}}) + "\n",
        encoding="utf-8",
    )
    with caplog.at_level(logging.WARNING):
        report = render_artifacts(art, job=JOB, cv_pages=1, letter_pages=1)
    assert report["cv"]["source"] == "tailored_resume.md"
    assert report["letter"]["source"] == "cover_letter.md"
    assert "tailored_resume.revised.md" in caplog.text
    assert resume == (art / "tailored_resume.md").read_text(encoding="utf-8")
    assert letter == (art / "cover_letter.md").read_text(encoding="utf-8")


def test_pdf_render_uses_a_verified_revision_for_that_file(tmp_path: Path, caplog) -> None:
    import logging

    from gomjobbar.pdf_render import render_artifacts

    art = tmp_path / "art"
    art.mkdir()
    resume, letter = _drafts(art)
    revised = resume + "\nRan Linux services.\n"
    (art / "tailored_resume.revised.md").write_text(revised, encoding="utf-8")
    (art / "cover_letter.revised.md").write_text("STALE revised letter\n", encoding="utf-8")
    (art / "review.json").write_text(
        json.dumps(
            {
                "revision": {
                    "applied": True,
                    "verified": True,
                    "edits_applied": 1,
                    "files": {
                        "tailored_resume.md": {"applied": True, "verified": True},
                        "cover_letter.md": {"applied": False, "verified": False},
                    },
                }
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with caplog.at_level(logging.WARNING):
        report = render_artifacts(art, job=JOB, cv_pages=1, letter_pages=1)
    assert report["cv"]["source"] == "tailored_resume.revised.md"
    assert report["letter"]["source"] == "cover_letter.md"
    assert "cover_letter.revised.md" in caplog.text
