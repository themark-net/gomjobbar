"""Inline Asks panels for Fit and Tailor (Phase C/E/F). Not a new nav place."""

from __future__ import annotations

from typing import Any, Callable

import streamlit as st

from gomjobbar import asks as asks_mod
from gomjobbar.asks import (
    CTA_PICK,
    EMPTY_COPY,
    EMPTY_NO_JOB_COPY,
    FAIL_FILE_COPY,
    FAIL_IDENTIFY_COPY,
    FAIL_LINK_COPY,
    LOADING_FILE,
    LOADING_IDENTIFY,
    LOADING_LINK,
    MAP_CONFLICT,
    MAP_MISS,
    MAP_REUSE,
    NEAR_PENDING_COPY,
    REVIEW_CONFLICT_COPY,
    STATUS_DISMISSED,
    STATUS_FILED,
    STATUS_OPEN,
    FitGate,
    asks_for_job,
    category_name_for,
    fit_gate,
    has_near_candidates,
    job_scope_id,
    load_lists,
    miss_primary_cta,
    panel_status_line,
    stickies_for_picker,
    store_counts,
)

from .chrome import fail_panel, review_panel


def _container():
    try:
        return st.container(border=True)
    except TypeError:
        return st.container()


def _journal(engine, user_key: str) -> dict[str, Any]:
    return engine.get_journal(user_key) or {}


def _visible_asks(journal: dict[str, Any], job: dict[str, Any]) -> list[dict[str, Any]]:
    asks, _s, _c = load_lists(journal)
    return asks_for_job(asks, job_scope_id(job))


def _err() -> str | None:
    return st.session_state.get("gj_asks_error")


def _set_err(msg: str | None) -> None:
    st.session_state["gj_asks_error"] = msg


def _busy() -> bool:
    return bool(st.session_state.get("gj_asks_busy"))


def _busy_caption() -> str:
    kind = str(st.session_state.get("gj_asks_busy_kind") or "identify")
    if kind == "link":
        return LOADING_LINK
    if kind == "file":
        return LOADING_FILE
    return LOADING_IDENTIFY


def _navigate(place: str, navigate: Callable[[str], None] | None) -> None:
    if navigate is not None:
        navigate(place)
        return
    try:
        from .app import switch_to

        switch_to(place)
    except Exception:
        st.session_state["gj_place"] = place


def render_empty_no_job(*, key_prefix: str, navigate: Callable[[str], None] | None = None) -> None:
    st.info(EMPTY_NO_JOB_COPY)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Go to Jobs", type="primary", key=f"{key_prefix}_go_jobs"):
            _navigate("jobs", navigate)
    with c2:
        if st.button("Go to Capture", key=f"{key_prefix}_go_catch"):
            _navigate("catch", navigate)


def render_create_once(
    *,
    engine,
    user_key: str,
    journal: dict[str, Any],
    ask: dict[str, Any],
    on_done: Callable[[], None] | None = None,
) -> None:
    ask_id = str(ask.get("id") or "")
    st.markdown(f"**Create once** — {ask.get('prompt_text') or ''}")
    st.caption("Files into durable career store (journal). Not session-only. Not auto-submit.")
    answer = st.text_area("Answer", key=f"create_ans_{ask_id}", height=100)
    _a, _s, cats = load_lists(journal)
    names = [str(c.get("name") or "") for c in cats if c.get("name")]
    options = ["(new category)"] + names
    pick = st.selectbox("Category", options, key=f"create_cat_{ask_id}")
    new_name = ""
    if pick == "(new category)":
        new_name = st.text_input("New category", key=f"create_newcat_{ask_id}")
    tags_raw = st.text_input("Tags (comma)", key=f"create_tags_{ask_id}")
    c1, c2 = st.columns(2)
    with c1:
        save = st.button("Save sticky", type="primary", key=f"create_save_{ask_id}", disabled=_busy())
    with c2:
        cancel = st.button("Cancel", key=f"create_cancel_{ask_id}")
    if cancel:
        st.session_state["gj_create_once_ask_id"] = None
        if on_done:
            on_done()
        st.rerun()
    if save:
        cat = new_name.strip() if pick == "(new category)" else pick
        tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
        st.session_state["gj_asks_busy"] = True
        st.session_state["gj_asks_busy_kind"] = "file"
        try:
            result = engine.asks_create(
                user_key,
                answer_text=answer,
                category=cat,
                prompt_text=str(ask.get("prompt_text") or ""),
                ask_id=ask_id,
                tags=tags or None,
            )
        except Exception as exc:
            result = {"ok": False, "error": str(exc), "next": "Retry / check journal write."}
        st.session_state["gj_asks_busy"] = False
        if result.get("ok"):
            st.session_state["gj_create_once_ask_id"] = None
            _set_err(None)
            if on_done:
                on_done()
            st.rerun()
        fail_panel("Create sticky", str(result.get("error") or "write failed"), str(result.get("next") or "Retry / check path."))


def render_pick_sticky(
    *,
    engine,
    user_key: str,
    journal: dict[str, Any],
    ask: dict[str, Any],
) -> None:
    ask_id = str(ask.get("id") or "")
    st.markdown(f"**Pick sticky** — {ask.get('prompt_text') or ''}")
    st.caption("Bind by sticky id — not fuzzy text match.")
    near_ids = [str(c.get("id") or "") for c in (ask.get("map_candidates") or []) if c.get("id")]
    picker = stickies_for_picker(journal, near_first=near_ids or None)
    if near_ids:
        st.caption("Near for this ask listed first.")
    if not picker:
        fail_panel("Pick sticky", "No stickies in store.", "Create once, then retry Pick.")
        if st.button("Cancel", key=f"pick_empty_cancel_{ask_id}"):
            st.session_state["gj_pick_sticky_ask_id"] = None
            st.rerun()
        return
    labels = [f"{p['id']}  · {p['category'] or '—'} · {p['preview']}" for p in picker]
    choice = st.radio("Sticky", labels, key=f"pick_radio_{ask_id}")
    c1, c2 = st.columns(2)
    with c1:
        use = st.button(
            "Use selected sticky",
            type="primary",
            key=f"pick_use_{ask_id}",
            disabled=_busy(),
        )
    with c2:
        cancel = st.button("Cancel", key=f"pick_cancel_{ask_id}")
    if cancel:
        st.session_state["gj_pick_sticky_ask_id"] = None
        st.rerun()
    if use:
        if not choice:
            fail_panel("Pick sticky", "none selected", "Select a sticky or Create once.")
            return
        idx = labels.index(choice)
        sid = str(picker[idx]["id"])
        st.session_state["gj_asks_busy"] = True
        st.session_state["gj_asks_busy_kind"] = "link"
        try:
            res = engine.asks_fill(user_key, ask_id, sticky_id=sid)
        except Exception as exc:
            res = {"ok": False, "error": str(exc), "next": "Retry Pick / Create once."}
        st.session_state["gj_asks_busy"] = False
        if res.get("ok"):
            st.session_state["gj_pick_sticky_ask_id"] = None
            _set_err(None)
            st.rerun()
        fail_panel(
            "Link sticky",
            str(res.get("error") or FAIL_LINK_COPY),
            str(res.get("next") or "Retry Pick / Create once."),
        )


def _bind_sticky(*, engine, user_key: str, ask_id: str, sticky_id: str) -> dict[str, Any]:
    st.session_state["gj_asks_busy"] = True
    st.session_state["gj_asks_busy_kind"] = "link"
    try:
        res = engine.asks_fill(user_key, ask_id, sticky_id=sticky_id)
    except Exception as exc:
        res = {"ok": False, "error": str(exc), "next": "Retry Pick / Create once."}
    st.session_state["gj_asks_busy"] = False
    return res


def _near_row_ctas(
    *,
    ask: dict[str, Any],
    journal: dict[str, Any],
    engine,
    user_key: str,
    key_prefix: str,
) -> None:
    """Exact miss + near candidates: strip + Pick selected (not auto-fill)."""
    ask_id = str(ask.get("id") or "")
    cands = [c for c in (ask.get("map_candidates") or []) if c.get("id")]
    st.caption(NEAR_PENDING_COPY)
    labels = []
    for cand in cands:
        score = cand.get("score")
        score_bit = f"  ~{score}" if score is not None else ""
        cat = cand.get("category") or "—"
        labels.append(f"{cand.get('id')}  · {cat} · {cand.get('preview') or ''}{score_bit}")
    radio_key = f"{key_prefix}near_radio_{ask_id}"
    choice = st.radio("Near stickies", labels, key=radio_key, index=None)
    b1, b2 = st.columns(2)
    with b1:
        pick = st.button(
            "Pick selected",
            type="primary",
            key=f"{key_prefix}near_pick_{ask_id}",
            disabled=_busy() or not choice,
        )
    with b2:
        if st.button("Full sticky list…", key=f"{key_prefix}near_full_{ask_id}", disabled=_busy()):
            st.session_state["gj_pick_sticky_ask_id"] = ask_id
            st.rerun()
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Create once…", key=f"{key_prefix}near_co_{ask_id}"):
            st.session_state["gj_create_once_ask_id"] = ask_id
            st.rerun()
    with c2:
        if st.button("Dismiss ask", key=f"{key_prefix}near_dis_{ask_id}", disabled=_busy()):
            res = engine.asks_dismiss(user_key, ask_id)
            if not res.get("ok"):
                _set_err(str(res.get("error") or "dismiss failed"))
            st.rerun()
    if pick:
        if not choice:
            fail_panel("Pick near", "none selected", "Select a near sticky, open the full list, or Create once.")
            return
        idx = labels.index(choice)
        sid = str(cands[idx]["id"])
        res = _bind_sticky(engine=engine, user_key=user_key, ask_id=ask_id, sticky_id=sid)
        if res.get("ok"):
            _set_err(None)
            st.rerun()
        fail_panel(
            "Link sticky",
            str(res.get("error") or FAIL_LINK_COPY),
            str(res.get("next") or "Retry Pick / Create once."),
        )


def _miss_row_ctas(*, ask_id: str, journal: dict[str, Any], engine, user_key: str, key_prefix: str) -> None:
    """One primary CTA: Pick sticky if store has stickies, else Create once."""
    sticky_n = store_counts(journal)["stickies"]
    primary = miss_primary_cta(sticky_n)
    if primary == CTA_PICK:
        b1, b2, b3 = st.columns(3)
        with b1:
            if st.button("Pick sticky", type="primary", key=f"{key_prefix}pick_{ask_id}", disabled=_busy()):
                st.session_state["gj_pick_sticky_ask_id"] = ask_id
                st.rerun()
        with b2:
            if st.button("Create once…", key=f"{key_prefix}co_{ask_id}"):
                st.session_state["gj_create_once_ask_id"] = ask_id
                st.rerun()
        with b3:
            if st.button("Dismiss ask", key=f"{key_prefix}dis_{ask_id}", disabled=_busy()):
                res = engine.asks_dismiss(user_key, ask_id)
                if not res.get("ok"):
                    _set_err(str(res.get("error") or "dismiss failed"))
                st.rerun()
        return
    b1, b2 = st.columns(2)
    with b1:
        if st.button("Create once…", type="primary", key=f"{key_prefix}co_{ask_id}"):
            st.session_state["gj_create_once_ask_id"] = ask_id
            st.rerun()
    with b2:
        if st.button("Dismiss ask", key=f"{key_prefix}dis_{ask_id}", disabled=_busy()):
            res = engine.asks_dismiss(user_key, ask_id)
            if not res.get("ok"):
                _set_err(str(res.get("error") or "dismiss failed"))
            st.rerun()


def _ask_row_fit(*, engine, user_key: str, journal: dict[str, Any], ask: dict[str, Any]) -> None:
    ask_id = str(ask.get("id") or "")
    status = str(ask.get("status") or STATUS_OPEN)
    map_status = str(ask.get("map_status") or "")
    st.markdown(f"**{ask.get('prompt_text') or '(ask)'}**")
    st.caption(f"{ask.get('source') or ''} · {status}" + (f" · {ask.get('map_note')}" if ask.get("map_note") else ""))

    if status == STATUS_DISMISSED:
        st.caption("Dismissed.")
        return

    if map_status == MAP_CONFLICT and status == STATUS_OPEN:
        review_panel(str(ask.get("map_note") or REVIEW_CONFLICT_COPY))
        cands = ask.get("map_candidates") or []
        cols = st.columns(max(2, min(len(cands), 3)))
        for i, cand in enumerate(cands[:3]):
            with cols[i]:
                label = f"Pick {chr(65 + i)} — {cand.get('preview') or cand.get('id')}"
                if st.button(label, key=f"pick_{ask_id}_{cand.get('id')}", disabled=_busy()):
                    res = engine.asks_fill(user_key, ask_id, sticky_id=str(cand.get("id") or ""))
                    if not res.get("ok"):
                        _set_err(str(res.get("error") or "pick failed"))
                    st.rerun()
        if st.button("Edit / create different…", key=f"conflict_create_{ask_id}"):
            st.session_state["gj_create_once_ask_id"] = ask_id
            st.rerun()
        return

    if map_status == MAP_REUSE:
        filed_bit = " · FILED" if status == STATUS_FILED else ""
        st.caption(f"[chip] From store · Sticky · {ask.get('map_note') or ''}{filed_bit}")
        b1, b2, b3 = st.columns(3)
        with b1:
            if st.button("Use this", key=f"use_{ask_id}", disabled=_busy()):
                res = engine.asks_fill(user_key, ask_id)
                if not res.get("ok"):
                    _set_err(str(res.get("error") or FAIL_IDENTIFY_COPY))
                st.rerun()
        with b2:
            if st.button("Edit draft", key=f"edit_{ask_id}"):
                st.session_state[f"gj_edit_{ask_id}"] = True
        with b3:
            if st.button("Create different…", key=f"diff_{ask_id}"):
                st.session_state["gj_create_once_ask_id"] = ask_id
                st.rerun()
        if st.session_state.get(f"gj_edit_{ask_id}"):
            draft = st.text_area("Draft", value=str(ask.get("draft_text") or ""), key=f"draft_fit_{ask_id}")
            if st.button("Keep draft", key=f"keep_{ask_id}"):
                ask_copy = dict(ask)
                ask_copy["draft_text"] = draft
                asks, _s, _c = load_lists(journal)
                for a in asks:
                    if a.get("id") == ask_id:
                        a["draft_text"] = draft
                        a["status"] = "drafted"
                journal[asks_mod.ASKS_KEY] = asks
                engine.update_journal(user_key, journal)
                st.session_state[f"gj_edit_{ask_id}"] = False
                st.rerun()
        return

    if map_status == MAP_MISS:
        st.caption("Store: MISS")
        if has_near_candidates(ask):
            _near_row_ctas(ask=ask, journal=journal, engine=engine, user_key=user_key, key_prefix="")
            return
        _miss_row_ctas(ask_id=ask_id, journal=journal, engine=engine, user_key=user_key, key_prefix="")
        return

    if status == STATUS_OPEN:
        b1, b2 = st.columns(2)
        with b1:
            if st.button("Create once…", key=f"co_{ask_id}"):
                st.session_state["gj_create_once_ask_id"] = ask_id
                st.rerun()
        with b2:
            if st.button("Dismiss ask", key=f"dis_{ask_id}", disabled=_busy()):
                res = engine.asks_dismiss(user_key, ask_id)
                if not res.get("ok"):
                    _set_err(str(res.get("error") or "dismiss failed"))
                st.rerun()


def render_fit_asks(
    *,
    engine,
    user_key: str,
    job: dict[str, Any] | None,
    score: dict[str, Any] | None,
    navigate: Callable[[str], None] | None = None,
) -> FitGate:
    """Gap-driven Asks panel. Returns FitGate for the approve control."""
    journal = _journal(engine, user_key)
    if not job:
        with _container():
            st.subheader("Asks for this job (gap-driven)")
            render_empty_no_job(key_prefix="fit_asks", navigate=navigate)
        return fit_gate([], identified=False)

    job_id = job_scope_id(job)
    asks = _visible_asks(journal, job)

    with _container():
        st.subheader("Asks for this job (gap-driven)")
        if _busy():
            st.caption(_busy_caption())
        counts = store_counts(journal)
        st.caption(f"Store: {counts['stickies']} stickies · {counts['categories']} categories")
        if asks:
            st.caption(panel_status_line(asks))

        err = _err()
        if err:
            fail_panel("Asks", err, "Retry / continue with warning.")

        create_id = st.session_state.get("gj_create_once_ask_id")
        if create_id:
            target = next((a for a in asks if a.get("id") == create_id), None)
            if target:
                render_create_once(engine=engine, user_key=user_key, journal=journal, ask=target)
            else:
                st.session_state["gj_create_once_ask_id"] = None

        pick_id = st.session_state.get("gj_pick_sticky_ask_id")
        if pick_id:
            target = next((a for a in asks if a.get("id") == pick_id), None)
            if target:
                render_pick_sticky(engine=engine, user_key=user_key, journal=journal, ask=target)
            else:
                st.session_state["gj_pick_sticky_ask_id"] = None

        if not asks:
            st.info(EMPTY_COPY)
            if st.button("Identify asks", type="primary", disabled=_busy() or not score, key="fit_identify"):
                st.session_state["gj_asks_busy"] = True
                st.session_state["gj_asks_busy_kind"] = "identify"
                try:
                    res = engine.asks_identify(user_key, job, score=score)
                except Exception as exc:
                    res = {"ok": False, "error": str(exc), "next": "Retry identify."}
                st.session_state["gj_asks_busy"] = False
                if res.get("ok"):
                    st.session_state["gj_asks_identified_job"] = job_id
                    _set_err(None)
                else:
                    _set_err(str(res.get("error") or FAIL_IDENTIFY_COPY))
                st.rerun()
            if not score:
                st.caption("Run fit review first.")
        else:
            for ask in asks:
                if ask.get("status") == STATUS_DISMISSED:
                    continue
                _ask_row_fit(engine=engine, user_key=user_key, journal=journal, ask=ask)
                st.markdown("---")
            if st.button("Re-scan gaps / Identify asks", key="fit_rescan", disabled=_busy() or not score):
                st.session_state["gj_asks_busy"] = True
                st.session_state["gj_asks_busy_kind"] = "identify"
                try:
                    res = engine.asks_identify(user_key, job, score=score)
                except Exception as exc:
                    res = {"ok": False, "error": str(exc)}
                st.session_state["gj_asks_busy"] = False
                if res.get("ok"):
                    st.session_state["gj_asks_identified_job"] = job_id
                    _set_err(None)
                else:
                    _set_err(str(res.get("error") or FAIL_IDENTIFY_COPY))
                st.rerun()

    live = _visible_asks(_journal(engine, user_key), job)
    identified_now = st.session_state.get("gj_asks_identified_job") == job_id or bool(live)
    return fit_gate(live, identified=identified_now)


def _ask_row_tailor(*, engine, user_key: str, journal: dict[str, Any], ask: dict[str, Any]) -> None:
    ask_id = str(ask.get("id") or "")
    status = str(ask.get("status") or STATUS_OPEN)
    if status == STATUS_DISMISSED:
        return
    st.markdown(f"**{ask.get('prompt_text') or '(ask)'}**")
    cat = ""
    for ref in ask.get("mapped_fact_refs") or []:
        if str(ref).startswith("sticky:"):
            _a, stickies, _c = load_lists(journal)
            sty = next((s for s in stickies if s.get("id") == str(ref).split(":", 1)[1]), None)
            if sty:
                cat = category_name_for(journal, str(sty.get("category_id") or ""))
    if ask.get("map_status") == MAP_REUSE:
        filed_bit = " · FILED" if status == STATUS_FILED else ""
        st.caption(f"[chip] Sticky · cat: {cat or '—'} · {ask.get('map_note') or ''}{filed_bit}")
    elif ask.get("map_status") == MAP_MISS:
        st.caption("Store: MISS")
    else:
        st.caption(str(ask.get("map_note") or status))

    if ask.get("map_status") == MAP_CONFLICT and status == STATUS_OPEN:
        review_panel(str(ask.get("map_note") or REVIEW_CONFLICT_COPY))
        for i, cand in enumerate(ask.get("map_candidates") or []):
            if st.button(f"Pick {chr(65 + i)}", key=f"t_pick_{ask_id}_{cand.get('id')}", disabled=_busy()):
                res = engine.asks_fill(user_key, ask_id, sticky_id=str(cand.get("id") or ""))
                if not res.get("ok"):
                    _set_err(str(res.get("error") or "pick failed"))
                st.rerun()
        return

    if ask.get("map_status") == MAP_MISS and not (ask.get("draft_text") or "").strip():
        if has_near_candidates(ask):
            _near_row_ctas(ask=ask, journal=journal, engine=engine, user_key=user_key, key_prefix="t_")
            return
        _miss_row_ctas(ask_id=ask_id, journal=journal, engine=engine, user_key=user_key, key_prefix="t_")
        return

    draft = st.text_area(
        "Draft",
        value=str(ask.get("draft_text") or ""),
        key=f"t_draft_{ask_id}",
        height=90,
        label_visibility="collapsed",
    )
    f1, f2, f3 = st.columns(3)
    with f1:
        if st.button("File sticky", key=f"t_file_{ask_id}", disabled=_busy()):
            st.session_state["gj_asks_busy"] = True
            st.session_state["gj_asks_busy_kind"] = "file"
            try:
                res = engine.asks_file(user_key, ask_id, answer_text=draft)
            except Exception as exc:
                res = {"ok": False, "error": str(exc), "next": "Retry / check journal write."}
            st.session_state["gj_asks_busy"] = False
            if res.get("ok"):
                _set_err(None)
            else:
                if res.get("error") and "No sticky yet" in str(res.get("error")):
                    st.session_state["gj_create_once_ask_id"] = ask_id
                    _set_err(None)
                else:
                    _set_err(str(res.get("error") or FAIL_FILE_COPY))
            st.rerun()
    with f2:
        if st.button("Use store", key=f"t_use_{ask_id}", disabled=_busy()):
            res = engine.asks_fill(user_key, ask_id)
            if not res.get("ok"):
                _set_err(str(res.get("error") or "Store miss. Create once."))
            st.rerun()
    with f3:
        if st.button("Revert", key=f"t_rev_{ask_id}"):
            st.session_state.pop(f"t_draft_{ask_id}", None)
            st.rerun()
    if status == STATUS_FILED:
        st.caption("Filed — durable in journal store.")


def render_tailor_asks(
    *,
    engine,
    user_key: str,
    job: dict[str, Any] | None,
    package: dict[str, Any] | None,
    navigate: Callable[[str], None] | None = None,
) -> None:
    journal = _journal(engine, user_key)
    if not job:
        with _container():
            st.subheader("Asks (form / behavioral)")
            render_empty_no_job(key_prefix="tailor_asks", navigate=navigate)
        return

    job_id = job_scope_id(job)
    asks = _visible_asks(journal, job)

    with _container():
        st.subheader("Asks (form / behavioral)")
        counts = store_counts(journal)
        st.caption(f"Store: {counts['stickies']} stickies · {counts['categories']} categories")
        if _busy():
            st.caption(_busy_caption())
        if asks:
            st.caption(panel_status_line(asks))
        err = _err()
        if err:
            fail_panel("Asks", err, "Retry / check journal write. Tailor is not marked filed.")

        create_id = st.session_state.get("gj_create_once_ask_id")
        if create_id:
            target = next((a for a in asks if a.get("id") == create_id), None)
            if target:
                render_create_once(engine=engine, user_key=user_key, journal=journal, ask=target)

        pick_id = st.session_state.get("gj_pick_sticky_ask_id")
        if pick_id:
            target = next((a for a in asks if a.get("id") == pick_id), None)
            if target:
                render_pick_sticky(engine=engine, user_key=user_key, journal=journal, ask=target)
            else:
                st.session_state["gj_pick_sticky_ask_id"] = None

        if not asks:
            st.info(EMPTY_COPY)
            if st.button("Identify asks", type="primary", key="tailor_identify", disabled=_busy()):
                st.session_state["gj_asks_busy"] = True
                st.session_state["gj_asks_busy_kind"] = "identify"
                try:
                    res = engine.asks_identify(user_key, job, score=st.session_state.get("gj_score"), package=package)
                except Exception as exc:
                    res = {"ok": False, "error": str(exc)}
                st.session_state["gj_asks_busy"] = False
                if res.get("ok"):
                    st.session_state["gj_asks_identified_job"] = job_id
                    _set_err(None)
                else:
                    _set_err(str(res.get("error") or FAIL_IDENTIFY_COPY))
                st.rerun()
            return

        for ask in asks:
            _ask_row_tailor(engine=engine, user_key=user_key, journal=journal, ask=ask)
            st.markdown("---")
        if st.button("Identify more from package", key="tailor_rescan", disabled=_busy()):
            st.session_state["gj_asks_busy"] = True
            st.session_state["gj_asks_busy_kind"] = "identify"
            try:
                res = engine.asks_identify(user_key, job, score=st.session_state.get("gj_score"), package=package)
            except Exception as exc:
                res = {"ok": False, "error": str(exc)}
            st.session_state["gj_asks_busy"] = False
            if res.get("ok"):
                _set_err(None)
            else:
                _set_err(str(res.get("error") or FAIL_IDENTIFY_COPY))
            st.rerun()
