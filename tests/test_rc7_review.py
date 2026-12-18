"""rc-7: review must scan the CV and the letter, not only the journal.

How this fails:
- A mutant that drops cv or letter from review._model_scan_texts, or that
  replaces the whole list, lets a restricted draft reach the model and
  returns PASS. With the list intact, both cases are FAIL with 0 calls.

Recovery: edit the restricted draft, then run the command again. Nothing
is submitted.
"""

from __future__ import annotations

import json

from gomjobbar.review import review_texts
from gomjobbar.term_scan import (
    answer_is_restricted,
    pay_range_review_warnings,
    text_has_banned_term,
    text_has_compensation_amount,
    text_has_level_wording,
)
from tests.test_rc6_review import CLEAN_JOURNAL, CV, LETTER

JOB_CLEAN = {
    "title": "Platform Engineer",
    "company": "Northwind",
    "description": "Run kubernetes and terraform for platform services.",
    "requirements": "kubernetes, terraform",
    "url": "https://jobs.example.test/northwind/platform-clean",
}


class _Stub:
    def __init__(self) -> None:
        self.called: list[str] = []

    def complete(self, prompt: str) -> str:
        self.called.append(prompt)
        return json.dumps({"edits": [], "suggestions": []})


def test_review_fails_a_restricted_cv_with_a_clean_journal() -> None:
    stub = _Stub()
    cv = CV + "\nDesired salary 185k.\n"
    report = review_texts(
        cv=cv,
        letter=LETTER,
        journal=CLEAN_JOURNAL,
        job=JOB_CLEAN,
        lm=stub,
        research_note="",
    )
    assert report["status"] == "FAIL", report
    assert report.get("recovery")
    assert "targeted_resume_md" in report["recovery"]
    assert "journal" not in report["recovery"].split("Recovery:")[0].lower()
    assert stub.called == []


def test_review_fails_a_restricted_letter_with_a_clean_journal() -> None:
    stub = _Stub()
    letter = LETTER + " Active Secret eligibility is current.\n"
    report = review_texts(
        cv=CV,
        letter=letter,
        journal=CLEAN_JOURNAL,
        job=JOB_CLEAN,
        lm=stub,
        research_note="",
    )
    assert report["status"] == "FAIL", report
    assert report.get("recovery")
    assert "cover_letter_draft" in report["recovery"]
    assert stub.called == []

def _warns(text: str) -> list[str]:
    return pay_range_review_warnings(text)


def test_degree_with_a_bare_k_amount_is_restricted() -> None:
    """Lead rc-7 (a): a non-numeric allowlisted category cannot hold 185k."""
    assert answer_is_restricted("Degree", "185k")
    assert answer_is_restricted("Education", "185k")
    assert not answer_is_restricted("Education", "B.S. Computer Science")
    assert not answer_is_restricted("Education", "2019")
    assert not answer_is_restricted("Location", "94107")
    assert not answer_is_restricted("Start date", "2 weeks")
    assert not answer_is_restricted("Education", "401k")
    assert answer_is_restricted("Degree", "50k")
    assert answer_is_restricted("Degree", "99,500")
    assert answer_is_restricted("Degree", "85,000")
    assert answer_is_restricted("Degree", "1,000")
    assert answer_is_restricted("Degree", "185000")
    assert answer_is_restricted("Degree", "10000")
    assert not answer_is_restricted("Years of experience", "10")
    assert answer_is_restricted("Years of experience", "185k")
    assert answer_is_restricted("Years of experience", "99,500")


def test_ambiguous_level_vocabulary_warns_and_does_not_block() -> None:
    """Lead rc-7 (b): exact terms still FAIL; ambiguous wording warns, never silent."""
    exact = (
        "cleared previously for a government program",
        "Holds Tier 3",
        "Tier 3 investigation",
        "Tier 3 background investigation",
        "Tier 4 BI",
        "Holds T-5",
        "Completed a Tier 4 investigation",
        "Worked on acme/t5_tools in the lab.",
        "prior TS",
        "cleared by DOE",
        "cleared by DOD",
    )
    for text in exact:
        assert text_has_banned_term(text), text
        assert _warns(text) == []

    # Qualifier nearby: warn, never silently pass, never hard-block.
    ambiguous = {
        "cleared in a prior role": "prior",
        "Cleared prior to joining Acme": "prior",
        "Tier 3 role": "Tier 3",
        "Tier 3 position": "position",
        "Tier 3 level": "level",
    }
    for text, needle in ambiguous.items():
        assert not text_has_banned_term(text), text
        assert not text_has_level_wording(text), text
        warns = _warns(text)
        assert warns, text
        assert any(needle.lower() in item.lower() for item in warns), (text, warns)
        assert any("REVIEW:" in item for item in warns)

    # Bare infra or work nouns must not warn (Tester rc-7 must-pass FPs).
    clean = (
        "Tier 1 support for the kubernetes platform.",
        "Tier 3 support for the platform.",
        "Tier 5 support for the platform.",
        "Ran t3.medium instances in the platform account.",
        "Ran t3-medium instances",
        "cleared prior tickets",
        "Cleared 2,000 tickets",
        "cleared the backlog",
        "cleared alerts",
        "cleared blockers",
        "bugs being cleared from the backlog",
    )
    for text in clean:
        assert not text_has_banned_term(text), text
        assert _warns(text) == [], (text, _warns(text))


def test_worded_ranges_block_with_pay_context_and_warn_without() -> None:
    """Lead rc-7 (c): no silent leaks; req/s is not a warning."""
    pay = (
        "salary 180 to 200 thousand",
        "salary 180k to 200k",
        "compensation between 180k-200k",
        "salary 180 to 200k",
        "expected 180k-200k",
        "compensation between 180 and 200 thousand",
        "salary 180,000 to 200,000",
    )
    for text in pay:
        assert text_has_compensation_amount(text), text
        assert text_has_banned_term(text), text
        assert _warns(text) == []

    bare = {
        "180 to 200 thousand": "180 to 200 thousand",
        "scaled 180k to 200k": "180k to 200k",
        "180 to 200k": "180 to 200k",
        "180k-200k": "180k-200k",
        "between 180 and 200 thousand": "between 180 and 200 thousand",
        "180,000 to 200,000": "180,000 to 200,000",
    }
    for text, span in bare.items():
        assert not text_has_compensation_amount(text), text
        assert not text_has_banned_term(text), text
        warns = _warns(text)
        assert warns, text
        assert any(span in item for item in warns), (text, warns)

    clean = (
        "between 180k and 200k req/s",
        "180 to 200 thousand requests",
        "Served between 180k-200k users",
        "between 180k and 200k users",
        "Managed 12,000 Kubernetes nodes.",
        "Ported the service from JS to TS.",
    )
    for text in clean:
        assert not text_has_banned_term(text), text
        assert _warns(text) == [], (text, _warns(text))
