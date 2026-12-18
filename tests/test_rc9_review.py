"""rc-9: restore exact investigation tiers, classify Q/L, kill heuristic warning mutant.

How this fails:
- "cleared for Q" or "cleared for a Q" reaches a model with no block and no warning.
- "Tier 3 investigation", "Tier 3 background investigation", or "Tier 4 BI" only
  warn, or a future edit silently reclassifies a corpus line.
- Heuristic review (no model) writes a PASS package with empty warnings, so a
  mutant that sets warnings=[] in review._pack still passes.

Recovery: edit the named draft or journal span, then run the command again.
Nothing is submitted.
"""

from __future__ import annotations

from pathlib import Path

from gomjobbar.review import review_artifacts, review_texts
from gomjobbar.term_scan import text_has_banned_term
from tests.test_rc5_paths import JOB
from tests.test_rc6_review import CLEAN_JOURNAL, CV, LETTER


def test_heuristic_review_records_warnings_in_the_report_and_review_md(
    tmp_path: Path,
) -> None:
    """Kills Y1: heuristic _pack warnings=[] would drop the REVIEW line."""
    art = tmp_path / "art"
    art.mkdir()
    (art / "tailored_resume.md").write_text(
        CV + "\nCleared prior to joining Acme.\n", encoding="utf-8"
    )
    (art / "cover_letter.md").write_text(LETTER, encoding="utf-8")
    report = review_artifacts(
        art,
        job=JOB,
        journal=CLEAN_JOURNAL,
        heuristic=True,
        local_required=False,
    )
    assert report["status"] in {"PASS", "REVIEW"}, report
    warns = report.get("warnings") or []
    assert warns, report
    assert any("REVIEW:" in item for item in warns), warns
    assert any("prior" in item.lower() for item in warns), warns
    notes = (art / "review.md").read_text(encoding="utf-8")
    assert "REVIEW:" in notes, notes
    assert "prior" in notes.lower(), notes
    # The same path with no LM object at all.
    report2 = review_texts(
        cv=CV + "\nTier 3 role.\n",
        letter=LETTER,
        journal=CLEAN_JOURNAL,
        job=JOB,
        lm=None,
        research_note="",
    )
    assert report2["status"] in {"PASS", "REVIEW"}, report2
    assert report2.get("warnings"), report2
    assert any("Tier 3" in item for item in report2["warnings"]), report2


def test_cleared_for_q_and_investigation_tiers_are_exact_blocks() -> None:
    for text in (
        "cleared for Q",
        "cleared for a Q",
        "cleared for L",
        "holds Q",
        "active Q",
        "cleared Q",
        "L cleared",
        "holds Secret",
        "hourly 120",
        "Tier 3 investigation",
        "Tier 3 background investigation",
        "Tier 4 BI",
    ):
        assert text_has_banned_term(text), text

    for text in (
        "The Q3 roadmap for the platform.",
        "Quality review of the Q board.",
        "The L-shaped rack in the lab.",
        "SQL queries on the L cluster.",
    ):
        assert not text_has_banned_term(text), text


def test_dspy_call_returns_warnings_per_call() -> None:
    """Warnings travel with the return value, not on the instance (rc-8 follow-up)."""
    from gomjobbar.intelligence import GomJobbar

    jb = GomJobbar()
    result, warns = jb._dspy_call(
        "assess_job_fit",
        lambda: "ok",
        inputs=["Tier 3 role on the platform team."],
    )
    assert result == "ok"
    assert warns
    assert any("REVIEW:" in item for item in warns)
    assert not hasattr(jb, "_last_model_warnings")


def test_lead_rc9_exact_terms_never_downgrade_to_a_warning() -> None:
    """Build may not turn prior TS or tier-investigation wording into a warning."""
    from gomjobbar.term_scan import review_warnings, text_has_banned_term

    for text in (
        "prior TS",
        "previous TS",
        "Tier 3 investigation",
        "Tier 3 background investigation",
        "Tier 4 BI",
    ):
        assert text_has_banned_term(text), text
        assert review_warnings(text) == [], text


def test_cleared_by_agency_is_an_exact_block() -> None:
    from gomjobbar.term_scan import review_warnings, text_has_banned_term

    for text in (
        "cleared by DCSA",
        "cleared by DOD",
        "cleared by DOE",
        "cleared DOD",
        "cleared DOE",
    ):
        assert text_has_banned_term(text), text
        assert review_warnings(text) == [], text


def test_range_separators_and_decimal_bounds_are_not_silent() -> None:
    from gomjobbar.term_scan import iter_magnitude_ranges, review_warnings, text_has_banned_term

    cases = [
        "180\N{EN DASH}200k",
        "180\N{EM DASH}200k",
        "180 through 200k",
        "180 thru 200k",
        "180~200k",
        "1.5M to 2.0M",
    ]
    for text in cases:
        assert not text_has_banned_term(text), text
        warns = review_warnings(text)
        assert warns, text
    spans = iter_magnitude_ranges("1.5M to 2.0M")
    assert any("1.5" in span and "2.0" in span for span in spans), spans


def test_allowlisted_located_based_zips_and_infra_ranges_stay_clean() -> None:
    from gomjobbar.term_scan import (
        answer_is_restricted,
        review_warnings,
        text_has_banned_term,
    )

    assert not answer_is_restricted("Where are you located", "94107")
    assert not answer_is_restricted("Where are you based", "94107")
    assert not answer_is_restricted("Location", "94107")
    for text in (
        "Ran t3.medium instances in a platform engineering role.",
        "between 100k and 200k GB",
        "10k to 20k users",
        "100 to 200k pods",
        "100k to 200k Gbps",
    ):
        assert not text_has_banned_term(text), text
        assert review_warnings(text) == [], (text, review_warnings(text))
