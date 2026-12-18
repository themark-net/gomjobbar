"""rc-5 review/distill chokepoint, scan classes, and Lead REVIEW warnings.

How this fails:
- review or distill sends unrestricted journal or catch text to a model.
- a held-out leak class is still a miss, or a cost metric is a false FAIL.
- a bare k-range with no pay word blocks a write or exits nonzero.
- a model call site is added without inputs for the pre-model scan.

Recovery: edit the journal or catch, then run the command again.
Nothing is submitted.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.draft_sources import draft_context, model_input_restricted_source
from gomjobbar.intelligence import GomJobbar
from gomjobbar.model_guard import RestrictedModelInput, require_clear_for_model
from gomjobbar.term_scan import (
    package_restricted_source,
    pay_range_review_warnings,
    text_has_banned_term,
    text_has_compensation_amount,
    text_has_level_wording,
)

_CORPUS = Path(__file__).resolve().parent / "fixtures"


def _corpus_lines(name: str) -> list[str]:
    lines = []
    for raw in (_CORPUS / name).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            lines.append(line)
    return lines

USER = "fixture-user"
URL = "https://jobs.example.test/northwind/platform-1"
JOB = {
    "title": "Platform Engineer",
    "company": "Northwind",
    "description": "Run kubernetes and terraform for the platform team.",
    "requirements": "kubernetes, terraform",
    "url": URL,
}
ROOT = Path(__file__).resolve().parents[1]


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")


def _base_journal(**extra: object) -> dict:
    journal: dict = {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor Labs",
                "description": "Ran kubernetes clusters with terraform for 40 services.",
                "achievements": ["Ran kubernetes clusters with terraform for 40 services."],
                "skills": ["kubernetes", "terraform"],
            }
        ],
        "skills": ["kubernetes"],
        "applications": [],
    }
    journal.update(extra)
    return journal


def _cli(capsys: pytest.CaptureFixture[str], argv: list[str]) -> tuple[int, str]:
    code = main_cli(argv)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


# --- held-out leak classes (invented strings, not Tester's corpus) ---

CLASS_HITS = [
    # Currency code split from the amount by quotes.
    'Compensation is USD "185000" base.',
    "Quoted figure USD '140000' for the role.",
    # Approximate-magnitude phrase next to a comp word.
    "Comp in the mid 100s at the last role.",
    "Total compensation around the mid 100s.",
    # Pay word plus a spelled magnitude idiom.
    "Paid six figures for platform work.",
    "Earned six figures last year.",
    # Currency amount next to equity-grant wording.
    "Equity grant of $50k on joining.",
    "RSU grant of $50,000.",
    # Investigation-tier tokens beyond T-5 (Tier 3-5).
    "Holds Tier 3",
    "Completed a Tier 4 investigation",
    "Holds Tier 5",
    "T-5 background investigation",
    "Holds T-5",
    "Assigned T-5 last year.",
    "Worked on acme/t5_tools in the lab.",
    "T-5 BI renewal",
    "T-3 background investigation",
    "T-4 BI renewal",
    # Background-form names.
    "Completed an SF-86 last year.",
    "Logged into e-QIP for the packet.",
    "NBIS account used for the investigation.",
    # Standalone prior-cleared wording.
    "Previously cleared for a government program.",
    "Was cleared in a prior role.",
    # Dotted S.C.I. plus eligible.
    "S.C.I. eligible for the program.",
    "Eligible for S.C.I.",
    # Hyphen/underscore-joined level phrases, including a repo slug.
    "Worked on acme/ts_sci_tools in the lab.",
    "Owned acme/top_secret utilities.",
    "Held ts-sci access.",
    # Combining accents inside pay words (NFKD).
    "salar\u0301y 185000 at the last role.",
    # Digit-for-letter swaps next to digits only.
    "Base salary 185O00 at Harbor.",
    "Salary 18I500 documented.",
    # Leading letter-digit fold: no real leading digits exist until O/I/l is mapped.
    "Base salary I0k at Harbor.",
]

CLASS_PASSES = [
    "Tier 1 support for the kubernetes platform.",
    "Ran t3.medium instances in the platform account.",
    "payment service handling $10M/day",
    "target 99.9 SLO",
    "ctc of 50 pods",
    "bugs being cleared from the backlog",
    "items being cleared through customs",
    "Tickets cleared after the incident",
    "Cut AWS spend by $400k",
    "Managed a $5,000 budget",
    "Built a 401k salary-deferral calculator",
    "Managed 12,000 Kubernetes nodes.",
    "Ported the service from JS to TS.",
    "Scientific computing on the cluster.",
]


@pytest.mark.parametrize("text", CLASS_HITS)
def test_held_out_classes_are_hits(text: str) -> None:
    assert text_has_banned_term(text), text


@pytest.mark.parametrize("text", CLASS_PASSES)
def test_held_out_class_neighbors_still_pass(text: str) -> None:
    assert not text_has_banned_term(text), text
    assert pay_range_review_warnings(text) == [], text


@pytest.mark.parametrize("text", _corpus_lines("must-pass.txt"))
def test_must_pass_corpus_does_not_block_or_warn(text: str) -> None:
    assert not text_has_banned_term(text), text
    assert pay_range_review_warnings(text) == [], text


@pytest.mark.parametrize("text", _corpus_lines("must-warn.txt"))
def test_must_warn_corpus_warns_and_does_not_block(text: str) -> None:
    assert not text_has_banned_term(text), text
    warns = pay_range_review_warnings(text)
    assert warns, text
    assert any("REVIEW:" in item for item in warns), warns


def _corpus_class_rows() -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for cls, name in (("pass", "must-pass.txt"), ("warn", "must-warn.txt"), ("block", "must-block.txt")):
        for line in _corpus_lines(name):
            rows.append((cls, line))
    return rows


@pytest.mark.parametrize(("cls", "text"), _corpus_class_rows(), ids=lambda v: v if isinstance(v, str) and len(v) > 8 else None)
def test_corpus_class_is_exact(cls: str, text: str) -> None:
    """Each fixture line has one class. Reclassification requires a fixture edit."""
    banned = text_has_banned_term(text)
    warns = pay_range_review_warnings(text)
    if cls == "block":
        assert banned, text
        assert warns == [], (text, warns)
    elif cls == "warn":
        assert not banned, text
        assert warns, text
        assert any("REVIEW:" in item for item in warns), warns
    else:
        assert not banned, text
        assert warns == [], (text, warns)


def test_401k_skip_stays_a_pass_next_to_a_pay_word() -> None:
    """Kills a mutant that drops the 401k skip near a pay word."""
    line = "Built a 401k salary-deferral calculator"
    assert not text_has_banned_term(line)
    assert "401k" in line.lower()
    assert "salary" in line.lower()


def test_ats_evidence_substring_of_clean_spend_sentence_is_not_a_hit() -> None:
    resume = "Cut AWS spend by $400k while running kubernetes.\n"
    package = {
        "targeted_resume_md": resume,
        "cover_letter_draft": "I want the platform role at Northwind.\n",
        "fact_sheet_draft": "",
        "ats_audit": {
            "matched": [
                {
                    "term": "cost",
                    "display": "cost",
                    "evidence": 'Quoted impact: $400k YoY.',
                }
            ],
            "missing": [],
            "recommendations": [],
        },
        "ats_audit_md": "Evidence: Quoted impact: $400k YoY.",
    }
    assert not text_has_banned_term(resume)
    assert package_restricted_source(package, JOB) == ""


# --- Lead REVIEW warnings ---

def test_bare_k_range_and_low_ns_are_warnings_not_hits() -> None:
    for text in ("between 180 and 200k", "the low 190s this quarter", "the high 180s"):
        assert not text_has_compensation_amount(text), text
        assert not text_has_banned_term(text), text
        warns = pay_range_review_warnings(text)
        assert warns, text
        assert any("REVIEW:" in item and "pay-range shape" in item for item in warns)
        assert any(span in item for item in warns for span in ("180", "190s", "180s") if span in text)


def test_salary_in_the_low_190s_is_still_a_hit() -> None:
    text = "salary in the low 190s"
    assert text_has_banned_term(text)
    assert pay_range_review_warnings(text) == []


def test_tailor_prints_review_warning_and_still_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    journal = _base_journal()
    journal["experiences"][0]["description"] = "Served between 180 and 200k on kubernetes."
    journal["experiences"][0]["achievements"] = [
        "Served between 180 and 200k on kubernetes."
    ]
    GomJobbar().update_journal(USER, journal)
    out_dir = tmp_path / "out"
    code, out = _cli(
        capsys,
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out_dir), "--skip-preflight"],
    )
    assert code == 0, out
    assert "REVIEW:" in out
    assert "between 180 and 200k" in out.lower() or "180 and 200k" in out
    assert out_dir.exists()
    blob = "\n".join(p.read_text(errors="replace") for p in out_dir.rglob("*") if p.is_file())
    assert "200k" in blob


# --- skills and role-blob pre-model mutants ---

def test_restricted_matching_skill_blocks_tailor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    called = []

    def boom(*_a, **_k):
        called.append(True)
        raise AssertionError("model was called on a restricted skill")

    monkeypatch.setattr("gomjobbar.intelligence.GomJobbar._dspy_call", boom)
    job = dict(JOB)
    job["description"] = "Run kubernetes. TS/SCI eligible candidates preferred."
    journal = _base_journal(skills=["kubernetes", "TS/SCI eligible"])
    ctx = draft_context(journal, job)
    assert ctx["restricted_source"] == "model_input"
    GomJobbar().update_journal(USER, journal)
    out_dir = tmp_path / "out"
    code, out = _cli(
        capsys,
        ["tailor", USER, "--job", json.dumps(job), "--output", str(out_dir), "--skip-preflight"],
    )
    assert code == 1, out
    assert "FAIL:" in out
    assert "model_input" in out
    assert not called
    assert not out_dir.exists() or not any(out_dir.rglob("*"))


def test_restricted_role_description_is_scanned_even_when_achievements_are_clean() -> None:
    journal = _base_journal()
    journal["experiences"][0]["achievements"] = ["Ran kubernetes clusters for 40 services."]
    journal["experiences"][0]["description"] = "Negotiated salary 185000 while running kubernetes."
    ctx = draft_context(journal, JOB)
    assert ctx["restricted_source"] == "model_input"


def test_restricted_per_role_skill_is_scanned_on_clean_role_text() -> None:
    journal = _base_journal()
    journal["experiences"][0]["skills"] = ["kubernetes", "TS/SCI eligible"]
    ctx = draft_context(journal, JOB)
    assert ctx["restricted_source"] == "model_input"


# --- review path ---

def test_review_uses_allowlisted_context_and_drops_a_nonmatching_role(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _offline(monkeypatch)
    from gomjobbar.review import _prompt, review_artifacts

    journal = _base_journal()
    journal["experiences"].append(
        {
            "title": "Sales Advisor",
            "company": "Other Co",
            "description": "Quoted salary 185000 to candidates.",
            "achievements": ["Quoted salary 185000 to candidates."],
            "skills": [],
        }
    )
    art = tmp_path / "art"
    art.mkdir()
    (art / "tailored_resume.md").write_text(
        "# Alex\n\n## Experience\n- Ran kubernetes clusters with terraform for 40 services.\n",
        encoding="utf-8",
    )
    (art / "cover_letter.md").write_text("I want the platform role at Northwind.\n", encoding="utf-8")
    prompt = _prompt(
        (art / "tailored_resume.md").read_text(encoding="utf-8"),
        (art / "cover_letter.md").read_text(encoding="utf-8"),
        journal,
        JOB,
        "",
    )
    assert "Harbor Labs" in prompt or "Platform Engineer" in prompt
    assert "185000" not in prompt
    assert "Other Co" not in prompt
    report = review_artifacts(art, job=JOB, journal=journal, heuristic=True)
    assert report["status"] in {"PASS", "REVIEW"}
    blob = (art / "review.json").read_text(encoding="utf-8") + (art / "review.md").read_text(encoding="utf-8")
    assert "185000" not in blob
    assert "Quoted salary" not in blob


def test_review_fails_closed_before_the_model_on_restricted_matching_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _offline(monkeypatch)
    from gomjobbar import review as review_mod

    called = []

    def boom(*_a, **_k):
        called.append(True)
        raise AssertionError("review model was called on restricted journal text")

    monkeypatch.setattr(review_mod, "_complete", boom)
    journal = _base_journal()
    journal["experiences"][0]["description"] = "Negotiated salary 185000 while running kubernetes."
    journal["experiences"][0]["achievements"] = [
        "Negotiated salary 185000 while running kubernetes."
    ]
    art = tmp_path / "art"
    art.mkdir()
    (art / "tailored_resume.md").write_text(
        "# Alex\n\n- Ran kubernetes clusters with terraform for 40 services.\n",
        encoding="utf-8",
    )
    (art / "cover_letter.md").write_text("I want the platform role.\n", encoding="utf-8")
    report = review_mod.review_artifacts(art, job=JOB, journal=journal, heuristic=False, local_required=True)
    assert report["status"] == "FAIL"
    assert report.get("recovery")
    assert "model_input" in report["recovery"]
    assert not called
    blob = (art / "review.json").read_text(encoding="utf-8")
    assert "185000" not in blob


# --- distill path ---

def test_distill_skips_a_restricted_catch_and_does_not_call_the_model(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _offline(monkeypatch)
    called = []

    def boom(*_a, **_k):
        called.append(True)
        raise AssertionError("distill model was called on restricted catch text")

    monkeypatch.setattr("gomjobbar.intelligence.GomJobbar._dspy_call", boom)
    journal = _base_journal(
        raw_catches=[
            {
                "subject": "Note",
                "body": "Configured ceph at Harbor Labs last week.",
                "ts": "2026-11-01T00:00:00Z",
            },
            {
                "subject": "Comp note",
                "body": "salary 185000 at Harbor Labs for the last role.",
                "ts": "2026-11-02T00:00:00Z",
            },
        ]
    )
    GomJobbar().update_journal(USER, journal)
    report = GomJobbar().distill_catches(USER, dry_run=True, apply=False)
    assert report["status"] == "FAIL"
    assert report.get("recovery")
    assert not called
    proposed = json.dumps(report.get("proposed_new_experiences") or [])
    assert "185000" not in proposed
    assert any("Harbor" in str(row.get("company") or "") or "ceph" in json.dumps(row).lower()
               for row in report.get("proposed_new_experiences") or []) or report.get("errors")
    code, out = _cli(capsys, ["distill", USER])
    assert code == 1, out
    assert "FAIL:" in out


def test_distill_heuristic_fallback_does_not_copy_restricted_raw_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _offline(monkeypatch)
    journal = _base_journal(
        raw_catches=[
            {
                "subject": "Comp",
                "body": "setup a cluster; salary 185000 at Harbor Labs",
                "ts": "2026-11-01T00:00:00Z",
            }
        ]
    )
    GomJobbar().update_journal(USER, journal)
    report = GomJobbar().distill_catches(USER, dry_run=True, apply=False)
    assert report["status"] == "FAIL"
    assert report.get("proposed_new_experiences") == []
    assert "185000" not in json.dumps(report)


def test_autorun_does_not_crash_on_a_restricted_catch(monkeypatch: pytest.MonkeyPatch) -> None:
    _offline(monkeypatch)
    from gomjobbar.ui.autorun import ingest_inbound

    journal = _base_journal(
        raw_catches=[
            {
                "subject": "Comp",
                "body": "salary 185000 at Harbor Labs",
                "ts": "2026-11-01T00:00:00Z",
            }
        ]
    )
    engine = GomJobbar()
    engine.update_journal(USER, journal)
    result = ingest_inbound(engine, USER)
    assert result["distill"]["status"] == "FAIL"
    assert result["distill"].get("recovery")


# --- chokepoint ---

def test_dspy_call_requires_inputs_and_scans_them() -> None:
    jb = GomJobbar()
    with pytest.raises(TypeError, match="missing inputs"):
        jb._dspy_call("assess_job_fit", lambda: "no")
    with pytest.raises(RestrictedModelInput):
        jb._dspy_call("assess_job_fit", lambda: "no", inputs=["salary 185000 at Harbor"])
    require_clear_for_model("Ran kubernetes clusters.")


def test_every_model_call_site_goes_through_the_guard() -> None:
    """A new _dspy_call or review _complete caller must pass text through the scan."""
    pkg = ROOT / "gomjobbar"
    dspy_calls = 0
    complete_calls = 0
    for path in pkg.rglob("*.py"):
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
    source = (pkg / "review.py").read_text(encoding="utf-8")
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
    guard = called[0]
    # Scanning the whole prompt (which embeds json.dumps(job)) is the rc-6 mutant.
    assert not (
        len(guard.args) == 1
        and isinstance(guard.args[0], ast.Name)
        and guard.args[0].id == "prompt"
        and not guard.keywords
    ), "require_clear_for_model must not scan the whole review prompt"
    assert dspy_calls >= 4
    assert complete_calls >= 1


def _call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr if node.func.attr == "_dspy_call" else f"x.{node.func.attr}"
    return ""


# --- applications list mixed rows ---

def test_applications_list_prints_clean_rows_then_fails_on_unparseable(
    capsys: pytest.CaptureFixture[str],
) -> None:
    journal = _base_journal(
        applications=[
            {
                "id": "app_clean",
                "url": "https://jobs.example.test/clean",
                "title": "Clean role",
                "stage": "submitted",
                "submitted_at": "2026-01-30T15:00:00+00:00",
                "updated_at": "2026-01-30T15:00:00+00:00",
            },
            {
                "id": "app_bad",
                "url": "https://jobs.example.test/bad",
                "title": "Bad role",
                "stage": "submitted",
                "submitted_at": "not-a-date",
                "updated_at": "2026-01-30T15:00:00+00:00",
            },
        ]
    )
    GomJobbar().update_journal(USER, journal)
    code, out = _cli(capsys, ["applications", "list", USER])
    assert code == 1, out
    clean_at = out.find("https://jobs.example.test/clean")
    fail_at = out.find("FAIL:")
    bad_at = out.find("https://jobs.example.test/bad")
    assert clean_at != -1
    assert fail_at != -1
    assert bad_at != -1
    assert clean_at < fail_at
    assert "Nothing was sent" in out or "Nothing was sent." in out

def test_pre_model_scan_flags_a_restricted_sourced_answer() -> None:
    """Backstop if an allowed label with a restricted value is already in context."""
    assert (
        model_input_restricted_source(
            [],
            [{"label": "Education", "value": "salary 185000"}],
            [],
        )
        == "model_input"
    )


def test_fold_amount_letters_is_required_for_a_leading_homoglyph() -> None:
    """Kills K2: dropping _fold_amount_letters must miss an I/O/l at the start of an amount."""
    from gomjobbar.term_scan import _fold_amount_letters, _pay_text, text_has_banned_term

    text = "Base salary I0k at Harbor."
    assert "10k" in _pay_text(text)
    assert _fold_amount_letters("I0k") == "10k"
    assert text_has_banned_term(text)


def test_bare_between_k_on_both_bounds_is_a_warning() -> None:
    text = "Served between 180k and 200k."
    assert not text_has_compensation_amount(text)
    assert not text_has_banned_term(text)
    warns = pay_range_review_warnings(text)
    assert warns
    assert any("between 180k and 200k" in item for item in warns)


def test_prior_cleared_wording_matches_when_cleared_comes_first() -> None:
    assert text_has_level_wording("cleared previously for a government program")
    assert text_has_level_wording("cleared-previously in that role")
    assert not text_has_level_wording("Cleared 2,000 tickets")
    assert not text_has_level_wording("Tickets cleared after the incident")
    assert not text_has_level_wording("cleared after the deploy")


def test_hyphen_joined_level_phrases_are_hits_including_repo_slugs() -> None:
    assert text_has_level_wording("access-to-classified-data")
    assert text_has_level_wording("currently-cleared engineer")
    assert text_has_banned_term("acme/access-to-classified")
    assert text_has_banned_term("acme/currently-cleared")
    assert text_has_banned_term("single-scope-background-investigation")
