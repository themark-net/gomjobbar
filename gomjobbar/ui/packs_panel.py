"""Handoff Fill pack section (Phase H). Not a new nav place."""

from __future__ import annotations

from typing import Any, Callable

import streamlit as st

from gomjobbar import packs as packs_mod
from gomjobbar.asks import job_scope_id, stickies_for_picker, store_counts
from gomjobbar.packs import (
    EMPTY_NO_JOB_COPY,
    EMPTY_PACK_COPY,
    EMPTY_STORE_COPY,
    FAIL_ASSEMBLE_COPY,
    FAIL_ASSEMBLE_NEXT,
    HITL_GATE_COPY,
    HITL_NEVER_SUBMIT,
    LOADING_ASSEMBLE,
    MAP_NEAR_PENDING,
    PLATFORMS,
    module_catalog,
    pack_for_job,
    pack_review_state,
    suggest_platform,
)

from .chrome import empty_state, fail_panel, review_panel


def _container():
    try:
        return st.container(border=True)
    except TypeError:
        return st.container()


def _err() -> str | None:
    return st.session_state.get("gj_pack_error")


def _set_err(msg: str | None) -> None:
    st.session_state["gj_pack_error"] = msg


def _navigate(place: str, navigate: Callable[[str], None] | None) -> None:
    if navigate is not None:
        navigate(place)
        return
    try:
        from .app import switch_to

        switch_to(place)
    except Exception:
        st.session_state["gj_place"] = place


def _current_pack(journal: dict[str, Any], job: dict[str, Any] | None) -> dict[str, Any] | None:
    if not job:
        return None
    return pack_for_job(packs_mod.load_packs(journal), job_scope_id(job))


def render_fill_pack(
    *,
    engine,
    user_key: str,
    job: dict[str, Any] | None,
    package: dict[str, Any] | None,
    navigate: Callable[[str], None] | None = None,
) -> None:
    """Platform + modules + slots on Handoff. Assemble is the pack-region primary CTA."""
    st.subheader("Fill pack")
    if not job:
        empty_state(EMPTY_NO_JOB_COPY)
        if st.button("Go to Jobs", type="primary", key="pack_go_jobs"):
            _navigate("jobs", navigate)
        return

    journal = engine.get_journal(user_key) or {}
    pack = _current_pack(journal, job)
    suggested, hint = suggest_platform(job)
    if _err():
        fail_panel("pack", str(_err()), FAIL_ASSEMBLE_NEXT)
    if st.session_state.get("gj_pack_busy"):
        st.caption(LOADING_ASSEMBLE)

    with _container():
        plat_col, hint_col = st.columns([1.2, 1.4])
        with plat_col:
            current_plat = str((pack or {}).get("platform") or suggested)
            idx = list(PLATFORMS).index(current_plat) if current_plat in PLATFORMS else list(PLATFORMS).index(suggested)
            platform = st.selectbox(
                "Platform",
                list(PLATFORMS),
                index=idx,
                key="gj_pack_platform",
            )
        with hint_col:
            st.caption(f"Suggested: **{suggested}** ({hint}). Operator confirms.")

        if pack and platform != pack.get("platform"):
            if st.button("Apply platform", key="pack_apply_platform"):
                res = engine.packs_set_platform(
                    user_key,
                    pack["id"],
                    platform,
                    confirm=bool(st.session_state.get("gj_pack_platform_confirm")),
                    job=job,
                    package=package,
                )
                if res.get("needs_confirm"):
                    st.session_state["gj_pack_platform_confirm"] = True
                    _set_err(str(res.get("error") or packs_mod.PLATFORM_RESET_COPY))
                    st.rerun()
                if not res.get("ok"):
                    _set_err(str(res.get("error") or FAIL_ASSEMBLE_COPY))
                    st.rerun()
                st.session_state["gj_pack_platform_confirm"] = False
                _set_err(None)
                st.rerun()
            if st.session_state.get("gj_pack_platform_confirm"):
                review_panel(packs_mod.PLATFORM_RESET_COPY)
                st.caption("Click Apply platform again to confirm the reset.")

        catalog = module_catalog(journal)
        selected = list((pack or {}).get("module_ids") or packs_mod.default_module_ids(platform))
        chips = " ".join(f"`{m}`" for m in selected)
        st.markdown(f"Modules {chips}")
        with st.expander("Add pack modules"):
            st.caption("Atlas emerges: modules you add later appear here. No standalone atlas product.")
            options = [str(m.get("id") or "") for m in catalog.values()]
            picked = st.multiselect(
                "Modules for this pack",
                options,
                default=[m for m in selected if m in options],
                key="gj_pack_module_pick",
            )
            if pack and st.button("Apply modules", key="pack_apply_modules"):
                res = engine.packs_set_modules(
                    user_key,
                    pack["id"],
                    picked or selected,
                    job=job,
                    package=package,
                )
                if not res.get("ok"):
                    _set_err(str(res.get("error") or FAIL_ASSEMBLE_COPY))
                else:
                    _set_err(None)
                st.rerun()

        counts = store_counts(journal)
        if not pack:
            if counts.get("stickies", 0) == 0 and not (journal.get("name") or journal.get("email")):
                empty_state(EMPTY_STORE_COPY)
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("Go to Capture", key="pack_go_capture"):
                        _navigate("catch", navigate)
                with c2:
                    if st.button("Go to Fit Asks", key="pack_go_fit"):
                        _navigate("fit", navigate)
            else:
                empty_state(EMPTY_PACK_COPY)
            if st.button("Assemble pack from store", type="primary", key="pack_assemble", disabled=bool(st.session_state.get("gj_pack_busy"))):
                st.session_state["gj_pack_busy"] = True
                st.rerun()
            return

        review = pack_review_state(pack)
        st.caption(
            f"Slots ({review['slot_count']}) · required filled {review['required_filled']}/{review['required_total']}"
        )
        if review["open_required"]:
            review_panel(
                f"{review['open_required']} required slot(s) open. Pick sticky / Create once / or Continue with warnings."
            )
        elif review["can_write_clean"]:
            st.success("READY — required slots filled. Write consumables when ready.")

        _render_slots(engine, user_key, journal, pack, job)
        st.caption(f"Status: {pack.get('status')} · {review['required_filled']}/{review['required_total']} required")

        b1, b2 = st.columns(2)
        with b1:
            if review["open_required"]:
                if st.button("Continue with warnings", type="primary", key="pack_continue_warn"):
                    res = packs_mod.mark_reviewed(
                        engine.db, user_key, pack["id"], continue_warn=True
                    )
                    if not res.get("ok"):
                        _set_err(str(res.get("error") or FAIL_ASSEMBLE_COPY))
                    else:
                        st.session_state["gj_pack_continue_warn"] = True
                        _set_err(None)
                    st.rerun()
            else:
                st.caption("Required slots faced.")
        with b2:
            if st.button("Re-assemble", key="pack_reassemble"):
                st.session_state["gj_pack_busy"] = True
                st.rerun()


def drain_assemble_busy(
    *,
    engine,
    user_key: str,
    job: dict[str, Any] | None,
    package: dict[str, Any] | None,
) -> None:
    if not st.session_state.get("gj_pack_busy"):
        return
    if not job:
        st.session_state["gj_pack_busy"] = False
        return
    platform = st.session_state.get("gj_pack_platform")
    modules = st.session_state.get("gj_pack_module_pick")
    res = engine.packs_assemble(
        user_key,
        job,
        platform=platform,
        module_ids=list(modules) if modules else None,
        package=package,
    )
    st.session_state["gj_pack_busy"] = False
    if not res.get("ok"):
        _set_err(str(res.get("error") or FAIL_ASSEMBLE_COPY))
    else:
        _set_err(None)


def _render_slots(engine, user_key: str, journal: dict[str, Any], pack: dict[str, Any], job: dict[str, Any]) -> None:
    pick_key = st.session_state.get("gj_pack_pick_slot")
    create_key = st.session_state.get("gj_pack_create_slot")
    stickies = stickies_for_picker(journal)
    for slot in pack.get("slots") or []:
        if not isinstance(slot, dict):
            continue
        key = str(slot.get("slot_key") or "")
        filled = bool(str(slot.get("value_text") or "").strip())
        mark = "✓" if filled else ("~" if slot.get("map_status") == MAP_NEAR_PENDING else "○")
        src = slot.get("source") or "empty"
        refs = ", ".join(str(r) for r in (slot.get("source_refs") or [])[:3])
        st.markdown(f"**{mark} {slot.get('prompt_text') or key}**")
        st.caption(f"{key} · {slot.get('map_status')} · {src}" + (f" · {refs}" if refs else ""))
        if filled:
            st.write(slot.get("value_text") or "")
        if slot.get("map_status") == MAP_NEAR_PENDING:
            st.caption("Near stickies — pick one to bind (not auto-filled).")
            for cand in slot.get("map_candidates") or []:
                cid = str(cand.get("id") or "")
                if st.button(f"Pick {cid}", key=f"pack_near_{key}_{cid}"):
                    res = engine.packs_pick(user_key, pack["id"], key, cid)
                    if not res.get("ok"):
                        _set_err(str(res.get("error") or "FAIL pick"))
                    else:
                        _set_err(None)
                    st.rerun()
        if not filled:
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Pick sticky", key=f"pack_pick_{key}"):
                    st.session_state["gj_pack_pick_slot"] = key
                    st.session_state["gj_pack_create_slot"] = None
                    st.rerun()
            with c2:
                if st.button("Create once", key=f"pack_create_{key}"):
                    st.session_state["gj_pack_create_slot"] = key
                    st.session_state["gj_pack_pick_slot"] = None
                    st.rerun()
        if pick_key == key:
            _render_pick(engine, user_key, pack, slot, stickies)
        if create_key == key:
            _render_create(engine, user_key, journal, pack, slot)


def _render_pick(engine, user_key: str, pack: dict[str, Any], slot: dict[str, Any], stickies: list[dict[str, Any]]) -> None:
    key = str(slot.get("slot_key") or "")
    if not stickies:
        st.caption("No stickies in store. Create once.")
        return
    labels = [f"{s.get('id')} · {s.get('category') or ''} · {s.get('preview') or ''}" for s in stickies]
    choice = st.selectbox("Sticky", labels, key=f"pack_pick_sel_{key}")
    if st.button("Pick selected", type="primary", key=f"pack_pick_go_{key}"):
        idx = labels.index(choice) if choice in labels else 0
        sid = str(stickies[idx].get("id") or "")
        res = engine.packs_pick(user_key, pack["id"], key, sid)
        if not res.get("ok"):
            _set_err(str(res.get("error") or "FAIL pick"))
        else:
            _set_err(None)
            st.session_state["gj_pack_pick_slot"] = None
        st.rerun()


def _render_create(engine, user_key: str, journal: dict[str, Any], pack: dict[str, Any], slot: dict[str, Any]) -> None:
    key = str(slot.get("slot_key") or "")
    st.caption("Files into durable career store (journal). Not session-only. Not auto-submit.")
    answer = st.text_area("Answer", key=f"pack_create_ans_{key}", height=80)
    cats = [str(c.get("name") or "") for c in (journal.get("sticky_categories") or []) if isinstance(c, dict)]
    options = ["(new category)"] + cats
    pick = st.selectbox("Category", options, key=f"pack_create_cat_{key}")
    new_name = st.text_input("New category name", key=f"pack_create_new_{key}") if pick == "(new category)" else ""
    cat = new_name.strip() if pick == "(new category)" else pick
    if st.button("Save sticky", type="primary", key=f"pack_create_go_{key}"):
        created = engine.asks_create(
            user_key,
            answer_text=answer,
            category=cat,
            prompt_text=str(slot.get("prompt_text") or key),
        )
        if not created.get("ok"):
            _set_err(str(created.get("error") or "FAIL create"))
            st.rerun()
        sty = created.get("sticky") or {}
        res = engine.packs_pick(user_key, pack["id"], key, str(sty.get("id") or ""))
        if not res.get("ok"):
            _set_err(str(res.get("error") or "FAIL pick after create"))
        else:
            _set_err(None)
            st.session_state["gj_pack_create_slot"] = None
        st.rerun()


def render_hitl_gate() -> None:
    with _container():
        st.markdown("**HITL submit gate**")
        st.write(HITL_GATE_COPY)
        st.caption(HITL_NEVER_SUBMIT)
        st.caption("There is no Submit / Apply-to-employer control here.")
