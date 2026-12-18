"""Offline intelligence tests — no live LLM, IMAP, or network (T-0001 / OQ-0001)."""

from __future__ import annotations

from unittest.mock import patch

import dspy

from pathlib import Path

from gomjobbar import ExperienceJournalDB, GomJobbar, TailoredApplication
from gomjobbar.intelligence import offline_resume_from_experiences
from gomjobbar.ui.loop import write_consumables
from tests.conftest import _RoutingPredict


def test_serialize_journal_includes_skills_and_catches(memory_jb: GomJobbar, golden_journal: dict):
    text = memory_jb._serialize_journal_for_assessment(golden_journal, max_catches=5)
    assert "Alex Example" in text
    assert "Kubernetes" in text or "Python" in text
    assert "observability" in text.lower() or "catchbox" in text.lower() or "shipped" in text.lower()


def test_matched_roles_caption_hides_the_number_when_empty() -> None:
    from gomjobbar.intelligence import matched_roles_caption

    assert matched_roles_caption({"overall_score": 40}) == ""
    assert matched_roles_caption({"overall_score": 15, "matched_roles": []}) is None
    assert (
        matched_roles_caption({"matched_roles": ["Senior Platform Engineer at Acme Labs"]})
        == "Matched roles: Senior Platform Engineer at Acme Labs"
    )


def test_heuristic_assess_offline_no_dspy(memory_jb: GomJobbar, golden_job: dict):
    """Direct heuristic path — never touches DSPy."""
    result = memory_jb._heuristic_assess("fixture-user", golden_job)
    assert result["assessment_method"] == "heuristic_fallback"
    assert 0 <= float(result["overall_score"]) <= 100
    assert result["job_id"]
    assert any("Platform" in role for role in result["matched_roles"])


def test_heuristic_does_not_score_an_unrelated_role(memory_jb: GomJobbar, golden_job: dict):
    memory_jb.update_journal(
        "fixture-user",
        {
            "skills": [{"name": "Baking"}],
            "experiences": [
                {"title": "Barista", "company": "Corner Cafe", "description": "Pulled espresso for the morning rush."}
            ],
        },
    )
    result = memory_jb._heuristic_assess("fixture-user", golden_job)
    assert result["matched_roles"] == []
    assert result["experience_match"] == 15.0
    assert "No journal role" in result["reasoning"]


def test_score_without_llm_backend_skips_configure_llm(tmp_path: Path) -> None:
    """score used to construct xai/grok-4 with no key (live HTTP) before heuristic;
    now it never calls configure_llm."""
    from gomjobbar.sim_dogfood import load_roles, seed_sim_dogfood

    db_path = tmp_path / "sim.db"
    seed_sim_dogfood(db_path, "sim", force=True)
    jb = GomJobbar(db=ExperienceJournalDB(str(db_path)))
    jb.config = {**jb.config, "grok_api_key": "", "use_ollama": False}
    jb._lm = None
    with patch("gomjobbar.intelligence.configure_llm", side_effect=AssertionError("no LLM backend")) as configure_llm:
        result = jb.assess_job_fit("sim", load_roles()[0])
        configure_llm.assert_not_called()
    assert result["assessment_method"] == "heuristic_fallback"
    assert 0 <= float(result["overall_score"]) <= 100


def test_tailor_without_llm_backend_skips_configure_llm(tmp_path: Path) -> None:
    """tailor used to hang on Grok with no key; now offline stub without configure_llm."""
    from gomjobbar.sim_dogfood import load_roles, seed_sim_dogfood

    db_path = tmp_path / "sim.db"
    seed_sim_dogfood(db_path, "sim", force=True)
    jb = GomJobbar(db=ExperienceJournalDB(str(db_path)))
    jb.config = {**jb.config, "grok_api_key": "", "use_ollama": False}
    jb._lm = None
    with patch("gomjobbar.intelligence.configure_llm", side_effect=AssertionError("no LLM backend")) as configure_llm:
        pkg = jb.generate_tailored_application("sim", load_roles()[0])
        configure_llm.assert_not_called()
    assert pkg["synthesis_method"] == "offline_stub"
    assert "Alex Example" in pkg["targeted_resume_md"]
    assert "offline stub" in pkg["targeted_resume_md"].lower()
    assert pkg["tracker_addition"]


def test_distill_without_llm_backend_skips_configure_llm(tmp_path: Path) -> None:
    """distill --dry-run used to call Grok per catch with no key (~27s); now heuristic."""
    from gomjobbar.sim_dogfood import seed_sim_dogfood

    db_path = tmp_path / "sim.db"
    seed_sim_dogfood(db_path, "sim", force=True)
    jb = GomJobbar(db=ExperienceJournalDB(str(db_path)))
    jb.config = {**jb.config, "grok_api_key": "", "use_ollama": False}
    jb._lm = None
    with patch("gomjobbar.intelligence.configure_llm", side_effect=AssertionError("no LLM backend")) as configure_llm:
        with patch("gomjobbar.intelligence.load_job_from_url", side_effect=RuntimeError("offline")):
            report = jb.distill_catches("sim", dry_run=True, apply=False)
        configure_llm.assert_not_called()
    assert "proposed_new_experiences" in report
    assert report.get("applied") in (False, None)


def test_assess_job_fit_falls_back_when_predict_raises(memory_jb: GomJobbar, golden_job: dict):
    with patch.object(dspy, "Predict", side_effect=RuntimeError("forced offline failure")):
        result = memory_jb.assess_job_fit("fixture-user", golden_job)
    assert result["assessment_method"] == "heuristic_fallback"
    assert "overall_score" in result


def test_assess_job_fit_uses_mocked_dspy(memory_jb: GomJobbar, golden_job: dict):
    with patch.object(dspy, "Predict", _RoutingPredict):
        result = memory_jb.assess_job_fit("fixture-user", golden_job)
    assert result["assessment_method"] == "dspy"
    assert result["overall_score"] == 84
    assert result["skills_match"] == 88
    assert "Mock DSPy" in result["reasoning"]
    assert isinstance(result["recommendations"], list)
    assert result["missing_skills"] == ["Go"]


def test_synthesize_for_job_mocked_dspy(memory_jb: GomJobbar, golden_job: dict):
    with patch.object(dspy, "Predict", _RoutingPredict):
        result = memory_jb.synthesize_for_job("fixture-user", golden_job)
    assert result["synthesis_method"] == "dspy"
    assert result["assessment"]["assessment_method"] == "dspy"
    assert "Platform engineer" in result["tailored_summary"]
    assert len(result["suggested_bullets"]) >= 2
    assert len(result["key_themes"]) >= 1


def test_generate_tailored_application_mocked_dspy(memory_jb: GomJobbar, golden_job: dict):
    with patch.object(dspy, "Predict", _RoutingPredict):
        pkg = memory_jb.generate_tailored_application("fixture-user", golden_job)

    ta = TailoredApplication(
        **{k: v for k, v in pkg.items() if k in TailoredApplication.model_fields}
    )
    assert ta.job_id == "job-fixture-platform-001"
    assert ta.synthesis_method == "dspy"
    assert "Alex Example" in ta.targeted_resume_md or "Summary" in ta.targeted_resume_md
    assert ta.cover_letter_draft
    assert ta.tracker_addition
    assert "Gom-Jabbar" in ta.career_ops_report_seed or len(ta.career_ops_report_seed) > 40
    assert ta.assessment.get("assessment_method") == "dspy"
    assert pkg["send_check"]["verdict"] == "not_sendable"
    failed = {item["id"] for item in pkg["send_check"]["checks"] if not item["ok"]}
    assert "names_role" in failed
    assert "bullets" in failed


def test_generate_tailored_application_fallback_without_dspy_success(
    memory_jb: GomJobbar, golden_job: dict
):
    """When DSPy fails entirely, package still has reviewable fallback markdown + tracker."""
    with patch.object(dspy, "Predict", side_effect=RuntimeError("no llm")):
        pkg = memory_jb.generate_tailored_application("fixture-user", golden_job)
    assert pkg["targeted_resume_md"]
    assert pkg["tracker_addition"]
    assert pkg["synthesis_method"] in ("offline_stub", "synthesis_fallback", "dspy")
    # Experiences must land in the offline stub (Phase E DoD — empty file is FAIL).
    assert "Acme Labs" in pkg["targeted_resume_md"] or "Senior Platform Engineer" in pkg["targeted_resume_md"]
    assert "offline stub" in pkg["targeted_resume_md"].lower()
    assert pkg["send_check"]["verdict"] == "not_sendable"
    failed = {item["id"] for item in pkg["send_check"]["checks"] if not item["ok"]}
    assert "not_stub" in failed
    TailoredApplication(**{k: v for k, v in pkg.items() if k in TailoredApplication.model_fields})


def test_offline_resume_stub_from_experiences(golden_journal: dict, golden_job: dict) -> None:
    md = offline_resume_from_experiences(golden_journal, golden_job)
    assert md.strip()
    assert "Senior Platform Engineer" in md
    assert "Acme Labs" in md
    assert "Cut deploy time 40%" in md
    assert "offline stub" in md.lower()


def test_offline_tailor_writes_nonempty_resume_file(
    tmp_path: Path, memory_jb: GomJobbar, golden_job: dict
) -> None:
    with patch.object(dspy, "Predict", side_effect=RuntimeError("no llm")):
        pkg = memory_jb.generate_tailored_application("fixture-user", golden_job)
    dest = tmp_path / "handoff"
    written = write_consumables(pkg, dest, career_ops_path=tmp_path / "career-ops")
    resume = Path(written["tailored_resume.md"])
    text = resume.read_text(encoding="utf-8")
    assert text.strip()
    assert "Acme Labs" in text or "Senior Platform Engineer" in text


def test_distill_catches_with_seeded_raw_catches(memory_jb: GomJobbar):
    report = memory_jb.distill_catches("fixture-user", limit=10, dry_run=True, apply=False)
    assert "proposed_new_experiences" in report
    assert "proposed_job_leads" in report
    assert isinstance(report["proposed_new_experiences"], list)
    assert isinstance(report["proposed_job_leads"], list)


def test_memory_db_isolation():
    """Two in-memory journals do not share state."""
    a = GomJobbar(db=ExperienceJournalDB(":memory:"))
    b = GomJobbar(db=ExperienceJournalDB(":memory:"))
    a.update_journal("u", {"skills": ["A"]})
    assert b.get_journal("u") is None
    a_j = a.get_journal("u")
    assert a_j is not None
    assert a_j["skills"] == ["A"]
