"""Visibility follow-ups through the CLI.

How this fails:
- Six stronger private roles push the one visible role out of the resume,
  matched_roles, and draft_roles.
- A private role that loses that cap is also skipped by the restricted scan.
- Review treats 37% or an employer that exists only on a private record as evidence.
- asks identify drafts an answer from a private experience.
- experience load stores " Public " instead of public.

Recovery: drop hidden roles before the cap, keep scanning them, and do not
count them as evidence or as an ask draft. Nothing is submitted.
"""

from __future__ import annotations

import json

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.intelligence import GomJobbar

USER = "fixture-user"
TOOLS = (
    "kubernetes",
    "terraform",
    "ansible",
    "postgres",
    "redis",
    "kafka",
    "grafana",
    "prometheus",
    "helm",
    "linux",
)
CROWD_JOB = {
    "title": "Platform Engineer",
    "company": "FakeCorp",
    "description": (
        "Build a platform with " + " ".join(TOOLS) + ". Keep the release queue moving."
    ),
}
VISIBLE = "Open Mill"
HIDDEN_NOTE = "Hidden Annex drafted this private queue note."
SALARY = "Paid $250,000 salary for the release queue platform."


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")


def _role(company: str, *, tools: tuple[str, ...] = (), visibility: str | None = None, description: str = "") -> dict:
    if not description:
        tool_text = " ".join(tools)
        description = f"{company} ran {tool_text} for the release queue platform.".replace("  ", " ")
    row = {
        "title": "Platform Engineer",
        "company": company,
        "start_date": "2020-01",
        "description": description,
        "achievements": [f"Kept the {company} release queue moving."],
    }
    if visibility is not None:
        row["visibility"] = visibility
    return row


def test_visible_role_survives_stronger_hidden_roles(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    hidden = [_role(f"Hidden Shop {index}", tools=TOOLS, visibility="private") for index in range(1, 7)]
    visible = _role(VISIBLE, description=f"{VISIBLE} kept the release queue platform moving.")
    GomJobbar().update_journal(USER, {"name": "Alex Example", "experiences": [*hidden, visible]})
    out = tmp_path / "crowd"
    code = main_cli(
        ["tailor", USER, "--job", json.dumps(CROWD_JOB), "--output", str(out), "--skip-preflight"]
    )
    printed = capsys.readouterr().out
    assert code == 0, printed
    resume = (out / "tailored_resume.md").read_text(encoding="utf-8")
    package = json.loads((out / "synthesis.json").read_text(encoding="utf-8"))
    assert VISIBLE in resume
    assert any(VISIBLE in role for role in package["draft_roles"])
    assert any(VISIBLE in role for role in package["assessment"]["matched_roles"])
    for index in range(1, 7):
        assert f"Hidden Shop {index}" not in resume
        assert f"Hidden Shop {index}" not in json.dumps(package["draft_roles"])
        assert f"Hidden Shop {index}" not in json.dumps(package["assessment"]["matched_roles"])


def test_hidden_role_outside_the_cap_still_blocks_the_model(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    public = [_role(f"Open Desk {index}", tools=TOOLS) for index in range(1, 7)]
    private = _role("Pay Co", visibility="private", description=SALARY)
    GomJobbar().update_journal(USER, {"name": "Alex Example", "experiences": [*public, private]})
    out = tmp_path / "blocked"
    code = main_cli(
        ["tailor", USER, "--job", json.dumps(CROWD_JOB), "--output", str(out), "--skip-preflight"]
    )
    printed = capsys.readouterr().out
    assert code == 1, printed
    assert "FAIL: model_input contains a restricted term" in printed
    assert "No model was called" in printed
    assert not out.exists()


def test_review_does_not_treat_a_private_record_as_evidence(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    journal = {
        "name": "Alex Example",
        "experiences": [
            _role(VISIBLE, description=f"{VISIBLE} kept the release queue platform moving."),
            {
                "title": "Platform Engineer",
                "company": "Shadow Shop",
                "start_date": "2019-01",
                "description": "Raised throughput 37% on the hidden queue.",
                "visibility": "private",
            },
            {
                "title": "Quiet project",
                "company": "Quiet Annex",
                "description": "The annex cut wait time 41%.",
                "visibility": "journal",
            },
        ],
    }
    GomJobbar().update_journal(USER, journal)
    art = tmp_path / "review"
    art.mkdir()
    (art / "tailored_resume.md").write_text(
        f"# Alex Example\n\n## Experience\n{VISIBLE} kept the release queue platform moving.\n",
        encoding="utf-8",
    )
    (art / "cover_letter.md").write_text(
        "The queue cleared after the handoff.\n\n"
        "Raised throughput 37% at Shadow Shop and 41% at Quiet Annex. "
        "Notes from 1999 and 2014-07. Call 555-010-0199. Cut 12 steps.\n",
        encoding="utf-8",
    )
    code = main_cli(
        ["review", USER, "--artifacts", str(art), "--job", json.dumps(CROWD_JOB), "--heuristic"]
    )
    printed = capsys.readouterr().out
    assert code == 0, printed
    notes = (art / "review.md").read_text(encoding="utf-8")
    assert "Flagged 37% " in notes
    assert "Flagged 41% " in notes
    assert "Flagged Shadow Shop " in notes
    assert "Flagged Quiet Annex " in notes
    assert "Flagged 12 " in notes
    for token in ("1999", "2014", "07", "555", "010", "0199"):
        assert f"Flagged {token} " not in notes


def test_asks_do_not_draft_from_a_hidden_experience(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    GomJobbar().update_journal(
        USER,
        {
            "name": "Alex Example",
            "experiences": [
                {
                    "title": "Platform Engineer",
                    "company": "Shadow Shop",
                    "description": f"Tell me about a time behavioral. {HIDDEN_NOTE}",
                    "achievements": [HIDDEN_NOTE],
                    "visibility": "private",
                }
            ],
        },
    )
    job = {
        "title": "Platform Engineer",
        "company": "FakeCorp",
        "description": "Tell us about a time you kept a release queue moving.",
    }
    code = main_cli(["asks", "identify", USER, "--job", json.dumps(job)])
    out = capsys.readouterr().out
    assert code == 0, out
    assert HIDDEN_NOTE not in out
    assert "Shadow Shop" not in out
    payload, _end = json.JSONDecoder().raw_decode(out[out.find("{") :])
    behavioral = [
        ask
        for ask in payload["asks"]
        if "time" in str(ask.get("prompt_text") or "").lower()
    ]
    assert behavioral
    assert all(not str(ask.get("draft_text") or "").strip() for ask in behavioral)
    assert all(ask.get("map_status") != "fact" for ask in behavioral)


def test_unset_visibility_still_writes_projects_and_story_facts(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    project_outcome = "The next person finished the release queue handoff."
    GomJobbar().update_journal(
        USER,
        {
            "name": "Alex Example",
            "experiences": [
                _role(VISIBLE, description=f"{VISIBLE} kept the release queue platform moving."),
            ],
            "projects": [
                {
                    "name": "Lab handoff notes",
                    "summary": "A note about the release queue platform.",
                    "situation": "Notes for the release queue lived in three places.",
                    "action": "I put the release queue handoff steps in one lab note.",
                    "outcome": project_outcome,
                }
            ],
        },
    )
    out = tmp_path / "plain"
    code = main_cli(
        ["tailor", USER, "--job", json.dumps(CROWD_JOB), "--output", str(out), "--skip-preflight"]
    )
    printed = capsys.readouterr().out
    assert code == 0, printed
    resume = (out / "tailored_resume.md").read_text(encoding="utf-8")
    sheet = (out / "fact_sheet.md").read_text(encoding="utf-8")
    assert "## Projects" in resume
    assert "Lab handoff notes" in resume
    assert "A note about the release queue platform." in sheet
    assert project_outcome in sheet
    journal = GomJobbar().get_journal(USER)
    assert journal is not None
    assert "visibility" not in json.dumps(
        {"experiences": journal["experiences"], "projects": journal["projects"]}
    )


def test_experience_load_folds_visibility(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    document = {
        "schema": "gomjobbar.experience/v1",
        "user_key": USER,
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Open Mill",
                "start_date": "2020-01",
                "description": "Kept the release queue moving.",
                "visibility": " Public ",
            }
        ],
        "projects": [
            {
                "name": "Lab notes",
                "summary": "A note about the release queue.",
                "visibility": "PRIVATE",
            }
        ],
        "skills": [{"name": "Python", "visibility": " Resume "}],
        "contexts": [{"name": "Lab bench", "visibility": " Journal "}],
    }
    path = tmp_path / "folded.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    code = main_cli(["experience", "load", USER, str(path)])
    loaded = capsys.readouterr().out
    assert code == 0, loaded
    code = main_cli(["journal", USER, "--get"])
    stored = capsys.readouterr().out
    assert code == 0, stored
    journal = json.loads(stored)
    assert journal["experiences"][0]["visibility"] == "public"
    assert journal["projects"][0]["visibility"] == "private"
    assert journal["skills"][0]["visibility"] == "resume"
    assert journal["contexts"][0]["visibility"] == "journal"
    assert " Public " not in stored
    assert "PRIVATE" not in stored
    assert " Resume " not in stored
    assert " Journal " not in stored
