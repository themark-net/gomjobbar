"""rc-6: model review must not FAIL a clean journal when the posting names pay or a level.

How this fails:
- review._complete scans the whole prompt, including json.dumps(job), so a
  posting that states $160,000 to $200,000 per year or a level requirement
  returns FAIL with no model call and a recovery line that blames the journal.
- A dirty journal with the same posting is allowed through to the model.

Recovery: edit the journal role, skill, or saved answer, then run the command
again. Nothing is submitted.
"""

from __future__ import annotations

import json

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.intelligence import GomJobbar
from gomjobbar.review import _complete, _model_scan_texts, review_texts

USER = "fixture-user"
CV = "# Alex\n\n## Experience\n- Ran kubernetes clusters with terraform for 40 services.\n"
LETTER = "I want the platform role at Northwind.\n"
CLEAN_JOURNAL = {
    "name": "Alex Example",
    "experiences": [
        {
            "title": "Platform Engineer",
            "company": "Harbor Labs",
            "description": "Ran kubernetes clusters with terraform for 40 services.",
            "achievements": ["Ran kubernetes clusters with terraform for 40 services."],
            "skills": ["kubernetes", "terraform"],
        }
    ],
    "skills": ["kubernetes"],
}
JOB_PAY_LEVEL = {
    "title": "Platform Engineer",
    "company": "Northwind",
    "description": (
        "The base pay range for this role in Washington is $160,000 to $200,000 per year. "
        "TS/SCI eligible candidates preferred. Run kubernetes and terraform."
    ),
    "requirements": "kubernetes, terraform, TS/SCI eligible",
    "url": "https://jobs.example.test/northwind/platform-1",
}


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")


def test_model_scan_texts_exclude_the_posting() -> None:
    blobs = _model_scan_texts(CV, LETTER, CLEAN_JOURNAL, JOB_PAY_LEVEL, "")
    joined = "\n".join(blobs)
    assert "Harbor Labs" in joined or "kubernetes" in joined.lower()
    assert "$160,000" not in joined
    assert "200,000" not in joined
    assert "TS/SCI" not in joined


def test_review_passes_a_clean_journal_when_the_posting_names_pay_and_level() -> None:
    called: list[str] = []

    class Stub:
        def complete(self, prompt: str) -> str:
            called.append(prompt)
            return json.dumps({"edits": [], "suggestions": []})

    report = review_texts(
        cv=CV,
        letter=LETTER,
        journal=CLEAN_JOURNAL,
        job=JOB_PAY_LEVEL,
        lm=Stub(),
        research_note="",
    )
    assert report["status"] == "PASS", report
    assert report.get("recovery") in {None, ""}
    assert len(called) == 1
    # The model may still see the posting; the scan must not block on it.
    assert "$160,000" in called[0] or "200,000" in called[0]


def test_review_still_fails_a_dirty_journal_with_the_same_posting() -> None:
    called: list[str] = []

    class Stub:
        def complete(self, prompt: str) -> str:
            called.append(prompt)
            return json.dumps({"edits": [], "suggestions": []})

    dirty = json.loads(json.dumps(CLEAN_JOURNAL))
    dirty["experiences"][0]["description"] = "Negotiated salary 185000 while running kubernetes."
    dirty["experiences"][0]["achievements"] = [
        "Negotiated salary 185000 while running kubernetes."
    ]
    report = review_texts(
        cv=CV,
        letter=LETTER,
        journal=dirty,
        job=JOB_PAY_LEVEL,
        lm=Stub(),
        research_note="",
    )
    assert report["status"] == "FAIL"
    assert report.get("recovery")
    assert "model_input" in report["recovery"]
    assert "journal" in report["recovery"].lower()
    assert called == []


def test_complete_requires_scan_texts_and_does_not_scan_the_prompt_alone() -> None:
    class Stub:
        def complete(self, prompt: str) -> str:
            return "ok"

    with pytest.raises(TypeError, match="missing inputs"):
        _complete(Stub(), "salary 185000 at Harbor")
    assert _complete(Stub(), "JOB salary 185000 per year\nJOURNAL clean kubernetes", CV) == "ok"


def test_tailor_and_prepare_do_not_fail_a_clean_journal_on_a_pay_posting(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    GomJobbar().update_journal(USER, CLEAN_JOURNAL)
    out_dir = tmp_path / "out"
    job = json.dumps(JOB_PAY_LEVEL)
    code = main_cli(["tailor", USER, "--job", job, "--output", str(out_dir), "--skip-preflight"])
    capsys.readouterr()
    assert code == 0
    assert out_dir.exists()
    prep = tmp_path / "prep"
    code = main_cli(["prepare", USER, "--job", job, "--artifacts-dir", str(prep)])
    capsys.readouterr()
    assert code == 0
    assert any(prep.rglob("*"))


def test_distill_still_records_a_job_lead_when_a_forward_quotes_a_range(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _offline(monkeypatch)
    journal = json.loads(json.dumps(CLEAN_JOURNAL))
    journal["raw_catches"] = [
        {
            "subject": "Fw: Platform Engineer at Northwind",
            "body": (
                "The base pay range is $160,000 to $200,000 per year.\n"
                "https://www.linkedin.com/jobs/view/12345"
            ),
            "ts": "2026-11-01T00:00:00Z",
        }
    ]
    GomJobbar().update_journal(USER, journal)
    report = GomJobbar().distill_catches(USER, dry_run=True, apply=False)
    leads = report.get("proposed_job_leads") or []
    assert any("linkedin.com/jobs" in str(row.get("source_url") or "") for row in leads), report
    # Experience distill of the quoted range stays skipped.
    assert report["status"] == "FAIL"
    proposed = json.dumps(report.get("proposed_new_experiences") or [])
    assert "160,000" not in proposed
    assert "185000" not in proposed


def test_assess_does_not_fail_a_clean_journal_on_a_pay_posting(monkeypatch: pytest.MonkeyPatch) -> None:
    _offline(monkeypatch)
    GomJobbar().update_journal(USER, CLEAN_JOURNAL)
    assessment = GomJobbar().assess_job_fit(USER, JOB_PAY_LEVEL)
    assert assessment.get("status") not in {"FAIL", "REVIEW"}
    assert not assessment.get("recovery")
    assert assessment.get("overall_score") is not None


def test_fail_package_does_not_get_review_warnings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Kills W5: warnings must not be attached when status is already FAIL."""
    _offline(monkeypatch)
    import gomjobbar.intelligence as intel

    orig = intel.offline_resume_from_experiences

    def restricted_resume(journal, job):
        return orig(journal, job) + "\n\nHolds TS/SCI.\n"

    monkeypatch.setattr(intel, "offline_resume_from_experiences", restricted_resume)
    journal = json.loads(json.dumps(CLEAN_JOURNAL))
    journal["experiences"][0]["description"] = (
        "Ran kubernetes clusters. Served between 180 and 200k."
    )
    journal["experiences"][0]["achievements"] = [
        "Ran kubernetes clusters. Served between 180 and 200k."
    ]
    job = {
        "title": "Platform Engineer",
        "company": "Northwind",
        "description": "Run kubernetes and terraform for platform services.",
        "requirements": "kubernetes, terraform",
        "url": "https://jobs.example.test/northwind/platform-clean",
    }
    GomJobbar().update_journal(USER, journal)
    package = GomJobbar().generate_tailored_application(USER, job)
    assert package.get("status") == "FAIL", package
    # The journal only has a warning-shaped k-range. If warnings were applied
    # before the PASS gate, this FAIL package would carry them.
    assert not package.get("warnings"), package.get("warnings")


def test_skills_log_rejects_a_hyphen_joined_level_repo(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _offline(monkeypatch)
    code = main_cli(
        [
            "skills",
            "log",
            USER,
            "--skill",
            "kubernetes",
            "--repo",
            "acme/access-to-classified",
            "--context",
            "platform tools",
        ]
    )
    out = capsys.readouterr().out
    assert code == 1, out
    assert "FAIL:" in out
