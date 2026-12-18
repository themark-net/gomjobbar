"""rc-5 allowlist anchors (Decision 0030 amendment).

How this fails:
- A pay label that starts with an allowed prefix (relocation, right to work)
  is sourced, and a bare amount such as 185k reaches the model or a draft file.
- The label Education is denied even though Decision 0030 allows it.
- A trailing .* on an allowlist category is restored and the four pay labels
  or a suffix without a deny word start being sourced again.

Recovery: edit the journal saved answer, then run the command again.
Nothing is submitted.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.draft_sources import draft_context, matching_answers
from gomjobbar.intelligence import GomJobbar
from gomjobbar.term_scan import (
    _ANSWER_ALLOWLIST,
    answer_category_allowed,
    answer_is_restricted,
    text_has_banned_term,
    text_has_level_wording,
)

USER = "fixture-user"
URL = "https://jobs.example.test/northwind/platform-1"
JOB = {
    "title": "Platform Engineer",
    "company": "Northwind",
    "description": "Run kubernetes and terraform for the platform team.",
    "requirements": "kubernetes, terraform",
    "url": URL,
}

# Reviewer B1: these prefixes used to match because of a trailing .*
PAY_PREFIX_LABELS = [
    "relocation_expected_amount",
    "Relocation (target)",
    "Right to work and expected total",
    "Willing to relocate, and minimum acceptable",
]
# No deny word in the suffix. A restored trailing .* would source this and
# leak the bare amount, because 185k has no pay context on its own.
STAR_SUFFIX_LABELS = [
    "Willing to relocate if asked",
    "Right to work in this region",
]
BARE_AMOUNT = "185k"


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")


def _journal(fields: list[tuple[str, str]]) -> dict:
    return {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor Labs",
                "description": "Ran kubernetes clusters with terraform for 40 services.",
                "achievements": [],
                "skills": ["kubernetes", "terraform"],
            }
        ],
        "skills": ["kubernetes"],
        "applications": [
            {
                "url": URL,
                "host": "jobs.example.test",
                "pages": [
                    {
                        "url": URL,
                        "fields": [{"label": lab, "value": val} for lab, val in fields],
                    }
                ],
            }
        ],
    }


@pytest.mark.parametrize("label", PAY_PREFIX_LABELS)
def test_pay_prefix_labels_are_denied(label: str) -> None:
    assert not answer_category_allowed(label)
    assert answer_is_restricted(label, BARE_AMOUNT)
    assert answer_is_restricted(label, "Yes")


def test_education_label_is_allowed() -> None:
    assert answer_category_allowed("Education")
    assert not answer_is_restricted("Education", "B.S. Computer Science")
    assert answer_is_restricted("Education", "salary 185000")


def test_allowlist_has_no_free_suffix() -> None:
    """A trailing .* on relocate or right-to-work must not be present.

    Restoring it is the mutant this test is written to kill, together with
    test_star_suffix_without_deny_word_is_not_sourced and the E2E cases.
    """
    source = _ANSWER_ALLOWLIST.pattern
    for stem in (
        "authori[sz]ed\\s+to\\s+work.*",
        "right\\s+to\\s+work.*",
        "sponsorship.*",
        "relocat(?:e|ion).*",
        "relocate.*",
        "relocation.*",
    ):
        assert stem not in source, stem


@pytest.mark.parametrize("label", [*PAY_PREFIX_LABELS, *STAR_SUFFIX_LABELS])
def test_bare_amount_on_prefix_label_never_reaches_context_or_files(
    label: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    fields = [(label, BARE_AMOUNT), ("Work setup", "Remote desk")]
    journal = _journal(fields)
    labels = [row["label"] for row in matching_answers(journal, JOB)]
    assert labels == ["Work setup"], labels
    ctx = draft_context(journal, JOB)
    assert ctx["restricted_source"] == ""
    assert BARE_AMOUNT not in ctx["text"]
    assert "185k" not in ctx["text"].lower()
    GomJobbar().update_journal(USER, journal)
    out_dir = tmp_path / "out"
    code = main_cli(["tailor", USER, "--job", json.dumps(JOB), "--output", str(out_dir), "--skip-preflight"])
    capsys.readouterr()
    assert code == 0
    assert out_dir.exists()
    blob = "\n".join(p.read_text(errors="replace") for p in out_dir.rglob("*") if p.is_file())
    assert BARE_AMOUNT not in blob
    assert "185k" not in blob.lower()
    assert "Remote desk" in blob


@pytest.mark.parametrize("label", STAR_SUFFIX_LABELS)
def test_star_suffix_without_deny_word_is_not_sourced(label: str) -> None:
    """Kills a mutant that restores trailing .* on relocate or right to work.

    The suffix has no deny word, and 185k is not pay-shaped on its own, so
    only the missing .* keeps this answer out of draft_context.
    """
    assert not answer_category_allowed(label)
    assert answer_is_restricted(label, BARE_AMOUNT)
    journal = _journal([(label, BARE_AMOUNT), ("Work setup", "Remote desk")])
    ctx = draft_context(journal, JOB)
    assert label not in ctx["text"]
    assert BARE_AMOUNT not in ctx["text"]


def test_deny_wins_over_a_widened_allowlist(monkeypatch: pytest.MonkeyPatch) -> None:
    """Deny words still block the Reviewer labels if a trailing .* is restored.

    This is the test that kills a mutant that drops the deny list, which is
    otherwise equivalent while the allowlist stays exact.
    """
    import re

    import gomjobbar.term_scan as ts

    wide = re.compile(
        r"^(?:relocation|right\s+to\s+work|willing\s+to\s+relocate).*$",
        re.IGNORECASE,
    )
    monkeypatch.setattr(ts, "_ANSWER_ALLOWLIST", wide)
    for label in PAY_PREFIX_LABELS:
        assert ts.answer_is_restricted(label, BARE_AMOUNT), label
        assert not ts.answer_category_allowed(label), label


def test_ts_scl_homoglyph_is_level_wording() -> None:
    assert text_has_level_wording("Holds TS/SCl")
    assert not text_has_banned_term("SCSS")
    assert not text_has_banned_term("scientific computing on the cluster")
