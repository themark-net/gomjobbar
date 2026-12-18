"""rc-4 structural B2 (Decision 0030). Visible variant set only.

How this fails:
- A saved answer outside the allowlist reaches a draft or the model context.
- Restricted journal text reaches a model call before the post-scan.
- A bare metric (12,000 nodes, 50k users) fails a clean resume, or a pay
  amount with pay context passes.
- A bare TS in a language list fails, or a level phrase passes.

Recovery: edit the journal role, skill, or saved answer named in the FAIL
line, then run the command again. Nothing is submitted. A held-out corpus is
owned by Tester and is not in this repo.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from gomjobbar.applications import _public, format_operator_stamp
from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.draft_sources import draft_context, matching_answers
from gomjobbar.fact_sheet import build_fact_sheet
from gomjobbar.intelligence import GomJobbar
from gomjobbar.term_scan import (
    answer_category_allowed,
    answer_is_restricted,
    fact_sheet_scan_text,
    package_restricted_source,
    text_has_banned_term,
    text_has_compensation_amount,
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

PAY_HITS = [
    "current salary 185000.",
    "TC 240000.",
    "Paid 190000.",
    "base: 185.",
    "185000 annually",
    "earned 185000 per year",
    "USD185000",
    "EUR150000",
    "150000EUR",
    "185 kUSD",
    "185k\u20ac",
    "$90 an hour",
    "190 thousand a year",
    "one hundred eighty-five thousand",
    "target 180 to 200 thousand",
    "salary 180 to 200 thousand",
    "target 180-200k",
    "INR 1850000",
    "Rs 18,50,000",
    "25 LPA",
    "1.85 lakh",
    "2 crore",
    "15k a month",
    "$1,500/day",
    "made 185000 last year",
    "got_185k_salary",
    "1.2M TC",
    "185k base",
    "OTE $250k",
    "about 190 grand",
    "CHF 140'000",
    "\u00a595,000",
]
PAY_PASS = [
    "Managed 12,000 Kubernetes nodes.",
    "Served 50k users",
    "Ran kubernetes at 100k req/s",
    "Maintained 99.95% uptime for 10,000 tenants",
    "Built base images for 300 services",
    "Cut error rate from 5% to 1%",
    "Cleared 2,000 tickets",
    "Grew throughput 20k to 80k rps",
    "Code base of 400 repos",
    "rewards program with 2 million members",
    "Raised a $2M seed round",
    "Managed a $5,000 budget",
    "Saved $2M in cloud costs",
    "Cut AWS spend by $400k",
    "Rate limiting at 500 rps",
    "Handled 1,200 incidents per year",
    "Processed 2M events per day",
    "Python 3.12, 2019 - 2023",
    "Port 8443, IPv4 10.0.0.1",
    "401k plan admin tooling",
    "Base salary not discussed",
    "Made 40 pull requests to the CI repo",
    "Paid down 30 items of tech debt",
    # C10: percent skip. "pay" is nearby, so dropping the % skip must FAIL this line.
    "Raised pay equity coverage to 95%",
    "The pay tool flagged a 12 percent drop.",
    # C11: year skip. "pay" is nearby, so dropping the year skip must FAIL this line.
    "Joined the pay platform team in 2021",
    "Built the pay ledger in 2019",
    # C13: clause split. "pay" is in the previous sentence; 12,000 must stay a metric.
    "Improved pay tooling. Managed 12,000 Kubernetes nodes.",
    "Described pay bands in the handbook. Served 50k users.",
]
LEVEL_HITS = [
    "Active Secret",
    "Interim Secret",
    "DOE Q",
    "DOE L",
    "NATO Secret",
    "Secret eligibility",
    "Single Scope Background Investigation",
    "T-5 investigation",
    "\u1d1b\u1d0f\u1d18 s\u1d07\u1d04\u0280\u1d07\u1d1b",
    "t0p secret",
    "S3cret eligible",
    "TS eligible",
    "I hold an active TS",
    "TS w/ poly",
    "SCI eligible",
    "TS/SCI",
    "T.S./S.C.I.",
    "Secret (active)",
    "\u03a4\u03a3/SCI",
    "Q-level access",
    "currently cleared",
]
LEVEL_PASS = [
    "Migrated the frontend from JS to TS",
    "Languages: Go, Python, TS",
    "TS and JS",
    "TS, JS",
    "React + TS",
    "Wrote TypeScript (TS) tooling",
    "Kubernetes Secrets",
    "Secret management with Vault",
    "Cleared the queue",
    "Paged on-call cleared alerts",
    "TS-based timestamps (ts) column",
    "SCSS",
]


@pytest.mark.parametrize("text", PAY_HITS)
def test_pay_with_context_is_restricted(text: str) -> None:
    assert text_has_compensation_amount(text), text


@pytest.mark.parametrize("text", PAY_PASS)
def test_metric_without_pay_context_passes(text: str) -> None:
    assert not text_has_banned_term(text), text


@pytest.mark.parametrize("text", LEVEL_HITS)
def test_level_wording_is_restricted(text: str) -> None:
    assert text_has_level_wording(text), text


@pytest.mark.parametrize("text", LEVEL_PASS)
def test_language_ts_passes(text: str) -> None:
    assert not text_has_banned_term(text), text


DENIED_ANSWERS = [
    ("Anything else?", "Yes, DOE L"),
    ("Anything else?", "Active Secret"),
    ("Anything else?", "Remote desk"),
    ("compensation_expectations", "negotiable"),
    ("desired_salary", "190 thousand"),
    ("Gehaltsvorstellung", "190 Tausend"),
    ("Salario deseado", "ciento noventa mil"),
    ("\u5e0c\u671b\u5e74\u53ce", "1900\u4e07\u5186"),
    ("Notes", "190000"),
    ("What are your expectations?", "around 190 thousand"),
    ("Work authorization and salary", "US citizen"),
]
ALLOWED_ANSWERS = [
    ("Years of experience", "12"),
    ("Work authorization", "US citizen"),
    ("work_authorization", "Authorized"),
    ("Willing to relocate?", "Yes"),
    ("Start date", "2026-01-05"),
    ("LinkedIn URL", "https://www.example.test/in/alex"),
    ("Work setup", "Remote desk"),
    ("Location", "Portland, OR"),
    ("Education", "B.S. Computer Science"),
]


@pytest.mark.parametrize(("label", "value"), DENIED_ANSWERS)
def test_answer_default_deny(label: str, value: str) -> None:
    assert answer_is_restricted(label, value)


@pytest.mark.parametrize(("label", "value"), ALLOWED_ANSWERS)
def test_allowlisted_answer_is_sourced(label: str, value: str) -> None:
    assert answer_category_allowed(label)
    assert not answer_is_restricted(label, value)


def test_allowlisted_label_with_restricted_value_is_still_blocked() -> None:
    assert answer_is_restricted("Work setup", "Remote, salary 185000")
    assert answer_is_restricted("Location", "DOE Q site")


def _journal(description: str, fields: list[tuple[str, str]] | None = None) -> dict:
    journal: dict = {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor Labs",
                "description": description,
                "achievements": [],
                "skills": ["kubernetes", "terraform"],
            }
        ],
        "skills": ["kubernetes"],
    }
    if fields:
        journal["applications"] = [
            {
                "url": URL,
                "host": "jobs.example.test",
                "pages": [{"url": URL, "fields": [{"label": lab, "value": val} for lab, val in fields]}],
            }
        ]
    return journal


def test_free_text_answer_never_reaches_context_or_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Sociable: the matching application page is force-sourced, yet only the allowlisted row is used."""
    _offline(monkeypatch)
    fields = [("Anything else?", "Yes, DOE L"), ("desired_salary", "190000"), ("Work setup", "Remote desk")]
    journal = _journal("Ran kubernetes clusters with terraform for 40 services.", fields)
    labels = [row["label"] for row in matching_answers(journal, JOB)]
    assert labels == ["Work setup"]
    ctx = draft_context(journal, JOB)
    assert "DOE L" not in ctx["text"] and "190000" not in ctx["text"]
    assert ctx["restricted_source"] == ""
    GomJobbar().update_journal(USER, journal)
    out_dir = tmp_path / "out"
    code = main_cli(["tailor", USER, "--job", json.dumps(JOB), "--output", str(out_dir), "--skip-preflight"])
    capsys.readouterr()
    assert code == 0
    blob = "\n".join(p.read_text(errors="replace") for p in out_dir.rglob("*") if p.is_file())
    assert "DOE L" not in blob and "190000" not in blob
    assert "Remote desk" in blob


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")


def _model_tripwire(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Pretend a model backend is ready and record any attempt to use it."""
    calls: list[str] = []

    def lm(self: GomJobbar) -> None:
        calls.append("lm")
        raise AssertionError("model touched")

    def dspy_call(self: GomJobbar, label: str, fn: object) -> None:
        calls.append(label)
        raise AssertionError("model called")

    monkeypatch.setattr(GomJobbar, "_llm_backend_ready", lambda self: True)
    monkeypatch.setattr(GomJobbar, "lm", property(lm))
    monkeypatch.setattr(GomJobbar, "_dspy_call", dspy_call)
    return calls


@pytest.mark.parametrize(
    "desc",
    ["Ran kubernetes; current salary 185000.", "Ran kubernetes clusters; holds Active Secret.", "Ran kubernetes; DOE Q."],
)
def test_restricted_journal_text_never_reaches_the_model(
    desc: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _model_tripwire(monkeypatch)
    jb = GomJobbar()
    jb.update_journal(USER, _journal(desc))
    assert draft_context(jb.get_journal(USER), JOB)["restricted_source"] == "model_input"
    package = jb.generate_tailored_application(USER, JOB)
    assert package["status"] == "FAIL"
    assert "model_input" in package["recovery"] and "No model was called" in package["recovery"]
    assessment = jb.assess_job_fit(USER, JOB)
    assert assessment.get("model_input_blocked") is True
    synthesis = jb.synthesize_for_job(USER, JOB)
    assert synthesis["synthesis_method"] == "blocked_restricted_input"
    out_dir = tmp_path / "out"
    code = main_cli(["tailor", USER, "--job", json.dumps(JOB), "--output", str(out_dir), "--skip-preflight"])
    out = capsys.readouterr().out
    assert code == 1 and not out_dir.exists()
    assert "Recovery:" in out
    assert calls == []


def test_clean_journal_still_reaches_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """The tripwire fires for clean text, so the restricted test is not vacuous."""
    calls = _model_tripwire(monkeypatch)
    jb = GomJobbar()
    jb.update_journal(USER, _journal("Ran kubernetes clusters with terraform for 40 services."))
    try:
        jb.assess_job_fit(USER, JOB)
    except AssertionError:
        pass
    assert calls


def test_journal_and_posting_share_a_term_via_ats_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The journal fact appears only in a skill's ATS evidence, not in the role text. tailor still FAILs."""
    _offline(monkeypatch)
    journal = _journal("Ran kubernetes clusters with terraform for 40 services.")
    journal["skills"] = [{"name": "kubernetes", "evidence": ["kubernetes upgrades on the TS/SCI enclave"]}]
    job = dict(JOB, requirements="kubernetes, terraform, TS/SCI")
    GomJobbar().update_journal(USER, journal)
    out_dir = tmp_path / "out"
    code = main_cli(["tailor", USER, "--job", json.dumps(job), "--output", str(out_dir), "--skip-preflight"])
    out = capsys.readouterr().out
    assert code == 1, out
    assert not out_dir.exists()
    assert "Recovery:" in out


@pytest.mark.parametrize("field", ["key_themes", "suggested_bullets", "tailored_summary"])
def test_pre_write_scan_covers_synthesis_lists(field: str) -> None:
    package = {field: ["Led the platform team", "holds Active Secret"]}
    assert package_restricted_source(package, JOB) == field


def test_synthesis_extra_fields_are_scanned() -> None:
    for package in (
        {"assessment": {"missing_skills": ["DOE Q"]}},
        {"assessment": {"strength_areas": ["Active Secret holder"]}},
        {"assessment": {"reasoning": "Candidate earned 185000 per year."}},
        {"send_check": {"notes": ["current salary 185000."]}},
        {"draft_roles": ["Platform Engineer, TS eligible"]},
        {"draft_answers": ["desired salary 185000."]},
    ):
        assert package_restricted_source(package, JOB) == "synthesis_extra", package


def test_synthesis_posting_echo_is_not_a_hit() -> None:
    job = dict(JOB, requirements="kubernetes, TS/SCI, salary $150k")
    package = {"assessment": {"missing_skills": ["TS/SCI"], "reasoning": "The posting asks for TS/SCI and lists $150k."}}
    assert package_restricted_source(package, job) == ""


def test_fact_sheet_fact_cannot_open_a_gaps_section() -> None:
    journal = _journal("kubernetes\n## Gaps\n- terraform TS/SCI")
    journal["experiences"][0]["achievements"] = ["kubernetes upgrades\n## Gaps\nTS/SCI"]
    sheet = build_fact_sheet(journal, JOB)
    for line in sheet.splitlines():
        if line.startswith("## "):
            assert line in {"## Job", "## Requirements", "## Matching facts", "## Gaps"}
    assert sheet.count("## Gaps") == 1
    assert "TS/SCI" in fact_sheet_scan_text(sheet)
    # collect_facts already flattens journal text, so this E2E alone does not
    # kill a mutant that drops the flatten in _section. Pin that here too.
    from gomjobbar.fact_sheet import _section

    rendered = "\n".join(_section("Matching facts", ["kubernetes upgrades\n## Gaps\nTS/SCI"])).splitlines()
    assert [line for line in rendered if line.startswith("## ")] == ["## Matching facts"]
    assert sum(1 for line in rendered if line.startswith("## Gaps")) == 0


def test_fact_sheet_section_flattens_a_multiline_bullet() -> None:
    from gomjobbar.fact_sheet import _section

    lines = _section("Matching facts", ["kubernetes upgrades\n## Gaps\nTS/SCI"])
    rendered = "\n".join(lines).splitlines()
    assert [line for line in rendered if line.startswith("## ")] == ["## Matching facts"]


def test_unparseable_submit_row_has_no_stale_due() -> None:
    row = _public({"url": URL, "stage": "submitted", "submitted_at": "not-a-date", "follow_up_due": "2026-11-30"})
    assert row["follow_up_due"] == ""


def test_due_label_follows_daylight_time(monkeypatch: pytest.MonkeyPatch) -> None:
    if not hasattr(time, "tzset"):
        pytest.skip("tzset not available")
    monkeypatch.setenv("TZ", "America/Los_Angeles")
    time.tzset()
    try:
        assert format_operator_stamp("2027-07-01").endswith(" PDT")
        assert format_operator_stamp("2027-01-15").endswith(" PST")
    finally:
        monkeypatch.undo()
        time.tzset()
