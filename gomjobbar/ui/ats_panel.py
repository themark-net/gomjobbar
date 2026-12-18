"""ATS keyword gap on the current-job (Fit) view — design 46–50.

Must prove (docs/design/50-ATS-GAP-DEVBOT-HANDOFF.md):
- Overall and ATS together; ATS never replaces overall.
- Present rows: term + evidence. Missing rows: term + Copy.
- Copy copies or FAIL on that row; never writes into the resume.
- No user-key / URL / journal prompt when the job is already loaded.
- No lexicon terms → "no terms found", not a green 0.
- No scraper controls. Rows on the current job, not a new pipeline stage.
"""

from __future__ import annotations

import shutil
import subprocess
from typing import Any

import streamlit as st

from .chrome import fail_panel

# Operator-facing empty/fail paints (journey table).
NO_TERMS_COPY = "no terms found"
JOURNAL_EMPTY_COPY = "journal empty"
ATS_STALE_LABEL = "stale — prior audit; retry on this job"
COPY_FAIL_COPY = "FAIL — could not copy. Retry copy."


def journal_looks_empty(journal: dict[str, Any] | None) -> bool:
    if not journal:
        return True
    for key in ("skills", "experiences", "education", "projects", "raw_text", "summary"):
        val = journal.get(key)
        if isinstance(val, list) and val:
            return False
        if isinstance(val, str) and val.strip():
            return False
    return True


def ats_paint_state(
    audit: dict[str, Any] | None,
    *,
    journal: dict[str, Any] | None = None,
    error: str | None = None,
    stale: bool = False,
) -> dict[str, Any]:
    """Pure paint decision for Overall/ATS chrome. No Streamlit.

    Returns keys: mode (ok|no_terms|journal_empty|fail), ats_display,
    caption, matched, missing, stale.
    """
    if error:
        prior_m = list((audit or {}).get("matched") or []) if stale else []
        prior_x = list((audit or {}).get("missing") or []) if stale else []
        return {
            "mode": "fail",
            "ats_display": "FAIL",
            "caption": error,
            "matched": prior_m,
            "missing": prior_x,
            "stale": stale,
        }
    if not audit:
        return {
            "mode": "fail",
            "ats_display": "—",
            "caption": "ATS not run yet",
            "matched": [],
            "missing": [],
            "stale": False,
        }

    matched = list(audit.get("matched") or [])
    missing = list(audit.get("missing") or [])
    cov = audit.get("coverage") or {}
    job_terms = int(cov.get("job_terms") or (len(matched) + len(missing)))

    if job_terms == 0:
        return {
            "mode": "no_terms",
            "ats_display": "—",
            "caption": NO_TERMS_COPY,
            "matched": [],
            "missing": [],
            "stale": stale,
        }

    if journal_looks_empty(journal) and not matched:
        return {
            "mode": "journal_empty",
            "ats_display": "—",
            "caption": JOURNAL_EMPTY_COPY,
            "matched": matched,
            "missing": missing,
            "stale": stale,
        }

    score = audit.get("ats_score")
    return {
        "mode": "ok",
        "ats_display": f"{score}/100" if score is not None else "—",
        "caption": ATS_STALE_LABEL if stale else "",
        "matched": matched,
        "missing": missing,
        "stale": stale,
    }


def copy_term_to_clipboard(term: str) -> bool:
    """Copy *term* only. Never mutates tailor/resume state. True on success."""
    text = str(term or "").strip()
    if not text:
        return False
    try:
        import pyperclip  # type: ignore

        pyperclip.copy(text)
        return True
    except Exception:
        pass
    for cmd in (
        ["wl-copy", text],
        ["xclip", "-selection", "clipboard"],
    ):
        binary = cmd[0]
        if not shutil.which(binary):
            continue
        try:
            if binary == "xclip":
                subprocess.run(
                    cmd,
                    input=text.encode("utf-8"),
                    check=True,
                    timeout=2,
                )
            else:
                subprocess.run(cmd, check=True, timeout=2)
            return True
        except Exception:
            continue
    return False


def ensure_ats_on_score(
    score: dict[str, Any] | None,
    *,
    engine: Any,
    user_key: str,
    job: dict[str, Any],
) -> tuple[dict[str, Any] | None, str | None, bool]:
    """Return (audit, error, stale). Prefer score['ats_audit']; else no-LLM ats_audit.

    On throw: error string, and prior session audit marked stale (or cleared).
    """
    prior = st.session_state.get("gj_ats_audit")
    if score and isinstance(score.get("ats_audit"), dict) and score["ats_audit"]:
        audit = score["ats_audit"]
        st.session_state["gj_ats_audit"] = audit
        st.session_state["gj_ats_error"] = None
        st.session_state["gj_ats_stale"] = False
        return audit, None, False
    try:
        audit = engine.ats_audit(user_key, job)
        st.session_state["gj_ats_audit"] = audit
        st.session_state["gj_ats_error"] = None
        st.session_state["gj_ats_stale"] = False
        if score is not None:
            score["ats_audit"] = audit
        return audit, None, False
    except Exception as exc:
        err = str(exc) or "ATS audit failed"
        st.session_state["gj_ats_error"] = err
        if prior:
            st.session_state["gj_ats_stale"] = True
            return prior, err, True
        st.session_state["gj_ats_audit"] = None
        st.session_state["gj_ats_stale"] = False
        return None, err, False


def render_ats_gap(
    *,
    score: dict[str, Any],
    job: dict[str, Any],
    journal: dict[str, Any] | None,
    engine: Any,
    user_key: str,
    tailor_package: dict[str, Any] | None = None,
) -> None:
    """Paint Overall + ATS + Present/Missing on the current job (Fit).

    Does not ask for user key, URL, or journal. Does not add scraper chrome.
    Copy never mutates tailor_package / resume text.
    """
    # Snapshot tailor text so tests/operators can prove Copy does not write.
    _ = tailor_package  # unused on purpose — Copy must not touch it

    audit, err, stale = ensure_ats_on_score(
        score, engine=engine, user_key=user_key, job=job
    )
    paint = ats_paint_state(audit, journal=journal, error=err, stale=stale)

    overall = score.get("overall_score", "—")
    c1, c2 = st.columns(2)
    c1.metric("Overall", f"{overall} / 100")
    # Never paint a green 0: use neutral "—" for empty modes; numeric only when ok.
    if paint["mode"] == "ok":
        c2.metric("ATS", paint["ats_display"])
    else:
        c2.metric("ATS", paint["ats_display"])
        if paint["mode"] == "no_terms":
            c2.caption(NO_TERMS_COPY)
        elif paint["mode"] == "journal_empty":
            c2.caption(JOURNAL_EMPTY_COPY)
        elif paint["mode"] == "fail":
            fail_panel("ATS", paint["caption"], "Retry on this job.")

    if paint["caption"] and paint["mode"] in {"no_terms", "journal_empty"}:
        st.info(
            f"ATS — · {paint['caption']}. "
            + (
                "Paste the requirements that are already on the job, or open the posting."
                if paint["mode"] == "no_terms"
                else "Import or open the journal that already exists for this operator."
            )
        )
        return

    if paint["mode"] == "fail" and not (paint.get("matched") or paint.get("missing") or stale):
        return

    if stale:
        st.caption(ATS_STALE_LABEL)

    matched = paint["matched"]
    missing = paint["missing"]

    st.markdown("**Present in journal**")
    if not matched:
        st.caption("None yet.")
    else:
        for i, row in enumerate(matched):
            term = str(row.get("display") or row.get("term") or "")
            evidence = str(row.get("evidence") or "").strip() or "(no evidence line)"
            st.write(f"**{term}**  ·  {evidence}")

    st.markdown("**Missing — do not invent these into the resume**")
    if not missing:
        st.caption("None.")
    else:
        for i, row in enumerate(missing):
            term = str(row.get("display") or row.get("term") or "")
            col_t, col_b = st.columns([4, 1])
            status_key = f"ats_copy_status_{row.get('term') or term}_{i}"
            with col_t:
                st.write(term)
            with col_b:
                btn_key = f"ats_copy_btn_{row.get('term') or term}_{i}"
                if st.button("Copy", key=btn_key):
                    # Prove we never write into tailor/resume: only clipboard.
                    if copy_term_to_clipboard(term):
                        st.session_state[status_key] = "copied"
                    else:
                        st.session_state[status_key] = "fail"
            status = st.session_state.get(status_key)
            if status == "fail":
                st.error(COPY_FAIL_COPY)
            elif status == "copied":
                st.caption(f"Copied “{term}” — not inserted into the resume.")
