"""rc-10: no false blocks on secret tooling or Q&A (Reviewer rc-9 B1).

How this fails:
- "with Secret Manager", "secret rotation", or "holds secret keys" is treated
  as an exact level term, or "Held a Q&A session" / "current Q results"
  hard-blocks a clean resume line.
- A mutant that restores the optional article on have/with/obtained, or
  drops the Q&A / Q/A guard, silently reclassifies those lines.

Recovery: edit the named draft or journal span, then run the command again.
Nothing is submitted.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from gomjobbar.term_scan import BANNED, review_warnings, text_has_banned_term

ROOT = Path(__file__).resolve().parents[1]


def _classify(text: str) -> str:
    if text_has_banned_term(text):
        return "block"
    if review_warnings(text):
        return "warn"
    return "pass"


CLEAN = (
    "Integrated the app with Secret Manager",
    "Worked with secret rotation in Vault",
    "Built tooling with secret scanning",
    "holds secret keys in KMS",
    "Obtained secret values from Vault",
    "Held a Q&A session for 200 engineers",
    "active Q&A forum",
    "current Q results",
    "Held a Q/A session for the platform team.",
    "active Q/A forum",
)


def test_secret_tooling_and_qa_lines_must_pass() -> None:
    """Kills a restored optional article and a dropped Q&A guard."""
    for text in CLEAN:
        assert _classify(text) == "pass", (text, _classify(text), review_warnings(text))


def test_holds_secret_and_holds_q_still_block() -> None:
    for text in (
        "holds Secret",
        "holds a Secret",
        "held Secret " + BANNED,
        "holds Q",
        "active Q",
        "cleared for Q",
        "cleared for a Q",
        "cleared for L",
    ):
        assert text_has_banned_term(text), text
        assert review_warnings(text) == [], text


def test_optional_article_mutant_is_killed() -> None:
    """have/with/obtained must require an article before secret."""
    src = (ROOT / "gomjobbar" / "term_scan.py").read_text(encoding="utf-8")
    assert "have|has|with|obtained){_SEP}an?{_SEP}secret" in src
    assert "have|with|obtained)(?:{_SEP}an?)?{_SEP}secret" not in src
    # Behavior: no-article tooling stays clean; article + level word still blocks.
    assert _classify("Worked with secret rotation in Vault") == "pass"
    assert text_has_banned_term("obtained a Secret")
    assert text_has_banned_term("with a Secret")


def test_qa_guard_mutant_is_killed() -> None:
    """The Q/L form must skip Q&A and Q/A and not treat 'current Q results' as a level."""
    src = (ROOT / "gomjobbar" / "term_scan.py").read_text(encoding="utf-8")
    assert "_QL_NOT_QA" in src
    assert "[ql]{_QL_TAIL}" in src
    assert _classify("Held a Q&A session for 200 engineers") == "pass"
    assert _classify("active Q&A forum") == "pass"
    assert _classify("current Q results") == "pass"
    assert text_has_banned_term("holds Q")
    assert text_has_banned_term("active Q")




_SECRET_VERBS = ("holds", "held", "have", "has", "with", "obtained")
_ARTICLES = ("", "a", "an")
_TOOLING_NOUNS = (
    "manager",
    "rotation",
    "scanning",
    "keys",
    "values",
    "store",
    "management",
    "tokens",
    "files",
)
_NO_ARTICLE_VERBS = {"have", "has", "with", "obtained"}
_HOLDS_VERBS = {"holds", "held"}


@pytest.mark.parametrize("verb", _SECRET_VERBS)
@pytest.mark.parametrize("article", _ARTICLES)
@pytest.mark.parametrize("noun", _TOOLING_NOUNS)
def test_verb_level_tooling_class_must_pass(verb: str, article: str, noun: str) -> None:
    """Every verb x article/no-article x tooling noun stays clean (Reviewer + Tester)."""
    mid = f"{article} " if article else ""
    text = f"{verb} {mid}secret {noun} in the platform.".replace("  ", " ")
    assert _classify(text) == "pass", text


@pytest.mark.parametrize("verb", tuple(_HOLDS_VERBS))
def test_holds_secret_without_tooling_still_blocks(verb: str) -> None:
    assert text_has_banned_term(f"{verb} Secret")
    assert text_has_banned_term(f"{verb} a Secret")


@pytest.mark.parametrize("verb", tuple(_NO_ARTICLE_VERBS))
def test_have_with_obtained_need_an_article_to_block(verb: str) -> None:
    assert _classify(f"{verb} Secret") == "pass"
    assert text_has_banned_term(f"{verb} a Secret")


_TIER_FORMS = {
    3: ("3", "III", "iii", "three"),
    4: ("4", "IV", "iv", "four"),
    5: ("5", "V", "v", "five"),
}
_INVESTIGATION_WORDS = ("investigation", "background", "BI")


def _tier_investigation_cases() -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for _digit, forms in _TIER_FORMS.items():
        for form in forms:
            for word in _INVESTIGATION_WORDS:
                rows.append((f"Tier {form} {word}", f"tier-{form}-{word}"))
                rows.append((f"Holds Tier {form}", f"holds-tier-{form}"))
    return rows


@pytest.mark.parametrize(("text", "_id"), _tier_investigation_cases(), ids=lambda v: v if isinstance(v, str) and len(v) < 40 else None)
def test_investigation_tier_numeral_forms_block(text: str, _id: str) -> None:
    """Normalize ordinals once; every numeral form x investigation word hard-blocks."""
    # "Holds Tier {form}" is in the rows twice per form (once per loop of words).
    assert text_has_banned_term(text), text
    assert review_warnings(text) == [], text


def test_hourly_is_pay_except_before_a_quantity_and_unit() -> None:
    assert text_has_banned_term("hourly 120")
    assert text_has_banned_term("$85 hourly")
    assert text_has_banned_term("85 hourly")
    for text in (
        "hourly 100 GB backups",
        "hourly 12 jobs",
        "hourly 12 backups",
    ):
        assert _classify(text) == "pass", text


def test_ql_letter_must_end_the_phrase_or_a_level_word() -> None:
    for text in (
        "Q&A session",
        "current Q roadmap",
        "holds Q items",
        "current Q results",
        "Held a Q&A session for 200 engineers",
    ):
        assert _classify(text) == "pass", text
    for text in ("holds Q", "active Q", "cleared for Q", "cleared for L"):
        assert text_has_banned_term(text), text


def test_dotted_agency_acronyms_are_exact_blocks() -> None:
    for text in (
        "cleared by D.O.E.",
        "cleared by D.C.S.A.",
        "cleared by D.O.D.",
        "cleared by DOE",
        "cleared by DCSA",
    ):
        assert text_has_banned_term(text), text
        assert review_warnings(text) == [], text


def test_m1_magnitude_gate_with_a_unit_that_is_not_excluded() -> None:
    """Kills M1: dropping the magnitude gate would warn on 5-digit bounds + services."""
    from gomjobbar.term_scan import iter_magnitude_ranges

    text = "Handled 12,000 to 15,000 services."
    assert iter_magnitude_ranges(text) == []
    assert _classify(text) == "pass"


def test_n7_instance_qualifier_is_not_the_generic_level_list() -> None:
    """Kills N7: swapping in _LEVEL_QUALIFIER would warn on an ordinary role word."""
    src = (ROOT / "gomjobbar" / "term_scan.py").read_text(encoding="utf-8")
    assert "_INSTANCE_STATUS_QUALIFIER.search(window)" in src
    assert _classify("Ran t3.medium instances in a platform engineering role.") == "pass"
    assert _classify("Ran t3.medium instances during the investigation.") == "warn"


def test_n8_agency_status_qualifier_is_required_for_cleared_at() -> None:
    """Kills N8: dropping dcsa/dod/doe from _STATUS_QUALIFIER would silence this warn."""
    src = (ROOT / "gomjobbar" / "term_scan.py").read_text(encoding="utf-8")
    assert "dcsa|dod|doe" in src or "dod|doe" in src
    for text in ("cleared at DOE", "cleared at DCSA", "cleared at DOD"):
        assert _classify(text) == "warn", (text, _classify(text))
