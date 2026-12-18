"""CLI score --job / --job-url parity tests (T-0010) — offline."""

from __future__ import annotations

import json
from unittest.mock import patch

from gomjobbar.cli import main_cli


def test_score_requires_job_or_url(capsys):
    code = main_cli(["score", "user@x"])
    assert code == 1
    err = capsys.readouterr().out
    assert "--job" in err and "--job-url" in err


def test_score_with_job_json(capsys):
    job = {"title": "SRE", "description": "k8s python", "requirements": "Linux"}
    fake = {
        "job_id": "SRE",
        "overall_score": 70,
        "assessment_method": "heuristic_fallback",
        "reasoning": "test",
    }
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.assess_job_fit.return_value = fake
        code = main_cli(["score", "u1", "--job", json.dumps(job)])
    assert code == 0
    inst.assess_job_fit.assert_called_once()
    call_user, call_job = inst.assess_job_fit.call_args[0]
    assert call_user == "u1"
    assert call_job["title"] == "SRE"
    out = capsys.readouterr().out
    assert "70" in out
    assert "heuristic_fallback" in out


def test_score_with_job_url(capsys):
    loaded = {
        "title": "Platform Engineer",
        "description": "From URL",
        "requirements": "Python",
        "source_url": "https://example.com/jobs/1",
    }
    fake = {"job_id": "Platform Engineer", "overall_score": 88, "assessment_method": "dspy"}
    with patch("gomjobbar.cli.load_job_from_url", return_value=loaded) as load:
        with patch("gomjobbar.cli.GomJobbar") as MockJB:
            inst = MockJB.return_value
            inst.assess_job_fit.return_value = fake
            code = main_cli(["score", "u2", "--job-url", "https://example.com/jobs/1"])
    assert code == 0
    load.assert_called_once_with("https://example.com/jobs/1")
    _, call_job = inst.assess_job_fit.call_args[0]
    assert call_job["title"] == "Platform Engineer"
    out = capsys.readouterr().out
    assert "job-url-helper" in out
    assert "88" in out


def test_score_job_url_uses_saved_posting(capsys):
    saved = {
        "applications": [
            {
                "url": "https://example.com/jobs/1",
                "title": "Saved role",
                "description": "The description captured on the application screen, long enough to score.",
            }
        ]
    }
    fake = {"job_id": "Saved role", "overall_score": 91, "assessment_method": "heuristic_fallback"}
    with patch("gomjobbar.cli.load_job_from_url") as load:
        with patch("gomjobbar.cli.GomJobbar") as MockJB:
            inst = MockJB.return_value
            inst.get_journal.return_value = saved
            inst.assess_job_fit.return_value = fake
            code = main_cli(["score", "u2", "--job-url", "https://example.com/jobs/1"])
    assert code == 0
    load.assert_not_called()
    _, call_job = inst.assess_job_fit.call_args[0]
    assert call_job["title"] == "Saved role"
    assert call_job["load_status"] == "saved"
    assert "saved posting" in capsys.readouterr().out


def test_score_job_url_fetch_failure(capsys):
    with patch("gomjobbar.cli.load_job_from_url", side_effect=RuntimeError("boom")):
        code = main_cli(["score", "u3", "--job-url", "https://bad.example/j"])
    assert code == 1
    assert "Failed to load job from URL" in capsys.readouterr().out


def test_score_bad_json(capsys):
    code = main_cli(["score", "u4", "--job", "{not-json"])
    assert code == 1
    assert "Bad --job JSON" in capsys.readouterr().out


def test_resolve_used_by_synthesize_still_works(capsys):
    with patch("gomjobbar.cli.load_job_from_url", return_value={"title": "T", "description": "D"}):
        with patch("gomjobbar.cli.GomJobbar") as MockJB:
            inst = MockJB.return_value
            inst.synthesize_for_job.return_value = {"job_id": "T", "synthesis_method": "mock"}
            code = main_cli(["synthesize", "u5", "--job-url", "https://example.com/x"])
    assert code == 0
    inst.synthesize_for_job.assert_called_once()
