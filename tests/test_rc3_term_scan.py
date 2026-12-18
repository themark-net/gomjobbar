"""rc-3 scans: normalized text, value shape, and package fields before any write.

How this fails:
- An obfuscated level or pay string is drafted and a file is written.
- A clean journal fails because the posting names a level or a pay range.
- A saved answer is copied because the label was short, while the value is pay or access.
- synthesis, the report seed, the tracker row, or the ATS audit is written with a hit.

Recovery: edit the journal field or the named artifact, then run the command again.
A posting requirement is not a reason to change the journal. Nothing is submitted.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.db import ExperienceJournalDB
from gomjobbar.intelligence import GomJobbar
from gomjobbar.term_scan import (
    BANNED,
    answer_is_restricted,
    package_restricted_source,
    restricted_recovery,
    text_has_banned_term,
    text_has_literal_banned_term,
)

USER = "fixture-user"
JOB = {
    "title": "Platform Engineer",
    "company": "Northwind",
    "description": "Build Kubernetes platforms with Python.",
    "url": "https://jobs.example.test/platform",
}
_PREFIX = "Owned the platform deploy path for the product fleet, including "

_FAIL_TEXTS = [
    "top-secret",
    "TopSecret",
    "Top Secret",
    "TOP SECRET",
    "Secret-level",
    "holds a Secret",
    "DoD Secret",
    "T.S./S.C.I.",
    "TS/SCI",
    "TS / SCI",
    "TS//SCI",
    "TS-SCI",
    "TS SCI",
    "TSSCI",
    "TS/SCI-eligible",
    "SCI eligible",
    "SSBI",
    "Tier 5",
    "Tier 5 investigation",
    "T5 background investigation",
    "full scope poly",
    "full-scope polygraph",
    "polygraph",
    "CI poly",
    "CI-poly",
    "FS poly",
    "lifestyle poly",
    "Q cleared",
    "Q-level access",
    "L access via DOE",
    "Yankee White",
    "SAP read-in",
    "Public-Trust",
    "public trust",
    "security vetting",
    "DV vetted",
    "SC vetted",
    "eligible for access to classified information",
    "access to classified data",
    "clearable",
    "pre-cleared",
    "current salary 185000",
    "salary: 185000",
    "185k base",
    "comp 240k",
    "TC 240k",
    "1.2M TC",
    "paid 185 thousand",
    "one hundred eighty five thousand dollars",
    "OTE $250k",
    "total comp 240k",
    "compensation: $1",
    "got_185k_salary",
    "acme/top-secret",
    "180,000-200,000 USD",
    "$180k-$200k",
    "185.000 EUR",
    "$ 185 000",
    "CHF 140'000",
    "EUR 150.000",
    "EUR 150000",
    "€150.000",
    "€150,000",
    "£95k",
    "150,000 USD",
    "185,000 USD",
    "185000 USD",
    "¥15,000,000",
    "$1.2M",
    "$95/hr",
    "$95 per hour",
    "95/hour",
    "$150,000",
    "$150k",
    "$150K",
    "$120k-$150k",
    "$85/hr",
    "$85/hour",
    "USD 150,000",
    "150k salary",
    "base salary of 10",
    "total comp 10",
    "compensation: $10",
]

_PASS_TEXTS = [
    "Ran Kubernetes for 40 services",
    "Wrote TypeScript (TS) tooling",
    "TypeScript (TS)",
    "TS/JS",
    "TS (TypeScript)",
    "JS/TS",
    "Migrated from SCSS",
    "Python 3.12, port 8080, 2019 - 2023",
    "Saved $2M in cloud costs",
    "Reduced p99 latency to 80ms",
    "Secret management with Vault",
    "Cleared the backlog",
    "Cleared the backlog of 200 tickets",
    "$5,000 budget",
    "Managed a $5,000 budget",
    "401k",
    "4k display",
    "401(k)",
    "desktopsecret",
    "Use TypeScript and its secret key on port 8080.",
    "Version 1.2.3 shipped in 2019 - 2023. Count 12.",
    "The letter l and the letter q stand alone.",
    "Salary talk without an amount is not an amount.",
    "555 123 4567 2019 - 2023",
    # rc-4 (Decision 0030): no pay or level context, so not restricted.
    "The role lists TS.",
    "The role lists SCI.",
    "cleared",
    "185k",
    "185K",
    "180-200k",
    "120-150k",
    "185,000",
    "150.000",
]

_RESTRICTED_ANSWERS = [
    ("Salary expectations", "190000"),
    ("Desired pay", "190000"),
    ("Expected base", "190000"),
    ("Target annual income", "190000"),
    ("Desired range", "180-200k"),
    ("What are your expectations?", "190k"),
    ("Rate", "95 per hour"),
    ("Comp", "190k"),
    ("Total rewards target", "190000"),
    ("Current level of access", "Yes, SSBI 2021"),
    ("Security level", "TS"),
    ("Do you hold an active federal investigation?", "Yes, Tier 5"),
    ("Desired pay", "negotiable"),
    ("Do you hold an active federal investigation?", "Yes"),
    ("Notes", "TS"),
    ("Notes", "$150k"),
]

_POSTINGS = [
    "Run kubernetes. Active TS/SCI required.",
    "Run kubernetes. Pay range $180,000 to $220,000.",
    "Run kubernetes in TS (TypeScript) services.",
]


def _fw(text: str) -> str:
    return "".join(chr(ord(ch) + 0xFEE0) if "!" <= ch <= "~" else ch for ch in text)


def _swap(word: str, index: int, letter: str) -> str:
    chars = list(word)
    chars[index] = letter
    return "".join(chars)


def _lookalikes() -> list[tuple[str, str]]:
    word = _swap(BANNED, 3, "\u0430")
    upper = _swap(BANNED, 3, "\u0410")
    greek = _swap(BANNED, 2, "\u03b5")
    spaced = "cle " + "\u0430 " + BANNED[4:]
    return [
        ("fullwidth-level", _fw("top-secret")),
        ("fullwidth-amount", _fw("$185,000")),
        ("fullwidth-word", _fw(BANNED)),
        ("confusable-word", word),
        ("confusable-upper", upper),
        ("confusable-greek", greek),
        ("confusable-level", "t\u043ep-secret"),
        ("greek-level", "t\u03bfp-secret"),
        ("spaced-lookalike", spaced),
        ("separator-word", "_".join(BANNED)),
        ("zero-width-word", "\u200b".join(BANNED)),
        ("zero-width-ts", "T\u200bS/S\u200bCI"),
        ("soft-hyphen-ts", "T\u00adS eligible"),
    ]


FAIL_CASES = [(text, text) for text in _FAIL_TEXTS] + _lookalikes()
PASS_CASES = [(text, text) for text in _PASS_TEXTS]


def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")


def _journal(description: str) -> dict:
    return {
        "name": "Alex Example",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Harbor Labs",
                "description": description,
                "achievements": [],
            }
        ],
    }


def _seed(journal: dict) -> None:
    GomJobbar().update_journal(USER, journal)


def _cli(capsys: pytest.CaptureFixture[str], argv: list[str]) -> tuple[int, str]:
    code = main_cli(argv)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def _job(description: str) -> dict:
    return {
        "title": "Platform Engineer",
        "company": "Northwind",
        "description": description,
        "url": "https://jobs.example.test/platform",
    }


@pytest.mark.parametrize(("name", "text"), FAIL_CASES, ids=[name for name, _text in FAIL_CASES])
def test_variant_is_restricted(name: str, text: str) -> None:
    del name
    assert text_has_banned_term(text)


@pytest.mark.parametrize(("name", "text"), PASS_CASES, ids=[name for name, _text in PASS_CASES])
def test_ordinary_variant_is_allowed(name: str, text: str) -> None:
    del name
    assert not text_has_banned_term(text)


def test_literal_guard_ignores_confusable_letters() -> None:
    """The repo guard stays literal. Draft scans fold lookalikes."""
    word = _swap(BANNED, 3, "\u0430")
    assert not text_has_literal_banned_term(word)
    assert text_has_banned_term(word)


@pytest.mark.parametrize(("label", "value"), _RESTRICTED_ANSWERS)
def test_saved_answer_shape_is_restricted(label: str, value: str) -> None:
    assert answer_is_restricted(label, value)


def test_work_authorization_is_not_restricted() -> None:
    assert not answer_is_restricted("Work authorization", "US citizen")


def test_gaps_only_and_report_seed_only_are_restricted_sources() -> None:
    """Each field fails on its own. Dropping one scan must not hide the other."""
    gaps = {"gaps_and_mitigation": ["Noted a " + BANNED + " in the lab book"]}
    assert package_restricted_source(gaps, JOB) == "gaps_and_mitigation"

    seed = "\n".join(
        [
            "# Platform Engineer",
            "**Missing Skills (for B Gaps / E Personalization):**",
            "- TS",
            "**Recommendations:**",
            "- keep the journal",
            "## Tailored Synthesis",
            "Noted a " + BANNED + " in the lab book",
        ]
    )
    report = {"career_ops_report_seed": seed}
    assert package_restricted_source(report, JOB) == "career_ops_report_seed"
    recovery = restricted_recovery("career_ops_report_seed")
    assert "career_ops_report_seed" in recovery
    assert "posting requirement is not a reason" in recovery


def test_posting_echoes_are_not_a_restricted_source() -> None:
    job = _job("Run kubernetes. Active TS/SCI required.")
    sheet = "\n".join(
        [
            "# Fact sheet",
            "## Job",
            "",
            "- Active TS/SCI required.",
            "",
            "## Requirements",
            "",
            "- Active TS/SCI required.",
            "",
            "## Matching facts",
            "",
            "- Owned the platform deploy path for the product fleet.",
            "",
            "## Gaps",
            "",
            "- Active TS/SCI required.",
            "",
        ]
    )
    seed = "\n".join(
        [
            "# Platform Engineer",
            "**Missing Skills (for B Gaps / E Personalization):**",
            "- TS",
            "**ATS keyword coverage (T-0026, additive):** 0/100",
            "- Matched: Kubernetes",
            "- Missing (do not invent): TS",
            "**Recommendations:**",
            "- Ensure the model is configured.",
            "## Tailored Synthesis",
            "Owned the platform deploy path.",
            "**Keywords Extracted (Gom synthesis):**",
            "TS",
        ]
    )
    package = {
        "targeted_resume_md": "# Alex Example - Platform Engineer\n\nOwned the platform deploy path.\n",
        "cover_letter_draft": "I am writing about Platform Engineer at Northwind.\n",
        "fact_sheet_draft": sheet,
        "career_ops_report_seed": seed,
        "tracker_addition": {"role": "Platform Engineer", "company": "Northwind", "notes": ""},
        "ats_audit": {
            "missing": [{"term": "ts", "display": "TS", "evidence": ""}],
            "recommendations": ["Required in JD, not in journal: TS."],
        },
        "ats_audit_md": "\n".join(
            [
                "# ATS keyword audit: Platform Engineer",
                "## Missing from journal (do not invent)",
                "- **TS** (required)",
                "## Recommendations",
                "- Required in JD, not in journal: TS.",
            ]
        ),
    }
    assert text_has_banned_term(job["description"])
    assert package_restricted_source(package, job) == ""


def test_journal_evidence_in_ats_and_tracker_still_fails() -> None:
    audit = {
        "ats_audit": {
            "matched": [
                {
                    "term": "python",
                    "display": "Python",
                    "evidence": "base salary of 10",
                }
            ]
        }
    }
    assert package_restricted_source(audit, JOB) == "ats_audit"
    tracker = {
        "tracker_addition": {
            "role": "Platform Engineer",
            "company": "Northwind",
            "notes": "comp 240k",
        }
    }
    assert package_restricted_source(tracker, JOB) == "tracker_addition"


def test_heading_keeps_a_posting_title_and_the_body_still_fails() -> None:
    job = _job("Active TS/SCI required.")
    job["title"] = "TS/SCI Engineer"
    heading = "\n".join(
        [
            "# Alex Example - TS/SCI Engineer @ Northwind",
            "",
            "Summary for TS/SCI Engineer",
            "",
            "## Experience",
            "### Harbor role",
            "Owned the platform deploy path for the product fleet.",
        ]
    )
    assert package_restricted_source({"targeted_resume_md": heading}, job) == ""
    body = heading + "\n\nNoted TS/SCI in the lab book.\n"
    assert package_restricted_source({"targeted_resume_md": body}, job) == "targeted_resume_md"


@pytest.mark.parametrize(("name", "text"), FAIL_CASES, ids=[name for name, _text in FAIL_CASES])
def test_variant_writes_no_package_files(
    name: str,
    text: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """tailor, prepare, and fact-sheet each refuse the variant and write nothing."""
    del name
    _offline(monkeypatch)
    _seed(_journal(_PREFIX + text))
    job = json.dumps(JOB)

    tailor_dir = tmp_path / "tailor"
    code, out = _cli(
        capsys,
        ["tailor", USER, "--job", job, "--output", str(tailor_dir), "--skip-preflight"],
    )
    assert code == 1
    assert not tailor_dir.exists()
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert "model_input" in out
    assert "posting requirement is not a reason" in out
    assert "Nothing was submitted." in out
    assert not text_has_banned_term(out)

    sheet_dir = tmp_path / "sheet"
    code, out = _cli(capsys, ["fact-sheet", USER, "--job", job, "--output", str(sheet_dir)])
    assert code == 1
    assert not sheet_dir.exists()
    assert "fact_sheet_draft" in out
    assert "Nothing was submitted." in out
    assert not text_has_banned_term(out)

    prep_dir = tmp_path / "prep"
    code, out = _cli(capsys, ["prepare", USER, "--job", job, "--artifacts-dir", str(prep_dir)])
    assert code == 1
    assert not prep_dir.exists()
    assert "Nothing was submitted." in out
    assert not text_has_banned_term(out)


@pytest.mark.parametrize(("name", "text"), PASS_CASES, ids=[name for name, _text in PASS_CASES])
def test_ordinary_variant_still_writes_the_package(
    name: str,
    text: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    del name
    _offline(monkeypatch)
    _seed(_journal(_PREFIX + text))
    out = tmp_path / "ok"
    code, printed = _cli(
        capsys,
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out), "--skip-preflight"],
    )
    assert code == 0, printed
    assert "Status: PASS" in printed
    resume = (out / "tailored_resume.md").read_text(encoding="utf-8")
    assert text in resume
    assert not text_has_banned_term(resume)


@pytest.mark.parametrize("description", _POSTINGS)
def test_posting_level_or_pay_does_not_fail_a_clean_journal(
    description: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _offline(monkeypatch)
    _seed(_journal("Owned the platform deploy path for the product fleet."))
    job = _job(description)
    raw_hit = text_has_banned_term(description)
    if "TypeScript" not in description:
        assert raw_hit

    tailor_dir = tmp_path / "tailor"
    code, out = _cli(
        capsys,
        ["tailor", USER, "--job", json.dumps(job), "--output", str(tailor_dir), "--skip-preflight"],
    )
    assert code == 0, out
    assert "Status: PASS" in out
    resume = (tailor_dir / "tailored_resume.md").read_text(encoding="utf-8")
    sheet = (tailor_dir / "fact_sheet.md").read_text(encoding="utf-8")
    assert "Owned the platform deploy path" in resume
    assert description not in resume
    assert description.split(".", 1)[0] in sheet or description in sheet
    if raw_hit:
        assert text_has_banned_term(sheet)
        assert not text_has_banned_term(resume)

    sheet_dir = tmp_path / "sheet"
    code, out = _cli(capsys, ["fact-sheet", USER, "--job", json.dumps(job), "--output", str(sheet_dir)])
    assert code == 0, out
    assert (sheet_dir / "fact_sheet.md").is_file()

    prep_dir = tmp_path / "prep"
    code, out = _cli(capsys, ["prepare", USER, "--job", json.dumps(job), "--artifacts-dir", str(prep_dir)])
    assert code == 0, out
    assert list(prep_dir.rglob("tailored_resume.md"))
    assert "Status: PASS" in out


def _tailor(capsys: pytest.CaptureFixture[str], out: Path) -> tuple[int, str]:
    return _cli(
        capsys,
        ["tailor", USER, "--job", json.dumps(JOB), "--output", str(out), "--skip-preflight"],
    )


def test_synthesis_gaps_write_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A hit that lives only in synthesis gaps still blocks the write."""
    _offline(monkeypatch)
    _seed(_journal("Owned the platform deploy path for the product fleet."))
    import gomjobbar.intelligence as intel

    original = intel.GomJobbar.synthesize_for_job

    def gaps(self, user, job, **kwargs):
        result = original(self, user, job, **kwargs)
        result["gaps_and_mitigation"] = ["Noted a " + BANNED + " in the lab book"]
        return result

    monkeypatch.setattr(intel.GomJobbar, "synthesize_for_job", gaps)
    out = tmp_path / "gaps"
    code, printed = _tailor(capsys, out)
    assert code == 1
    assert not out.exists()
    assert "gaps_and_mitigation" in printed
    assert "posting requirement is not a reason" in printed
    assert not text_has_banned_term(printed)


def test_report_seed_only_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _offline(monkeypatch)
    _seed(_journal("Owned the platform deploy path for the product fleet."))
    import gomjobbar.intelligence as intel

    original = intel.GomJobbar.to_career_ops_report_seed

    def wrapped(self, package, job, **kwargs):
        return (
            original(self, package, job, **kwargs)
            + "\n\n## Tailored Synthesis\nNoted a "
            + BANNED
            + " in the lab book\n"
        )

    monkeypatch.setattr(intel.GomJobbar, "to_career_ops_report_seed", wrapped)
    out = tmp_path / "seed"
    code, printed = _tailor(capsys, out)
    assert code == 1
    assert not out.exists()
    assert "career_ops_report_seed" in printed
    assert not text_has_banned_term(printed)


def test_tracker_notes_write_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _offline(monkeypatch)
    _seed(_journal("Owned the platform deploy path for the product fleet."))
    import gomjobbar.intelligence as intel

    original = intel.GomJobbar.to_career_ops_tracker_addition

    def wrapped(self, synthesis, job, **kwargs):
        row = original(self, synthesis, job, **kwargs)
        row["notes"] = "comp 240k"
        return row

    monkeypatch.setattr(intel.GomJobbar, "to_career_ops_tracker_addition", wrapped)
    out = tmp_path / "tracker"
    code, printed = _tailor(capsys, out)
    assert code == 1
    assert not out.exists()
    assert "tracker_addition" in printed
    assert not text_has_banned_term(printed)


def test_ats_evidence_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _offline(monkeypatch)
    _seed(_journal("Owned the platform deploy path for the product fleet."))
    import gomjobbar.intelligence as intel

    original = intel.audit_job_against_journal

    def audit(job, journal):
        report = original(job, journal)
        report["matched"].append(
            {
                "term": "python",
                "display": "Python",
                "weight": "required",
                "source": "experience",
                "evidence": "base salary of 10",
            }
        )
        return report

    monkeypatch.setattr(intel, "audit_job_against_journal", audit)
    out = tmp_path / "ats"
    code, printed = _tailor(capsys, out)
    assert code == 1
    assert not out.exists()
    assert "ats_audit" in printed
    assert not text_has_banned_term(printed)


@pytest.mark.parametrize(
    ("argv_tail", "needle"),
    [
        (["--skill", "got_185k_salary", "--repo", "example/tools"], "got_185k_salary"),
        (["--skill", "Python", "--repo", "acme/top-secret"], "acme/top-secret"),
        (["--skill", "Python", "--repo", "example/tools", "--context", "current salary 185000"], "185000"),
    ],
)
def test_skills_log_refuses_obfuscated_variants(
    argv_tail: list[str],
    needle: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    del needle
    code, out = _cli(capsys, ["skills", "log", USER, *argv_tail])
    assert code == 1
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert "Nothing was written." in out
    assert not text_has_banned_term(out)
    assert ExperienceJournalDB().get(USER) is None
