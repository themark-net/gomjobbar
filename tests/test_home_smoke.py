"""Offline Streamlit Home smoke on a seeded sim journal (no LLM, no network).

Boots the real ``streamlit_app.py``. Home auto-runs the latest inbound lead
(``gomjobbar.ui.simple._home`` → ``_show_result``). With no GROK/XAI key and
``USE_OLLAMA=false`` that path is the offline stub.

How this fails:
- ``pick_operator_user`` returns an empty row (legacy default) → session user is not
  ``sim`` and the latest lead title never renders.
- ``CONFIG['db_path']`` / ``JOURNAL_DB_PATH`` still point at the operator DB →
  wrong journal, or a write into ``gomjobbar_journal.db``.
- An LLM key or ``USE_OLLAMA=true`` leaks in → auto-run leaves the offline stub
  (network or hang).

Recover: re-seed a temp DB, point ``CONFIG['db_path']`` and ``JOURNAL_DB_PATH``
at it, unset the LLM keys, set ``USE_OLLAMA=false``, rerun this file.
Do not point the test at the operator journal.
"""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from gomjobbar.config import CONFIG
from gomjobbar.db import ExperienceJournalDB
from gomjobbar.sim_dogfood import seed_sim_dogfood
from gomjobbar.ui.autorun import pick_latest_lead

_APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"
_LLM_KEYS = ("GROK_API_KEY", "XAI_API_KEY", "GOMJOBBAR_USER")


def _visible_text(at: AppTest) -> str:
    chunks: list[str] = []
    for name in (
        "title",
        "header",
        "subheader",
        "markdown",
        "caption",
        "text",
        "code",
        "warning",
        "error",
        "info",
        "success",
    ):
        for el in getattr(at, name):
            value = getattr(el, "value", None)
            if value:
                chunks.append(str(value))
    for el in at.metric:
        chunks.append(f"{getattr(el, 'label', '')} {getattr(el, 'value', '')}")
    return "\n".join(chunks)


def test_home_renders_seeded_sim_latest_lead(tmp_path: Path, monkeypatch) -> None:
    """Home on the sim journal shows that user's latest lead and selects ``sim``."""
    db_path = tmp_path / "journal.db"
    # Auto-run writes artifacts relative to cwd. Keep them in the temp dir.
    monkeypatch.chdir(tmp_path)
    for key in _LLM_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.setenv("JOURNAL_DB_PATH", str(db_path))
    monkeypatch.setitem(CONFIG, "db_path", str(db_path))
    monkeypatch.setitem(CONFIG, "grok_api_key", None)
    monkeypatch.setitem(CONFIG, "use_ollama", False)

    seeded = seed_sim_dogfood(db_path, "sim")
    assert seeded.get("ok"), seeded
    journal = ExperienceJournalDB(str(db_path)).get("sim")
    lead = pick_latest_lead(journal)
    title = str((lead or {}).get("title") or "").strip()
    assert title, "seeded sim journal has no latest lead title"

    at = AppTest.from_file(str(_APP), default_timeout=60).run(timeout=60)

    assert not at.exception, at.exception
    # Home does not paint the user key (Admin does). The selection ``_ensure_user``
    # stores is the session value ``pick_operator_user`` just wrote.
    assert at.session_state["gj_user_key"] == "sim"
    engine = at.session_state["gj_engine"]
    assert Path(engine.db.db_path).resolve() == db_path.resolve()

    rendered = _visible_text(at)
    assert title in rendered
    assert "offline stub" in rendered.lower()
