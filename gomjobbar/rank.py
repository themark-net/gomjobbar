"""Batch fit scores over journal job_leads.

Ported idea from MadsLorentzen/ai-job-search ``tools/rank_state.py`` (MIT):
skip a lead whose job key and text have not changed. This module does not
tailor, send, or submit (Decision 0006).
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from .intelligence import GomJobbar
from .portals import lead_keys

MAILBOX_SOURCES = frozenset({"mailbox", "catchbox", "email", "imap", ""})
SOURCES = frozenset({"mailbox", "linkedin", "freehire", "all"})


def verdict_for(score: float) -> str:
    if score >= 75:
        return "Strong"
    if score >= 60:
        return "Good"
    if score >= 45:
        return "Moderate"
    if score >= 30:
        return "Weak"
    return "Poor"


def job_key(lead: dict[str, Any]) -> str:
    """Lead id, else ``source:portal_id``, else a normalized URL."""
    ident = str(lead.get("id") or "").strip()
    if ident:
        return ident
    keys = lead_keys(lead)
    portal = sorted(key for key in keys if not key.startswith("url:"))
    if portal:
        return portal[0]
    urls = sorted(key for key in keys if key.startswith("url:"))
    return urls[0] if urls else ""


def content_fingerprint(lead: dict[str, Any]) -> str:
    blob = {
        "title": str(lead.get("title") or ""),
        "company": str(lead.get("company") or ""),
        "description": str(lead.get("description") or ""),
        "requirements": str(lead.get("requirements") or ""),
        "url": str(lead.get("url") or lead.get("source_url") or ""),
    }
    raw = json.dumps(blob, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()[:16]


def _score_plan(cloud: bool) -> str:
    from .config import CONFIG

    # configure_llm builds Ollama when USE_OLLAMA is set, even on --cloud.
    if cloud and not CONFIG.get("use_ollama"):
        return "grok"
    from .review import local_ollama_model

    model = local_ollama_model()
    if model:
        return f"ollama:{model}"
    if cloud and CONFIG.get("use_ollama"):
        from .job_control import JobControl

        return f"ollama:{JobControl.from_env(CONFIG).effective_ollama_model()}"
    return "heuristic"


def _refund_unused(jb: GomJobbar, before: int) -> None:
    used = jb.job_control.calls_used
    if used > before:
        jb.job_control.refund_calls(used - before)


def _bind_ollama(jb: GomJobbar, model: str) -> None:
    from .review import ollama_lm

    jb._lm = ollama_lm(model)


def _score_one(
    jb: GomJobbar,
    user_key: str,
    lead: dict[str, Any],
    plan: str,
) -> tuple[dict[str, Any], str, bool]:
    spent = jb._llm_backend_ready() and jb.job_control.remaining_calls() <= 0
    if plan == "heuristic" and not (spent and jb._lm is not None):
        return jb._heuristic_assess(user_key, lead), "heuristic", False
    if spent:
        return jb._heuristic_assess(user_key, lead), "heuristic", True
    if plan.startswith("ollama:"):
        model = plan.split(":", 1)[1]
        if jb._lm is None:
            _bind_ollama(jb, model)
        before = jb.job_control.calls_used
        import dspy

        with dspy.context(lm=jb._lm):
            assessment = jb.assess_job_fit(user_key, lead)
        method = str(assessment.get("assessment_method") or "")
        if method != "dspy":
            _refund_unused(jb, before)
            return assessment, "heuristic", False
        return assessment, plan, False
    if plan == "grok":
        assessment = jb.assess_job_fit(user_key, lead)
        method = str(assessment.get("assessment_method") or "")
        backend = "grok" if method == "dspy" else "heuristic"
        return assessment, backend, False
    return jb._heuristic_assess(user_key, lead), "heuristic", False


def rank_leads(
    jb: GomJobbar,
    user_key: str,
    *,
    limit: int | None = None,
    source: str = "all",
    remote_only: bool = False,
    rescore: bool = False,
    write: bool = False,
    fetch: bool = False,
    clock: Callable[[], str] | None = None,
    transport: Callable[..., dict[str, Any]] | None = None,
    cloud: bool = False,
) -> dict[str, Any]:
    """Score stored leads. Rows sort by score, then title, then job_key. ``--write`` stores ``job_rank``. Never submits."""
    if limit is not None and limit < 0:
        return _fail(
            "rank --limit must be 0 or greater.",
            "Recovery: drop --limit, or pass a positive cap.",
        )
    if source not in SOURCES:
        return _fail(
            f"Unknown rank source {source!r}.",
            "Recovery: use mailbox, linkedin, freehire, or all.",
        )

    journal = jb.get_journal(user_key)
    if not isinstance(journal, dict):
        return _fail(
            f"No journal for {user_key}.",
            "Recovery: import a resume or seed the sim journal, then run rank again.",
        )

    leads_blob = journal.get("job_leads")
    raw: list[Any] = leads_blob if isinstance(leads_blob, list) else []
    rank_blob = journal.get("job_rank")
    stored: dict[str, Any] = rank_blob if isinstance(rank_blob, dict) else {}
    entries_blob = stored.get("entries")
    entries: dict[str, Any] = entries_blob if isinstance(entries_blob, dict) else {}
    warnings: list[str] = []
    candidates: list[tuple[str, dict[str, Any]]] = []
    for index, lead in enumerate(raw):
        if not isinstance(lead, dict):
            warnings.append(f"skipped corrupt job_leads row {index}: not an object")
            continue
        key = job_key(lead)
        if not key and not str(lead.get("title") or "").strip():
            warnings.append(f"skipped corrupt job_leads row {index}: no title, url, or id")
            continue
        if not key:
            key = f"row:{index}"
        if not _source_ok(lead, source) or not _remote_ok(lead, remote_only):
            continue
        candidates.append((key, lead))

    if not candidates:
        message = "No rankable job leads." if warnings else "No job leads."
        recovery = "Recovery: fix the corrupt job_leads rows and rank again." if warnings else ""
        return {
            "status": "PASS",
            "rows": [],
            "warnings": warnings,
            "message": message,
            "recovery": recovery,
            "submitted": False,
        }

    rows: list[dict[str, Any]] = []
    new_entries: dict[str, Any] = dict(entries)
    fetched_at: float | None = None
    replaced = False
    plan = _score_plan(cloud)
    for key, lead in candidates:
        fingerprint = content_fingerprint(lead)
        raw_previous = entries.get(key)
        previous = raw_previous if isinstance(raw_previous, dict) else None
        thin = _needs_fetch(lead, fetch)
        if (
            previous is not None
            and not rescore
            and not thin
            and previous.get("fingerprint") == fingerprint
            and "score" in previous
        ):
            row = _row_from_stored(previous, job_key_value=key, skipped=True)
            row["eligibility"] = _eligibility(journal, lead)
            rows.append(row)
            continue
        scored_lead, fetched_at = _maybe_fetch(
            lead,
            fetch=fetch,
            warnings=warnings,
            key=key,
            last_at=fetched_at,
            transport=transport,
        )
        if scored_lead is not lead and scored_lead.get("detail_fetched_url"):
            for index, item in enumerate(raw):
                if item is lead:
                    raw[index] = scored_lead
                    replaced = True
                    break
        fingerprint = content_fingerprint(scored_lead)
        assessment, backend, budget_exhausted = _score_one(jb, user_key, scored_lead, plan)
        score = float(assessment.get("overall_score") or 0)
        row = {
            "job_key": key,
            "title": str(scored_lead.get("title") or ""),
            "company": str(scored_lead.get("company") or ""),
            "source": str(scored_lead.get("source") or ""),
            "url": str(scored_lead.get("url") or scored_lead.get("source_url") or ""),
            "score": score,
            "verdict": verdict_for(score),
            "backend": backend,
            "budget_exhausted": budget_exhausted,
            "skipped": False,
            "scored_at": _stamp(clock),
            "fingerprint": fingerprint,
        }
        new_entries[key] = {field: row[field] for field in row if field != "skipped"}
        row["eligibility"] = _eligibility(journal, scored_lead)
        rows.append(row)

    rows.sort(key=lambda row: (-float(row["score"]), str(row["title"]), str(row["job_key"])))
    shown = rows if limit is None else rows[:limit]
    if write or replaced:
        updated: dict[str, Any] = dict(journal)
        if replaced:
            # A successful detail is stored on the lead. Scores still need --write.
            updated["job_leads"] = list(raw)
        if write:
            updated["job_rank"] = {"entries": new_entries, "updated_at": _stamp(clock)}
        jb.update_journal(user_key, updated)
    return {
        "status": "PASS",
        "rows": shown,
        "warnings": warnings,
        "message": "",
        "recovery": "",
        "submitted": False,
    }


def _fail(message: str, recovery: str) -> dict[str, Any]:
    return {
        "status": "FAIL",
        "rows": [],
        "warnings": [],
        "message": message,
        "recovery": recovery,
        "submitted": False,
    }


def _stamp(clock: Callable[[], str] | None) -> str:
    if clock is not None:
        return clock()
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _source_ok(lead: dict[str, Any], source: str) -> bool:
    if source == "all":
        return True
    raw = str(lead.get("source") or "").strip().lower()
    if source == "mailbox":
        return raw in MAILBOX_SOURCES
    return raw == source


def _remote_ok(lead: dict[str, Any], remote_only: bool) -> bool:
    if not remote_only:
        return True
    if lead.get("remote") is False:
        return False
    if lead.get("remote") is True:
        return True
    text = " ".join(str(lead.get(name) or "") for name in ("location", "title", "description")).lower()
    return "remote" in text


def _needs_fetch(lead: dict[str, Any], fetch: bool) -> bool:
    if not fetch:
        return False
    url = str(lead.get("url") or lead.get("source_url") or "").strip()
    if url and str(lead.get("detail_fetched_url") or "") == url:
        return False
    if len(str(lead.get("description") or "").strip()) >= 40:
        return False
    return bool(url)


def _maybe_fetch(
    lead: dict[str, Any],
    *,
    fetch: bool,
    warnings: list[str],
    key: str,
    last_at: float | None = None,
    transport: Callable[..., dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], float | None]:
    if not _needs_fetch(lead, fetch):
        return lead, last_at
    url = str(lead.get("url") or lead.get("source_url") or "").strip()
    try:
        from .portals import fetch_posting

        loaded, last_at = fetch_posting(
            url,
            portal_id=str(lead.get("portal_id") or ""),
            transport=transport,
            last_at=last_at,
        )
    except Exception as exc:
        recovery = str(getattr(exc, "recovery", "") or "")
        if "Recovery" not in recovery:
            recovery = "Recovery: rank without --fetch, or job load the lead first."
        warnings.append(f"fetch failed for {key}: {type(exc).__name__}. {recovery}")
        # A failed GET still counts for spacing: stamp it so the next request waits the gap.
        if getattr(exc, "requested", True):
            return lead, time.monotonic()
        return lead, last_at
    merged = dict(lead)
    description = str(loaded.get("description") or "").strip()
    if description:
        merged["description"] = description
        # Remember the lead URL, not the guest endpoint, so a still-short body is not fetched again.
        merged["detail_fetched_url"] = url
    for field in ("title", "requirements"):
        if loaded.get(field):
            merged[field] = loaded[field]
    return merged, last_at


def _eligibility(journal: dict[str, Any], lead: dict[str, Any]) -> str:
    """pass, warn, or fail. Stored scores stay free of this label."""
    from .gates import eligibility_label

    return eligibility_label(journal, lead)


def _row_from_stored(entry: dict[str, Any], *, job_key_value: str, skipped: bool) -> dict[str, Any]:
    score = float(entry.get("score") or 0)
    return {
        "job_key": str(entry.get("job_key") or job_key_value),
        "title": str(entry.get("title") or ""),
        "company": str(entry.get("company") or ""),
        "source": str(entry.get("source") or ""),
        "url": str(entry.get("url") or ""),
        "score": score,
        "verdict": str(entry.get("verdict") or verdict_for(score)),
        "backend": str(entry.get("backend") or "heuristic"),
        "budget_exhausted": bool(entry.get("budget_exhausted")),
        "skipped": skipped,
        "scored_at": str(entry.get("scored_at") or ""),
        "fingerprint": str(entry.get("fingerprint") or ""),
    }
