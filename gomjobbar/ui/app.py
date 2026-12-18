"""Streamlit navigation + pages for the operator loop (Decision 0013)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

import streamlit as st

from gomjobbar import GomJobbar, load_discovered_jobs_from_career_ops, load_job_from_url
from gomjobbar import capture as capture_mod
from gomjobbar.intake import lead_label, list_job_leads, resolve_job_from_lead
from gomjobbar.asks import CTA_APPROVE, fit_approve_primary, job_scope_id
from gomjobbar.catchbox import test_catchbox_retrieval
from gomjobbar.config import CONFIG
from gomjobbar.job_control import LLMBudgetExceeded, LLMTimeoutError, preflight_llm

from .asks_panel import render_fit_asks, render_tailor_asks
from .ats_panel import render_ats_gap
from .packs_panel import drain_assemble_busy, render_fill_pack, render_hitl_gate
from .chrome import (
    advanced_cli,
    empty_state,
    evidence_lines,
    fail_panel,
    inject_css,
    next_card,
    render_loop_strip,
    review_panel,
    status_row,
)
from .loop import (
    DEFAULT_OPERATOR_KEY,
    HealthRow,
    OFFLINE_STUB_CAPTION,
    PipelineSnapshot,
    career_ops_health,
    catchbox_health,
    compute_tier_fail,
    derive_loop,
    is_compute_limited,
    job_label,
    journal_counts,
    journal_gap_hints,
    journal_home_health,
    journal_ready_to_score,
    land_endpoint_health,
    lm_health_from_config,
    ollama_health_from_config,
    slug_for_job,
    tailor_partial_flags,
    write_consumables,
)

PAGES: dict[str, Any] = {}

_SESSION_DEFAULTS: dict[str, Any] = {
    "gj_user_key": DEFAULT_OPERATOR_KEY,
    "gj_current_job": None,
    "gj_score": None,
    "gj_fit_approved": False,
    "gj_fit_continue_anyway": False,
    "gj_tailor_package": None,
    "gj_tailor_approved": False,
    "gj_artifacts": None,
    "gj_catchbox_test": None,
    "gj_ollama_probe": None,
    "gj_discovered_jobs": None,
    "gj_distill_preview": None,
    "gj_last_poll": None,
    "gj_last_import": None,
    "gj_url_fail": None,
    "gj_lead_fail": None,
    "gj_last_distill_apply": None,
    "gj_asks_identified_job": None,
    "gj_create_once_ask_id": None,
    "gj_pick_sticky_ask_id": None,
    "gj_asks_error": None,
    "gj_asks_busy": False,
    "gj_asks_busy_kind": "identify",
    "gj_capture_apply_preview": None,
    "gj_last_capture_apply": None,
    "gj_capture_error": None,
    "gj_pack_error": None,
    "gj_pack_busy": False,
    "gj_pack_continue_warn": False,
    "gj_pack_pick_slot": None,
    "gj_pack_create_slot": None,
    "gj_pack_platform_confirm": False,
}


def init_session() -> None:
    for key, value in _SESSION_DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value


@st.cache_resource
def get_engine() -> GomJobbar:
    return GomJobbar()


def _user() -> str:
    return str(st.session_state.get("gj_user_key") or DEFAULT_OPERATOR_KEY).strip() or DEFAULT_OPERATOR_KEY


def _journal() -> dict[str, Any]:
    return get_engine().get_journal(_user()) or {}


def journal_user_known() -> bool:
    """True when this session's user already has a journal row.

    docs/design/50-ATS-GAP-DEVBOT-HANDOFF.md item 4: never re-ask User key
    once the operator is known. No row yet → False, and the shell keeps the
    existing field so it can still learn the user. No new settings page.
    """
    key = str(st.session_state.get("gj_user_key") or "").strip()
    if not key:
        return False
    try:
        return get_engine().get_journal(key) is not None
    except Exception:
        return False


def _llm_ok() -> tuple[bool, str]:
    cfg = CONFIG
    if cfg.get("use_ollama"):
        probe = st.session_state.get("gj_ollama_probe")
        if probe is None:
            # Credentials/path exist; do not block the loop until Retest fails.
            return True, f"Ollama ({cfg.get('ollama_model')})"
        if probe.get("ok"):
            return True, str(probe.get("model") or cfg.get("ollama_model") or "ollama")
        return False, str(probe.get("error") or "Ollama probe failed")
    if cfg.get("grok_api_key"):
        return True, str(cfg.get("default_model") or "Grok")
    return False, "No GROK_API_KEY and USE_OLLAMA is false"


def snapshot() -> PipelineSnapshot:
    llm_ok, llm_detail = _llm_ok()
    return PipelineSnapshot(
        user_key=_user(),
        journal=_journal(),
        llm_ok=llm_ok,
        llm_detail=llm_detail,
        current_job=st.session_state.get("gj_current_job"),
        score=st.session_state.get("gj_score"),
        fit_approved=bool(st.session_state.get("gj_fit_approved")),
        tailor_package=st.session_state.get("gj_tailor_package"),
        tailor_approved=bool(st.session_state.get("gj_tailor_approved")),
        artifacts=st.session_state.get("gj_artifacts"),
    )


def loop_now():
    return derive_loop(snapshot())


def switch_to(place: str) -> None:
    page = PAGES.get(place)
    if page is not None:
        st.switch_page(page)


def reset_from_job_onward() -> None:
    st.session_state["gj_score"] = None
    st.session_state["gj_fit_approved"] = False
    st.session_state["gj_fit_continue_anyway"] = False
    st.session_state["gj_tailor_package"] = None
    st.session_state["gj_tailor_approved"] = False
    st.session_state["gj_artifacts"] = None
    st.session_state["gj_asks_identified_job"] = None
    st.session_state["gj_create_once_ask_id"] = None
    st.session_state["gj_pick_sticky_ask_id"] = None
    st.session_state["gj_asks_error"] = None
    st.session_state["gj_asks_busy"] = False
    st.session_state["gj_asks_busy_kind"] = "identify"


def set_current_job(job: dict[str, Any] | None) -> None:
    st.session_state["gj_current_job"] = job
    reset_from_job_onward()
    st.session_state["gj_url_fail"] = None
    st.session_state["gj_lead_fail"] = None


def page_shell(place: str, title: str) -> Any:
    init_session()
    inject_css()
    loop = loop_now()
    render_loop_strip(loop)
    st.header(title)
    st.caption(loop.where)
    return loop


# --- Pages -----------------------------------------------------------------


def page_today() -> None:
    loop = page_shell("today", "Today")
    nxt = loop.next
    if loop.stages["seed"].status == "IDLE":
        empty_state("Nothing seeded.")
        home = journal_home_health(str(CONFIG.get("db_path") or ""))
        st.caption(f"User-space home: journal at JOURNAL_DB_PATH / {home.detail}")
        if home.status == "FAIL":
            fail_panel("user-space home", home.detail, home.next_hint)
            if st.button("Open Setup", type="primary"):
                switch_to("setup")
            advanced_cli("today", _user())
            return
        if st.button("Go to Capture", type="primary"):
            switch_to("catch")
        advanced_cli("today", _user())
        return

    st.write(f"**Where you are:** {loop.where}")
    next_card(loop)
    cols = st.columns(2)
    with cols[0]:
        if st.button(nxt.cta, type="primary"):
            switch_to(nxt.place)
    with cols[1]:
        if nxt.secondary_cta and nxt.secondary_place:
            if st.button(nxt.secondary_cta):
                switch_to(nxt.secondary_place)

    counts = journal_counts(_journal())
    llm_ok, llm_detail = _llm_ok()
    cop = career_ops_health(CONFIG)
    listed = get_engine().capture_list(_user())
    mobile_n = sum(
        1
        for item in (listed.get("items") or [])
        if capture_mod.is_mobile_source(str((item.get("provenance") or {}).get("source") or ""))
        and item.get("status") in (capture_mod.STATUS_LANDED, capture_mod.STATUS_STORED, capture_mod.STATUS_NEEDS_JUDGMENT)
    )
    st.markdown("---")
    st.write(
        f"**Journal**  {counts['experiences']} experiences · "
        f"{counts['raw_catches']} raw catches"
        + (f" · last distill {counts['last_distill'][:16]}" if counts["last_distill"] else "")
    )
    if mobile_n:
        st.caption("Review mobile captures in Capture — Process inbox. Not a phone Jobs home.")
        if st.button("Process inbox", key="today_mobile_process"):
            switch_to("catch")
    status_row("LM", "READY" if llm_ok else "FAIL", llm_detail)
    status_row("career-ops path", cop.status, cop.detail, cop.next_hint)
    advanced_cli("today", _user())


def _retest_all() -> None:
    cfg = CONFIG
    if cfg.get("gmx_imap_user") and cfg.get("gmx_imap_password"):
        try:
            st.session_state["gj_catchbox_test"] = test_catchbox_retrieval()
        except Exception as exc:
            st.session_state["gj_catchbox_test"] = {"ok": False, "error": str(exc)}
    else:
        st.session_state["gj_catchbox_test"] = None
    if cfg.get("use_ollama"):
        try:
            st.session_state["gj_ollama_probe"] = preflight_llm(get_engine().job_control, require_model=True)
        except Exception as exc:
            st.session_state["gj_ollama_probe"] = {"ok": False, "error": str(exc)}
    else:
        st.session_state["gj_ollama_probe"] = None


def page_setup() -> None:
    loop = page_shell("setup", "Setup")
    cfg = CONFIG
    llm = lm_health_from_config(cfg)
    if cfg.get("use_ollama") and st.session_state.get("gj_ollama_probe"):
        probe = st.session_state["gj_ollama_probe"]
        if probe.get("ok"):
            llm = HealthRow("LLM", "READY", str(probe.get("model") or cfg.get("ollama_model") or "ollama"), "")
        else:
            llm = HealthRow(
                "LLM",
                "FAIL",
                str(probe.get("error") or "Ollama probe failed"),
                "Start Ollama and pull the model, then Retest.",
            )
    ollama = ollama_health_from_config(cfg, st.session_state.get("gj_ollama_probe"))
    catch = catchbox_health(cfg, st.session_state.get("gj_catchbox_test"))
    cop = career_ops_health(cfg)
    land_h = land_endpoint_health(str(CONFIG.get("land_token") or ""), str(CONFIG.get("db_path") or ""))

    left, right = st.columns([1.35, 0.85])
    with left:
        st.subheader("Environment")
        home = journal_home_health(str(CONFIG.get("db_path") or ""))
        status_row("LLM", llm.status, llm.detail, llm.next_hint)
        status_row("Ollama", ollama.status, ollama.detail, ollama.next_hint)
        status_row("Catchbox TEST", catch.status, catch.detail, catch.next_hint)
        status_row("career-ops path", cop.status, cop.detail, cop.next_hint)
        status_row("user-space home", home.status, home.detail, home.next_hint)
        status_row("Mobile land endpoint", land_h.status, land_h.detail, land_h.next_hint)
        key = st.text_input("User key", value=_user(), key="setup_user_key")
        if key != _user():
            st.session_state["gj_user_key"] = key.strip() or DEFAULT_OPERATOR_KEY
            st.rerun()
        for row in (llm, ollama, catch, cop, home, land_h):
            if row.status == "FAIL":
                fail_panel(row.name, row.detail, row.next_hint)
    with right:
        st.subheader("What’s next")
        if llm.status == "FAIL" or (cfg.get("use_ollama") and ollama.status == "FAIL"):
            st.write("Fix any FAIL before scoring or tailoring.")
        else:
            st.write("Environment can run the loop. Seed the journal next.")
        if st.button("Retest all", type="primary"):
            with st.spinner("Retesting environment…"):
                _retest_all()
            st.rerun()
        if st.button("Retest land endpoint"):
            token = str(CONFIG.get("land_token") or "")
            if not token.strip():
                fail_panel("Mobile land endpoint", "unpaired — no land token", "set GOMJOBBAR_LAND_TOKEN then Retest.")
            elif home.status != "READY":
                fail_panel("Mobile land endpoint", home.detail, home.next_hint)
            else:
                from gomjobbar.land_api import probe_land

                probe = probe_land(get_engine().db, _user())
                if probe.get("ok"):
                    st.success("READY · land accepting captures (fixture probe).")
                else:
                    fail_panel(
                        "Mobile land endpoint",
                        str(probe.get("error") or "probe land failed"),
                        str(probe.get("next") or ""),
                    )
        if loop.stages["seed"].status == "IDLE":
            if st.button("Continue to Capture"):
                switch_to("catch")
        else:
            if st.button("Continue to Journal"):
                switch_to("journal")
    advanced_cli("setup", _user())


def page_journal() -> None:
    page_shell("journal", "Journal")
    journal = _journal()
    counts = journal_counts(journal)
    ready = journal_ready_to_score(journal)
    st.write(f"**Ready to score?**  {'YES' if ready else 'NOT YET'}")
    st.write(
        f"Experiences {counts['experiences']}   ·   Raw catches {counts['raw_catches']}   ·   "
        f"Last distill {counts['last_distill'][:19] or '—'}"
    )
    hints = journal_gap_hints(journal)
    if hints:
        st.caption("Gaps: " + " ".join(hints))

    if not journal_counts(journal)["experiences"] and not journal_counts(journal)["raw_catches"] and not (journal.get("raw_text") or ""):
        empty_state("No journal yet. Land a capture or Poll email — no illustration, just the next step.")
        if st.button("Go to Capture", type="primary"):
            switch_to("catch")
        advanced_cli("journal", _user())
        return

    experiences = journal.get("experiences") or []
    st.subheader("Recent experiences")
    if not experiences:
        st.caption("No structured experiences yet. Apply inbox items on Capture or land a CV.")
    else:
        for exp in experiences[-12:]:
            if not isinstance(exp, dict):
                st.write(f"- {exp}")
                continue
            title = exp.get("title") or "(untitled)"
            company = exp.get("company") or ""
            st.write(f"- **{title}**" + (f" @ {company}" if company else ""))
            ach = exp.get("achievements") or []
            if ach:
                st.caption("; ".join(str(a) for a in ach[:3]))

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Go to Capture"):
            switch_to("catch")
    with c2:
        if st.button("Continue to Jobs", type="primary" if ready else "secondary"):
            switch_to("jobs")
    with st.expander("Advanced: raw JSON"):
        st.json(journal)
    advanced_cli("journal", _user())


def page_catch() -> None:
    page_shell("catch", "Capture / Home")
    st.caption("Land anything here — one inbox for the closed loop.")
    jb = get_engine()
    user = _user()
    home = journal_home_health(str(CONFIG.get("db_path") or ""))
    home_ok = home.status == "READY"
    if not home_ok:
        fail_panel("user-space home", home.detail, home.next_hint)
        if st.button("Open Setup", type="primary", key="capture_home_setup"):
            switch_to("setup")
        st.caption("Drop zone disabled until home READY.")
        advanced_cli("catch", user)
        return

    st.markdown("**Drop zone**")
    st.caption("Drop voice · photo · PDF · file — or click to choose")
    uploaded = st.file_uploader(
        "Drop voice · photo · PDF · file",
        type=["pdf", "png", "jpg", "jpeg", "webp", "gif", "tif", "tiff", "wav", "mp3", "m4a", "ogg", "flac", "txt", "md", "docx", "json", "yml", "yaml"],
        accept_multiple_files=True,
        key="capture_drop",
        label_visibility="collapsed",
    )
    land_clicked = st.button("Land in inbox", type="primary", key="capture_land", disabled=not home_ok)
    if land_clicked:
        if not uploaded:
            fail_panel("land capture", "No file selected.", "Drop a file, then Land in inbox.")
        else:
            files = uploaded if isinstance(uploaded, list) else [uploaded]
            with st.spinner(capture_mod.LOADING_LAND):
                for up in files:
                    suffix = Path(up.name).suffix or ".bin"
                    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                        tmp.write(up.getbuffer())
                        tmp_path = tmp.name
                    res = jb.capture_land(
                        user,
                        title=up.name,
                        filename=up.name,
                        source_path=tmp_path,
                        provenance={"source": "upload"},
                    )
                    if not res.get("ok"):
                        fail_panel("land capture", str(res.get("error") or "land failed"), str(res.get("next") or ""))
                    else:
                        item = res.get("item") or {}
                        st.success(f"PASS · landed {item.get('kind')} `{item.get('id')}` — {item.get('title')}")

    catch_h = catchbox_health(CONFIG, st.session_state.get("gj_catchbox_test"))
    status_row("Catchbox", catch_h.status, catch_h.detail, catch_h.next_hint)
    p1, p2, p3 = st.columns(3)
    with p1:
        poll_clicked = st.button("Poll email", type="secondary", key="poll_inbox", disabled=not home_ok)
    with p2:
        test_clicked = st.button("Test IMAP", key="test_catch")
    with p3:
        dry = st.checkbox("Dry-run (do not write)", value=False, key="dry_catch")
    lim = st.slider("Max messages", 1, 30, 10, key="catch_lim")
    force = st.checkbox("Force (ignore Message-ID dedup)", value=False, key="force_poll")

    if test_clicked:
        with st.spinner("Testing Catchbox IMAP…"):
            try:
                st.session_state["gj_catchbox_test"] = test_catchbox_retrieval()
            except Exception as exc:
                st.session_state["gj_catchbox_test"] = {"ok": False, "error": str(exc)}
        st.rerun()

    if poll_clicked:
        with st.spinner(capture_mod.LOADING_POLL):
            res = jb.catchbox_poll(user, dry_run=dry, limit=lim, delete=False, force=force)
        st.session_state["gj_last_poll"] = res
        if res.get("ok"):
            st.success(
                f"Last poll: {res.get('caught', 0)} new · {res.get('duplicates_skipped', 0)} dupes"
                + (" (dry-run, not written)" if dry else "")
            )
        else:
            fail_panel(
                "Poll email",
                str(res.get("error") or "poll failed"),
                "Edit .env IMAP_* then Test. Prior journal is unchanged.",
            )

    last_poll = st.session_state.get("gj_last_poll")
    if last_poll and last_poll.get("ok"):
        st.caption(f"Last poll: {last_poll.get('caught', 0)} new · {last_poll.get('duplicates_skipped', 0)} dupes")

    listed = jb.capture_list(user)
    items = listed.get("items") or []
    counts = listed.get("counts") or {}
    st.subheader(f"Inbox · {counts.get('total', len(items))} items")
    if not items:
        empty_state(capture_mod.EMPTY_INBOX_COPY)
    else:
        stored_ids: list[str] = []
        for item in items:
            iid = str(item.get("id") or "")
            kind = str(item.get("kind") or "?")
            status = str(item.get("status") or "")
            title = str(item.get("title") or iid)
            tier = str(item.get("compute_tier") or "")
            prov_chip = capture_mod.provenance_label(item)
            extra = (f" · {tier}" if tier else "") + (f" · {prov_chip}" if prov_chip else "")
            st.markdown(f"**{kind}** `{status}` — {title}{extra}")
            if item.get("snippet"):
                st.caption(str(item.get("snippet") or "")[:180])
            if status == capture_mod.STATUS_LANDED:
                if st.button("Process", key=f"proc_{iid}"):
                    with st.spinner(capture_mod.LOADING_PROCESS):
                        pres = jb.capture_process(user, iid)
                    if not pres.get("ok"):
                        fail_panel("compute tier", str(pres.get("error") or ""), str(pres.get("next") or ""))
                    else:
                        if pres.get("offline_stub"):
                            review_panel(capture_mod.OFFLINE_STUB_CAPTION)
                        st.rerun()
            elif status == capture_mod.STATUS_NEEDS_JUDGMENT:
                review_panel(str(item.get("error") or capture_mod.NEEDS_JUDGMENT_COPY))
                edited = st.text_area("extract", value=str(item.get("text_extract") or ""), key=f"ex_{iid}", height=120)
                b1, b2 = st.columns(2)
                with b1:
                    if st.button("Save extract", type="primary", key=f"save_ex_{iid}"):
                        jb.capture_process(user, iid, edited_extract=edited)
                        st.rerun()
                with b2:
                    if st.button("Retry Process", key=f"retry_{iid}"):
                        jb.capture_process(user, iid)
                        st.rerun()
            elif status in (capture_mod.STATUS_STORED, capture_mod.STATUS_CONSUMED):
                if tier == capture_mod.TIER_OFFLINE_STUB:
                    st.caption(capture_mod.OFFLINE_STUB_CAPTION)
                pick = st.checkbox("Select for Apply", value=status == capture_mod.STATUS_STORED, key=f"sel_{iid}")
                if pick and status == capture_mod.STATUS_STORED:
                    stored_ids.append(iid)
            if item.get("error") and status == capture_mod.STATUS_LANDED:
                fail_panel("compute tier", str(item.get("error") or ""), str(item.get("next_hint") or ""))

        st.markdown("---")
        st.subheader("Apply from inbox")
        if not stored_ids:
            st.caption("Inbox has nothing ready to apply. Land + Process first.")
        else:
            if st.button("Preview apply selected", type="primary", key="capture_preview_apply"):
                st.session_state["gj_capture_apply_preview"] = jb.capture_preview_apply(user, stored_ids)
            cap_preview = st.session_state.get("gj_capture_apply_preview")
            if cap_preview:
                exps = cap_preview.get("proposed_new_experiences") or []
                leads = cap_preview.get("proposed_job_leads") or []
                st.write(f"Proposed: **{len(exps)}** experiences · **{len(leads)}** job leads")
                for exp in exps[:12]:
                    st.write(f"- {exp.get('title', '?')} @ {exp.get('company', '?')}")
                for lead in leads[:12]:
                    st.write(
                        f"- Lead: {lead.get('title') or '(untitled)'} → {lead.get('source_url', '')}  [{lead.get('load_status') or ''}]"
                    )
                confirm = st.checkbox("I reviewed this preview (required)", key="capture_apply_confirm")
                if st.button("Apply to journal", type="primary", key="capture_apply"):
                    if not confirm:
                        fail_panel("Apply", "Confirm the preview first.", "Check the review box, then Apply.")
                    else:
                        with st.spinner(capture_mod.LOADING_APPLY):
                            report = jb.capture_apply(user, stored_ids, confirm=True)
                        st.session_state["gj_last_capture_apply"] = report
                        if not report.get("ok"):
                            fail_panel("store write", str(report.get("error") or ""), str(report.get("next") or ""))
                        else:
                            st.rerun()

    last_apply = st.session_state.get("gj_last_capture_apply") or st.session_state.get("gj_last_distill_apply")
    leads_ready = 0
    if last_apply and last_apply.get("applied"):
        leads_ready = int(
            last_apply.get("job_leads_total")
            or last_apply.get("new_job_leads_added")
            or len(last_apply.get("proposed_job_leads") or [])
            or 0
        )
        n_exp = last_apply.get("new_experiences_added", 0)
        if leads_ready > 0:
            st.success(f"PASS · {n_exp} experiences added · {leads_ready} mailbox leads ready on Jobs.")
        else:
            st.success(f"PASS · {n_exp} experiences added.")

    if leads_ready > 0:
        if st.button("Continue to Jobs", type="primary", key="distill_continue_jobs"):
            switch_to("jobs")
        st.caption("Or stay on Capture.")
    elif st.button("Continue to Jobs", key="distill_continue_jobs"):
        switch_to("jobs")

    with st.expander("Apply / Distill (consume inbox — not a separate product)"):
        st.caption("Preview first. Apply is a review gate — it mutates the journal. Not submit.")
        dlim = st.number_input("Catches to distill", 1, 50, 15, key="dlim_ui")
        reprocess = st.checkbox("Reprocess imported experiences", value=False, key="reproc")
        if st.button("Preview distill", key="distill_preview"):
            with st.spinner("Distilling (preview, not applied)…"):
                report = jb.distill_catches(
                    user,
                    limit=int(dlim),
                    dry_run=True,
                    apply=False,
                    include_job_leads=True,
                    reprocess_existing=reprocess,
                )
            st.session_state["gj_distill_preview"] = report
        preview = st.session_state.get("gj_distill_preview")
        if not preview:
            empty_state("No distill preview yet. Preview first — Apply mutates the journal.")
        else:
            exps = preview.get("proposed_new_experiences") or []
            leads = preview.get("proposed_job_leads") or []
            st.write(f"Preview: **{len(exps)}** proposed experiences · **{len(leads)}** job leads")
            for exp in exps[:12]:
                st.write(f"- {exp.get('title', '?')} @ {exp.get('company', '?')}")
            for lead in leads[:12]:
                status = lead.get("load_status") or ""
                status_bit = f"  ({status})" if status else ""
                st.write(
                    f"- lead: {lead.get('title') or '(untitled)'} → {lead.get('source_url', '')}{status_bit}"
                )
            if leads:
                st.caption("After Apply, these appear under Jobs → Mailbox leads.")
            if preview.get("errors"):
                fail_panel(
                    "Distill (partial)",
                    "; ".join(str(e) for e in preview["errors"][:3]),
                    "Apply still possible for the rest; or retry. Do not claim Apply succeeded.",
                )
            confirm = st.checkbox("I reviewed the preview — apply to journal", key="distill_confirm")
            if st.button("Apply distill", key="distill_apply"):
                if not confirm:
                    fail_panel("Distill apply", "Confirm the preview first.", "Check the review box, then Apply.")
                else:
                    with st.spinner("Applying to journal…"):
                        report = jb.distill_catches(
                            user,
                            limit=int(dlim),
                            dry_run=False,
                            apply=True,
                            include_job_leads=True,
                            reprocess_existing=reprocess,
                        )
                    st.session_state["gj_distill_preview"] = report
                    st.session_state["gj_last_distill_apply"] = report
                    if not report.get("applied"):
                        fail_panel("store write", "Backend did not apply.", "Retry preview, then Apply.")
                    else:
                        st.rerun()

    with st.expander("Advanced: career-ops cv.md (read-only source)"):
        cop = Path(str(CONFIG.get("career_ops_path") or ""))
        cv = cop / "cv.md" if cop.as_posix() else None
        if cv is not None and cv.exists():
            if st.button("Import career-ops cv.md (read-only source)"):
                with st.spinner("Importing career-ops cv.md…"):
                    try:
                        data = jb.import_journal(user, str(cv), format="career-ops", merge=True)
                        st.success(
                            f"PASS · {len(data.get('experiences') or [])} experiences from cv.md (source not modified)."
                        )
                    except Exception as exc:
                        fail_panel("career-ops import", str(exc), "Check CAREER_OPS_PATH; file is read-only.")
        elif cop.as_posix():
            st.caption("career-ops cv.md not found — file land still works.")

    advanced_cli("catch", user)


def _job_from_json_text(raw: str) -> dict[str, Any]:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("JSON must be an object with at least title/description")
    return data


def page_jobs() -> None:
    page_shell("jobs", "Jobs")
    journal = _journal()
    leads = list_job_leads(journal)
    current = st.session_state.get("gj_current_job")
    lead_fail = st.session_state.get("gj_lead_fail")
    selected = None

    left, right = st.columns([1.2, 0.9])
    with left:
        st.subheader("Mailbox leads (from Capture Apply)")
        if leads:
            last = str(journal.get("last_distill") or "")
            cap = f"{len(leads)} lead" + ("s" if len(leads) != 1 else "")
            if last:
                cap += f" · last distill {last[:16]}"
            st.caption(cap)
            labels = [lead_label(lead, index=i) for i, lead in enumerate(leads)]
            choice = st.radio("Select a mailbox lead", labels, index=0, key="mailbox_lead_radio")
            selected = leads[labels.index(choice)]
            if selected.get("load_status") == "fetch_failed":
                review_panel(
                    "This lead has load_status=fetch_failed. Use this lead still sets "
                    "current job from stored title/URL; paste JSON if Fit needs a fuller posting."
                )
            if st.button("Use this lead →", type="primary", key="use_mailbox_lead"):
                with st.spinner("Loading job details…"):
                    result = resolve_job_from_lead(selected)
                set_current_job(result["job"])
                if result["fetch_failed"] or result["thin"]:
                    st.session_state["gj_lead_fail"] = {
                        "message": result["error"] or "Thin job payload (little title/description).",
                        "thin": result["thin"],
                        "fetch_failed": result["fetch_failed"],
                    }
                st.rerun()
        else:
            empty_state(
                "No mailbox leads yet. Land email in Capture (Poll) and Apply — or load a URL / Discover from career-ops."
            )
            if st.button("Go to Capture", type="primary", key="jobs_go_catch"):
                switch_to("catch")
            st.caption("Secondary: load a URL on the right. Discover is tertiary (optional).")

        if lead_fail:
            kind = "Job URL" if lead_fail.get("fetch_failed") else "Mailbox lead"
            fail_panel(
                kind,
                str(lead_fail.get("message") or "Could not fully load this lead."),
                "Retry Use this lead, paste job JSON, or pick another lead. List selection is kept.",
            )

    with right:
        st.subheader("Current job")
        if current:
            st.write(f"**{job_label(current)}**")
            url = current.get("source_url") or current.get("url") or ""
            if url:
                st.caption(url)
            if current.get("from_mailbox_lead") and current.get("load_status") == "fetch_failed":
                st.caption("Loaded from stored lead fields (fetch failed). Paste JSON if Fit is thin.")
            if st.button("Clear"):
                set_current_job(None)
                st.rerun()
        else:
            st.caption("(none)")

        st.markdown("**Or load URL**")
        manual_url = st.text_input("https://…", key="manual_job_url")
        if st.button("Load job") and manual_url:
            with st.spinner("Loading job details…"):
                try:
                    loaded = load_job_from_url(manual_url)
                    set_current_job(loaded)
                    st.success(f"Loaded {job_label(loaded)}")
                    st.rerun()
                except Exception as exc:
                    st.session_state["gj_url_fail"] = str(exc)
                    fail_panel(
                        "Job URL",
                        str(exc),
                        "Retry, or paste job JSON below (title + description). List selection is kept.",
                    )
        elif st.session_state.get("gj_url_fail"):
            fail_panel("Job URL", st.session_state["gj_url_fail"], "Retry or paste JSON.")

        with st.expander("Paste job JSON (ATS fallback)"):
            raw = st.text_area("JSON", key="job_json_paste", height=120)
            if st.button("Load JSON job"):
                try:
                    set_current_job(_job_from_json_text(raw))
                    st.rerun()
                except Exception as exc:
                    fail_panel("Job JSON", str(exc), "Need an object with title and description.")

        if st.session_state.get("gj_current_job") and st.button("Continue to Fit"):
            switch_to("fit")

    with st.expander("Discover from career-ops (optional)"):
        st.caption("Tertiary source — mailbox leads are primary (Decision 0016).")
        if st.button("Refresh pipeline"):
            with st.spinner("Reading career-ops pipeline.md…"):
                try:
                    jobs = load_discovered_jobs_from_career_ops()
                    st.session_state["gj_discovered_jobs"] = jobs
                    if not jobs:
                        fail_panel(
                            "Discover",
                            "No pending jobs in pipeline.md.",
                            "Add rows there, or use a mailbox lead / paste a URL.",
                        )
                    else:
                        st.success(f"Found {len(jobs)} jobs.")
                except Exception as exc:
                    fail_panel(
                        "Discover",
                        str(exc),
                        "Set CAREER_OPS_PATH to a checkout that has data/pipeline.md, or load a URL.",
                    )
        discovered = st.session_state.get("gj_discovered_jobs") or []
        disc_selected = None
        if discovered:
            disc_labels = []
            for job in discovered[:25]:
                title = job.get("title") or "Job"
                company = job.get("company") or ""
                pending = job.get("status") or "pending"
                disc_labels.append(f"{title} @ {company} · {pending}".strip(" @"))
            disc_choice = st.radio("Pipeline jobs", disc_labels, index=0, key="disc_radio")
            disc_selected = discovered[disc_labels.index(disc_choice)]
            if st.button("Use discovered job →", key="use_discovered_job"):
                url = disc_selected.get("url") or disc_selected.get("source_url")
                if url:
                    with st.spinner("Loading job details…"):
                        try:
                            loaded = load_job_from_url(url)
                            if not loaded.get("title"):
                                loaded["title"] = disc_selected.get("title") or loaded.get("title")
                            if disc_selected.get("company") and not loaded.get("company"):
                                loaded["company"] = disc_selected["company"]
                            set_current_job(loaded)
                            st.rerun()
                        except Exception as exc:
                            fail_panel(
                                "Discover",
                                str(exc),
                                "Retry, paste JSON, or pick a mailbox lead. List selection is kept.",
                            )
                else:
                    set_current_job(dict(disc_selected))
                    st.rerun()
        else:
            st.caption("No discovered list yet. Refresh pipeline, or skip — mailbox/URL are enough.")

    advanced_cli("jobs", _user())


def page_fit() -> None:
    loop = page_shell("fit", "Fit review")
    job = st.session_state.get("gj_current_job")
    if not job:
        render_fit_asks(
            engine=get_engine(),
            user_key=_user(),
            job=None,
            score=None,
            navigate=switch_to,
        )
        advanced_cli("fit", _user())
        return
    if loop.stages["fit"].locked and loop.stages["fit"].lock_reason:
        fail_panel("Fit", loop.stages["fit"].lock_reason, "Open Setup, then return here.")
        if st.button("Open Setup"):
            switch_to("setup")
        advanced_cli("fit", _user())
        return

    st.write(f"**Job:** {job_label(job)}")
    score = st.session_state.get("gj_score")

    if not score:
        if st.button("Run fit review", type="primary"):
            with st.spinner("Scoring…"):
                try:
                    get_engine().job_control.reset_budget()
                    score = get_engine().assess_job_fit(_user(), job)
                    st.session_state["gj_score"] = score
                    st.session_state["gj_fit_approved"] = False
                except (LLMTimeoutError, LLMBudgetExceeded) as exc:
                    msg, nxt = compute_tier_fail(exc)
                    fail_panel("compute tier", msg, nxt)
                    if st.button("Open Setup"):
                        switch_to("setup")
                    advanced_cli("fit", _user())
                    return
                except Exception as exc:
                    fail_panel("Fit score", str(exc), "Retry, or fix LM on Setup. Job selection is kept.")
                    advanced_cli("fit", _user())
                    return
            st.rerun()
        if st.button("Pick another job"):
            switch_to("jobs")
        advanced_cli("fit", _user())
        return

    if is_compute_limited(score):
        review_panel(OFFLINE_STUB_CAPTION)

    # ATS gap on current job (design 46–50 / 50-ATS-GAP-DEVBOT-HANDOFF.md).
    # Overall + ATS together; Present/Missing rows; Copy does not write resume.
    render_ats_gap(
        score=score,
        job=job,
        journal=_journal(),
        engine=get_engine(),
        user_key=_user(),
        tailor_package=st.session_state.get("gj_tailor_package"),
    )
    st.caption(f"Confidence: {score.get('assessment_method') or 'unknown'}")
    dims = st.columns(3)
    dims[0].caption(f"Skills {score.get('skills_match', '—')}")
    dims[1].caption(f"Experience {score.get('experience_match', '—')}")
    dims[2].caption(f"Qualification {score.get('qualification_match', '—')}")

    st.subheader("Evidence")
    ev = evidence_lines(score)
    if ev:
        box = st.container(height=240)
        with box:
            for line in ev:
                st.write(f"- {line}")
    else:
        empty_state("No evidence lines returned. Re-run score or review raw JSON.")

    judge, why = loop.needs_judgment, loop.judgment_reason
    if judge:
        review_panel(why)

    job_id = job_scope_id(job)
    if score and st.session_state.get("gj_asks_identified_job") != job_id:
        try:
            res = get_engine().asks_identify(_user(), job, score=score)
            st.session_state["gj_asks_identified_job"] = job_id
            if res.get("ok"):
                st.session_state["gj_asks_error"] = None
            else:
                st.session_state["gj_asks_error"] = str(res.get("error") or "Could not identify asks.")
        except Exception as exc:
            st.session_state["gj_asks_identified_job"] = job_id
            st.session_state["gj_asks_error"] = str(exc)
        st.rerun()

    gate = render_fit_asks(
        engine=get_engine(),
        user_key=_user(),
        job=job,
        score=score,
        navigate=switch_to,
    )

    if st.session_state.get("gj_fit_approved"):
        st.success("Fit approved — Tailor is unlocked.")
        if st.button("Continue to tailor", type="primary"):
            switch_to("tailor")
    else:
        anyway = True
        if judge:
            anyway = st.checkbox("Continue anyway despite thin evidence", key="fit_continue_anyway")
        primary = fit_approve_primary(gate)
        blocked = judge and not anyway
        if primary == CTA_APPROVE:
            approve = st.button(
                "Approve & continue to tailor",
                type="primary",
                disabled=blocked,
            )
            if approve:
                st.session_state["gj_fit_approved"] = True
                st.session_state["gj_fit_continue_anyway"] = bool(judge)
                switch_to("tailor")
        else:
            st.warning(
                f"Open asks remain ({gate.warn_reason}). Approving continues with gaps "
                "faced via warning — not silent skip."
            )
            w1, w2 = st.columns(2)
            with w1:
                cont = st.button(
                    "Continue with open asks",
                    type="primary",
                    disabled=blocked,
                    key="fit_continue_open_asks",
                )
            with w2:
                st.button("Stay on Fit", key="fit_stay")
            if cont:
                st.session_state["gj_fit_approved"] = True
                st.session_state["gj_fit_continue_anyway"] = True
                switch_to("tailor")

    r1, r2 = st.columns(2)
    with r1:
        if st.button("Re-run score"):
            st.session_state["gj_score"] = None
            st.session_state["gj_fit_approved"] = False
            st.rerun()
    with r2:
        if st.button("Pick another job"):
            switch_to("jobs")
    with st.expander("Advanced: raw score JSON"):
        st.json(score)
    advanced_cli("fit", _user())


def page_tailor() -> None:
    loop = page_shell("tailor", "Tailor review")
    job = st.session_state.get("gj_current_job")
    if not job:
        render_tailor_asks(
            engine=get_engine(),
            user_key=_user(),
            job=None,
            package=None,
            navigate=switch_to,
        )
        advanced_cli("tailor", _user())
        return
    if not st.session_state.get("gj_fit_approved"):
        review_panel("Fit is not approved. No auto-advance to Tailor.")
        if st.button("Go to Fit review", type="primary"):
            switch_to("fit")
        advanced_cli("tailor", _user())
        return
    if loop.stages["tailor"].locked and loop.stages["tailor"].lock_reason:
        fail_panel("Tailor", loop.stages["tailor"].lock_reason, "Open Setup, then return.")
        return

    st.write(f"**Artifacts for {job_label(job)}**")
    pkg = st.session_state.get("gj_tailor_package")
    if not pkg:
        if st.button("Generate artifacts", type="primary"):
            with st.spinner("Tailoring…"):
                try:
                    pkg = get_engine().generate_tailored_application(_user(), job)
                    st.session_state["gj_tailor_package"] = pkg
                    st.session_state["gj_tailor_approved"] = False
                    st.session_state["gj_artifacts"] = None
                    try:
                        get_engine().asks_identify(
                            _user(),
                            job,
                            score=st.session_state.get("gj_score"),
                            package=pkg,
                        )
                    except Exception:
                        pass
                except (LLMTimeoutError, LLMBudgetExceeded) as exc:
                    msg, nxt = compute_tier_fail(exc)
                    fail_panel("compute tier", msg, nxt)
                    if st.button("Open Setup"):
                        switch_to("setup")
                    advanced_cli("tailor", _user())
                    return
                except Exception as exc:
                    fail_panel("Tailor", str(exc), "Retry. Fit approval is kept; nothing was submitted.")
                    advanced_cli("tailor", _user())
                    return
            st.rerun()
        if st.button("Back to fit"):
            switch_to("fit")
        advanced_cli("tailor", _user())
        return

    flags = tailor_partial_flags(pkg)
    if is_compute_limited(pkg):
        review_panel(OFFLINE_STUB_CAPTION)
    if flags:
        fail_panel("Tailor partial", " ".join(flags), "Re-run tailor, or approve only if the remaining artifacts are enough.")
    else:
        st.success("READY for handoff (after you approve).")

    for warning in (pkg or {}).get("warnings") or []:
        st.caption(str(warning))
    art_col, asks_col = st.columns([1.15, 0.95])
    with art_col:
        tabs = st.tabs(["Resume MD", "Synthesis", "Cover draft", "QA drafts"])
        with tabs[0]:
            st.markdown(pkg.get("targeted_resume_md") or "_(empty)_")
        with tabs[1]:
            st.write(pkg.get("tailored_summary") or "")
            st.write("Themes:", pkg.get("key_themes") or [])
            st.write("Gaps:", pkg.get("gaps_and_mitigation") or [])
            st.json({k: pkg.get(k) for k in ("assessment", "suggested_bullets") if k in pkg})
        with tabs[2]:
            st.write(pkg.get("cover_letter_draft") or "_(empty)_")
        with tabs[3]:
            qa = pkg.get("qa_answers") or []
            if not qa:
                empty_state("No QA draft. File stickies in the Asks panel — not only this tab.")
            else:
                st.caption("Working drafts (package). File sticky writes the durable store.")
                for item in qa:
                    st.write(item)
    with asks_col:
        render_tailor_asks(
            engine=get_engine(),
            user_key=_user(),
            job=job,
            package=pkg,
            navigate=switch_to,
        )

    if st.session_state.get("gj_tailor_approved"):
        st.success("Artifacts approved — Handoff is unlocked.")
        if st.button("Continue to handoff", type="primary"):
            switch_to("handoff")
        if st.button("Assemble fill pack on Handoff"):
            switch_to("handoff")
    else:
        if st.button("Approve artifacts", type="primary"):
            st.session_state["gj_tailor_approved"] = True
            switch_to("handoff")

    r1, r2 = st.columns(2)
    with r1:
        if st.button("Re-run tailor"):
            st.session_state["gj_tailor_package"] = None
            st.session_state["gj_tailor_approved"] = False
            st.session_state["gj_artifacts"] = None
            st.rerun()
    with r2:
        if st.button("Back to fit"):
            switch_to("fit")
    advanced_cli("tailor", _user())


def page_handoff() -> None:
    page_shell("handoff", "Handoff to career-ops")
    st.write(
        "Jobbar prepares materials. You submit in career-ops or the employer ATS. **Never auto-submit.**"
    )
    if not st.session_state.get("gj_tailor_approved"):
        review_panel("Artifacts are not approved. Handoff will not write files yet.")
        if st.button("Go to Tailor review", type="primary"):
            switch_to("tailor")
        advanced_cli("handoff", _user())
        return

    pkg = st.session_state.get("gj_tailor_package") or {}
    job = st.session_state.get("gj_current_job")
    artifacts = st.session_state.get("gj_artifacts")
    engine = get_engine()
    drain_assemble_busy(engine=engine, user_key=_user(), job=job, package=pkg)
    render_fill_pack(engine=engine, user_key=_user(), job=job, package=pkg, navigate=switch_to)

    from gomjobbar.packs import pack_for_job
    from gomjobbar.asks import job_scope_id as _job_scope_id

    journal = engine.get_journal(_user()) or {}
    pack = pack_for_job(journal.get("fill_packs") or [], _job_scope_id(job) if job else "") if job else None

    if not artifacts:
        if st.button("Write / refresh consumables", type="primary"):
            from gomjobbar.config import artifacts_dir

            dest = artifacts_dir() / "ui-handoff" / slug_for_job(job, pkg)
            with st.spinner("Writing local consumables…"):
                try:
                    if pack:
                        wr = engine.packs_write(
                            _user(),
                            dest,
                            pack_id=str(pack.get("id") or ""),
                            job=job,
                            package=pkg,
                            continue_warn=bool(st.session_state.get("gj_pack_continue_warn")),
                            format_tsv=engine.format_tracker_addition_tsv,
                        )
                        if not wr.get("ok"):
                            fail_panel(
                                "pack write",
                                str(wr.get("error") or "FAIL pack/handoff write."),
                                str(wr.get("next") or "Retry. Nothing was submitted."),
                            )
                            advanced_cli("handoff", _user())
                            return
                        written = wr.get("written") or {}
                    else:
                        written = write_consumables(
                            pkg,
                            dest,
                            career_ops_path=CONFIG.get("career_ops_path"),
                            format_tsv=engine.format_tracker_addition_tsv,
                        )
                    st.session_state["gj_artifacts"] = written
                except PermissionError as exc:
                    fail_panel("Handoff write", str(exc), "Choose a local artifacts path — never career-ops user files.")
                    advanced_cli("handoff", _user())
                    return
                except Exception as exc:
                    fail_panel("Handoff write", str(exc), "Retry. Nothing was submitted.")
                    return
            st.rerun()
        render_hitl_gate()
        advanced_cli("handoff", _user())
        return

    st.subheader("Files written")
    for name in (
        "tracker_addition.tsv",
        "report_seed.md",
        "tailored_resume.md",
        "fill_pack.json",
        "fill_pack.md",
    ):
        path = artifacts.get(name)
        if not path:
            if name.startswith("fill_pack"):
                st.caption(f"{name} — assemble a pack, then write again")
            else:
                st.caption(f"{name} — missing")
            continue
        st.code(path, language="text")
        p = Path(path)
        if p.exists():
            st.download_button(f"Download {name}", p.read_bytes(), file_name=name, key=f"dl_{name}")

    st.subheader("Next in career-ops")
    st.markdown(
        "1. Merge tracker TSV (`merge-tracker.mjs`)\n"
        "2. Paste fill pack into the employer ATS\n"
        "3. You submit manually"
    )
    render_hitl_gate()
    st.success("Sacred career-ops files were not modified.")
    st.caption("There is no submit control here (Decision 0006).")

    if st.button("Start another job", type="primary"):
        set_current_job(None)
        switch_to("jobs")
    if st.button("Write / refresh consumables", key="handoff_rewrite"):
        st.session_state["gj_artifacts"] = None
        st.rerun()
    advanced_cli("handoff", _user())


def _sidebar_meta() -> None:
    # Known journal user: do not re-ask. Fit (and every other view) inherits
    # this shell sidebar. Unknown user keeps the field (50-ATS-GAP item 4).
    if not journal_user_known():
        st.caption("User key")
        key = st.text_input(
            "User key",
            value=_user(),
            label_visibility="collapsed",
            key="sidebar_user_key",
        )
        if key.strip() and key.strip() != _user():
            st.session_state["gj_user_key"] = key.strip()
            st.rerun()
    llm_ok, llm_detail = _llm_ok()
    status_row("LM", "READY" if llm_ok else "FAIL", llm_detail)
    st.caption("never auto-submit")


def run() -> None:
    """Default operator surface is Home + Admin (Decision 0022)."""
    from .simple import run as run_simple

    run_simple()
