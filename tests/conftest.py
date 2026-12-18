"""Shared fixtures for offline CI tests (no live LLM / IMAP)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from gomjobbar import ExperienceJournalDB, GomJobbar

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture(autouse=True)
def _isolate_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the default journal at a temp folder.

    The product default is the user data dir. A test that calls ``GomJobbar()``
    without this fixture would open that real directory.

    How this fails: the fixture is removed and a later test writes a journal
    under the operator's home. Recovery: keep the fixture, or set
    ``JOURNAL_DB_PATH`` and ``CONFIG['db_path']`` inside the test.
    A test of the unset-env default must clear ``GOMJOBBAR_DATA_DIR`` itself
    and pass a stand-in ``HOME`` / ``XDG_DATA_HOME``.
    """
    data = tmp_path / "isolated-data"
    data.mkdir()
    monkeypatch.setenv("GOMJOBBAR_DATA_DIR", str(data))
    # Empty string is unset for journal_db_path, and the undo drops dotenv leaks.
    monkeypatch.setenv("JOURNAL_DB_PATH", "")
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "db_path", str(data / "gomjobbar_journal.db"))
    monkeypatch.setitem(CONFIG, "data_dir", str(data))
    monkeypatch.setitem(CONFIG, "artifacts_dir", str(data / "artifacts"))


@pytest.fixture(autouse=True)
def _stub_ollama_tags(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unit tests do not probe a live Ollama. Opt in with GOMJOBBAR_LIVE=1."""
    if os.environ.get("GOMJOBBAR_LIVE") == "1":
        return
    from gomjobbar import review

    monkeypatch.setattr(review, "ollama_model_names", lambda: None)


@pytest.fixture
def golden_journal() -> dict[str, Any]:
    return json.loads((FIXTURES / "golden_journal.json").read_text(encoding="utf-8"))


@pytest.fixture
def golden_job() -> dict[str, Any]:
    return json.loads((FIXTURES / "golden_job.json").read_text(encoding="utf-8"))


@pytest.fixture
def memory_jb(golden_journal: dict[str, Any]) -> GomJobbar:
    """GomJobbar with in-memory DB and seeded golden journal (no disk, no network)."""
    jb = GomJobbar(db=ExperienceJournalDB(":memory:"))
    jb.update_journal("fixture-user", golden_journal)
    # Prevent configure_llm / real API on accidental lm access until tests set a mock
    jb._lm = MagicMock(name="offline_lm")
    return jb


def fake_assess_pred() -> SimpleNamespace:
    return SimpleNamespace(
        overall_score=84,
        skills_match=88,
        experience_match=80,
        qualification_match=70,
        reasoning="Mock DSPy: strong platform overlap with Kubernetes and Python evidence.",
        recommendations=["Highlight multi-cluster ownership", "Quantify deploy latency wins"],
        missing_skills=["Go"],
        strength_areas=["Kubernetes", "Python", "CI/CD"],
    )


def fake_synthesize_pred() -> SimpleNamespace:
    return SimpleNamespace(
        tailored_summary="Platform engineer with Kubernetes and Python impact for this Staff role.",
        suggested_bullets=[
            "Reduced deploy time 40% via pipeline consolidation",
            "Operated multi-cluster Kubernetes for 50+ services",
        ],
        key_themes=["Platform reliability", "Developer velocity", "Observability"],
        gaps_and_mitigation=["Limited Go — emphasize Python platform tooling"],
    )


def fake_targeted_pred() -> SimpleNamespace:
    return SimpleNamespace(
        targeted_resume_md=(
            "# Alex Example\n\n## Summary\n"
            "Staff-leaning platform engineer focused on Kubernetes and CI/CD.\n\n"
            "## Experience\n- Senior Platform Engineer, Acme Labs\n"
        ),
        cover_letter_draft="I am excited about Example Corp's platform role given my multi-cluster work.",
        example_qa=["Q: Why us? A: Your scale matches my multi-cluster experience."],
    )


class _RoutingPredict:
    """Stand-in for dspy.Predict: returns fixed outputs based on Signature class name."""

    def __init__(self, signature: type):
        self._name = getattr(signature, "__name__", "") or str(signature)

    def __call__(self, **_kwargs: Any) -> SimpleNamespace:
        if self._name == "AssessJobFit":
            return fake_assess_pred()
        if self._name == "SynthesizeTailoring":
            return fake_synthesize_pred()
        if self._name == "GenerateTargetedMaterials":
            return fake_targeted_pred()
        # Unknown signature — empty namespace so getattr defaults apply
        return SimpleNamespace()
