"""rc-8: surface REVIEW warnings at the chokepoint, tighten amounts and ranges.

How this fails:
- review, score, prepare, distill, or tailor --review lets "Cleared prior to
  joining Acme" or "Tier 3 role" reach a model or a write with no REVIEW line.
- require_clear_for_model stops returning warnings, and those paths stay green.
- a grouped amount under 100k, or a magnitude range without a pay word, passes
  silently. A clean infra line warns or blocks.

Recovery: edit the draft or journal span named in the REVIEW or FAIL line,
then run the command again. Nothing is submitted.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from gomjobbar.intelligence import GomJobbar
from gomjobbar.model_guard import require_clear_for_model
from gomjobbar.review import _complete, review_texts
from gomjobbar.term_scan import (
    answer_is_restricted,
    text_has_banned_term,
)
from tests.test_rc5_paths import JOB, USER, _cli, _offline
from tests.test_rc6_review import CLEAN_JOURNAL, CV, LETTER

ROOT = Path(__file__).resolve().parents[1]
AMBIG_CV = "Cleared prior to joining Acme"
AMBIG_TIER = "Tier 3 role"
PKG = ROOT / "gomjobbar"


class _Stub:
    def __init__(self) -> None:
        self.called: list[str] = []

    def complete(self, prompt: str) -> str:
        self.called.append(prompt)
        return json.dumps({"edits": [], "suggestions": []})


def _journal_with(phrase: str) -> dict:
    journal = json.loads(json.dumps(CLEAN_JOURNAL))
    journal["experiences"][0]["description"] = (
        f"Ran kubernetes clusters. {phrase}."
    )
    journal["experiences"][0]["achievements"] = [
        f"Ran kubernetes clusters. {phrase}."
    ]
    return journal


def test_review_warns_on_ambiguous_cv_and_still_calls_the_model() -> None:
    stub = _Stub()
    report = review_texts(
        cv=CV + f"\n{AMBIG_CV}.\n",
        letter=LETTER,
        journal=CLEAN_JOURNAL,
        job=JOB,
        lm=stub,
        research_note="",
    )
    assert report["status"] in {"PASS", "REVIEW"}, report
    assert report.get("warnings"), report
    assert any(AMBIG_CV in item or "prior" in item.lower() for item in report["warnings"]), report
    assert any("REVIEW:" in item for item in report["warnings"])
    assert stub.called, "review must still call the model on a warning"


def test_review_warns_on_a_tier_role_in_the_letter() -> None:
    stub = _Stub()
    report = review_texts(
        cv=CV,
        letter=LETTER + f" {AMBIG_TIER}.",
        journal=CLEAN_JOURNAL,
        job=JOB,
        lm=stub,
        research_note="",
    )
    assert report["status"] in {"PASS", "REVIEW"}, report
    assert report.get("warnings"), report
    assert any("Tier 3" in item for item in report["warnings"]), report
    assert stub.called


def test_tailor_review_prepare_score_and_distill_surface_the_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """E2E: every CLI path prints a REVIEW line naming the span and exits 0."""
    _offline(monkeypatch)
    journal = _journal_with(AMBIG_CV)
    GomJobbar().update_journal(USER, journal)
    job = json.dumps(JOB)

    out_dir = tmp_path / "tailor"
    code, out = _cli(
        capsys,
        [
            "tailor",
            USER,
            "--job",
            job,
            "--output",
            str(out_dir),
            "--review",
            "--skip-preflight",
        ],
    )
    assert code == 0, out
    assert "REVIEW:" in out, out
    assert "prior" in out.lower(), out
    assert out_dir.exists()

    prep = tmp_path / "prep"
    code, out = _cli(
        capsys,
        ["prepare", USER, "--job", job, "--artifacts-dir", str(prep)],
    )
    assert code == 0, out
    assert "REVIEW:" in out, out
    assert "prior" in out.lower(), out
    assert any(prep.rglob("*"))

    code, out = _cli(capsys, ["score", USER, "--job", job])
    assert code == 0, out
    assert "REVIEW:" in out, out
    assert "prior" in out.lower(), out

    catch_journal = _journal_with("Ran kubernetes")
    catch_journal["raw_catches"] = [
        {
            "subject": "Note from Harbor",
            "body": f"Ran kubernetes clusters. {AMBIG_TIER} on the platform team.",
            "ts": "2026-11-01T00:00:00Z",
        }
    ]
    GomJobbar().update_journal(USER, catch_journal)
    code, out = _cli(capsys, ["distill", USER])
    assert code == 0, out
    assert "REVIEW:" in out, out
    assert "Tier 3" in out, out


def test_dropping_chokepoint_warning_surfacing_is_killed() -> None:
    """Mutant: require_clear_for_model no longer returns review warnings."""
    source = (PKG / "model_guard.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    fn = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "require_clear_for_model"
    )
    called = [
        item
        for item in ast.walk(fn)
        if isinstance(item, ast.Call)
        and isinstance(item.func, ast.Name)
        and item.func.id in {"collect_review_warnings", "review_warnings"}
    ]
    assert called, "require_clear_for_model must collect REVIEW warnings"
    # The return value is what callers record. A `return` of [] would drop them.
    returns = [node for node in fn.body if isinstance(node, ast.Return)]
    assert returns, "require_clear_for_model must return warnings"
    last = returns[-1]
    assert not (
        isinstance(last.value, ast.Constant) and last.value.value in (None, [])
    ), "require_clear_for_model must not drop warning surfacing"

    warns = require_clear_for_model(f"{AMBIG_CV}. Ran kubernetes.")
    assert warns, "chokepoint must return a REVIEW warning for a qualified span"
    assert any("REVIEW:" in item for item in warns)


def test_every_model_call_site_goes_through_the_guarded_chokepoint() -> None:
    """Every _dspy_call / review._complete must go through require_clear_for_model."""
    dspy_calls = 0
    complete_calls = 0
    for path in PKG.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = _call_name(node)
            if name == "_dspy_call" or name.endswith("._dspy_call"):
                dspy_calls += 1
                has_inputs = any(kw.arg == "inputs" for kw in node.keywords)
                extra_positional = len(node.args) > 2
                assert has_inputs or extra_positional, f"{path}:{node.lineno} _dspy_call missing inputs"
            if name == "_complete":
                complete_calls += 1
    source = (PKG / "review.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    complete_fn = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_complete"
    )
    called = [
        item
        for item in ast.walk(complete_fn)
        if isinstance(item, ast.Call) and _call_name(item) == "require_clear_for_model"
    ]
    assert called, "review._complete must call require_clear_for_model"
    assigned = [
        item
        for item in ast.walk(complete_fn)
        if isinstance(item, ast.Assign)
        and isinstance(item.value, ast.Call)
        and _call_name(item.value) == "require_clear_for_model"
    ]
    assert assigned, "review._complete must record warnings from the chokepoint"
    assert dspy_calls >= 4
    assert complete_calls >= 1


def _call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr if node.func.attr == "_dspy_call" else f"x.{node.func.attr}"
    return ""


def test_grouped_and_shaped_amounts_are_restricted_without_a_threshold() -> None:
    """Kills the scale, 5+ digit, grouping, and 401k-skip mutants."""
    assert answer_is_restricted("Degree", "50k")
    assert answer_is_restricted("Degree", "85k")
    assert answer_is_restricted("Degree", "99,500")
    assert answer_is_restricted("Degree", "85,000")
    assert answer_is_restricted("Degree", "1,000")
    assert answer_is_restricted("Degree", "185000")
    assert answer_is_restricted("Degree", "10000")
    assert answer_is_restricted("Degree", "$50")
    assert not answer_is_restricted("Education", "2019")
    assert not answer_is_restricted("Education", "401k")
    assert not answer_is_restricted("Location", "94107")
    assert not answer_is_restricted("Start date", "2 weeks")
    assert not answer_is_restricted("Years of experience", "10")
    assert answer_is_restricted("Years of experience", "50k")


def test_dcsa_cleared_is_an_exact_block_and_prior_ts_blocks() -> None:
    """Lead rc-9: exact abbreviated-level prior wording and agency-cleared forms block."""
    assert text_has_banned_term("DCSA cleared")
    assert text_has_banned_term("cleared DCSA")
    assert text_has_banned_term("prior TS")
    assert text_has_banned_term("prior TS work at Harbor.")
    assert text_has_banned_term("cleared by DCSA")
    assert text_has_banned_term("cleared by DOD")
    assert text_has_banned_term("cleared by DOE")


def test_tier_5_support_lookahead_is_required() -> None:
    """Kills a mutant that drops the Tier 5 support exemption (M15)."""
    from gomjobbar.term_scan import pay_range_review_warnings, text_has_banned_term

    for text in (
        "Tier 5 support for the platform.",
        "Tier 5 engineer on the platform.",
    ):
        assert not text_has_banned_term(text), text
        assert pay_range_review_warnings(text) == [], text
    assert text_has_banned_term("Tier 5")
    assert text_has_banned_term("Holds Tier 5")


def test_complete_still_returns_the_model_text() -> None:
    class Stub:
        def complete(self, prompt: str) -> str:
            return "ok"

    assert _complete(Stub(), "JOB salary 185000 per year\nJOURNAL clean kubernetes", CV) == "ok"
