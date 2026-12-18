"""Post–Phase I Asks miss-path regression (issue #15).

Design: jobbar-master/design/43–45. Phase E UX: design 18–22.
Decisions 0017 (id map + Pick / Create / Continue-warn) and 0018 (near is
Pick, not fuzzy auto-bind). Locked at tip ≥ a5a9621 (Phase I). Offline.

Out of this suite: fuzzy Expansion, scrapers/JobSpy, sim-dogfood pack,
offline tailor, Phase J.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from gomjobbar import ExperienceJournalDB, GomJobbar
from gomjobbar.cli import main_cli

_REPO_ROOT = Path(__file__).resolve().parents[1]
MISS_SKILL = "ObscureCertXYZ"
USER = "u"


def _job(job_id: str) -> dict:
    return {"id": job_id, "title": "SRE", "description": "platform reliability role"}


def _score() -> dict:
    return {"missing_skills": [MISS_SKILL], "job_id": "score"}


def _jb(tmp_path: Path | None = None) -> GomJobbar:
    if tmp_path is None:
        db = ExperienceJournalDB(":memory:")
    else:
        db = ExperienceJournalDB(str(tmp_path / "journal.db"))
    jb = GomJobbar(db=db)
    jb.update_journal(
        USER,
        {
            "name": "Alex",
            "skills": [{"name": "Python"}, {"name": "Kubernetes"}],
            "experiences": [
                {
                    "title": "SRE",
                    "company": "Acme",
                    "description": "On-call for platform.",
                    "achievements": ["Led a P1 bridge."],
                }
            ],
        },
    )
    return jb


def _row(asks: list[dict], skill: str = MISS_SKILL) -> dict:
    return next(a for a in asks if skill in str(a.get("prompt_text") or ""))


def _cli_payload(out: str) -> dict:
    """Parse the JSON object CLI prints. Structlog may prefix a timestamp line."""
    start = out.find("{")
    assert start >= 0, out
    payload, _end = json.JSONDecoder().raw_decode(out[start:])
    assert isinstance(payload, dict)
    return payload


def _offline_cli_jb(tmp_path: Path) -> GomJobbar:
    """CLI identify runs score; stub it so the miss path stays offline."""
    jb = _jb(tmp_path)
    jb.assess_job_fit = lambda *_a, **_k: _score()  # type: ignore[method-assign]
    return jb


def test_identify_miss_is_map_miss_not_fuzzy() -> None:
    """DoD 1 — identify with no exact sticky is map_status=miss. Near is not reuse."""
    jb = _jb()
    ident = jb.asks_identify(USER, _job("job-miss"), score=_score())
    assert ident["ok"] is True
    row = _row(ident["asks"])
    assert row["status"] == "open"
    assert row["map_status"] == "miss"
    assert row["mapped_fact_refs"] == []
    assert not (row.get("draft_text") or "").strip()
    assert row.get("map_candidates") in ([], None)

    paraphrased = _jb()
    created = paraphrased.asks_create(
        USER,
        answer_text="Cited ObscureCertXYZ in production for two years.",
        category="certs",
        prompt_text="Can you cite your ObscureCertXYZ background in production?",
    )
    assert created["ok"] is True
    sty_id = created["sticky"]["id"]
    again = paraphrased.asks_identify(USER, _job("job-near"), score=_score())
    near = _row(again["asks"])
    assert near["map_status"] == "miss"
    assert near["mapped_fact_refs"] == []
    assert not (near.get("draft_text") or "").strip()
    assert sty_id in [c.get("id") for c in near.get("map_candidates") or []]


def test_pick_sticky_binds_by_id() -> None:
    """DoD 2 — Pick binds sticky:{id} and map=reuse. Wording may diverge."""
    jb = _jb()
    created = jb.asks_create(
        USER,
        answer_text="Production Go at Acme — services and on-call.",
        category="languages",
        prompt_text="Go experience (unrelated wording)",
    )
    assert created["ok"] is True
    sty_id = created["sticky"]["id"]
    ident = jb.asks_identify(USER, _job("job-pick"), score=_score())
    miss = _row(ident["asks"])
    assert miss["map_status"] == "miss"
    filled = jb.asks_fill(USER, miss["id"], sticky_id=sty_id)
    assert filled["ok"] is True
    ask = filled["ask"]
    assert ask["status"] == "drafted"
    assert ask["map_status"] == "reuse"
    assert ask["mapped_fact_refs"] == [f"sticky:{sty_id}"]
    assert "Production Go" in ask["draft_text"]


def test_create_once_exact_prompt_reuses_on_reidentify() -> None:
    """DoD 3 — Create-once stores the exact ask prompt; a later identify reuses it."""
    jb = _jb()
    ident = jb.asks_identify(USER, _job("job-co"), score=_score())
    miss = _row(ident["asks"])
    created = jb.asks_create(
        USER,
        answer_text="Held ObscureCertXYZ through 2028.",
        category="certs",
        ask_id=miss["id"],
    )
    assert created["ok"] is True
    sid = created["sticky"]["id"]
    assert created["sticky"]["prompt_text"] == miss["prompt_text"]
    assert created["sticky"]["prompt_fingerprint"] == miss["prompt_fingerprint"]
    assert created["ask"]["status"] == "filed"
    assert created["ask"]["mapped_fact_refs"] == [f"sticky:{sid}"]

    same = jb.asks_identify(USER, _job("job-co"), score=_score())
    kept = _row(same["asks"])
    assert kept["id"] == miss["id"]
    assert kept["status"] == "filed"
    assert kept["map_status"] == "reuse"
    assert kept["mapped_fact_refs"] == [f"sticky:{sid}"]

    other = jb.asks_identify(USER, _job("job-co-2"), score=_score())
    fresh = _row(other["asks"])
    assert fresh["id"] != miss["id"]
    assert fresh["map_status"] == "reuse"
    assert fresh["mapped_fact_refs"] == [f"sticky:{sid}"]
    assert "through 2028" in fresh["draft_text"]


def test_reidentify_preserves_filed_sticky_id() -> None:
    """DoD 4 — filed + sticky:{id} survives re-identify even when prompts diverge."""
    jb = _jb()
    created = jb.asks_create(
        USER,
        answer_text="Production Go at Acme — services and on-call.",
        category="languages",
        prompt_text="Go experience (unrelated wording)",
    )
    sty_id = created["sticky"]["id"]
    ident = jb.asks_identify(USER, _job("job-filed"), score=_score())
    miss = _row(ident["asks"])
    filled = jb.asks_fill(USER, miss["id"], sticky_id=sty_id)
    assert filled["ask"]["status"] == "drafted"
    filed = jb.asks_file(USER, miss["id"])
    assert filed["ok"] is True
    assert filed["ask"]["status"] == "filed"
    refs = list(filed["ask"]["mapped_fact_refs"])
    again = jb.asks_identify(USER, _job("job-filed"), score=_score())
    row = _row(again["asks"])
    assert row["id"] == miss["id"]
    assert row["status"] == "filed"
    assert row["map_status"] == "reuse"
    assert row["mapped_fact_refs"] == refs == [f"sticky:{sty_id}"]
    assert "MISS" not in str(row.get("map_note") or "")


def test_reidentify_preserves_drafted_sticky_id() -> None:
    """DoD 5 — drafted + sticky:{id} survives re-identify (Pick, not yet filed)."""
    jb = _jb()
    created = jb.asks_create(
        USER,
        answer_text="Led the P1 bridge for 14h.",
        category="incidents",
        prompt_text="Incident leadership (sticky wording)",
    )
    sty_id = created["sticky"]["id"]
    ident = jb.asks_identify(USER, _job("job-draft"), score=_score())
    miss = _row(ident["asks"])
    filled = jb.asks_fill(USER, miss["id"], sticky_id=sty_id)
    assert filled["ask"]["status"] == "drafted"
    again = jb.asks_identify(USER, _job("job-draft"), score=_score())
    row = _row(again["asks"])
    assert row["id"] == miss["id"]
    assert row["status"] == "drafted"
    assert row["map_status"] == "reuse"
    assert row["mapped_fact_refs"] == [f"sticky:{sty_id}"]
    assert "MISS" not in str(row.get("map_note") or "")


def test_open_ask_without_sticky_stays_miss() -> None:
    """DoD 6 — an open ask with no sticky:{id} stays miss across re-identify."""
    jb = _jb()
    jb.asks_create(
        USER,
        answer_text="Production Go at Acme.",
        category="languages",
        prompt_text="Go experience (unrelated wording)",
    )
    ident = jb.asks_identify(USER, _job("job-open"), score=_score())
    miss = _row(ident["asks"])
    assert miss["status"] == "open"
    assert miss["map_status"] == "miss"
    assert miss["mapped_fact_refs"] == []
    silent = jb.asks_fill(USER, miss["id"])
    assert silent["ok"] is False
    again = jb.asks_identify(USER, _job("job-open"), score=_score())
    row = _row(again["asks"])
    assert row["id"] == miss["id"]
    assert row["status"] == "open"
    assert row["map_status"] == "miss"
    assert row["mapped_fact_refs"] == []
    assert not (row.get("draft_text") or "").strip()


def test_cli_pick_then_reidentify_preserves_drafted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """DoD 7 — CLI fill --sticky-id matches Pick; re-identify keeps drafted sticky:{id}."""
    jb = _offline_cli_jb(tmp_path)
    job = json.dumps(_job("job-cli-pick"))
    with patch("gomjobbar.cli.GomJobbar", return_value=jb):
        assert (
            main_cli(
                [
                    "asks",
                    "create",
                    USER,
                    "--category",
                    "languages",
                    "--text",
                    "Production Go at Acme.",
                    "--prompt",
                    "Go experience (unrelated wording)",
                ]
            )
            == 0
        )
        created = _cli_payload(capsys.readouterr().out)
        sty_id = created["sticky"]["id"]
        assert main_cli(["asks", "identify", USER, "--job", job]) == 0
        ident = _cli_payload(capsys.readouterr().out)
        miss = _row(ident["asks"])
        assert miss["map_status"] == "miss"
        assert (
            main_cli(
                [
                    "asks",
                    "fill",
                    USER,
                    "--from-store",
                    "--ask-id",
                    miss["id"],
                    "--sticky-id",
                    sty_id,
                ]
            )
            == 0
        )
        filled = _cli_payload(capsys.readouterr().out)
        assert filled["ask"]["status"] == "drafted"
        assert filled["ask"]["map_status"] == "reuse"
        assert filled["ask"]["mapped_fact_refs"] == [f"sticky:{sty_id}"]
        assert main_cli(["asks", "identify", USER, "--job", job]) == 0
        again = _cli_payload(capsys.readouterr().out)
        row = _row(again["asks"])
        assert row["id"] == miss["id"]
        assert row["status"] == "drafted"
        assert row["map_status"] == "reuse"
        assert row["mapped_fact_refs"] == [f"sticky:{sty_id}"]


def test_cli_create_once_exact_prompt_reuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """DoD 7 — CLI create-once on the ask, then re-identify, reuses sticky:{id}."""
    jb = _offline_cli_jb(tmp_path)
    job = json.dumps(_job("job-cli-co"))
    other = json.dumps(_job("job-cli-co-2"))
    with patch("gomjobbar.cli.GomJobbar", return_value=jb):
        assert main_cli(["asks", "identify", USER, "--job", job]) == 0
        ident = _cli_payload(capsys.readouterr().out)
        miss = _row(ident["asks"])
        assert miss["map_status"] == "miss"
        assert (
            main_cli(
                [
                    "asks",
                    "create",
                    USER,
                    "--category",
                    "certs",
                    "--text",
                    "Held ObscureCertXYZ through 2028.",
                    "--ask-id",
                    miss["id"],
                ]
            )
            == 0
        )
        created = _cli_payload(capsys.readouterr().out)
        sid = created["sticky"]["id"]
        assert created["sticky"]["prompt_fingerprint"] == miss["prompt_fingerprint"]
        assert created["ask"]["status"] == "filed"
        assert created["ask"]["mapped_fact_refs"] == [f"sticky:{sid}"]
        assert main_cli(["asks", "identify", USER, "--job", job]) == 0
        again = _cli_payload(capsys.readouterr().out)
        row = _row(again["asks"])
        assert row["status"] == "filed"
        assert row["map_status"] == "reuse"
        assert row["mapped_fact_refs"] == [f"sticky:{sid}"]
        assert main_cli(["asks", "identify", USER, "--job", other]) == 0
        fresh = _cli_payload(capsys.readouterr().out)
        new_row = _row(fresh["asks"])
        assert new_row["map_status"] == "reuse"
        assert new_row["mapped_fact_refs"] == [f"sticky:{sid}"]


def test_miss_path_does_not_mutate_sacred_or_submit(tmp_path: Path) -> None:
    """DoD 8 — Pick / Create-once / re-identify never touch career-ops or submit."""
    cop = tmp_path / "career-ops"
    cop.mkdir()
    cv = cop / "cv.md"
    cv.write_text("# sacred cv\n", encoding="utf-8")
    before = cv.read_bytes()
    jb = _jb(tmp_path)
    ident = jb.asks_identify(USER, _job("job-sacred"), score=_score())
    miss = _row(ident["asks"])
    created = jb.asks_create(
        USER,
        answer_text="Held ObscureCertXYZ through 2028.",
        category="certs",
        ask_id=miss["id"],
    )
    assert created["ok"] is True
    again = jb.asks_identify(USER, _job("job-sacred"), score=_score())
    assert _row(again["asks"])["map_status"] == "reuse"
    assert cv.read_bytes() == before
    assert list(cop.rglob("*")) == [cv]
    journal = jb.get_journal(USER) or {}
    assert journal.get("sticky_answers")
    assert "qa_answers" not in journal
    app = (_REPO_ROOT / "gomjobbar/ui/app.py").read_text(encoding="utf-8")
    panel = (_REPO_ROOT / "gomjobbar/ui/asks_panel.py").read_text(encoding="utf-8")
    assert 'st.button("Submit' not in app
    assert 'st.button("Submit' not in panel
    assert "never auto-submit" in app.lower()
    assert "There is no submit control here" in app


def test_fit_miss_cta_is_pick_or_create_once() -> None:
    """DoD 9 — Fit miss row: one primary, Pick sticky if stickies exist else Create once."""
    panel = (_REPO_ROOT / "gomjobbar/ui/asks_panel.py").read_text(encoding="utf-8")
    miss_fn = panel.split("def _miss_row_ctas", 1)[1].split("def _ask_row_fit", 1)[0]
    assert "miss_primary_cta" in miss_fn
    assert 'st.button("Pick sticky", type="primary"' in miss_fn
    assert 'st.button("Create once…", type="primary"' in miss_fn
    assert "Bind by sticky id" in panel
    fit = panel.split("def _ask_row_fit", 1)[1].split("def render_fit_asks", 1)[0]
    assert 'st.caption("Store: MISS")' in fit
    assert "_miss_row_ctas(" in fit
    assert "Go to Jobs" in panel
    assert "Go to Capture" in panel


def test_tailor_miss_cta_matches_fit() -> None:
    """DoD 10 — Tailor miss row uses the same Pick / Create-once CTAs. No submit."""
    panel = (_REPO_ROOT / "gomjobbar/ui/asks_panel.py").read_text(encoding="utf-8")
    tailor = panel.split("def _ask_row_tailor", 1)[1].split("def render_tailor_asks", 1)[0]
    assert 'st.caption("Store: MISS")' in tailor
    assert "_miss_row_ctas(" in tailor
    assert 'st.button("Submit' not in panel
    app = (_REPO_ROOT / "gomjobbar/ui/app.py").read_text(encoding="utf-8")
    assert "Continue with open asks" in app
    assert "Stay on Fit" in app


def test_fuzzy_scrapers_and_later_phases_stay_out() -> None:
    """DoD 11 — this lock does not reopen fuzzy, scrapers, sim-dogfood, tailor, or Phase J."""
    asks_src = (_REPO_ROOT / "gomjobbar/asks.py").read_text(encoding="utf-8")
    assert "jobspy" not in asks_src.lower()
    assert "sim_dogfood" not in asks_src
    assert "offline_resume" not in asks_src
    assert "Never Jaccard-auto-bind" in asks_src
    root = (_REPO_ROOT / "gomjobbar")
    assert not (root / "scrapers.py").exists()
    assert not list(root.glob("*phase_j*"))
    assert not list(root.glob("*jobspy*"))
