
"""Review grounding through the CLI: dates and phone numbers versus invented metrics.

How this fails:
- A phone pattern absorbs a neighbouring number or crosses a line.
- A quantity is exempt only because it has four digits or looks like a short phone.
- A real date, date range, or phone number is flagged.
- An abbreviated currency amount is grounded by a different magnitude.

Recovery: exempt only whole dates and whole phone numbers, and compare currency scales.
"""

from __future__ import annotations

import json
import re

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.config import CONFIG
from gomjobbar.intelligence import GomJobbar

USER = "fixture-user"
JOB = {
    "title": "Platform Engineer",
    "company": "FakeCorp",
    "description": "Keep the release queue moving.",
}
DRAFTS = ["tailored_resume.md", "cover_letter.md"]


def _review(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    text: str,
    filename: str = "cover_letter.md",
    evidence: str = "Kept the release queue moving.",
) -> tuple[list[str], str]:
    monkeypatch.setitem(CONFIG, "grok_api_key", "")
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")
    GomJobbar().update_journal(
        USER,
        {
            "name": "Alex Example",
            "experiences": [
                {
                    "title": "Platform Engineer",
                    "company": "Open Mill",
                    "description": evidence,
                }
            ],
        },
    )
    art = tmp_path / "review"
    art.mkdir(exist_ok=True)
    for name in DRAFTS:
        content = "The queue cleared after the handoff.\n"
        if name == filename:
            content = text if text.endswith("\n") else text + "\n"
        (art / name).write_text(content, encoding="utf-8")
    code = main_cli(["review", USER, "--artifacts", str(art), "--job", json.dumps(JOB), "--heuristic"])
    printed = capsys.readouterr().out
    assert code == 0, printed
    notes = (art / "review.md").read_text(encoding="utf-8")
    flagged = re.findall(r"Flagged (\S+(?: \S+)*) in (?:tailored_resume|cover_letter)\.md\.", notes)
    return flagged, notes


@pytest.mark.parametrize("filename", DRAFTS)
@pytest.mark.parametrize("phone", ["555 010 0199", "555-010-0199", "(555) 010-0199", "+1 555 010 0199"])
@pytest.mark.parametrize(
    "template",
    [
        "Contact: 45 {phone} more.",
        "Contact: {phone} 45 more.",
        "Contact: 45\n{phone} more.",
        "Contact: {phone}\n45 more.",
        "Contact: {phone}\r\n45 more.",
        "Phone: 45 {phone} more.",
        "Phone: {phone} 45 more.",
    ],
)
def test_number_next_to_phone_is_flagged(tmp_path, monkeypatch, capsys, filename, phone, template) -> None:
    flagged, _ = _review(tmp_path, monkeypatch, capsys, template.format(phone=phone), filename)
    assert flagged == ["45"]


@pytest.mark.parametrize(
    "text",
    [
        "Notes: 45 Phone: 555-0199.",
        "Phone: 555-0199 45 more.",
        "Notes: 45\nPhone: 555-0199.",
        "Phone: 555-0199\n45 more.",
    ],
)
def test_number_next_to_short_phone_is_flagged(tmp_path, monkeypatch, capsys, text) -> None:
    flagged, _ = _review(tmp_path, monkeypatch, capsys, text)
    assert flagged == ["45"]


@pytest.mark.parametrize("filename", DRAFTS)
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Migrated 2019 servers.", ["2019"]),
        ("Supported 555-0199 users.", ["555", "0199"]),
        ("Supported 555 0199 users.", ["555", "0199"]),
        ("Added 2021 servers and 2022 workers.", ["2021", "2022"]),
        ("Grew from 2019 servers.", ["2019"]),
        ("Notes in 2019.5 days.", ["2019.5"]),
        ("Phone:\n555-0199 users.", ["555", "0199"]),
        ("Contact: 555 010\n0199.", ["555", "010", "0199"]),
    ],
)
def test_quantities_that_look_like_dates_or_phones_are_flagged(
    tmp_path, monkeypatch, capsys, filename, text, expected
) -> None:
    flagged, _ = _review(tmp_path, monkeypatch, capsys, text, filename)
    assert flagged == expected


@pytest.mark.parametrize("filename", DRAFTS)
@pytest.mark.parametrize(
    "text",
    [
        "I started in 2019.",
        "I have worked there since 2019.",
        "I worked there from 2019.",
        "I stayed until 2019.",
        "It was finished by 2019.",
        "The work happened during 2019.",
        "Open Mill (2019-2023)",
        "Open Mill (2019 - 2023)",
        "Open Mill: 2019–2023",
        "Worked 2019 to 2023.",
        "Worked between 2019 and 2023.",
        "Open Mill: 2019 – present",
        "Started March 2021.",
        "Started Mar. 2021.",
        "Started on March 12, 2021.",
        "Started on 12 March 2021.",
        "The 2021 March release cleared the queue.",
        "Worked Jan 2019 - Feb 2021.",
        "Started 2021-03.",
        "Started 2021-03-12.",
        "Started 03/2021.",
        "Contact: 555-010-0199.",
        "Contact: 555 010 0199.",
        "Contact: 555.010.0199.",
        "Contact: (555) 010-0199.",
        "Contact: +1 555 010 0199.",
        "Contact: 5550100199.",
        "(555-010-0199)",
        "Phone: 555-0199.",
        "Tel. 555 0199.",
        "Cell: 555-0199.",
        "Mobile 555-0199.",
        "Contact: 555-0199 (mobile).",
        "555-010-0199",
        "Summary: started in 2019",
    ],
)
def test_real_dates_ranges_and_phones_are_not_flagged(
    tmp_path, monkeypatch, capsys, filename, text
) -> None:
    flagged, _ = _review(tmp_path, monkeypatch, capsys, text, filename)
    assert flagged == []


@pytest.mark.parametrize("filename", DRAFTS)
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Improved delivery by 37%.", ["37%"]),
        ("Managed a $2M budget.", ["2"]),
        ("Made the queue 3x faster.", ["3"]),
        ("Led a team of 12.", ["12"]),
        ("Operated 1,500 servers.", ["1", "500"]),
        ("In 2019 revenue grew 45%.", ["45%"]),
        ("I saved $400k.", ["400"]),
    ],
)
def test_invented_metrics_remain_flagged(
    tmp_path, monkeypatch, capsys, filename, text, expected
) -> None:
    flagged, _ = _review(tmp_path, monkeypatch, capsys, text, filename)
    assert flagged == expected


@pytest.mark.parametrize(
    ("evidence", "text", "expected"),
    [
        ("Saved $400 on infrastructure.", "I saved $400k.", ["400"]),
        ("Saved $400M on infrastructure.", "I saved $400k.", ["400"]),
        ("Saved $400k on infrastructure.", "I saved $400k.", []),
        ("Saved $400 thousand on infrastructure.", "I saved $400k.", []),
        ("Managed a $2 million budget.", "Managed a $2M budget.", []),
    ],
)
def test_currency_scale_must_match_evidence(
    tmp_path, monkeypatch, capsys, evidence, text, expected
) -> None:
    flagged, _ = _review(tmp_path, monkeypatch, capsys, text, evidence=evidence)
    assert flagged == expected


def test_abbreviation_does_not_end_the_opening_sentence(tmp_path, monkeypatch, capsys) -> None:
    warning = "cover_letter.md opens with a stock application line."
    _, notes = _review(
        tmp_path,
        monkeypatch,
        capsys,
        "Referred by Dr. Smith and Mr. Jones, I am writing to apply for the role. The queue cleared.\n",
    )
    assert warning in notes
    _, notes = _review(
        tmp_path,
        monkeypatch,
        capsys,
        "Dr. Smith referred me to the team. I am writing to apply for the role. The queue cleared.\n",
    )
    assert warning not in notes
