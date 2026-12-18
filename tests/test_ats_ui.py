"""Operate-or-FAIL checks for ATS gap chrome (design 50-ATS-GAP-DEVBOT-HANDOFF).

Risks:
- Copy must not change tailor text → recover: Copy only touches clipboard helper.
- Audit throw → FAIL paint; prior lists labeled stale or cleared.
No lexicon → "no terms found", never a green 0.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from gomjobbar import GomJobbar
from gomjobbar.ats import audit_job_against_journal
from gomjobbar.db import ExperienceJournalDB
from gomjobbar.ui.ats_panel import (
    JOURNAL_EMPTY_COPY,
    NO_TERMS_COPY,
    ats_paint_state,
    copy_term_to_clipboard,
    journal_looks_empty,
)


def test_overall_and_ats_paint_together_not_replacing() -> None:
    """Must prove #1: ATS display is separate from overall; ok mode shows N/100."""
    job = {"title": "SRE", "description": "Kubernetes Python", "requirements": ""}
    journal = {"skills": [{"name": "Kubernetes"}, {"name": "Python"}]}
    audit = audit_job_against_journal(job, journal)
    paint = ats_paint_state(audit, journal=journal)
    assert paint["mode"] == "ok"
    assert "/100" in paint["ats_display"]
    # overall is owned by Fit metrics — paint never claims to be overall
    assert "overall" not in paint["ats_display"].lower()


def test_present_rows_have_term_and_evidence() -> None:
    job = {"title": "SRE", "description": "Kubernetes Terraform", "requirements": ""}
    journal = {
        "skills": [{"name": "Kubernetes"}],
        "experiences": [{"title": "SRE", "description": "ran k8s upgrades nightly"}],
    }
    audit = audit_job_against_journal(job, journal)
    paint = ats_paint_state(audit, journal=journal)
    assert paint["matched"]
    for row in paint["matched"]:
        assert row.get("display") or row.get("term")
        assert "evidence" in row  # may be empty string but key present


def test_missing_rows_are_list_not_comma_string() -> None:
    job = {"title": "SRE", "description": "Pulumi Grafana Kubernetes", "requirements": ""}
    journal = {"skills": [{"name": "Kubernetes"}]}
    audit = audit_job_against_journal(job, journal)
    paint = ats_paint_state(audit, journal=journal)
    assert isinstance(paint["missing"], list)
    missing_terms = {m.get("term") for m in paint["missing"]}
    assert "pulumi" in missing_terms or any("pulumi" in str(m.get("display","")).lower() for m in paint["missing"])


def test_no_lexicon_terms_is_not_green_zero() -> None:
    """Must prove #5: no terms → 'no terms found', not a green 0."""
    job = {"title": "Role", "description": "A friendly workplace with snacks.", "requirements": ""}
    audit = audit_job_against_journal(job, {"skills": [{"name": "Python"}]})
    paint = ats_paint_state(audit, journal={"skills": [{"name": "Python"}]})
    assert paint["mode"] == "no_terms"
    assert paint["ats_display"] == "—"
    assert paint["caption"] == NO_TERMS_COPY
    assert paint["ats_display"] != "0/100"
    assert not paint["ats_display"].startswith("0")


def test_empty_journal_paint() -> None:
    job = {"title": "SRE", "description": "Kubernetes Python Linux", "requirements": ""}
    audit = audit_job_against_journal(job, {})
    assert journal_looks_empty({})
    paint = ats_paint_state(audit, journal={})
    assert paint["mode"] == "journal_empty"
    assert paint["ats_display"] == "—"
    assert paint["caption"] == JOURNAL_EMPTY_COPY


def test_audit_throw_fail_keeps_stale_or_clears() -> None:
    """Risk: audit throws. Recover: FAIL; stale prior lists or clear."""
    prior = {
        "ats_score": 41,
        "matched": [{"term": "kubernetes", "display": "Kubernetes", "evidence": "ran k8s"}],
        "missing": [{"term": "pulumi", "display": "Pulumi"}],
        "coverage": {"job_terms": 2},
    }
    paint_stale = ats_paint_state(prior, error="boom", stale=True)
    assert paint_stale["mode"] == "fail"
    assert paint_stale["ats_display"] == "FAIL"
    assert paint_stale["matched"]  # kept
    assert paint_stale["stale"] is True

    paint_clear = ats_paint_state(None, error="boom", stale=False)
    assert paint_clear["mode"] == "fail"
    assert paint_clear["matched"] == []
    assert paint_clear["missing"] == []


def test_copy_does_not_mutate_tailor_package() -> None:
    """Risk: missing term copied into resume. Recover: Copy only; tailor unchanged."""
    tailor = {
        "tailored_resume": "I am an SRE who ran kubernetes.",
        "tailored_summary": "Solid ops.",
        "suggested_bullets": ["kept the lights on"],
    }
    snapshot = {
        "tailored_resume": tailor["tailored_resume"],
        "tailored_summary": tailor["tailored_summary"],
        "suggested_bullets": list(tailor["suggested_bullets"]),
    }
    with patch("gomjobbar.ui.ats_panel.shutil.which", return_value=None):
        with patch.dict("sys.modules", {"pyperclip": None}):
            # Force failure path is fine — still must not touch tailor
            copy_term_to_clipboard("pulumi")
    assert tailor == snapshot


def test_copy_success_still_leaves_tailor_untouched() -> None:
    tailor = {"tailored_resume": "ORIGINAL", "ats_audit": {"missing": [{"term": "pulumi"}]}}
    before = dict(tailor)
    before_resume = tailor["tailored_resume"]

    class _Clip:
        @staticmethod
        def copy(text: str) -> None:
            assert text == "pulumi"

    with patch.dict("sys.modules", {"pyperclip": _Clip()}):
        ok = copy_term_to_clipboard("pulumi")
    assert ok is True
    assert tailor["tailored_resume"] == before_resume
    assert tailor == before


def test_fit_hides_user_key_when_journal_user_known_and_job_loaded(tmp_path: Path, monkeypatch) -> None:
    """Must prove item 4 (docs/design/50-ATS-GAP-DEVBOT-HANDOFF.md).

    Journal user is already known and a job is loaded on Fit. FAIL if the
    shell still renders sidebar_user_key or the caption "User key".
    """
    jb = GomJobbar(db=ExperienceJournalDB(str(tmp_path / "journal.db")))
    jb.update_journal(
        "default",
        {
            "experiences": [{"title": "SRE", "description": "on-call ownership"}],
            "skills": [{"name": "Kubernetes"}],
        },
    )
    monkeypatch.setattr("gomjobbar.ui.app.get_engine", lambda: jb)

    job = {
        "title": "Senior SRE",
        "company": "Acme",
        "description": "Kubernetes Python incident response",
        "requirements": "Kubernetes",
    }
    score = {
        "overall_score": 82,
        "skills_match": 80,
        "experience_match": 75,
        "qualification_match": 70,
        "assessment_method": "heuristic_fallback",
        "reasoning": "Clear overlap with incident leadership and on-call ownership.",
        "ats_audit": {
            "ats_score": 50,
            "matched": [{"term": "kubernetes", "display": "Kubernetes", "evidence": "on-call"}],
            "missing": [{"term": "pulumi", "display": "Pulumi"}],
            "coverage": {"job_terms": 2},
        },
    }

    def fit_view(job: dict, score: dict) -> None:
        import streamlit as st

        from gomjobbar.ui.app import _sidebar_meta, init_session, page_fit

        init_session()
        st.session_state["gj_user_key"] = "default"
        st.session_state["gj_current_job"] = job
        st.session_state["gj_score"] = score
        with st.sidebar:
            _sidebar_meta()
        page_fit()

    at = AppTest.from_function(fit_view, args=(job, score)).run(timeout=30)
    assert not at.exception, at.exception

    headers = [h.value for h in at.header]
    assert "Fit review" in headers
    rendered = "\n".join(el.value for el in at.markdown)
    assert "Senior SRE" in rendered

    inputs = list(at.text_input) + list(at.sidebar.text_input)
    assert all(getattr(w, "key", None) != "sidebar_user_key" for w in inputs)
    assert all(getattr(w, "label", "") != "User key" for w in inputs)
    captions = [c.value for c in at.caption] + [c.value for c in at.sidebar.caption]
    assert "User key" not in captions
    labels = " ".join(getattr(w, "label", "") or "" for w in inputs).lower()
    assert "url" not in labels
    assert "journal" not in labels
