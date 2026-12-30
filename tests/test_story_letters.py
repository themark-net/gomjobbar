"""Story-shaped cover letters, through tailor and review.

How this fails:
- Offline tailor pastes a journal achievement into cover_letter.md.
- A role with no outcome still produces a made-up result.
- A journal or private story is quoted in the letter, the resume, the fact sheet, or a model call.
- A matching project that contains a restricted term crashes tailor instead of exiting 1.
- Review stays silent on a fact-list letter, or warns on a year, a date, or a phone number.
- Review turns a grounded story letter into FAIL.

Recovery: tell at most two stories that already have a situation, an action,
and an outcome. Otherwise name the missing part and ask. Leave metrics on the
resume. Nothing is submitted.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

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
    assert letter.index(SITUATION) < letter.index(ACTION) < letter.index(OUTCOME)
    assert letter.index(PROJECT_SITUATION) < letter.index(PROJECT_ACTION) < letter.index(PROJECT_OUTCOME)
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
    project_lines = [line for line in text.splitlines() if "Lab handoff notes" in line]
    assert project_lines, text
    project_line = project_lines[0]
    assert PROJECT_SITUATION in project_line
    assert PROJECT_ACTION in project_line
    assert PROJECT_OUTCOME in project_line
    assert "A short note." in project_line
    assert "note.." not in project_line
    assert ".." not in project_line


SALARY = "Paid $250,000 salary for the release queue platform."
OPEN_MILL = "Open Mill"
PLAIN_DESK = "Plain Desk"
SHADOW_SHOP = "Shadow Shop"
QUIET_ANNEX = "Quiet Annex"
OPEN_NOTES = "Open Notes"
PLAIN_NOTES = "Plain Notes"
SHADOW_NOTES = "Shadow Notes"
QUIET_NOTES = "Quiet Notes"
BOOL_SHOP = "Bool Shop"
ZERO_SHOP = "Zero Shop"
VISIBLE = (OPEN_MILL, PLAIN_DESK, OPEN_NOTES, PLAIN_NOTES)
HIDDEN = (SHADOW_SHOP, QUIET_ANNEX, SHADOW_NOTES, QUIET_NOTES, BOOL_SHOP, ZERO_SHOP)
CANARY_JOB = {
    "title": "Platform Engineer",
    "company": "FakeCorp",
    "description": "Keep the release queue moving for the platform team.",
    "requirements": "Python, Linux, Prometheus, Kubernetes, Terraform",
}
_NUMBERS = _SHAPE_WARNINGS[3]
_SKILLS = _SHAPE_WARNINGS[2]
_OPENER = _SHAPE_WARNINGS[1]
_OUTCOME = _SHAPE_WARNINGS[4]


def _story(company: str, **extra: object) -> dict:
    row = _experience(
        company=company,
        description=f"{company} used Python on the release queue platform.",
        situation=f"The release queue at {company} had stalled.",
        action=f"I rewrote the handoff at {company}.",
        outcome=f"{company} cleared the queue.",
        achievements=[f"Kept the {company} release queue moving."],
    )
    row.update(extra)
    return row


def _project(name: str, **extra: object) -> dict:
    row: dict[str, object] = {
        "name": name,
        "summary": f"{name} used Prometheus on the release queue platform.",
        "situation": f"Notes for the release queue at {name} were scattered.",
        "action": f"I put the {name} handoff in one place.",
        "outcome": f"{name} finished the next handoff.",
    }
    row.update(extra)
    return row


def _canary_journal() -> dict:
    plain = _story(
        PLAIN_DESK,
        description=f"{PLAIN_DESK} used Linux on the release queue platform.",
    )
    plain.pop("visibility", None)
    return {
        "name": "Alex Example",
        "experiences": [
            _story(
                SHADOW_SHOP,
                visibility="private",
                description=f"{SHADOW_SHOP} used Terraform on the release queue platform.",
            ),
            _story(QUIET_ANNEX, visibility="journal"),
            _story(
                OPEN_MILL,
                visibility="public",
                description=f"{OPEN_MILL} used Python on the release queue platform.",
                achievements=["Kept one public handoff note."],
            ),
            plain,
        ],
        "projects": [
            _project(SHADOW_NOTES, visibility="private"),
            _project(QUIET_NOTES, visibility="journal"),
            _project(OPEN_NOTES, visibility="public"),
            _project(
                PLAIN_NOTES,
                summary=f"{PLAIN_NOTES} used Kubernetes on the release queue platform.",
            ),
        ],
    }


def _hide(text: str) -> None:
    for phrase in HIDDEN:
        assert phrase not in text, phrase


def _show(text: str) -> None:
    for phrase in VISIBLE:
        assert phrase in text, phrase


def _files(directory) -> str:
    return "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(directory.rglob("*")) if path.is_file()
    )


def _tripwire(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []

    def lm(self: GomJobbar) -> object:
        return object()

    def dspy_call(self: GomJobbar, label: str, fn: object, *input_texts: str, inputs: list[str] | None = None) -> None:
        del self, fn, input_texts, inputs
        calls.append(label)
        raise AssertionError("model called")

    monkeypatch.setattr(GomJobbar, "_llm_backend_ready", lambda self: True)
    monkeypatch.setattr(GomJobbar, "lm", property(lm))
    monkeypatch.setattr(GomJobbar, "_dspy_call", dspy_call)
    return calls


def _restricted_journal(kind: str, visibility: str) -> dict:
    clean = _experience(company="Keep Co", description="Kept the release queue moving.")
    if kind == "experience":
        hidden = _story("Pay Co", visibility=visibility, description=SALARY, achievements=[SALARY])
        return {"name": "Alex Example", "experiences": [hidden, clean], "projects": []}
    project = _project("Pay Notes", visibility=visibility, summary=SALARY)
    return {"name": "Alex Example", "experiences": [clean], "projects": [project]}


@pytest.mark.parametrize(
    ("kind", "visibility"),
    [
        ("experience", "public"),
        ("experience", "private"),
        ("experience", "journal"),
        ("project", "public"),
        ("project", "private"),
        ("project", "journal"),
    ],
)
def test_restricted_matching_record_exits_before_the_model(
    kind: str,
    visibility: str,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _offline(monkeypatch)
    calls = _tripwire(monkeypatch)
    journal = _restricted_journal(kind, visibility)
    from gomjobbar.draft_sources import draft_context

    ctx = draft_context(journal, JOB)
    assert ctx["restricted_source"] == "model_input"
    if visibility in {"private", "journal"}:
        assert "250,000" not in ctx["text"]
        companies = [str(exp.get("company") or "") for exp in ctx["roles"]]
        assert "Pay Co" not in companies
    else:
        assert "250,000" in ctx["text"]
    GomJobbar().update_journal(USER, journal)
    out = tmp_path / "blocked"
    code = main_cli(
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out), "--skip-preflight"]
    )
    printed = capsys.readouterr().out
    assert code == 1, printed
    assert "FAIL: model_input contains a restricted term" in printed
    assert "No model was called" in printed
    assert "Traceback" not in printed
    assert calls == []
    assert not out.exists()
    if kind == "project" and visibility == "private":
        prepared = tmp_path / "prepared"
        prepare_code = main_cli(
            ["prepare", USER, "--job", json.dumps(JOB), "--artifacts-dir", str(prepared)]
        )
        prepare_out = capsys.readouterr().out
        assert prepare_code == 1, prepare_out
        assert "FAIL: model_input contains a restricted term" in prepare_out
        assert "No model was called" in prepare_out
        assert calls == []
        assert not any(prepared.rglob("*"))


def test_visibility_case_and_non_strings_follow_the_draft_rule(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _offline(monkeypatch)
    public_role = _story(OPEN_MILL, visibility=" Public ")
    private_role = _story(SHADOW_SHOP, visibility="PRIVATE")
    bool_role = _story(BOOL_SHOP, visibility=False)
    zero_role = _story(ZERO_SHOP, visibility=0)
    public_project = _project(OPEN_NOTES, visibility=" Public ")
    private_project = _project(SHADOW_NOTES, visibility="PRIVATE")
    journal = {
        "name": "Alex Example",
        "experiences": [private_role, bool_role, zero_role, public_role],
        "projects": [private_project, public_project],
    }
    from gomjobbar.draft_sources import draft_context

    ctx = draft_context(journal, JOB)
    assert OPEN_MILL in ctx["text"]
    assert OPEN_NOTES in ctx["text"]
    _hide(ctx["text"])
    companies = [str(exp.get("company") or "") for exp in ctx["roles"]]
    assert OPEN_MILL in companies
    assert SHADOW_SHOP not in companies
    assert BOOL_SHOP not in companies
    assert ZERO_SHOP not in companies
    _resume, letter = _tailor(journal, tmp_path)
    assert OPEN_MILL in letter
    assert "The release queue at Open Mill had stalled." in letter
    _hide(letter)
    _hide(_resume)


def test_private_records_stay_out_of_drafts_and_the_journal_keeps_them(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    journal = _canary_journal()
    GomJobbar().update_journal(USER, journal)
    code = main_cli(["journal", USER, "--get"])
    got = capsys.readouterr().out
    assert code == 0, got
    for phrase in HIDDEN:
        if phrase in {BOOL_SHOP, ZERO_SHOP}:
            continue
        assert phrase in got

    out = tmp_path / "tailor"
    tailor = main_cli(
        ["tailor", USER, "--job", json.dumps(CANARY_JOB), "--output", str(out), "--skip-preflight"]
    )
    tailor_out = capsys.readouterr().out
    assert tailor == 0, tailor_out
    resume = (out / "tailored_resume.md").read_text(encoding="utf-8")
    letter = (out / "cover_letter.md").read_text(encoding="utf-8")
    sheet = (out / "fact_sheet.md").read_text(encoding="utf-8")
    audit = (out / "ats_audit.md").read_text(encoding="utf-8")
    package = json.loads((out / "synthesis.json").read_text(encoding="utf-8"))
    assert "offline stub" in resume.lower()
    assert "## Projects" in resume
    _show(resume)
    _hide(resume)
    assert OPEN_MILL in letter and PLAIN_DESK in letter
    _hide(letter)
    _show(sheet)
    _hide(sheet)
    _show(audit)
    _hide(audit)
    blob = _files(out)
    _show(blob)
    _hide(blob)
    roles = package["assessment"]["matched_roles"]
    assert any(OPEN_MILL in role for role in roles)
    assert any(PLAIN_DESK in role for role in roles)
    assert not any(SHADOW_SHOP in role or QUIET_ANNEX in role for role in roles)
    assert any(OPEN_MILL in role for role in package["draft_roles"])
    assert not any(SHADOW_SHOP in role for role in package["draft_roles"])

    prepared = tmp_path / "prepared"
    prepare = main_cli(
        ["prepare", USER, "--job", json.dumps(CANARY_JOB), "--artifacts-dir", str(prepared)]
    )
    prepare_out = capsys.readouterr().out
    assert prepare == 0, prepare_out
    prepared_blob = _files(prepared)
    _show(prepared_blob)
    _hide(prepared_blob)

    sheet_dir = tmp_path / "sheet"
    sheet_code = main_cli(
        ["fact-sheet", USER, "--job", json.dumps(CANARY_JOB), "--output", str(sheet_dir)]
    )
    assert sheet_code == 0, capsys.readouterr().out
    _show(_files(sheet_dir))
    _hide(_files(sheet_dir))

    audit_dir = tmp_path / "audit"
    audit_code = main_cli(
        ["ats-audit", USER, "--job", json.dumps(CANARY_JOB), "--output", str(audit_dir)]
    )
    assert audit_code == 0, capsys.readouterr().out
    audit_blob = _files(audit_dir)
    _show(audit_blob)
    _hide(audit_blob)
    assert "terraform" in audit_blob.lower()

    score = main_cli(["score", USER, "--job", json.dumps(CANARY_JOB)])
    score_out = capsys.readouterr().out
    assert score == 0, score_out
    assert OPEN_MILL in score_out and PLAIN_DESK in score_out
    _hide(score_out)

    review = main_cli(
        [
            "review",
            USER,
            "--artifacts",
            str(out),
            "--job",
            json.dumps(CANARY_JOB),
            "--heuristic",
        ]
    )
    review_out = capsys.readouterr().out
    assert review == 0, review_out
    _hide(review_out)
    _hide(_files(out))
    assert OPEN_MILL in _files(out)

    asks = main_cli(["asks", "identify", USER, "--job", json.dumps(CANARY_JOB)])
    asks_out = capsys.readouterr().out
    assert asks == 0, asks_out
    _hide(asks_out)

    pack_code = main_cli(
        [
            "packs",
            "assemble",
            USER,
            "--job",
            json.dumps(CANARY_JOB),
            "--platform",
            "generic",
            "--module",
            "core_contact",
        ]
    )
    assert pack_code == 0, capsys.readouterr().out
    pack_dir = tmp_path / "pack"
    write_code = main_cli(
        [
            "packs",
            "write",
            USER,
            "--output",
            str(pack_dir),
            "--job",
            json.dumps(CANARY_JOB),
            "--continue-warn",
        ]
    )
    write_out = capsys.readouterr().out
    assert write_code == 0, write_out
    pack_blob = _files(pack_dir)
    assert OPEN_MILL in pack_blob and PLAIN_DESK in pack_blob
    _hide(pack_blob)

    again = main_cli(["journal", USER, "--get"])
    kept = capsys.readouterr().out
    assert again == 0, kept
    assert SHADOW_SHOP in kept and QUIET_ANNEX in kept
    assert SHADOW_NOTES in kept and QUIET_NOTES in kept


def test_model_calls_see_public_records_and_not_hidden_ones(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    calls: list[tuple[str, str]] = []

    def lm(self: GomJobbar) -> object:
        return object()

    def dspy_call(
        self: GomJobbar,
        label: str,
        fn: object,
        *input_texts: str,
        inputs: list[str] | None = None,
    ) -> tuple[SimpleNamespace, list[str]]:
        del self, fn
        blobs = [str(item) for item in input_texts]
        if inputs:
            blobs.extend(str(item) for item in inputs)
        joined = "\n".join(blobs)
        calls.append((label, joined))
        pred = SimpleNamespace(
            overall_score=70,
            skills_match=70,
            experience_match=70,
            qualification_match=70,
            reasoning="Grounded in the Open Mill release queue.",
            recommendations=["Keep the public story."],
            missing_skills=[],
            strength_areas=["Python"],
            tailored_summary="Open Mill kept the release queue moving.",
            suggested_bullets=["Open Mill used Python on the release queue platform."],
            key_themes=["release queue"],
            gaps_and_mitigation=[],
            targeted_resume_md=joined,
            cover_letter_draft=joined,
            example_qa=[],
        )
        return pred, []

    monkeypatch.setattr(GomJobbar, "_llm_backend_ready", lambda self: True)
    monkeypatch.setattr(GomJobbar, "lm", property(lm))
    monkeypatch.setattr(GomJobbar, "_dspy_call", dspy_call)
    GomJobbar().update_journal(USER, _canary_journal())
    out = tmp_path / "model"
    code = main_cli(
        ["tailor", USER, "--job", json.dumps(CANARY_JOB), "--output", str(out), "--skip-preflight"]
    )
    printed = capsys.readouterr().out
    assert code == 0, printed
    labels = [label for label, _blob in calls]
    assert "assess_job_fit" in labels
    assert "synthesize_for_job" in labels
    assert "generate_targeted_materials" in labels
    for _label, blob in calls:
        assert OPEN_MILL in blob and PLAIN_DESK in blob
        assert OPEN_NOTES in blob and PLAIN_NOTES in blob
        _hide(blob)
    written = _files(out)
    assert OPEN_MILL in written and PLAIN_DESK in written
    _hide(written)

    class _Reviewer:
        def complete(self, prompt: str) -> str:
            calls.append(("review", prompt))
            return json.dumps(
                {
                    "edits": [
                        {
                            "file": "tailored_resume.md",
                            "old_string": "Kept one public handoff note.",
                            "new_string": "Kept one public handoff note for the team.",
                            "reason": "style",
                        }
                    ],
                    "suggestions": ["The public story is grounded."],
                }
            )

    monkeypatch.setattr("gomjobbar.review.build_local_reviewer_lm", lambda: _Reviewer())
    review = main_cli(
        ["review", USER, "--artifacts", str(out), "--job", json.dumps(CANARY_JOB)]
    )
    review_out = capsys.readouterr().out
    assert review == 0, review_out
    revised = out / "tailored_resume.revised.md"
    assert revised.is_file()
    revised_text = revised.read_text(encoding="utf-8")
    assert "for the team" in revised_text
    assert OPEN_MILL in revised_text
    _hide(revised_text)
    review_prompts = [blob for label, blob in calls if label == "review"]
    assert review_prompts
    assert OPEN_MILL in review_prompts[0]
    _hide(review_prompts[0])
    _hide(review_out)


def _review_letter(tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], letter: str) -> str:
    _offline(monkeypatch)
    GomJobbar().update_journal(USER, {"name": "Alex Example", "experiences": [_experience()]})
    art = tmp_path / "art"
    art.mkdir(exist_ok=True)
    (art / "tailored_resume.md").write_text(
        "# Alex Example\n\n## Experience\n- Kept the platform running.\n",
        encoding="utf-8",
    )
    (art / "cover_letter.md").write_text(letter, encoding="utf-8")
    code = main_cli(
        ["review", USER, "--artifacts", str(art), "--job", json.dumps(JOB), "--heuristic"]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    return out


def test_numbers_warning_ignores_years(tmp_path, monkeypatch, capsys) -> None:
    out = _review_letter(
        tmp_path,
        monkeypatch,
        capsys,
        "The queue cleared after the handoff. The years on the resume are 2018, 2019, and 2020.\n",
    )
    assert _NUMBERS not in out


def test_numbers_warning_ignores_dates(tmp_path, monkeypatch, capsys) -> None:
    out = _review_letter(
        tmp_path,
        monkeypatch,
        capsys,
        "The queue cleared after the handoff. Dates were 2021-03, 2022-11, and 2023-06.\n",
    )
    assert _NUMBERS not in out


def test_numbers_warning_ignores_a_phone_number(tmp_path, monkeypatch, capsys) -> None:
    out = _review_letter(
        tmp_path,
        monkeypatch,
        capsys,
        "The queue cleared after the handoff. Call 555-010-0199.\n",
    )
    assert _NUMBERS not in out


def test_skill_warning_ignores_common_words_and_prose(tmp_path, monkeypatch, capsys) -> None:
    listed = _review_letter(
        tmp_path,
        monkeypatch,
        capsys,
        "The queue cleared after the handoff. I used security, monitoring, networking, chef, and react.\n",
    )
    assert _SKILLS not in listed
    prose = tmp_path / "prose"
    prose.mkdir()
    (prose / "tailored_resume.md").write_text("# Alex Example\n\nKept the platform running.\n", encoding="utf-8")
    (prose / "cover_letter.md").write_text(
        "The queue cleared after the handoff. I used Kubernetes Terraform Python and Linux there.\n",
        encoding="utf-8",
    )
    code = main_cli(
        ["review", USER, "--artifacts", str(prose), "--job", json.dumps(JOB), "--heuristic"]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    assert _SKILLS not in out


def test_stock_opener_warning_looks_at_the_opening_only(tmp_path, monkeypatch, capsys) -> None:
    out = _review_letter(
        tmp_path,
        monkeypatch,
        capsys,
        "The queue cleared after the handoff.\n\nI am writing to apply for the Platform Engineer role.\n",
    )
    assert _OPENER not in out
    from gomjobbar.review import review_artifacts

    art = tmp_path / "art"
    for letter, expected in (
        ("# Cover letter\n\nHello,\n\nI am writing to apply for the role.\n\nThe queue cleared.", True),
        ("Dear Hiring Manager,\nI am writing to apply for the role. The queue cleared.", True),
        ("Hello,\n\nThe queue cleared.\n\nI am writing to apply for the role.", False),
    ):
        (art / "cover_letter.md").write_text(letter, encoding="utf-8")
        report = review_artifacts(art, job=JOB, journal={"name": "Alex Example"}, heuristic=True)
        assert (_OPENER in "\n".join(report["suggestions"])) is expected, letter


def test_outcome_warning_accepts_a_result_phrase(tmp_path, monkeypatch, capsys) -> None:
    out = _review_letter(
        tmp_path,
        monkeypatch,
        capsys,
        "The release queue cleared within a week.\n",
    )
    assert _OUTCOME not in out
    routine = _review_letter(
        tmp_path,
        monkeypatch,
        capsys,
        "The release handoff became routine.\n",
    )
    assert _OUTCOME not in routine


def test_stock_opener_warning_is_the_first_sentence_only(tmp_path, monkeypatch, capsys) -> None:
    later = _review_letter(
        tmp_path,
        monkeypatch,
        capsys,
        "The queue cleared after the handoff. I am writing to apply for the role.\n",
    )
    assert _OPENER not in later
    opening = _review_letter(
        tmp_path,
        monkeypatch,
        capsys,
        "I am writing to apply for the role. The queue cleared after the handoff.\n",
    )
    assert _OPENER in opening


def test_journal_set_folds_visibility_and_rejects_unknown_values(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    kept = {
        "name": "Alex Example",
        "experiences": [_story("Keep Co", visibility="resume")],
    }
    code = main_cli(["journal", USER, "--set", json.dumps(kept), "--get"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert '"visibility": "resume"' in out

    folded = {
        "name": "Alex Example",
        "experiences": [_story(OPEN_MILL, visibility=" Public ")],
        "projects": [_project(OPEN_NOTES, visibility="PRIVATE")],
    }
    code = main_cli(["journal", USER, "--set", json.dumps(folded), "--get"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert '"visibility": "public"' in out
    assert '"visibility": "private"' in out
    assert " Public " not in out
    assert "PRIVATE" not in out

    secret = {"name": "Alex Example", "experiences": [_story("Secret Co", visibility="secret")]}
    code = main_cli(["journal", USER, "--set", json.dumps(secret)])
    out = capsys.readouterr().out
    assert code == 1, out
    assert "unknown visibility" in out
    assert "Nothing was written." in out
    code = main_cli(["journal", USER, "--get"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert OPEN_MILL in out
    assert "Secret Co" not in out

    bogus = {"experiences": [_story(BOOL_SHOP, visibility=False)]}
    code = main_cli(["journal", USER, "--merge", json.dumps(bogus)])
    out = capsys.readouterr().out
    assert code == 1, out
    assert "unknown visibility" in out
    assert "Nothing was written." in out
    code = main_cli(["journal", USER, "--get"])
    out = capsys.readouterr().out
    assert OPEN_MILL in out
    assert BOOL_SHOP not in out

    merged = {"experiences": [_story(PLAIN_DESK, visibility=" Resume ")]}
    code = main_cli(["journal", USER, "--merge", json.dumps(merged), "--get"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert '"visibility": "resume"' in out
    assert " Resume " not in out
    assert PLAIN_DESK in out

    spaced = {
        "schema": "gomjobbar.experience/v1",
        "name": "Alex Example",
        "experiences": [_story(OPEN_MILL, visibility=" Public ")],
    }
    checked = validate_experience_document(spaced)
    assert checked["ok"] is True, checked
    assert checked["document"]["experiences"][0]["visibility"] == "public"
    assert spaced["experiences"][0]["visibility"] == " Public "
    path = tmp_path / "spaced.json"
    path.write_text(json.dumps(spaced), encoding="utf-8")
    code = main_cli(["experience", "validate", str(path)])
    assert code == 0, capsys.readouterr().out

    bad = {
        "schema": "gomjobbar.experience/v1",
        "name": "Alex Example",
        "experiences": [_story(BOOL_SHOP, visibility=False)],
    }
    rejected = validate_experience_document(bad)
    assert rejected["ok"] is False
    assert any("unknown visibility" in err for err in rejected["errors"])
    bad_path = tmp_path / "bad.json"
    bad_path.write_text(json.dumps(bad), encoding="utf-8")
    code = main_cli(["experience", "validate", str(bad_path)])
    out = capsys.readouterr().out
    assert code == 1, out
    assert "unknown visibility" in out
