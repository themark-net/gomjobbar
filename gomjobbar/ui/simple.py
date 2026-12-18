"""One-column operator Home + Admin (Decision 0022).

No sidebar stages. No job picker. No approve gates. Ask only when a posting
cannot be retrieved and stored text is too thin.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

import streamlit as st

from gomjobbar import GomJobbar
from gomjobbar.catchbox import test_catchbox_retrieval
from gomjobbar.config import CONFIG
from gomjobbar.job_control import preflight_llm
from gomjobbar.ui.autorun import (
    ingest_inbound,
    load_latest_job,
    pick_operator_user,
    write_home_artifacts,
)
from gomjobbar.draft_sources import append_role, first_role_needing_sentence, set_role_sentence
from gomjobbar.field_fills import list_fills
from gomjobbar.intelligence import matched_roles_caption
from gomjobbar.resume_check import format_send_check
from gomjobbar.ui.loop import DEFAULT_OPERATOR_KEY, job_label, journal_counts, journal_is_seeded

_CSS = """
<style>
[data-testid="stSidebar"], [data-testid="stSidebarNav"], [data-testid="stHeader"] { display: none; }
div.block-container { max-width: 40rem; padding-top: 2.2rem; }
.gj-kicker { color: #6b4f00; font-weight: 650; letter-spacing: 0.02em; font-size: 0.8rem; }
.gj-quiet { color: #5b6770; font-size: 0.9rem; }
</style>
"""


def _engine() -> GomJobbar:
    if "gj_engine" not in st.session_state:
        st.session_state["gj_engine"] = GomJobbar()
    return st.session_state["gj_engine"]


def _ensure_user() -> str:
    engine = _engine()
    current = str(st.session_state.get("gj_user_key") or "").strip()
    picked = pick_operator_user(engine.db, current or None)
    st.session_state["gj_user_key"] = picked
    return picked


def run() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
    if st.session_state.get("gj_admin"):
        _admin()
        return
    _home()


def _home() -> None:
    user = _ensure_user()
    engine = _engine()
    st.markdown('<div class="gj-kicker">never auto-submit</div>', unsafe_allow_html=True)
    st.title("Gom-Jobbar")
    st.markdown(
        '<p class="gj-quiet">Drop a note or check mail. Jobs run. Experience files. '
        "We only stop if a posting is missing.</p>",
        unsafe_allow_html=True,
    )

    up = st.file_uploader(
        "Drop a note, resume, or job posting",
        type=["pdf", "png", "jpg", "jpeg", "webp", "txt", "md", "docx", "json", "wav", "mp3", "m4a"],
        label_visibility="collapsed",
    )
    mail, _ = st.columns(2)
    with mail:
        check_mail = st.button("Check mail", use_container_width=True)

    if up is not None and st.session_state.get("gj_last_upload") != up.name:
        st.session_state["gj_last_upload"] = up.name
        suffix = Path(up.name).suffix or ".bin"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(up.getbuffer())
            path = tmp.name
        engine.capture_land(user, source_path=path, filename=up.name, provenance={"source": "home"})
        _run_sequence(engine, user, reason=f"filed {up.name}")

    if check_mail:
        try:
            engine.catchbox_poll(user)
        except Exception as exc:
            st.error(f"Mail failed — {exc}")
        else:
            _run_sequence(engine, user, reason="checked mail")

    if st.session_state.get("gj_need_paste"):
        st.warning("We could not retrieve that posting. Paste the text.")
        pasted = st.text_area("Posting", height=180, key="gj_paste_body")
        if st.button("Continue with this posting") and pasted.strip():
            job = {"title": "Pasted posting", "description": pasted.strip(), "source": "paste"}
            _prepare(engine, user, job)
            st.session_state["gj_need_paste"] = False
            st.rerun()

    if st.button("Admin", type="secondary"):
        st.session_state["gj_admin"] = True
        st.rerun()

    _show_result()


def _run_sequence(engine: GomJobbar, user: str, *, reason: str) -> None:
    try:
        ingest = ingest_inbound(engine, user)
        st.session_state["gj_ingest"] = ingest
        st.session_state["gj_reason"] = reason
        loaded = load_latest_job(engine, user)
        st.session_state["gj_loaded"] = loaded
        if loaded.get("need_paste"):
            st.session_state["gj_need_paste"] = True
            return
        job = loaded.get("job")
        if job:
            _prepare(engine, user, job)
    except Exception as exc:
        st.error(str(exc))


def _prepare(engine: GomJobbar, user: str, job: dict[str, Any]) -> None:
    try:
        with st.spinner("Preparing materials…"):
            package = engine.generate_tailored_application(user, job)
            written: dict[str, Any] = {}
            status = str(package.get("status") or "")
            if status not in {"FAIL", "REVIEW"}:
                written = write_home_artifacts(engine, user, job, package)
    except Exception as exc:
        st.error(f"Could not prepare materials — {exc}")
        st.session_state["gj_job"] = job
        return
    st.session_state["gj_job"] = job
    st.session_state["gj_package"] = package
    st.session_state["gj_written"] = written
    st.session_state["gj_need_paste"] = False


def _add_role_form() -> None:
    """Shown only when the score has no matching role."""
    with st.form("gj_add_role"):
        title = st.text_input("Role title")
        company = st.text_input("Company")
        submitted = st.form_submit_button("Add role")
    if not submitted:
        return
    engine = _engine()
    user = st.session_state.get("gj_user_key") or DEFAULT_OPERATOR_KEY
    journal = engine.get_journal(user) or {}
    result = append_role(journal, title=title, company=company)
    if not result.get("ok"):
        st.caption(str(result.get("error") or "Name the role."))
        return
    engine.update_journal(user, journal)
    job = st.session_state.get("gj_job")
    if isinstance(job, dict):
        _prepare(engine, user, job)
    st.rerun()


def _role_sentence_form(job: dict[str, Any]) -> None:
    """Shown only when every matching role lacks a description and an achievement."""
    engine = _engine()
    user = st.session_state.get("gj_user_key") or DEFAULT_OPERATOR_KEY
    journal = engine.get_journal(user) or {}
    role = first_role_needing_sentence(journal, job)
    if not role:
        return
    title = str(role.get("title") or "").strip()
    company = str(role.get("company") or "").strip()
    who = title + (f" at {company}" if company else "")
    st.caption(f"What did you do as {who}?")
    with st.form("gj_role_sentence"):
        sentence = st.text_input("One sentence")
        submitted = st.form_submit_button("Save")
    if not submitted:
        return
    result = set_role_sentence(journal, title=title, company=company, sentence=sentence)
    if not result.get("ok"):
        st.caption(str(result.get("error") or "Add a sentence about what you did."))
        return
    engine.update_journal(user, journal)
    _prepare(engine, user, job)
    st.rerun()


def _show_result() -> None:
    ingest = st.session_state.get("gj_ingest") or {}
    job = st.session_state.get("gj_job")
    package = st.session_state.get("gj_package")
    written = st.session_state.get("gj_written") or {}
    loaded = st.session_state.get("gj_loaded") or {}

    filed_e = int(ingest.get("experiences_filed") or 0)
    filed_j = int(ingest.get("jobs_filed") or 0)
    if filed_e or filed_j:
        bits = []
        if filed_e:
            bits.append(f"{filed_e} experience")
        if filed_j:
            bits.append(f"{filed_j} job")
        st.caption("Filed " + " · ".join(bits) + ". No questions.")

    if loaded.get("fetch_failed") and not loaded.get("need_paste") and job:
        st.caption("Posting URL failed; used the text we already had.")

    if job and package:
        st.subheader(job_label(job) or "This job")
        score = package.get("assessment") or package.get("fit") or {}
        if isinstance(score, dict) and score.get("overall_score") is not None:
            roles = matched_roles_caption(score)
            if roles is None:
                st.caption(
                    "No journal role matches this posting. "
                    "Add a matching role before treating a fit number as evidence."
                )
                _add_role_form()
            else:
                st.metric("Fit", score.get("overall_score"))
                if roles:
                    st.caption(roles)
                if isinstance(job, dict):
                    if str(package.get("status") or "") == "REVIEW" and package.get("recovery"):
                        st.caption(str(package.get("recovery")))
                    _role_sentence_form(job)
        check = package.get("send_check")
        if isinstance(check, dict) and check:
            st.caption(format_send_check(check))
        for warning in package.get("warnings") or []:
            st.caption(str(warning))
        resume = str(package.get("targeted_resume_md") or "").strip()
        if str(package.get("status") or "") == "FAIL":
            recovery = str(package.get("recovery") or "").strip()
            if recovery:
                st.caption(recovery)
        elif resume:
            st.markdown(resume[:2500] + ("…" if len(resume) > 2500 else ""))
        if written:
            st.caption("Local files only. You submit.")
            for name, path in written.items():
                st.code(f"{name}\n{path}", language="text")
        return

    engine = _engine()
    user = st.session_state.get("gj_user_key") or DEFAULT_OPERATOR_KEY
    journal = engine.get_journal(user) or {}
    counts = journal_counts(journal)
    if journal_is_seeded(journal) and not job:
        leads = journal.get("job_leads") or []
        if leads and not st.session_state.get("gj_autoran"):
            if not st.session_state.get("gj_autorun_armed"):
                st.session_state["gj_autorun_armed"] = True
                st.caption("Preparing the latest inbound job…")
                st.rerun()
            st.session_state["gj_autoran"] = True
            _run_sequence(engine, user, reason="latest inbound")
            st.rerun()
        st.caption(
            f"Journal ready ({counts.get('experiences', 0)} experiences). "
            "Drop a posting or check mail."
        )
        return
    st.caption("Nothing here yet. Drop a file or check mail.")


def _admin() -> None:
    st.title("Admin")
    st.caption("Knobs stay here. Home does not ask these.")
    if st.button("← Home"):
        st.session_state["gj_admin"] = False
        st.rerun()

    engine = _engine()
    key = st.text_input("User key", value=_ensure_user())
    if key.strip() and key.strip() != st.session_state.get("gj_user_key"):
        st.session_state["gj_user_key"] = key.strip()
        st.rerun()

    st.write(f"JOURNAL_DB_PATH: `{CONFIG.get('db_path')}`")
    st.write(f"Users in DB: {', '.join(engine.db.list_user_keys()) or '(none)'}")
    user = st.session_state.get("gj_user_key") or key.strip()
    fills = list_fills(engine.get_journal(user))
    st.subheader("Application fields")
    st.caption(
        f"{len(fills)} saved. On a company form, click the Gom-Jobbar fills icon "
        "(load unpacked from gomjobbar/browser) while capture serve is running. "
        "Exact fields pre-fill. A close label is an assumption: editing it saves a new field "
        "and leaves the original. Identical fields update the latest value. Nothing is submitted."
    )
    for row in fills[:8]:
        label = str(row.get("label") or row.get("fingerprint") or "field")
        st.text(f"{label}: {str(row.get('value') or '')[:80]}")

    if st.button("Retest LM"):
        try:
            preflight_llm(engine.job_control, require_model=True)
            st.success("LM preflight ok")
        except Exception as exc:
            st.error(str(exc))
    if st.button("Retest IMAP"):
        try:
            st.json(test_catchbox_retrieval())
        except Exception as exc:
            st.error(str(exc))

    st.code(
        "uv run gomjobbar --help\n"
        "uv run gomjobbar capture land USER --file ./note.pdf\n"
        "uv run gomjobbar leads list USER\n"
        "uv run gomjobbar tailor USER --job-url https://… --output ./artifacts/job",
        language="bash",
    )
    if st.session_state.get("gj_package"):
        with st.expander("Last synthesis JSON"):
            st.json(st.session_state["gj_package"])
