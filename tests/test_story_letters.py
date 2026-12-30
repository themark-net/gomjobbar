"""Story-shaped cover letters, through tailor and review.

How this fails:
- Offline tailor pastes a journal achievement into cover_letter.md.
- A role with no outcome still produces a made-up result.
- A journal or private story is quoted in the letter.
- Review stays silent on a fact-list letter, or turns a grounded story letter into FAIL.

Recovery: tell at most two stories that already have a situation, an action,
and an outcome. Otherwise name the missing part and ask. Leave metrics on the
resume. Nothing is submitted.
"""

from __future__ import annotations

import json

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.experience_schema import validate_experience_document
from gomjobbar.intelligence import GomJobbar

USER = "fixture-user"
JOB = {
    "title": "Platform Engineer",
    "company": "FakeCorp",
    "description": (
        "Keep the release queue moving for the platform team. "
        "The posting is about a stuck release queue and a handoff."
    ),
}
SITUATION = "The release queue for the platform team had stalled."
ACTION = "I rewrote the handoff so the next release left the queue the same day."
OUTCOME = "The queue was clear after 17 days."
BULLET = "Cut deploy time 40% by rewriting the pipeline for 12 services."
DESCRIPTION = "Kept the platform running for the team."
PROJECT_SITUATION = "Notes for the release queue lived in three different places."
PROJECT_ACTION = "I put the handoff steps in one lab note the platform team could follow."
PROJECT_OUTCOME = "The next person finished the handoff without asking around."
PRIVATE_SITUATION = "The hidden release queue at Shadow Shop had stalled."
JOURNAL_ONLY = "Quiet Annex kept a private release queue no letter should quote."

_SHAPE_WARNINGS = (
    "Warning: cover_letter.md copies resume or journal bullets.",
    "Warning: cover_letter.md opens with a stock application line.",
    "Warning: cover_letter.md reads as a list of skills or tools.",
    "Warning: cover_letter.md uses several numbers; metrics belong on the CV.",
    "Warning: cover_letter.md does not say what changed.",
)


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")


def _experience(**extra: object) -> dict:
    row = {
        "title": "Platform Engineer",
        "company": "FakeCorp",
        "start_date": "2022-01",
        "current": True,
        "description": DESCRIPTION,
        "achievements": [BULLET],
        "skills": ["Python"],
        "situation": SITUATION,
        "action": ACTION,
        "outcome": OUTCOME,
        "visibility": "resume",
    }
    row.update(extra)
    return row


def _tailor(journal: dict, tmp_path) -> tuple[str, str]:
    GomJobbar().update_journal(USER, journal)
    out = tmp_path / "letter"
    code = main_cli(
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out), "--skip-preflight"]
    )
    assert code == 0, out
    resume = (out / "tailored_resume.md").read_text(encoding="utf-8")
    letter = (out / "cover_letter.md").read_text(encoding="utf-8")
    return resume, letter


def test_offline_tailor_tells_a_story_and_leaves_the_bullet_on_the_resume(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _offline(monkeypatch)
    experience = _experience()
    project = {
        "name": "Lab handoff notes",
        "summary": "A short note.",
        "situation": PROJECT_SITUATION,
        "action": PROJECT_ACTION,
        "outcome": PROJECT_OUTCOME,
        "visibility": "public",
    }
    document = {
        "schema": "gomjobbar.experience/v1",
        "name": "Alex Example",
        "experiences": [experience],
        "projects": [project],
    }
    checked = validate_experience_document(document)
    assert checked["ok"] is True, checked
    restored = checked["document"]["experiences"][0]
    assert restored["situation"] == SITUATION
    assert restored["action"] == ACTION
    assert restored["outcome"] == OUTCOME
    assert restored["visibility"] == "resume"
    assert checked["document"]["projects"][0]["outcome"] == PROJECT_OUTCOME
    secret = {
        "schema": "gomjobbar.experience/v1",
        "experiences": [_experience(visibility="secret")],
    }
    rejected = validate_experience_document(secret)
    assert rejected["ok"] is False
    assert any("unknown visibility" in err for err in rejected["errors"])

    resume, letter = _tailor({"name": "Alex Example", "experiences": [experience], "projects": [project]}, tmp_path)
    assert BULLET in resume
    assert BULLET not in letter
    assert "40%" not in letter
    assert DESCRIPTION not in letter
    assert SITUATION in letter
    assert ACTION in letter
    assert OUTCOME in letter
    assert PROJECT_SITUATION in letter
    assert PROJECT_OUTCOME in letter
    assert "The result was:" in letter
    assert "I am writing to apply" not in letter
    assert "I am writing about" not in letter
    assert "offline stub" in letter.lower()
    assert "no LLM" in letter
    assert "Nothing in this file was submitted." in letter

    from gomjobbar.review import review_artifacts

    art = tmp_path / "letter"
    report = review_artifacts(art, job=JOB, journal=document, heuristic=True)
    assert report["status"] == "PASS"
    assert report["submitted"] is False
    notes = "\n".join(report["suggestions"])
    for warning in _SHAPE_WARNINGS:
        assert warning not in notes
    flagged = {str(edit.get("old_string") or "") for edit in report["edits"]}
    assert "17" not in flagged
    assert "FakeCorp" not in flagged


def test_missing_outcome_is_asked_and_not_invented(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _offline(monkeypatch)
    experience = _experience(outcome="")
    _resume, letter = _tailor({"name": "Alex Example", "experiences": [experience]}, tmp_path)
    assert SITUATION not in letter
    assert ACTION not in letter
    assert BULLET not in letter
    assert "40%" not in letter
    assert "17 days" not in letter
    assert "latency" not in letter.lower()
    assert "Platform Engineer at FakeCorp has a situation and an action, and no outcome." in letter
    assert "What was the result of Platform Engineer at FakeCorp?" in letter
    assert "No outcome was invented." in letter
    assert "I am writing to apply" not in letter
    assert "I am writing about" not in letter
    assert "offline stub" in letter.lower()


def test_journal_and_private_stories_do_not_appear(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _offline(monkeypatch)
    public = _experience(visibility="")
    private = _experience(
        title="Platform Engineer",
        company="Shadow Shop",
        visibility="private",
        situation=PRIVATE_SITUATION,
        action="I hid the handoff notes for the release queue.",
        outcome="Nobody outside Shadow Shop heard about the queue.",
        description="Private notes.",
        achievements=["Do not quote this private bullet about the release queue."],
    )
    journal_only = {
        "name": "Quiet Annex notes",
        "summary": JOURNAL_ONLY,
        "situation": JOURNAL_ONLY,
        "action": "I kept the release queue notes off the resume.",
        "outcome": "The private queue stayed in the journal.",
        "visibility": "journal",
    }
    _resume, letter = _tailor(
        {
            "name": "Alex Example",
            "experiences": [private, public],
            "projects": [journal_only],
        },
        tmp_path,
    )
    assert OUTCOME in letter
    assert "Shadow Shop" not in letter
    assert "Quiet Annex" not in letter
    assert JOURNAL_ONLY not in letter
    assert "Do not quote this private bullet" not in letter


def test_review_warns_on_a_fact_list_and_still_flags_invented_facts(tmp_path, monkeypatch) -> None:
    _offline(monkeypatch)
    from gomjobbar.review import review_artifacts

    journal = {"name": "Alex Example", "experiences": [_experience(outcome="", situation="", action="")]}
    art = tmp_path / "facts"
    art.mkdir()
    (art / "tailored_resume.md").write_text(
        "# Alex Example\n\n## Experience\n- Kept the platform running.\n",
        encoding="utf-8",
    )
    (art / "cover_letter.md").write_text(
        "I am writing to apply for the Platform Engineer role at Invented Robotics.\n\n"
        "I bring Kubernetes, Terraform, Python, Linux, Prometheus, and Go.\n\n"
        f"- {BULLET}\n"
        "- Ran 3 clusters and 8 environments and called it a 99% win.\n",
        encoding="utf-8",
    )
    report = review_artifacts(art, job=JOB, journal=journal, heuristic=True)
    assert report["status"] == "PASS"
    assert report["submitted"] is False
    notes = "\n".join(report["suggestions"])
    for warning in _SHAPE_WARNINGS:
        assert warning in notes
    flagged = {str(edit.get("old_string") or "") for edit in report["edits"]}
    assert "Invented Robotics" in flagged
    assert "99%" in flagged
    assert all(edit.get("new_string") is None for edit in report["edits"])
    assert not (art / "cover_letter.revised.md").exists()


def test_complete_story_is_not_followed_by_gap_questions_for_plain_roles(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _offline(monkeypatch)
    plain = {
        "title": "Systems Engineer",
        "company": "OtherCo",
        "start_date": "2018-01",
        "description": "Ran the platform release queue.",
        "achievements": ["Maintained the handoff for the release queue."],
    }
    _resume, letter = _tailor(
        {"name": "Alex Example", "experiences": [_experience(), plain]}, tmp_path
    )
    assert OUTCOME in letter
    assert "Missing story parts" not in letter
    assert "Questions for you" not in letter
    assert "Maintained the handoff" not in letter


def test_model_context_drops_private_roles_and_carries_project_stories() -> None:
    from gomjobbar.draft_sources import draft_context

    private = _experience(
        company="Shadow Shop",
        visibility="private",
        situation=PRIVATE_SITUATION,
        outcome="Nobody outside Shadow Shop heard about the queue.",
    )
    project = {
        "name": "Lab handoff notes",
        "summary": "A short note.",
        "situation": PROJECT_SITUATION,
        "action": PROJECT_ACTION,
        "outcome": PROJECT_OUTCOME,
        "visibility": "public",
    }
    hidden_project = dict(project, name="Quiet Annex notes", visibility="journal", situation=JOURNAL_ONLY)
    text = draft_context(
        {"experiences": [private, _experience()], "projects": [project, hidden_project]}, JOB
    )["text"]
    assert SITUATION in text
    assert PROJECT_OUTCOME in text
    assert "Shadow Shop" not in text
    assert PRIVATE_SITUATION not in text
    assert "Quiet Annex" not in text
    assert JOURNAL_ONLY not in text
    assert "questions.." not in text and "note.." not in text
