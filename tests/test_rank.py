"""Batch rank over journal job_leads. Offline. No tailor, no apply."""

from __future__ import annotations

import json
from pathlib import Path


def _offline(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "db_path", str(tmp_path / "journal.db"))
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.setitem(CONFIG, "grok_api_key", None)


def test_sim_journal_ranks_offline_and_sorted(tmp_path: Path, monkeypatch, capsys) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.cli import main_cli
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.sim_dogfood import seed_sim_dogfood

    seed_sim_dogfood(tmp_path / "journal.db", "sim")
    from gomjobbar.rank import rank_leads

    first = rank_leads(GomJobbar(), "sim", source="mailbox")
    second = rank_leads(GomJobbar(), "sim", source="mailbox")
    assert first["status"] == "PASS"
    assert first["submitted"] is False
    assert len(first["rows"]) == 2
    assert [row["score"] for row in first["rows"]] == [row["score"] for row in second["rows"]]
    assert [row["job_key"] for row in first["rows"]] == [row["job_key"] for row in second["rows"]]
    scores = [row["score"] for row in first["rows"]]
    assert scores == sorted(scores, reverse=True)
    assert all(row["backend"] == "heuristic" for row in first["rows"])
    assert all(row["budget_exhausted"] is False for row in first["rows"])
    titles = {row["title"] for row in first["rows"]}
    assert titles == {"Staff Platform Engineer", "Senior Site Reliability Engineer"}
    journal = GomJobbar().get_journal("sim")
    assert journal is not None
    assert "job_rank" not in journal

    code = main_cli(["rank", "sim", "--source", "mailbox"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Staff Platform Engineer" in out
    payload = json.loads(out[out.index("{") :])
    assert payload["submitted"] is False
    assert len(payload["rows"]) == 2
    assert "tailor" not in out.lower()


def test_role_match_outranks_an_unrelated_lead(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.rank import rank_leads

    GomJobbar().update_journal(
        "ada",
        {
            "name": "Ada",
            "skills": ["Python", "Linux"],
            "experiences": [
                {"title": "Platform Engineer", "company": "Example", "description": "Python services on Linux."}
            ],
            "job_leads": [
                {
                    "id": "mail",
                    "title": "Mail Clerk",
                    "company": "Desk",
                    "description": "Sort the front desk stamps and greet visitors each morning.",
                    "source": "mailbox",
                },
                {
                    "id": "plat",
                    "title": "Platform Engineer",
                    "company": "Example",
                    "description": "Python services on Linux for a remote platform team.",
                    "source": "mailbox",
                },
            ],
        },
    )
    report = rank_leads(GomJobbar(), "ada")
    assert report["status"] == "PASS"
    assert report["rows"][0]["title"] == "Platform Engineer"
    assert report["rows"][0]["score"] > report["rows"][1]["score"]
    assert report["submitted"] is False


def test_equal_scores_break_ties_by_job_key(tmp_path: Path, monkeypatch) -> None:
    """Same score and title must not follow journal insertion order."""
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.rank import rank_leads

    leads = []
    for ident in ("c", "a", "b"):
        leads.append(
            {
                "id": ident,
                "title": "Engineer",
                "company": "Same",
                "description": "Python role",
                "source": "mailbox",
            }
        )
    GomJobbar().update_journal(
        "ada",
        {
            "name": "Ada",
            "skills": ["Python"],
            "experiences": [{"title": "Engineer", "company": "Same", "description": "Python role"}],
            "job_leads": leads,
        },
    )
    report = rank_leads(GomJobbar(), "ada", rescore=True)
    assert report["status"] == "PASS"
    assert len({row["score"] for row in report["rows"]}) == 1
    assert [row["job_key"] for row in report["rows"]] == ["a", "b", "c"]
    assert report["submitted"] is False


def test_unchanged_lead_is_not_rescored(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.sim_dogfood import seed_sim_dogfood

    seed_sim_dogfood(tmp_path / "journal.db", "sim")
    calls = {"n": 0}
    real = GomJobbar._heuristic_assess

    def wrapped(self, user, job):
        calls["n"] += 1
        return real(self, user, job)

    monkeypatch.setattr(GomJobbar, "_heuristic_assess", wrapped)
    from gomjobbar.rank import rank_leads

    jb = GomJobbar()
    first = rank_leads(jb, "sim", write=True, clock=lambda: "2026-01-01T00:00:00+00:00")
    assert first["status"] == "PASS"
    assert calls["n"] == 2
    again = rank_leads(jb, "sim", write=True, clock=lambda: "2026-06-01T00:00:00+00:00")
    assert calls["n"] == 2
    assert all(row["skipped"] is True for row in again["rows"])
    assert all(row["scored_at"] == "2026-01-01T00:00:00+00:00" for row in again["rows"])
    rescored = rank_leads(jb, "sim", write=True, rescore=True, clock=lambda: "2026-06-01T00:00:00+00:00")
    assert calls["n"] == 4
    assert all(row["skipped"] is False for row in rescored["rows"])
    assert all(row["scored_at"] == "2026-06-01T00:00:00+00:00" for row in rescored["rows"])
    stored = GomJobbar().get_journal("sim")
    assert stored is not None
    entries = stored["job_rank"]["entries"]
    assert set(entries) == {"job-sim-platform-001", "job-sim-sre-002"}
    assert all(row["scored_at"] == "2026-06-01T00:00:00+00:00" for row in entries.values())


def test_budget_exhaustion_labels_heuristic_rows(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.sim_dogfood import seed_sim_dogfood

    seed_sim_dogfood(tmp_path / "journal.db", "sim")

    def boom(self, user, job):
        raise AssertionError("assess_job_fit must not run when the call budget is already spent")

    monkeypatch.setattr(GomJobbar, "assess_job_fit", boom)
    jb = GomJobbar()
    jb._lm = object()
    jb.job_control.max_llm_calls = 0
    from gomjobbar.rank import rank_leads

    report = rank_leads(jb, "sim")
    assert report["status"] == "PASS"
    assert len(report["rows"]) == 2
    assert all(row["budget_exhausted"] is True for row in report["rows"])
    assert all(row["backend"] == "heuristic" for row in report["rows"])
    assert all(isinstance(row["score"], (int, float)) for row in report["rows"])


def test_empty_leads_exits_0_with_a_clear_message(tmp_path: Path, monkeypatch, capsys) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.cli import main_cli
    from gomjobbar.intelligence import GomJobbar

    GomJobbar().update_journal("ada", {"name": "Ada", "job_leads": []})
    code = main_cli(["rank", "ada"])
    out = capsys.readouterr().out
    assert code == 0
    assert "No job leads" in out


def test_corrupt_lead_is_skipped_with_a_warning(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar

    GomJobbar().update_journal(
        "ada",
        {
            "name": "Ada",
            "skills": ["Python"],
            "experiences": [{"title": "Engineer", "company": "Acme", "description": "Python platform"}],
            "job_leads": [
                "not-a-lead",
                {
                    "id": "ok-1",
                    "title": "Platform Engineer",
                    "company": "Acme",
                    "description": "Python kubernetes platform work for a remote team that runs CI.",
                    "source": "mailbox",
                    "url": "https://example.com/jobs/ok-1",
                },
            ],
        },
    )
    from gomjobbar.rank import rank_leads

    report = rank_leads(GomJobbar(), "ada")
    assert report["status"] == "PASS"
    assert len(report["rows"]) == 1
    assert report["rows"][0]["title"] == "Platform Engineer"
    assert report["warnings"]
    assert any("corrupt" in warning.lower() for warning in report["warnings"])


def test_missing_journal_fails_with_recovery(tmp_path: Path, monkeypatch, capsys) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.cli import main_cli

    code = main_cli(["rank", "nobody"])
    out = capsys.readouterr().out
    assert code == 1
    assert "FAIL" in out
    assert "Recovery" in out
    assert "submitted" in out
    payload = json.loads(out[out.index("{") :])
    assert payload["status"] == "FAIL"
    assert payload["submitted"] is False
    assert payload["rows"] == []
    assert "Recovery" in payload["recovery"]
