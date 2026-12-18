"""Deterministic ATS keyword coverage tests (T-0026) — no LLM, no network."""

from __future__ import annotations

import json
from unittest.mock import patch

from gomjobbar.ats import (
    audit_job_against_journal,
    find_lexicon_terms,
    format_ats_markdown,
    format_ats_prompt_suffix,
    split_required_preferred,
)
from gomjobbar.cli import main_cli


def test_alias_k8s_and_golang():
    found = find_lexicon_terms("Need k8s and golang plus CI/CD")
    assert found["kubernetes"].lower() == "k8s"
    assert found["go"].lower() == "golang"
    assert "ci/cd" in found


def test_go_does_not_match_going_or_google():
    found = find_lexicon_terms("We are going to the movies about google maps")
    assert "go" not in found
    assert "gcp" not in found
    found2 = find_lexicon_terms("Need GKE and golang")
    assert "gcp" in found2
    assert "go" in found2


def test_preferred_section_split():
    text = "Required: Kubernetes and Python.\nNice to have: Terraform, Rust."
    req, pref = split_required_preferred(text)
    assert "Kubernetes" in req
    assert "Terraform" in pref
    audit = audit_job_against_journal(
        {"title": "X", "description": text, "requirements": ""},
        {"skills": [{"name": "Python"}, {"name": "Kubernetes"}]},
    )
    missing_terms = {m["term"] for m in audit["missing"]}
    matched_terms = {m["term"] for m in audit["matched"]}
    assert "python" in matched_terms
    assert "kubernetes" in matched_terms
    assert "terraform" in missing_terms
    assert "rust" in missing_terms
    pref_missing = [m for m in audit["missing"] if m["weight"] == "preferred"]
    assert {m["term"] for m in pref_missing} >= {"terraform", "rust"}
    # required 2×, preferred 1× → 2*2 / (2*2 + 1 + 1) = 4/6 → 67
    assert audit["ats_score"] == 67


def test_empty_journal_is_zero():
    job = {"title": "SRE", "description": "Kubernetes Python Linux", "requirements": ""}
    audit = audit_job_against_journal(job, {})
    assert audit["ats_score"] == 0
    assert audit["coverage"]["matched"] == 0
    assert audit["missing"]
    assert any("do not fabricate" in r.lower() or "not in journal" in r.lower() for r in audit["recommendations"])


def test_golden_journal_vs_golden_job(golden_journal, golden_job):
    audit = audit_job_against_journal(golden_job, golden_journal)
    matched = {m["term"] for m in audit["matched"]}
    missing = {m["term"] for m in audit["missing"]}
    assert {"python", "kubernetes", "linux"} <= matched
    assert "ci/cd" in matched
    assert "observability" in matched
    assert "go" in missing
    assert audit["ats_score"] > 50
    # Evidence cites a real journal location
    py = next(m for m in audit["matched"] if m["term"] == "python")
    assert py["source"] in {"skill", "experience", "raw_text"}
    md = format_ats_markdown(audit, title=golden_job["title"])
    assert "Go" in md or "go" in md
    assert "do not invent" in md.lower() or "Missing" in md
    suffix = format_ats_prompt_suffix(audit)
    assert "do not invent" in suffix.lower()
    assert str(audit["ats_score"]) in suffix


def test_assess_attaches_ats_without_changing_dspy_score(memory_jb, golden_job):
    import dspy
    from tests.conftest import _RoutingPredict

    with patch.object(dspy, "Predict", _RoutingPredict):
        result = memory_jb.assess_job_fit("fixture-user", golden_job)
    assert result["overall_score"] == 84
    assert result["assessment_method"] == "dspy"
    assert "ats_audit" in result
    assert result["ats_audit"]["method"] == "keyword_overlap"
    assert "go" in {m["term"] for m in result["ats_audit"]["missing"]}


def test_tailor_package_includes_ats(memory_jb, golden_job):
    import dspy
    from tests.conftest import _RoutingPredict

    with patch.object(dspy, "Predict", _RoutingPredict):
        pkg = memory_jb.generate_tailored_application("fixture-user", golden_job)
    assert pkg["ats_audit"]["matched"]
    assert "ATS keyword coverage" in pkg["career_ops_report_seed"]
    assert pkg["ats_audit_md"].startswith("# ATS")


def test_cli_ats_audit(capsys, tmp_path):
    fake = {
        "ats_score": 71,
        "method": "keyword_overlap",
        "matched": [{"term": "python", "display": "Python", "weight": "required", "source": "skill", "evidence": "Python"}],
        "missing": [{"term": "go", "display": "Go", "weight": "required", "source": "", "evidence": ""}],
        "coverage": {"matched": 1, "job_terms": 2, "matched_weight": 2, "total_weight": 4, "ratio": 0.5},
        "recommendations": ["do not fabricate: Go"],
    }
    job = {"title": "SRE", "description": "Python Go", "requirements": ""}
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.ats_audit.return_value = fake
        code = main_cli(["ats-audit", "u1", "--job", json.dumps(job), "--output", str(tmp_path)])
    assert code == 0
    inst.ats_audit.assert_called_once()
    out = capsys.readouterr().out
    assert "71" in out
    assert (tmp_path / "ats_audit.json").exists()
    assert (tmp_path / "ats_audit.md").exists()


def test_phone_keeps_a_paren_and_skips_year_spans() -> None:
    """Year spans are not phones. A phone after a span, or in parentheses, is kept.

    How this fails: a year line is returned as the phone, two spans collapse into
    one fake number, or the opening parenthesis is dropped.
    Recovery: parse each line, reject year-shaped matches, and keep the parenthesis.
    """
    from gomjobbar.ats import contact_from_markdown

    after_span = contact_from_markdown("# Ada Lovelace\n2019 - 2023\n555-123-4567\n")
    assert after_span["phone"] == "555-123-4567"
    assert "2019" not in after_span["phone"]

    two_spans = contact_from_markdown("# Ada Lovelace\n2015 - 2019 2019 - 2023\n")
    assert two_spans["phone"] == ""

    paren = contact_from_markdown("# Ada Lovelace\n(555) 123-4567\n")
    assert paren["phone"] == "(555) 123-4567"

    same_line = contact_from_markdown("# Ada Lovelace\n2019 - 2023 555-123-4567\n")
    assert same_line["phone"] == "555-123-4567"

    phone_then_span = contact_from_markdown("# Ada Lovelace\n555 123 4567 2019 - 2023\n")
    assert phone_then_span["phone"] == "555 123 4567"
    assert "2019" not in phone_then_span["phone"]
