"""Offline tests for UI loop derivation and sacred-write guards (Decision 0013)."""

from __future__ import annotations

from pathlib import Path

import pytest

from gomjobbar.ui.loop import (
    PipelineSnapshot,
    derive_loop,
    job_label,
    journal_ready_to_score,
    needs_judgment,
    refuse_sacred_write,
    write_consumables,
)


_REPO_ROOT = Path(__file__).resolve().parents[1]

def test_empty_journal_points_at_seed() -> None:
    loop = derive_loop(PipelineSnapshot(user_key="u", journal=None, llm_ok=True, llm_detail="Grok"))
    assert loop.stages["seed"].status == "IDLE"
    assert loop.next.place == "catch"
    assert "seed" in loop.where.lower() or "seeded" in loop.where.lower() or "nothing" in loop.where.lower()


def test_setup_fail_blocks_next() -> None:
    loop = derive_loop(
        PipelineSnapshot(
            journal={"experiences": [{"title": "SRE"}]},
            llm_ok=False,
            llm_detail="no key",
        )
    )
    assert loop.stages["setup"].status == "FAIL"
    assert loop.next.place == "setup"


def test_seeded_without_job_next_is_jobs() -> None:
    loop = derive_loop(
        PipelineSnapshot(
            journal={"experiences": [{"title": "SRE", "company": "Lab"}]},
            llm_ok=True,
            llm_detail="Grok",
        )
    )
    assert loop.journal_ready
    assert loop.stages["job"].status == "IDLE"
    assert loop.next.place == "jobs"
    assert "mailbox" in loop.next.why.lower()
    assert loop.stages["fit"].locked
    assert loop.stages["tailor"].locked


def test_job_selected_fit_not_run() -> None:
    job = {"title": "Senior SRE", "company": "Acme"}
    loop = derive_loop(
        PipelineSnapshot(
            journal={"experiences": [{"title": "SRE"}]},
            llm_ok=True,
            llm_detail="Grok",
            current_job=job,
        )
    )
    assert loop.stages["job"].status == "READY"
    assert loop.stages["fit"].status == "IDLE"
    assert loop.next.place == "fit"
    assert "Senior SRE" in loop.next.why
    assert loop.stages["fit"].locked is False


def test_fit_review_until_human_approve() -> None:
    snap = PipelineSnapshot(
        journal={"experiences": [{"title": "SRE"}]},
        llm_ok=True,
        llm_detail="Grok",
        current_job={"title": "SRE", "company": "Acme"},
        score={"overall_score": 78, "reasoning": "Clear overlap with incident leadership and on-call ownership."},
        fit_approved=False,
    )
    loop = derive_loop(snap)
    assert loop.stages["fit"].status == "REVIEW"
    assert loop.next.place == "fit"
    assert loop.stages["tailor"].locked is True
    snap.fit_approved = True
    loop2 = derive_loop(snap)
    assert loop2.stages["fit"].status == "READY"
    assert loop2.stages["tailor"].locked is False
    assert loop2.next.place == "tailor"


def test_needs_judgment_heuristic() -> None:
    judge, why = needs_judgment(
        {
            "overall_score": 40,
            "assessment_method": "heuristic_fallback",
            "reasoning": "short",
            "missing_skills": ["public cloud cert"],
        }
    )
    assert judge is True
    assert "heuristic" in why.lower()
    assert "gap" in why.lower() or "Gaps" in why


def test_tailor_review_then_handoff_gate() -> None:
    pkg = {
        "targeted_resume_md": "# Resume",
        "career_ops_report_seed": "# Seed",
        "tracker_addition": {"role": "SRE"},
    }
    snap = PipelineSnapshot(
        journal={"experiences": [{"title": "SRE"}]},
        llm_ok=True,
        llm_detail="Grok",
        current_job={"title": "SRE", "company": "Acme"},
        score={"overall_score": 80, "reasoning": "Evidence across platform and incident work is sufficient."},
        fit_approved=True,
        tailor_package=pkg,
        tailor_approved=False,
    )
    loop = derive_loop(snap)
    assert loop.stages["tailor"].status == "REVIEW"
    assert loop.stages["handoff"].locked is True
    snap.tailor_approved = True
    loop2 = derive_loop(snap)
    assert loop2.next.place == "handoff"


def test_job_label_company_nested() -> None:
    assert job_label({"title": "SRE", "hiringOrganization": {"name": "Acme"}}) == "SRE @ Acme"


def test_journal_ready_requires_substance() -> None:
    assert journal_ready_to_score({}) is False
    assert journal_ready_to_score({"raw_text": "x"}) is False
    assert journal_ready_to_score({"experiences": [{"title": "SRE"}]}) is True


def test_write_consumables_local_only(tmp_path: Path) -> None:
    dest = tmp_path / "artifacts" / "job"
    package = {
        "targeted_resume_md": "# tailored",
        "career_ops_report_seed": "# seed",
        "tracker_addition": {
            "date": "2026-09-16",
            "company": "Acme",
            "role": "SRE",
            "status": "Evaluated",
            "score": "78",
        },
    }
    written = write_consumables(package, dest, career_ops_path=tmp_path / "career-ops")
    assert (dest / "tracker_addition.tsv").is_file()
    assert (dest / "report_seed.md").is_file()
    assert (dest / "tailored_resume.md").is_file()
    assert "tracker_addition.tsv" in written
    text = (dest / "tracker_addition.tsv").read_text(encoding="utf-8")
    assert "Acme" in text
    assert "SRE" in text


def test_refuse_write_inside_career_ops(tmp_path: Path) -> None:
    cop = tmp_path / "career-ops"
    cop.mkdir()
    (cop / "cv.md").write_text("# sacred\n", encoding="utf-8")
    err = refuse_sacred_write(cop / "batch", cop)
    assert err is not None
    with pytest.raises(PermissionError):
        write_consumables(
            {"targeted_resume_md": "x", "career_ops_report_seed": "y", "tracker_addition": {}},
            cop / "reports",
            career_ops_path=cop,
        )
    assert (cop / "cv.md").read_text(encoding="utf-8") == "# sacred\n"


def test_refuse_sacred_basename(tmp_path: Path) -> None:
    err = refuse_sacred_write(tmp_path / "cv.md", None)
    assert err is not None


def test_ui_app_has_no_submit_button() -> None:
    src = (_REPO_ROOT / "gomjobbar/ui/simple.py").read_text(encoding="utf-8")
    assert "never auto-submit" in src
    assert 'st.button("Submit' not in src
    assert "auto_submit" not in src
    assert "Approve & continue to tailor" not in src
    assert "Go to Jobs" not in src
    assert "st.navigation" not in src
    assert "st.sidebar" not in src


def test_cli_by_place_has_asks_parity() -> None:
    from gomjobbar.ui.loop import CLI_BY_PLACE, NAV_PLACES

    assert "asks" not in NAV_PLACES
    assert "asks identify" in CLI_BY_PLACE["fit"]
    assert "asks fill" in CLI_BY_PLACE["fit"]
    assert "--sticky-id" in CLI_BY_PLACE["fit"]
    assert "asks file" in CLI_BY_PLACE["tailor"]
    assert "asks list" in CLI_BY_PLACE["tailor"]
    assert "asks create" in CLI_BY_PLACE["tailor"]
    assert "--sticky-id" in CLI_BY_PLACE["tailor"]
    assert "no auto-fill" in CLI_BY_PLACE["fit"]
    assert "no auto-fill" in CLI_BY_PLACE["tailor"]


def test_journal_home_health_missing_parent(tmp_path: Path) -> None:
    from gomjobbar.ui.loop import journal_home_health

    missing = tmp_path / "no-such-dir" / "journal.db"
    row = journal_home_health(str(missing))
    assert row.status == "FAIL"
    assert "cannot open journal" in row.detail
    assert "JOURNAL_DB_PATH" in row.next_hint
    mem = journal_home_health(":memory:")
    assert mem.status == "READY"
    ok = journal_home_health(str(tmp_path / "journal.db"))
    assert ok.status == "READY"


def test_compute_tier_copy_helpers() -> None:
    from gomjobbar.ui.loop import (
        FAIL_COMPUTE_COPY,
        OFFLINE_STUB_CAPTION,
        compute_tier_fail,
        is_compute_limited,
    )

    msg, nxt = compute_tier_fail("budget")
    assert FAIL_COMPUTE_COPY in msg
    assert "Setup" in nxt
    assert is_compute_limited({"assessment_method": "heuristic_fallback"})
    assert is_compute_limited({"synthesis_method": "offline_stub"})
    assert not is_compute_limited({"assessment_method": "dspy"})
    assert "not full LM quality" in OFFLINE_STUB_CAPTION
