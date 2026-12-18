"""T-0020 / OQ-0004 — structural send-check, no LLM."""

from gomjobbar.intelligence import offline_resume_from_experiences
from gomjobbar.resume_check import format_send_check, send_check

GOOD = """# Alex Example — Staff Platform Engineer

## Summary
Platform engineer aiming at the Staff Platform Engineer role.

## Experience
### Senior Platform Engineer · Acme Labs
- Cut deploy time 40% by consolidating pipelines
- Ran multi-cluster Kubernetes for 50+ services

## Skills
Python, Kubernetes
"""


def test_sendable_when_draft_names_role_and_journal(golden_journal: dict, golden_job: dict) -> None:
    result = send_check(GOOD, job=golden_job, journal=golden_journal)
    assert result["verdict"] == "sendable"
    assert result["passed"] == result["total"] == 5
    assert format_send_check(result).startswith("Sendable (5/5)")


def test_offline_stub_is_not_sendable(golden_journal: dict, golden_job: dict) -> None:
    md = offline_resume_from_experiences(golden_journal, golden_job)
    result = send_check(md, job=golden_job, journal=golden_journal)
    assert result["verdict"] == "not_sendable"
    failed = {item["id"] for item in result["checks"] if not item["ok"]}
    assert failed == {"not_stub"}
    assert "offline stub" in format_send_check(result)


def test_generic_resume_fails_role_and_grounding(golden_job: dict, golden_journal: dict) -> None:
    md = """## Summary
Results-driven engineer.

## Experience
- Built things
- Shipped more things
"""
    result = send_check(md, job=golden_job, journal=golden_journal)
    failed = {item["id"] for item in result["checks"] if not item["ok"]}
    assert "names_role" in failed
    assert "grounded" in failed
    assert result["verdict"] == "not_sendable"


def test_one_bullet_and_missing_section_fail() -> None:
    result = send_check("# Hi\n- only one\n", job={"title": "x"}, journal={"experiences": []})
    failed = {item["id"] for item in result["checks"] if not item["ok"]}
    assert "sections" in failed
    assert "bullets" in failed
    assert "grounded" in failed


def test_short_title_is_not_required(golden_journal: dict) -> None:
    md = GOOD.replace("Staff Platform Engineer", "Role")
    result = send_check(md, job={"title": "SRE"}, journal=golden_journal)
    names = next(item for item in result["checks"] if item["id"] == "names_role")
    assert names["ok"] is True
