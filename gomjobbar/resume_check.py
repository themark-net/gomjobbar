"""Light send-check for a tailored resume (OQ-0004 / T-0020).

Good enough for a human to send means the draft is a real resume for this
job and grounded in the journal. An offline stub is never sendable.
Fit score stays a separate number; this check does not refuse a weak fit.
It never submits.
"""

from __future__ import annotations

import re
from typing import Any

_SUMMARY = re.compile(r"(?im)^#{1,3}\s+summary\b")
_EXPERIENCE = re.compile(r"(?im)^#{1,3}\s+experience\b")
_BULLET = re.compile(r"(?m)^\s*[-*]\s+\S")


def send_check(
    resume_md: str,
    *,
    job: dict[str, Any] | None = None,
    journal: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Five structural checks. ``verdict`` is ``sendable`` only when all pass."""
    text = resume_md or ""
    folded = text.lower()
    job = job or {}
    journal = journal or {}

    has_sections = bool(_SUMMARY.search(text) and _EXPERIENCE.search(text))
    bullet_count = len(_BULLET.findall(text))
    title = str(job.get("title") or "").strip()
    anchors = _journal_anchors(journal)

    checks = [
        {
            "id": "sections",
            "ok": has_sections,
            "detail": "has ## Summary and ## Experience" if has_sections else "missing ## Summary or ## Experience",
        },
        {
            "id": "bullets",
            "ok": bullet_count >= 2,
            "detail": f"{bullet_count} bullets" if bullet_count >= 2 else "fewer than 2 experience bullets",
        },
        {
            "id": "not_stub",
            "ok": "offline stub" not in folded,
            "detail": "not an offline stub" if "offline stub" not in folded else "offline stub is not a sendable draft",
        },
        _names_role(folded, title),
        _grounded(folded, anchors),
    ]
    passed = sum(1 for item in checks if item["ok"])
    return {
        "verdict": "sendable" if passed == len(checks) else "not_sendable",
        "passed": passed,
        "total": len(checks),
        "checks": checks,
    }


def format_send_check(result: dict[str, Any]) -> str:
    """One line for Home or a log. Does not imply the app will submit."""
    passed = int(result.get("passed") or 0)
    total = int(result.get("total") or 0)
    if result.get("verdict") == "sendable":
        return f"Sendable ({passed}/{total}). You still submit."
    misses = [str(item.get("detail") or item.get("id")) for item in result.get("checks") or [] if not item.get("ok")]
    why = "; ".join(misses) if misses else "failed"
    return f"Not sendable yet ({passed}/{total}): {why}"


def _names_role(folded_resume: str, title: str) -> dict[str, Any]:
    if len(title) < 4:
        return {"id": "names_role", "ok": True, "detail": "no job title to require"}
    ok = title.lower() in folded_resume
    if ok:
        detail = f"names the role {title}"
    else:
        detail = f"does not name the role {title}"
    return {"id": "names_role", "ok": ok, "detail": detail}


def _grounded(folded_resume: str, anchors: list[str]) -> dict[str, Any]:
    if not anchors:
        return {
            "id": "grounded",
            "ok": False,
            "detail": "journal has no experiences to ground the draft",
        }
    hit = next((anchor for anchor in anchors if anchor.lower() in folded_resume), "")
    if hit:
        return {"id": "grounded", "ok": True, "detail": f"names journal experience {hit}"}
    return {
        "id": "grounded",
        "ok": False,
        "detail": "no journal role or company appears in the draft",
    }


def _journal_anchors(journal: dict[str, Any]) -> list[str]:
    anchors: list[str] = []
    from .draft_sources import draft_visible

    for exp in journal.get("experiences") or []:
        if not isinstance(exp, dict) or not draft_visible(exp):
            continue
        for key in ("title", "company"):
            value = str(exp.get(key) or "").strip()
            if len(value) >= 4 and value not in anchors:
                anchors.append(value)
    return anchors
