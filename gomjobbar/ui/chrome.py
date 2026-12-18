"""Shared Streamlit chrome: loop strip, chips, empty/fail/review panels."""

from __future__ import annotations

from typing import Any

import streamlit as st

from .loop import CLI_BY_PLACE, LoopState, Stage, Status

_CSS = """
<style>
div.block-container { max-width: 58rem; padding-top: 1.1rem; }
.gj-shell { color: #3a4650; font-size: 0.85rem; margin-bottom: 0.2rem; }
.gj-never { color: #6b4f00; font-weight: 600; }
.gj-strip { font-size: 0.95rem; line-height: 1.7; margin: 0.15rem 0 0.85rem; }
.gj-chip {
  display: inline-block;
  padding: 0.05rem 0.45rem;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 650;
  letter-spacing: 0.02em;
  vertical-align: middle;
}
.gj-ready { background: #d7efe3; color: #0d5c3d; }
.gj-skip, .gj-idle { background: #e8ecef; color: #5b6770; }
.gj-fail { background: #f8d4d4; color: #8a1f1f; }
.gj-review { background: #f7e6c1; color: #6b4f00; }
.gj-lock { color: #6b4f00; font-size: 0.85rem; }
.gj-meta { color: #5b6770; font-size: 0.85rem; }
hr.gj-rule { margin: 0.4rem 0 0.9rem; border: none; border-top: 1px solid #e2e8ec; }
</style>
"""

_CHIP_CLASS: dict[str, str] = {
    "READY": "gj-ready",
    "SKIP": "gj-skip",
    "FAIL": "gj-fail",
    "REVIEW": "gj-review",
    "IDLE": "gj-idle",
}

_STRIP_MARK: dict[str, str] = {
    "READY": "✓",
    "SKIP": "–",
    "FAIL": "×",
    "REVIEW": "!",
    "IDLE": "○",
}


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def chip_html(status: Status | str) -> str:
    s = str(status)
    cls = _CHIP_CLASS.get(s, "gj-idle")
    return f'<span class="gj-chip {cls}">{s}</span>'


def render_loop_strip(loop: LoopState) -> None:
    bits: list[str] = []
    for key in ("setup", "seed", "job", "fit", "tailor", "handoff"):
        stg: Stage = loop.stages[key]
        mark = _STRIP_MARK.get(stg.status, "○")
        bits.append(f"{stg.label}{mark} {chip_html(stg.status)}")
    joined = " ▸ ".join(bits)
    st.markdown(
        f'<div class="gj-shell"><strong>Gom-Jobbar</strong>'
        f' &nbsp; <span class="gj-never">never auto-submit</span></div>'
        f'<div class="gj-strip">loop: {joined}</div>',
        unsafe_allow_html=True,
    )
    locked = [s for s in loop.stages.values() if s.locked and s.lock_reason]
    if locked:
        reasons = " · ".join(f"{s.label}: {s.lock_reason}" for s in locked)
        st.caption(f"Locked — {reasons}")
    st.markdown('<hr class="gj-rule" />', unsafe_allow_html=True)


def status_row(label: str, status: Status | str, detail: str = "", next_hint: str = "") -> None:
    extra = f" — {detail}" if detail else ""
    st.markdown(f"**{label}** {chip_html(status)}{extra}", unsafe_allow_html=True)
    if next_hint and str(status) in ("FAIL", "IDLE", "REVIEW"):
        st.caption(f"Next: {next_hint}")


def fail_panel(title: str, message: str, next_hint: str = "") -> None:
    st.error(f"FAIL {title} — {message}")
    if next_hint:
        st.caption(f"Next: {next_hint}")


def empty_state(message: str) -> None:
    st.info(message)


def review_panel(message: str) -> None:
    st.warning(f"Needs your judgment — {message}")


def next_card(loop: LoopState) -> None:
    nxt = loop.next
    st.subheader("What’s next")
    st.write(nxt.why)


def advanced_cli(place: str, user_key: str) -> None:
    snippet = CLI_BY_PLACE.get(place, "uv run gomjobbar --help").replace("USER", user_key or "USER")
    with st.expander("Advanced: CLI (same stage)"):
        st.caption("First-class option for this stage — not a second product (Decision 0013).")
        if place in ("fit", "tailor"):
            st.caption("Near stickies need --sticky-id / Pick (no auto-fill). Exact fingerprint may reuse without --sticky-id.")
        if place == "catch":
            st.caption(
                "capture land|list|process|apply|serve — same unified inbox; "
                "--source mobile-fixture matches phone land (Decision 0019/0021)."
            )
        if place == "handoff":
            st.caption("packs assemble|list|show|write — fill pack on Handoff (Decision 0020). Never auto-submit.")
        st.code(snippet, language="bash")


def evidence_lines(score: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    reasoning = str(score.get("reasoning") or "").strip()
    if reasoning:
        lines.append(reasoning)
    for s in score.get("strength_areas") or []:
        lines.append(f"Strength: {s}")
    for m in score.get("missing_skills") or []:
        lines.append(f"Gap: {m}")
    for r in score.get("recommendations") or []:
        lines.append(f"Rec: {r}")
    return lines
