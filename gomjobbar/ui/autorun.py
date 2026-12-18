"""Classify inbound + run the pipeline without operator quizzes (Decision 0022).

Streamlit-free. CLI still has explicit confirm/pick verbs; Home calls these.
"""

from __future__ import annotations

import os
from typing import Any

from gomjobbar.capture import STATUS_LANDED, STATUS_NEEDS_JUDGMENT, STATUS_STORED
from gomjobbar.config import CONFIG, artifacts_dir
from gomjobbar.intake import job_payload_is_thin, list_job_leads, resolve_job_from_lead
from gomjobbar.fact_sheet import write_fact_sheet_file
from gomjobbar.ui.loop import (
    DEFAULT_OPERATOR_KEY,
    journal_counts,
    journal_is_seeded,
    job_label,
    slug_for_job,
    write_consumables,
)


def pick_operator_user(db, preferred: str | None = None) -> str:
    """Pick the journal to run. Never strand an operator on an empty legacy row."""
    env = (os.getenv("GOMJOBBAR_USER") or "").strip()
    want = (preferred or env or "").strip()
    keys = []
    try:
        keys = list(db.list_user_keys())
    except Exception:
        keys = []

    def _seeded(key: str) -> bool:
        return journal_is_seeded(db.get(key))

    if want and _seeded(want):
        return want
    seeded = [k for k in keys if _seeded(k)]
    if len(seeded) == 1:
        return seeded[0]
    if want == DEFAULT_OPERATOR_KEY and "sim" in seeded:
        return "sim"
    if seeded:
        return seeded[0]
    return want or DEFAULT_OPERATOR_KEY


def pick_latest_lead(journal: dict[str, Any] | None) -> dict[str, Any] | None:
    leads = list_job_leads(journal or {})
    if not leads:
        return None
    return leads[-1]


def ingest_inbound(engine, user_key: str) -> dict[str, Any]:
    """Process + apply capture, distill job vs experience. No preview quiz."""
    journal = engine.get_journal(user_key) or {}
    items = journal.get("capture_items") or []
    processed: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("status") != STATUS_LANDED:
            continue
        iid = str(item.get("id") or "")
        if not iid:
            continue
        engine.capture_process(user_key, iid)
        processed.append(iid)

    journal = engine.get_journal(user_key) or {}
    ready = [
        str(i.get("id"))
        for i in (journal.get("capture_items") or [])
        if isinstance(i, dict) and i.get("status") in (STATUS_STORED, STATUS_NEEDS_JUDGMENT) and i.get("id")
    ]
    applied: dict[str, Any] = {}
    if ready:
        applied = engine.capture_apply(user_key, ready, confirm=True)

    distill = engine.distill_catches(
        user_key,
        dry_run=False,
        apply=True,
        include_job_leads=True,
    )
    journal = engine.get_journal(user_key) or {}
    return {
        "processed_ids": processed,
        "applied": applied,
        "distill": distill,
        "counts": journal_counts(journal),
        "experiences_filed": int(
            (applied or {}).get("new_experiences_added") or (distill or {}).get("new_experiences_added") or 0
        ),
        "jobs_filed": int((applied or {}).get("new_job_leads_added") or (distill or {}).get("new_job_leads_added") or 0),
    }


def load_latest_job(engine, user_key: str, *, pasted: dict[str, Any] | None = None) -> dict[str, Any]:
    """Latest inbound job. Ask (need_paste) only when fetch failed and body is thin."""
    if pasted and (pasted.get("title") or pasted.get("description")):
        job = dict(pasted)
        job.setdefault("from_mailbox_lead", True)
        return {"job": job, "need_paste": False, "fetch_failed": False, "thin": job_payload_is_thin(job), "ok": True}

    journal = engine.get_journal(user_key) or {}
    lead = pick_latest_lead(journal)
    if not lead:
        return {"job": None, "need_paste": False, "fetch_failed": False, "thin": True, "ok": False, "error": "no inbound job yet"}

    loaded = resolve_job_from_lead(lead, fetch=True, journal=journal)
    job = loaded.get("job")
    thin = bool(loaded.get("thin"))
    fetch_failed = bool(loaded.get("fetch_failed"))
    need_paste = thin and fetch_failed
    return {
        "job": job,
        "need_paste": need_paste,
        "fetch_failed": fetch_failed,
        "thin": thin,
        "ok": bool(job) and not need_paste,
        "error": loaded.get("error") or "",
        "label": job_label(job) if job else "",
    }


def write_home_artifacts(engine, user_key: str, job: dict[str, Any], package: dict[str, Any]) -> dict[str, str]:
    dest = artifacts_dir() / "ui-handoff" / slug_for_job(job, package)
    pack = None
    try:
        assembled = engine.packs_assemble(user_key, job, package=package)
        pack = assembled.get("pack") if isinstance(assembled, dict) else None
    except Exception:
        pack = None
    written = write_consumables(
        package,
        dest,
        career_ops_path=CONFIG.get("career_ops_path"),
        format_tsv=engine.format_tracker_addition_tsv,
        fill_pack=pack if isinstance(pack, dict) else None,
    )
    draft = package.get("fact_sheet_draft")
    if isinstance(draft, str) and draft.strip():
        path = write_fact_sheet_file(dest, draft)
        written["fact_sheet.md"] = str(path.resolve())
    return written
