"""Drafter review: heuristic grounding and a fresh LM context.

Imports of gomjobbar.review stay inside each test.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

JOURNAL = {
    "name": "Ada Lovelace",
    "experiences": [
        {
            "title": "Platform Engineer",
            "company": "Example Corp",
            "start_date": "2020",
            "description": "Ran Kubernetes and Python services on Linux.",
        }
    ],
}
JOB = {
    "title": "Staff Platform Engineer",
    "company": "Example Corp",
    "domain": "example.com",
    "description": "Required: Kubernetes and Go on Linux.",
}
CV = """# Ada Lovelace
ada@example.com

## Experience
### Platform Engineer · Example Corp (2020 – present)
- Improved deploy latency 99% at Example Corp using Kubernetes.
- Shipped the queue at Northwind Labs.
- Ran Python services on Linux.
"""
LETTER = "Ada Lovelace\nada@example.com\n\nI want the staff role at Example Corp.\n"


def test_heuristic_flags_invented_metric_without_rewriting(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.review import review_artifacts

    art = tmp_path / "art"
    art.mkdir()
    (art / "tailored_resume.md").write_text(CV, encoding="utf-8")
    (art / "cover_letter.md").write_text(LETTER, encoding="utf-8")
    before = (art / "tailored_resume.md").read_bytes()
    report = review_artifacts(art, job=JOB, journal=JOURNAL)
    original = (art / "tailored_resume.md").read_text(encoding="utf-8")
    assert (art / "tailored_resume.md").read_bytes() == before
    assert "99%" in original
    assert "Northwind" in original
    assert "Example Corp" in original
    assert not (art / "tailored_resume.revised.md").exists()
    assert not (art / "cover_letter.revised.md").exists()
    assert report["backend"] == "heuristic"
    assert report["revision"]["applied"] is False
    assert report["revision"]["edits_applied"] == 0
    assert report["edits"]
    assert all(edit.get("new_string") is None and edit.get("applied") is False for edit in report["edits"])
    reasons = [edit["reason"] for edit in report["edits"]]
    assert "grounding" in reasons
    assert (art / "review.md").is_file()
    assert (art / "review.json").is_file()
    # Required term the journal does not support is named, not inserted.
    assert "Go" in (art / "review.md").read_text(encoding="utf-8")
    assert "Go" not in original.split("## Experience", 1)[-1]


def test_ambiguous_old_string_is_skipped(tmp_path: Path) -> None:
    from gomjobbar.review import review_texts

    cv = "- Python at Example Corp\n- Python at Example Corp\n"
    payload = {
        "edits": [
            {
                "file": "tailored_resume.md",
                "old_string": "Python at Example Corp",
                "new_string": "Python services at Example Corp",
                "reason": "style",
            }
        ],
        "suggestions": ["Leave both lines until a human picks one."],
    }

    class Scripted:
        def complete(self, prompt: str) -> str:
            return json.dumps(payload)

    report = review_texts(
        cv=cv,
        letter=LETTER,
        journal=JOURNAL,
        job=JOB,
        lm=Scripted(),
        research_note="",
    )
    assert report["revised_cv"].count("Python at Example Corp") == 2
    assert "Python services" not in report["revised_cv"]
    assert report["skipped"]
    assert any("2" in item["reason"] for item in report["skipped"])


def test_fresh_lm_applies_edits_and_ignores_drafter_history() -> None:
    import dspy

    from gomjobbar.review import review_texts

    sentinel = "DRAFTER_ONLY_HISTORY_TOKEN"
    drafter = dspy.LM("ollama_chat/drafter", api_base="http://127.0.0.1:9", cache=False)
    drafter.history.append({"prompt": sentinel})

    class Reviewer(dspy.LM):
        def __init__(self) -> None:
            super().__init__("ollama_chat/reviewer", api_base="http://127.0.0.1:9", cache=False)
            self.prompts: list[str] = []

        def complete(self, prompt: str) -> str:
            self.prompts.append(prompt)
            return json.dumps(
                {
                    "edits": [
                        {
                            "file": "tailored_resume.md",
                            "old_string": "generic platform work",
                            "new_string": "Kubernetes platform work",
                            "reason": "targeting",
                        }
                    ],
                    "suggestions": ["Grounding looks consistent."],
                }
            )

    reviewer = Reviewer()
    cv = "# Ada\n\n## Experience\n- generic platform work at Example Corp\n"
    dspy.configure(lm=drafter)
    try:
        report = review_texts(
            cv=cv,
            letter=LETTER,
            journal=JOURNAL,
            job=JOB,
            lm=reviewer,
            research_note="no fetch",
        )
    finally:
        dspy.configure(lm=None)
    assert reviewer.prompts, "reviewer LM was not called"
    assert sentinel not in reviewer.prompts[0]
    assert "generic platform work" in reviewer.prompts[0]
    assert "Kubernetes platform work" in report["revised_cv"]
    assert not any(sentinel in str(item) for item in drafter.history[1:])
    assert report["backend"] == "dspy"


def test_ollama_down_falls_back_to_heuristic(tmp_path: Path, monkeypatch, caplog) -> None:
    monkeypatch.setenv("USE_OLLAMA", "true")
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:9")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.review import review_artifacts

    art = tmp_path / "art"
    art.mkdir()
    (art / "tailored_resume.md").write_text(CV, encoding="utf-8")
    (art / "cover_letter.md").write_text(LETTER, encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        report = review_artifacts(art, job=JOB, journal=JOURNAL)
    assert report["backend"] == "heuristic"
    assert report["status"] == "REVIEW"
    assert "REVIEW" in caplog.text
    assert not (art / "tailored_resume.revised.md").exists()
    assert "99%" in (art / "tailored_resume.md").read_text(encoding="utf-8")


def test_review_cli_missing_letter_fails(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.cli import main_cli
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "db_path", str(tmp_path / "journal.db"))
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.setitem(CONFIG, "grok_api_key", None)
    art = tmp_path / "art"
    art.mkdir()
    (art / "tailored_resume.md").write_text(CV, encoding="utf-8")
    code = main_cli(
        [
            "review",
            "ada",
            "--artifacts",
            str(art),
            "--job",
            json.dumps(JOB),
        ]
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "cover_letter.md" in captured.out
    assert "Recovery" in captured.out
    assert not (art / "tailored_resume.revised.md").exists()


def test_tailor_review_writes_letter_and_keeps_original(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.cli import main_cli
    from gomjobbar.config import CONFIG
    from gomjobbar.intelligence import GomJobbar

    monkeypatch.setitem(CONFIG, "db_path", str(tmp_path / "journal.db"))
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.setitem(CONFIG, "grok_api_key", None)
    GomJobbar().update_journal("ada", JOURNAL)
    out = tmp_path / "out"
    code = main_cli(
        [
            "tailor",
            "ada",
            "--job",
            json.dumps(JOB),
            "--output",
            str(out),
            "--review",
            "--skip-preflight",
        ]
    )
    assert code == 0
    original = (out / "tailored_resume.md").read_text(encoding="utf-8")
    assert original.strip()
    assert (out / "cover_letter.md").is_file()
    assert not (out / "cover_letter.revised.md").exists()
    assert not (out / "tailored_resume.revised.md").exists()
    assert (out / "review.md").is_file()
    assert (out / "tailored_resume.md").read_text(encoding="utf-8") == original
