"""Fill packs — platform-aware answer packs from the sticky store (Phase H / Decision 0020).

Persistence is extra keys on the raw journal JSON blob (Decision 0002).
Assemble fills slots from exact sticky reuse, journal facts, Capture provenance,
and tailor package narrative — never Jaccard/near auto-bind (Decision 0018).
Writing pack files is not submitting to an employer (Decision 0006).
Sacred career-ops remains read-only (Decision 0005).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from .asks import (
    MAP_CONFLICT,
    MAP_FACT,
    MAP_MISS,
    MAP_REUSE,
    STATUS_DISMISSED,
    asks_for_job,
    fingerprint,
    job_scope_id,
    load_lists,
    map_ask,
    store_counts,
)
from .db import ExperienceJournalDB

PACKS_KEY = "fill_packs"
MODULES_KEY = "pack_modules"

STATUS_DRAFT = "draft"
STATUS_REVIEWED = "reviewed"
STATUS_WRITTEN = "written"
STATUS_FAILED = "failed"
PACK_STATUSES = (STATUS_DRAFT, STATUS_REVIEWED, STATUS_WRITTEN, STATUS_FAILED)

SOURCE_STICKY = "sticky"
SOURCE_FACT = "fact"
SOURCE_CAPTURE = "capture"
SOURCE_TAILOR = "tailor"
SOURCE_OPERATOR = "operator"
SOURCE_EMPTY = "empty"

MAP_NEAR_PENDING = "near_pending"

PLATFORM_GREENHOUSE = "greenhouse"
PLATFORM_LEVER = "lever"
PLATFORM_ASHBY = "ashby"
PLATFORM_WORKDAY = "workday"
PLATFORM_GENERIC = "generic"
PLATFORM_UNKNOWN = "unknown"
PLATFORMS: tuple[str, ...] = (
    PLATFORM_GREENHOUSE,
    PLATFORM_LEVER,
    PLATFORM_ASHBY,
    PLATFORM_WORKDAY,
    PLATFORM_GENERIC,
    PLATFORM_UNKNOWN,
)

CTA_PICK = "pick"
CTA_CREATE = "create"

EMPTY_PACK_COPY = "No pack yet. Assemble from store for this job."
EMPTY_STORE_COPY = (
    "Nothing to pack yet. Land evidence in Capture, or File asks on Fit/Tailor, then Assemble."
)
EMPTY_NO_JOB_COPY = "Pick a job on Jobs before assembling a pack."
LOADING_ASSEMBLE = "Assembling pack from store…"
LOADING_WRITE = "Writing pack + handoff files…"
NEAR_PENDING_SLOT_COPY = "Near stickies — pick one to bind (not auto-filled)."
FAIL_ASSEMBLE_COPY = "FAIL — could not assemble pack."
FAIL_ASSEMBLE_NEXT = "retry · check journal path / Setup · re-identify asks."
FAIL_WRITE_COPY = "FAIL — pack/handoff write."
FAIL_WRITE_NEXT = "retry local artifacts path. Nothing was submitted."
FAIL_NEAR_PICK_COPY = "FAIL — near candidates only; Pick a sticky or Create once."
FAIL_NEAR_PICK_NEXT = "Pick sticky / Create once. Do not auto-fill from Jaccard."
FAIL_OPEN_REQUIRED_COPY = "REVIEW — required slots are still open."
FAIL_OPEN_REQUIRED_NEXT = "Pick sticky / Create once / or Continue with warnings (--continue-warn)."
FAIL_STORE_COPY = "FAIL store write — could not save fill pack to journal."
FAIL_STORE_NEXT = "retry; check disk space and journal path; pack not marked written."
FAIL_HOME_NEXT = "fix JOURNAL_DB_PATH or permissions, then Retest on Setup."
HITL_GATE_COPY = (
    "Jobbar prepares the pack. You submit in career-ops or the employer ATS. "
    "There is no submit control here."
)
HITL_NEVER_SUBMIT = "Jobbar does not submit. You copy / merge / submit elsewhere."
SACRED_UNTOUCHED = "Sacred career-ops files were not modified."
PLATFORM_RESET_COPY = (
    "Changing platform would refresh default modules and reset slots. Confirm to continue."
)

_HOST_PLATFORM: tuple[tuple[str, str], ...] = (
    ("greenhouse.io", PLATFORM_GREENHOUSE),
    ("boards.greenhouse", PLATFORM_GREENHOUSE),
    ("lever.co", PLATFORM_LEVER),
    ("jobs.lever.co", PLATFORM_LEVER),
    ("ashbyhq.com", PLATFORM_ASHBY),
    ("jobs.ashbyhq.com", PLATFORM_ASHBY),
    ("myworkdayjobs.com", PLATFORM_WORKDAY),
    ("workday.com", PLATFORM_WORKDAY),
)

STARTER_MODULES: list[dict[str, Any]] = [
    {
        "id": "core_contact",
        "name": "Core contact",
        "version": 1,
        "platform_affinity": list(PLATFORMS),
        "created_from": "starter",
        "slot_defs": [
            {
                "slot_key": "core_contact.full_name",
                "prompt_text": "Full name",
                "required": True,
                "category_hint": "contact",
            },
            {
                "slot_key": "core_contact.email",
                "prompt_text": "Email address",
                "required": True,
                "category_hint": "contact",
            },
            {
                "slot_key": "core_contact.phone",
                "prompt_text": "Phone number",
                "required": False,
                "category_hint": "contact",
            },
            {
                "slot_key": "core_contact.links",
                "prompt_text": "LinkedIn / portfolio / GitHub",
                "required": False,
                "category_hint": "contact",
            },
        ],
    },
    {
        "id": "work_auth",
        "name": "Work authorization",
        "version": 1,
        "platform_affinity": list(PLATFORMS),
        "created_from": "starter",
        "slot_defs": [
            {
                "slot_key": "work_auth.visa_status",
                "prompt_text": "Work authorization / visa?",
                "required": True,
                "category_hint": "work-auth",
            },
        ],
    },
    {
        "id": "experience_narrative",
        "name": "Experience narrative",
        "version": 1,
        "platform_affinity": list(PLATFORMS),
        "created_from": "starter",
        "slot_defs": [
            {
                "slot_key": "experience_narrative.summary",
                "prompt_text": "Professional summary",
                "required": False,
                "category_hint": "narrative",
                "kind": "narrative",
            },
            {
                "slot_key": "experience_narrative.role_story",
                "prompt_text": "Role story / relevant experience",
                "required": False,
                "category_hint": "narrative",
                "kind": "narrative",
            },
        ],
    },
    {
        "id": "behavioral_star",
        "name": "Behavioral STAR",
        "version": 1,
        "platform_affinity": list(PLATFORMS),
        "created_from": "starter",
        "slot_defs": [
            {
                "slot_key": "behavioral_star.tell_me_about_a_time",
                "prompt_text": "Tell me about a time (behavioral)",
                "required": False,
                "category_hint": "behavioral",
            },
        ],
    },
    {
        "id": "ats_greenhouse_basics",
        "name": "Greenhouse basics",
        "version": 1,
        "platform_affinity": [PLATFORM_GREENHOUSE],
        "created_from": "starter",
        "slot_defs": [
            {
                "slot_key": "ats_greenhouse_basics.linkedin_url",
                "prompt_text": "LinkedIn profile URL",
                "required": False,
                "category_hint": "contact",
            },
            {
                "slot_key": "ats_greenhouse_basics.hear_about",
                "prompt_text": "How did you hear about this job?",
                "required": False,
                "category_hint": "greenhouse",
            },
        ],
    },
    {
        "id": "ats_generic_form",
        "name": "Generic form (this job's asks)",
        "version": 1,
        "platform_affinity": list(PLATFORMS),
        "created_from": "starter",
        "slot_defs": [],  # slots pulled from identified asks at assemble time
    },
]

DEFAULT_MODULES: dict[str, list[str]] = {
    PLATFORM_GREENHOUSE: ["core_contact", "work_auth", "ats_greenhouse_basics"],
    PLATFORM_LEVER: ["core_contact", "work_auth"],
    PLATFORM_ASHBY: ["core_contact", "work_auth"],
    PLATFORM_WORKDAY: ["core_contact", "work_auth"],
    PLATFORM_GENERIC: ["core_contact", "work_auth", "ats_generic_form"],
    PLATFORM_UNKNOWN: ["core_contact", "work_auth", "ats_generic_form"],
}

STARTER_IDS = tuple(m["id"] for m in STARTER_MODULES)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def _fail(message: str, next_hint: str, **extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"ok": False, "error": message, "next": next_hint}
    out.update(extra)
    return out


def _write(db: ExperienceJournalDB, user_key: str, journal: dict[str, Any]) -> dict[str, Any]:
    db.insert_or_update(user_key, journal)
    return journal


def _find(rows: list[dict[str, Any]], item_id: str | None) -> Optional[dict[str, Any]]:
    if not item_id:
        return None
    for row in rows:
        if str(row.get("id") or "") == item_id:
            return row
    return None


def load_packs(journal: dict[str, Any] | None) -> list[dict[str, Any]]:
    j = journal or {}
    return [p for p in (j.get(PACKS_KEY) or []) if isinstance(p, dict)]


def load_custom_modules(journal: dict[str, Any] | None) -> list[dict[str, Any]]:
    j = journal or {}
    return [m for m in (j.get(MODULES_KEY) or []) if isinstance(m, dict)]


def module_catalog(journal: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    """Starter modules plus operator-grown journal modules. Atlas emerges here — no release."""
    catalog: dict[str, dict[str, Any]] = {str(m["id"]): dict(m) for m in STARTER_MODULES}
    for mod in load_custom_modules(journal):
        mid = str(mod.get("id") or "")
        if not mid or mid in catalog:
            continue
        catalog[mid] = dict(mod)
    return catalog


def default_module_ids(platform: str) -> list[str]:
    return list(DEFAULT_MODULES.get(platform, DEFAULT_MODULES[PLATFORM_UNKNOWN]))


def _job_url(job: dict[str, Any] | None) -> str:
    if not job:
        return ""
    for key in ("url", "source_url", "applicationUrl", "job_url"):
        val = job.get(key)
        if val:
            return str(val)
    return ""


def suggest_platform(job: dict[str, Any] | None) -> tuple[str, str]:
    """URL/host hint only — operator confirms. No scrape-to-schema."""
    if not job:
        return PLATFORM_UNKNOWN, "no job"
    tagged = str(job.get("platform") or job.get("ats") or "").strip().lower()
    if tagged in PLATFORMS:
        return tagged, "from job tag"
    url = _job_url(job)
    host = ""
    if url:
        try:
            host = (urlparse(url).netloc or "").lower()
        except Exception:
            host = url.lower()
    blob = f"{host} {url}".lower()
    for needle, plat in _HOST_PLATFORM:
        if needle in blob:
            return plat, "suggested from job URL"
    if url:
        return PLATFORM_GENERIC, "no ATS host match"
    return PLATFORM_UNKNOWN, "no URL"


def pack_for_job(packs: list[dict[str, Any]], job_id: str) -> Optional[dict[str, Any]]:
    for pack in reversed(packs):
        if str(pack.get("job_id") or "") == job_id:
            return pack
    return None


def pack_review_state(pack: dict[str, Any] | None) -> dict[str, Any]:
    slots = [s for s in (pack or {}).get("slots") or [] if isinstance(s, dict)]
    required = [s for s in slots if s.get("required")]
    filled = [s for s in required if str(s.get("value_text") or "").strip()]
    open_n = len(required) - len(filled)
    near_n = sum(1 for s in slots if str(s.get("map_status") or "") == MAP_NEAR_PENDING)
    miss_n = sum(
        1
        for s in slots
        if str(s.get("map_status") or "") == MAP_MISS and not str(s.get("value_text") or "").strip()
    )
    return {
        "slot_count": len(slots),
        "required_total": len(required),
        "required_filled": len(filled),
        "open_required": open_n,
        "near_pending": near_n,
        "miss": miss_n,
        "can_write_clean": open_n == 0,
    }


def miss_primary_cta(sticky_count: int) -> str:
    return CTA_PICK if sticky_count > 0 else CTA_CREATE


def _preview(text: str, n: int = 80) -> str:
    t = " ".join((text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _capture_refs(journal: dict[str, Any], value_text: str) -> list[str]:
    """Attach CaptureItem ids as provenance when extract/snippet overlaps the bound value."""
    text = (value_text or "").strip()
    if len(text) < 8:
        return []
    needle = text.lower()[:80]
    refs: list[str] = []
    for item in journal.get("capture_items") or []:
        if not isinstance(item, dict):
            continue
        cid = str(item.get("id") or "")
        if not cid:
            continue
        blob = f"{item.get('text_extract') or ''} {item.get('snippet') or ''} {item.get('title') or ''}"
        if needle[:24] and needle[:24] in blob.lower():
            refs.append(f"capture:{cid}")
    return refs


def _journal_contact_fact(slot_key: str, journal: dict[str, Any]) -> dict[str, str] | None:
    if slot_key.endswith(".full_name"):
        name = str(journal.get("name") or "").strip()
        if name:
            return {"value": name, "ref": "fact:name", "note": "Draft from journal · name"}
    if slot_key.endswith(".email"):
        email = str(journal.get("email") or "").strip()
        if email:
            return {"value": email, "ref": "fact:email", "note": "Draft from journal · email"}
    if slot_key.endswith(".phone"):
        phone = str(journal.get("phone") or "").strip()
        if phone:
            return {"value": phone, "ref": "fact:phone", "note": "Draft from journal · phone"}
    return None


def _tailor_narrative(slot_def: dict[str, Any], package: dict[str, Any] | None) -> dict[str, str] | None:
    if not package:
        return None
    kind = str(slot_def.get("kind") or "")
    key = str(slot_def.get("slot_key") or "")
    if kind != "narrative" and "summary" not in key:
        return None
    summary = str(package.get("tailored_summary") or "").strip()
    if summary and ("summary" in key or kind == "narrative"):
        return {"value": summary, "ref": "tailor:summary", "note": "From tailor package"}
    resume = str(package.get("targeted_resume_md") or "").strip()
    if resume and "role_story" in key:
        return {"value": _preview(resume, 400), "ref": "tailor:resume", "note": "From tailor package"}
    return None


def _empty_slot(
    *,
    slot_key: str,
    prompt_text: str,
    required: bool,
    module_id: str,
) -> dict[str, Any]:
    return {
        "slot_key": slot_key,
        "prompt_text": prompt_text,
        "required": bool(required),
        "value_text": "",
        "source": SOURCE_EMPTY,
        "source_refs": [],
        "map_status": MAP_MISS,
        "map_candidates": [],
        "module_id": module_id,
        "map_note": "Store: MISS",
    }


def _fill_slot_from_map(
    slot: dict[str, Any],
    mapped: dict[str, Any],
    journal: dict[str, Any],
    *,
    slot_def: dict[str, Any] | None = None,
    package: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply Asks map_ask result. Near never copies value (Decision 0018)."""
    status = str(mapped.get("map_status") or MAP_MISS)
    candidates = list(mapped.get("map_candidates") or [])
    refs = list(mapped.get("mapped_fact_refs") or [])
    slot["map_candidates"] = candidates
    slot["map_note"] = str(mapped.get("map_note") or "")

    if status == MAP_REUSE and refs:
        value = str(mapped.get("draft_text") or "").strip()
        slot["map_status"] = MAP_REUSE
        slot["source"] = SOURCE_STICKY
        slot["source_refs"] = list(refs)
        slot["value_text"] = value
        for cref in _capture_refs(journal, value):
            if cref not in slot["source_refs"]:
                slot["source_refs"].append(cref)
        return slot

    if status == MAP_CONFLICT:
        slot["map_status"] = MAP_CONFLICT
        slot["source"] = SOURCE_EMPTY
        slot["source_refs"] = []
        slot["value_text"] = ""
        slot["map_note"] = str(mapped.get("map_note") or "REVIEW — two stickies match. Pick one.")
        return slot

    if status == MAP_MISS and candidates:
        slot["map_status"] = MAP_NEAR_PENDING
        slot["source"] = SOURCE_EMPTY
        slot["source_refs"] = []
        slot["value_text"] = ""
        slot["map_note"] = NEAR_PENDING_SLOT_COPY
        return slot

    if status == MAP_FACT and refs:
        value = str(mapped.get("draft_text") or "").strip()
        slot["map_status"] = MAP_FACT
        slot["source"] = SOURCE_FACT
        slot["source_refs"] = list(refs)
        slot["value_text"] = value
        return slot

    tailor = _tailor_narrative(slot_def or {}, package)
    if tailor:
        slot["map_status"] = MAP_FACT
        slot["source"] = SOURCE_TAILOR
        slot["source_refs"] = [tailor["ref"]]
        slot["value_text"] = tailor["value"]
        slot["map_note"] = tailor["note"]
        return slot

    contact = _journal_contact_fact(str(slot.get("slot_key") or ""), journal)
    if contact:
        slot["map_status"] = MAP_FACT
        slot["source"] = SOURCE_FACT
        slot["source_refs"] = [contact["ref"]]
        slot["value_text"] = contact["value"]
        slot["map_note"] = contact["note"]
        return slot

    slot["map_status"] = MAP_MISS
    slot["source"] = SOURCE_EMPTY
    slot["source_refs"] = []
    slot["value_text"] = ""
    slot["map_note"] = "Store: MISS"
    return slot


def _slot_from_def(
    slot_def: dict[str, Any],
    module_id: str,
    stickies: list[dict[str, Any]],
    journal: dict[str, Any],
    package: dict[str, Any] | None,
) -> dict[str, Any]:
    prompt = str(slot_def.get("prompt_text") or slot_def.get("slot_key") or "")
    slot = _empty_slot(
        slot_key=str(slot_def.get("slot_key") or prompt),
        prompt_text=prompt,
        required=bool(slot_def.get("required")),
        module_id=module_id,
    )
    synthetic = {
        "id": f"slot:{slot['slot_key']}",
        "prompt_text": prompt,
        "prompt_fingerprint": fingerprint(prompt),
        "status": "open",
        "draft_text": "",
        "mapped_fact_refs": [],
        "map_candidates": [],
    }
    mapped = map_ask(synthetic, stickies, journal)
    return _fill_slot_from_map(slot, mapped, journal, slot_def=slot_def, package=package)


def _slot_from_ask(
    ask: dict[str, Any],
    module_id: str,
    stickies: list[dict[str, Any]],
    journal: dict[str, Any],
    package: dict[str, Any] | None,
) -> dict[str, Any]:
    ask_id = str(ask.get("id") or new_id("ask"))
    prompt = str(ask.get("prompt_text") or "")
    required = str(ask.get("status") or "") != STATUS_DISMISSED
    slot = _empty_slot(
        slot_key=f"ats_generic_form.{ask_id}",
        prompt_text=prompt,
        required=required,
        module_id=module_id,
    )
    mapped = map_ask(dict(ask), stickies, journal)
    return _fill_slot_from_map(slot, mapped, journal, package=package)


def slots_for_module(
    mod: dict[str, Any],
    journal: dict[str, Any],
    job: dict[str, Any],
    package: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    mid = str(mod.get("id") or "")
    asks, stickies, _cats = load_lists(journal)
    if mid == "ats_generic_form":
        scoped = asks_for_job(asks, job_scope_id(job))
        out: list[dict[str, Any]] = []
        for ask in scoped:
            if str(ask.get("status") or "") == STATUS_DISMISSED:
                continue
            out.append(_slot_from_ask(ask, mid, stickies, journal, package))
        return out
    out = []
    for slot_def in mod.get("slot_defs") or []:
        if not isinstance(slot_def, dict):
            continue
        out.append(_slot_from_def(slot_def, mid, stickies, journal, package))
    return out


def _home_gate(db: ExperienceJournalDB) -> dict[str, Any] | None:
    from .capture import home_status

    path = getattr(db, "db_path", None)
    gate = home_status(path)
    if gate.get("ok"):
        return None
    return _fail(str(gate.get("detail") or FAIL_ASSEMBLE_COPY), str(gate.get("next") or FAIL_HOME_NEXT))


def assemble(
    db: ExperienceJournalDB,
    user_key: str,
    job: dict[str, Any] | None,
    *,
    platform: str | None = None,
    module_ids: list[str] | None = None,
    package: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build or replace the draft pack for this job from the store."""
    home = _home_gate(db)
    if home:
        return home
    if not job:
        return _fail(EMPTY_NO_JOB_COPY, "Open Jobs and Use this lead (or pass --job).")
    job_id = job_scope_id(job)
    if job_id == "unknown" and not (job.get("title") or job.get("url") or job.get("source_url")):
        return _fail(EMPTY_NO_JOB_COPY, "Open Jobs and Use this lead (or pass --job).")
    try:
        journal = db.get(user_key) or {}
        suggested, hint = suggest_platform(job)
        plat = (platform or suggested).strip().lower() or suggested
        if plat not in PLATFORMS:
            return _fail(
                f"Unknown platform {plat!r}.",
                f"Use one of: {', '.join(PLATFORMS)}.",
            )
        catalog = module_catalog(journal)
        mods = [m for m in (module_ids or default_module_ids(plat)) if m]
        if not mods:
            mods = default_module_ids(plat)
        unknown = [m for m in mods if m not in catalog]
        if unknown:
            return _fail(
                f"Unknown module(s): {', '.join(unknown)}.",
                "Pick a starter module or add one (schema grows; no atlas release).",
            )
        slots: list[dict[str, Any]] = []
        pinned: list[dict[str, Any]] = []
        for mid in mods:
            mod = catalog[mid]
            pinned.append({"id": mid, "version": int(mod.get("version") or 1)})
            slots.extend(slots_for_module(mod, journal, job, package))
        packs = load_packs(journal)
        existing = pack_for_job(packs, job_id)
        pack_id = str(existing.get("id") or "") if existing else new_id("pack")
        cap_ids = [
            r.split(":", 1)[1]
            for s in slots
            for r in (s.get("source_refs") or [])
            if str(r).startswith("capture:")
        ]
        pack = {
            "id": pack_id,
            "job_id": job_id,
            "platform": plat,
            "platform_suggested": suggested,
            "platform_hint": hint,
            "module_ids": mods,
            "module_versions": pinned,
            "status": STATUS_DRAFT,
            "slots": slots,
            "provenance": {
                "assembled_at": now_iso(),
                "capture_item_ids": cap_ids,
                "store_stickies": store_counts(journal).get("stickies", 0),
            },
            "consumable_paths": (existing or {}).get("consumable_paths") or {},
            "error": "",
            "next_hint": "",
            "continue_warn": False,
            "updated_at": now_iso(),
        }
        review = pack_review_state(pack)
        if existing:
            packs = [p for p in packs if str(p.get("id") or "") != pack_id]
        packs.append(pack)
        journal[PACKS_KEY] = packs
        _write(db, user_key, journal)
        empty_store = (
            store_counts(journal).get("stickies", 0) == 0
            and not str(journal.get("name") or "").strip()
            and not str(journal.get("email") or "").strip()
            and review["required_filled"] == 0
        )
        return {
            "ok": True,
            "pack": pack,
            "review": review,
            "suggested_platform": suggested,
            "platform_hint": hint,
            "empty_store": empty_store,
            "counts": store_counts(journal),
        }
    except Exception as exc:
        return _fail(f"{FAIL_ASSEMBLE_COPY} ({exc})", FAIL_ASSEMBLE_NEXT)


def set_platform(
    db: ExperienceJournalDB,
    user_key: str,
    pack_id: str,
    platform: str,
    *,
    confirm: bool = False,
    job: dict[str, Any] | None = None,
    package: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Operator confirms platform. Changing it may refresh default modules (slots reset)."""
    plat = (platform or "").strip().lower()
    if plat not in PLATFORMS:
        return _fail(f"Unknown platform {plat!r}.", f"Use one of: {', '.join(PLATFORMS)}.")
    try:
        journal = db.get(user_key) or {}
        packs = load_packs(journal)
        pack = _find(packs, pack_id)
        if pack is None:
            return _fail(f"Pack {pack_id} not found.", "Assemble a pack first.")
        if pack.get("platform") == plat:
            return {"ok": True, "pack": pack, "unchanged": True}
        new_defaults = default_module_ids(plat)
        would_reset = list(pack.get("module_ids") or []) != new_defaults and bool(pack.get("slots"))
        if would_reset and not confirm:
            return {
                "ok": False,
                "needs_confirm": True,
                "error": PLATFORM_RESET_COPY,
                "next": "Confirm platform change to refresh default modules.",
                "pack": pack,
                "next_modules": new_defaults,
            }
        job = job or {"id": pack.get("job_id"), "title": pack.get("job_id")}
        return assemble(
            db,
            user_key,
            job,
            platform=plat,
            module_ids=new_defaults,
            package=package,
        )
    except Exception as exc:
        return _fail(f"{FAIL_STORE_COPY} ({exc})", FAIL_STORE_NEXT)


def set_modules(
    db: ExperienceJournalDB,
    user_key: str,
    pack_id: str,
    module_ids: list[str],
    *,
    job: dict[str, Any] | None = None,
    package: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Add/remove modules and reassemble slots. ats_generic_form pulls this job's asks."""
    try:
        journal = db.get(user_key) or {}
        packs = load_packs(journal)
        pack = _find(packs, pack_id)
        if pack is None:
            return _fail(f"Pack {pack_id} not found.", "Assemble a pack first.")
        job = job or {"id": pack.get("job_id"), "title": pack.get("job_id")}
        return assemble(
            db,
            user_key,
            job,
            platform=str(pack.get("platform") or PLATFORM_UNKNOWN),
            module_ids=module_ids,
            package=package,
        )
    except Exception as exc:
        return _fail(f"{FAIL_STORE_COPY} ({exc})", FAIL_STORE_NEXT)


def add_module(
    db: ExperienceJournalDB,
    user_key: str,
    *,
    module_id: str,
    name: str,
    slot_defs: list[dict[str, Any]],
    platform_affinity: list[str] | None = None,
) -> dict[str, Any]:
    """Grow the atlas in-journal. No separate atlas release (DoD 7)."""
    mid = (module_id or "").strip()
    label = (name or "").strip()
    if not mid or not label:
        return _fail("Module id and name required.", "Pass a new module id (not a starter id).")
    if mid in STARTER_IDS:
        return _fail(f"Starter module {mid} is pinned.", "Choose a new id — schema grows alongside starters.")
    try:
        journal = db.get(user_key) or {}
        mods = load_custom_modules(journal)
        if any(str(m.get("id") or "") == mid for m in mods):
            return _fail(f"Module {mid} already exists.", "Use a new id or pick it in the module picker.")
        row = {
            "id": mid,
            "name": label,
            "version": 1,
            "platform_affinity": list(platform_affinity or [PLATFORM_GENERIC]),
            "slot_defs": [d for d in slot_defs if isinstance(d, dict)],
            "created_from": "operator",
            "created_at": now_iso(),
        }
        mods.append(row)
        journal[MODULES_KEY] = mods
        _write(db, user_key, journal)
        return {"ok": True, "module": row, "catalog_ids": list(module_catalog(journal).keys())}
    except Exception as exc:
        return _fail(f"{FAIL_STORE_COPY} ({exc})", FAIL_STORE_NEXT)


def pick_slot(
    db: ExperienceJournalDB,
    user_key: str,
    pack_id: str,
    slot_key: str,
    sticky_id: str,
) -> dict[str, Any]:
    """Bind a sticky onto a pack slot. Near never auto-fills — Pick is the path."""
    try:
        journal = db.get(user_key) or {}
        packs = load_packs(journal)
        pack = _find(packs, pack_id)
        if pack is None:
            return _fail(f"Pack {pack_id} not found.", "Assemble a pack first.")
        _asks, stickies, _cats = load_lists(journal)
        sty = _find(stickies, sticky_id)
        if sty is None:
            return _fail("Sticky id missing.", "Pick another sticky or Create once.")
        slot = None
        for row in pack.get("slots") or []:
            if str(row.get("slot_key") or "") == slot_key:
                slot = row
                break
        if slot is None:
            return _fail(f"Slot {slot_key} not found.", "Re-assemble or pick a listed slot.")
        value = str(sty.get("answer_text") or "")
        slot["value_text"] = value
        slot["source"] = SOURCE_STICKY
        slot["source_refs"] = [f"sticky:{sty.get('id')}"]
        for cref in _capture_refs(journal, value):
            if cref not in slot["source_refs"]:
                slot["source_refs"].append(cref)
        slot["map_status"] = MAP_REUSE
        slot["map_note"] = f"From store · Sticky · {_preview(value, 60)}"
        pack["status"] = STATUS_DRAFT
        pack["updated_at"] = now_iso()
        journal[PACKS_KEY] = packs
        _write(db, user_key, journal)
        return {"ok": True, "pack": pack, "slot": slot, "sticky": sty, "review": pack_review_state(pack)}
    except Exception as exc:
        return _fail(f"{FAIL_STORE_COPY} ({exc})", FAIL_STORE_NEXT)


def set_slot_value(
    db: ExperienceJournalDB,
    user_key: str,
    pack_id: str,
    slot_key: str,
    value_text: str,
) -> dict[str, Any]:
    """Operator edit of a slot value (source=operator)."""
    try:
        journal = db.get(user_key) or {}
        packs = load_packs(journal)
        pack = _find(packs, pack_id)
        if pack is None:
            return _fail(f"Pack {pack_id} not found.", "Assemble a pack first.")
        slot = None
        for row in pack.get("slots") or []:
            if str(row.get("slot_key") or "") == slot_key:
                slot = row
                break
        if slot is None:
            return _fail(f"Slot {slot_key} not found.", "Re-assemble.")
        slot["value_text"] = value_text
        slot["source"] = SOURCE_OPERATOR
        slot["map_status"] = MAP_REUSE if (value_text or "").strip() else MAP_MISS
        slot["map_note"] = "Operator edit"
        pack["status"] = STATUS_DRAFT
        pack["updated_at"] = now_iso()
        journal[PACKS_KEY] = packs
        _write(db, user_key, journal)
        return {"ok": True, "pack": pack, "slot": slot, "review": pack_review_state(pack)}
    except Exception as exc:
        return _fail(f"{FAIL_STORE_COPY} ({exc})", FAIL_STORE_NEXT)


def mark_reviewed(
    db: ExperienceJournalDB,
    user_key: str,
    pack_id: str,
    *,
    continue_warn: bool = False,
) -> dict[str, Any]:
    try:
        journal = db.get(user_key) or {}
        packs = load_packs(journal)
        pack = _find(packs, pack_id)
        if pack is None:
            return _fail(f"Pack {pack_id} not found.", "Assemble a pack first.")
        review = pack_review_state(pack)
        if review["open_required"] and not continue_warn:
            return _fail(
                f"{FAIL_OPEN_REQUIRED_COPY} {review['open_required']}/{review['required_total']} required unfilled.",
                FAIL_OPEN_REQUIRED_NEXT,
                pack=pack,
                review=review,
            )
        pack["status"] = STATUS_REVIEWED
        pack["continue_warn"] = bool(continue_warn and review["open_required"])
        pack["updated_at"] = now_iso()
        journal[PACKS_KEY] = packs
        _write(db, user_key, journal)
        return {"ok": True, "pack": pack, "review": review}
    except Exception as exc:
        return _fail(f"{FAIL_STORE_COPY} ({exc})", FAIL_STORE_NEXT)


def list_packs(
    db: ExperienceJournalDB,
    user_key: str,
    *,
    job_id: str | None = None,
) -> dict[str, Any]:
    journal = db.get(user_key) or {}
    packs = load_packs(journal)
    if job_id:
        packs = [p for p in packs if str(p.get("job_id") or "") == job_id]
    return {
        "ok": True,
        "packs": packs,
        "modules": list(module_catalog(journal).values()),
        "counts": {"packs": len(packs), **store_counts(journal)},
    }


def show_pack(
    db: ExperienceJournalDB,
    user_key: str,
    pack_id: str | None = None,
    *,
    job_id: str | None = None,
) -> dict[str, Any]:
    journal = db.get(user_key) or {}
    packs = load_packs(journal)
    pack = _find(packs, pack_id) if pack_id else None
    if pack is None and job_id:
        pack = pack_for_job(packs, job_id)
    if pack is None and packs:
        pack = packs[-1]
    if pack is None:
        return _fail("No pack yet.", "Assemble from store for this job.")
    return {"ok": True, "pack": pack, "review": pack_review_state(pack)}


def render_pack_md(pack: dict[str, Any]) -> str:
    job_id = pack.get("job_id") or ""
    platform = pack.get("platform") or ""
    status = pack.get("status") or ""
    mods = ", ".join(str(m) for m in (pack.get("module_ids") or []))
    lines = [
        f"# Fill pack — {job_id} · {platform}",
        "",
        f"Status: {status}",
        f"Modules: {mods}",
        "",
        HITL_NEVER_SUBMIT,
        "",
        "## Slots",
        "",
    ]
    for slot in pack.get("slots") or []:
        if not isinstance(slot, dict):
            continue
        req = "required" if slot.get("required") else "optional"
        src = slot.get("source") or SOURCE_EMPTY
        refs = ", ".join(str(r) for r in (slot.get("source_refs") or []) if r)
        lines.append(f"### {slot.get('prompt_text') or slot.get('slot_key')}")
        lines.append(f"- key: `{slot.get('slot_key')}` ({req})")
        lines.append(f"- source: {src}" + (f" · {refs}" if refs else ""))
        lines.append(f"- map: {slot.get('map_status') or ''}")
        value = str(slot.get("value_text") or "").strip()
        lines.append(f"- answer: {value if value else '_(empty)_'}")
        lines.append("")
    lines.append(SACRED_UNTOUCHED)
    lines.append("")
    return "\n".join(lines)


def pack_consumable(pack: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": pack.get("id"),
        "job_id": pack.get("job_id"),
        "platform": pack.get("platform"),
        "module_ids": list(pack.get("module_ids") or []),
        "module_versions": list(pack.get("module_versions") or []),
        "status": pack.get("status"),
        "slots": list(pack.get("slots") or []),
        "provenance": dict(pack.get("provenance") or {}),
        "continue_warn": bool(pack.get("continue_warn")),
        "hitl": HITL_NEVER_SUBMIT,
        "never_submit": True,
    }


def _package_for_write(
    journal: dict[str, Any],
    job: dict[str, Any] | None,
    package: dict[str, Any] | None,
) -> dict[str, Any]:
    if package and (
        (package.get("targeted_resume_md") or "").strip()
        or package.get("tracker_addition")
        or (package.get("career_ops_report_seed") or "").strip()
    ):
        return package
    from .intelligence import offline_resume_from_experiences

    job = job or {}
    title = str(job.get("title") or "")
    company = ""
    if job.get("company"):
        company = str(job.get("company"))
    elif isinstance(job.get("hiringOrganization"), dict):
        company = str(job["hiringOrganization"].get("name") or "")
    return {
        "targeted_resume_md": offline_resume_from_experiences(journal, job),
        "career_ops_report_seed": "# Fill pack write — existing handoff seed.\n",
        "tracker_addition": {
            "company": company,
            "role": title,
            "status": "Evaluated",
            "notes": "fill pack write — never submitted",
        },
        "job_id": job_scope_id(job) if job else "",
    }


def write_pack(
    db: ExperienceJournalDB,
    user_key: str,
    dest_dir: str | Path,
    *,
    pack_id: str | None = None,
    job: dict[str, Any] | None = None,
    package: dict[str, Any] | None = None,
    career_ops_path: str | Path | None = None,
    continue_warn: bool = False,
    format_tsv=None,
) -> dict[str, Any]:
    """Emit fill_pack.json (+ md) alongside tracker TSV / report_seed / tailored_resume.

    Reviewed gate: open required slots need explicit continue_warn. Never submit.
    """
    home = _home_gate(db)
    if home:
        return home
    dest = Path(dest_dir)
    try:
        journal = db.get(user_key) or {}
        packs = load_packs(journal)
        pack = _find(packs, pack_id) if pack_id else None
        if pack is None and job:
            pack = pack_for_job(packs, job_scope_id(job))
        if pack is None and packs:
            pack = packs[-1]
        if pack is None:
            return _fail("No pack yet.", "Assemble from store, then write.")
        review = pack_review_state(pack)
        if review["open_required"] and not continue_warn:
            pack["status"] = STATUS_DRAFT
            pack["error"] = FAIL_OPEN_REQUIRED_COPY
            pack["next_hint"] = FAIL_OPEN_REQUIRED_NEXT
            journal[PACKS_KEY] = packs
            _write(db, user_key, journal)
            return _fail(
                f"{FAIL_OPEN_REQUIRED_COPY} {review['open_required']}/{review['required_total']} required unfilled.",
                FAIL_OPEN_REQUIRED_NEXT,
                pack=pack,
                review=review,
            )
        if review["open_required"] and continue_warn:
            pack["continue_warn"] = True
        pack["status"] = STATUS_REVIEWED
        pkg = _package_for_write(journal, job, package)
        from .ui.loop import write_consumables

        payload = pack_consumable(pack)
        written = write_consumables(
            pkg,
            dest,
            career_ops_path=career_ops_path,
            format_tsv=format_tsv,
            fill_pack=payload,
        )
        pack["status"] = STATUS_WRITTEN
        pack["consumable_paths"] = written
        pack["error"] = ""
        pack["next_hint"] = ""
        pack["updated_at"] = now_iso()
        journal[PACKS_KEY] = packs
        _write(db, user_key, journal)
        return {
            "ok": True,
            "pack": pack,
            "written": written,
            "review": review,
            "hitl": HITL_NEVER_SUBMIT,
        }
    except PermissionError as exc:
        try:
            journal = db.get(user_key) or {}
            packs = load_packs(journal)
            pack = _find(packs, pack_id) if pack_id else pack_for_job(packs, job_scope_id(job) if job else "")
            if pack:
                pack["status"] = STATUS_FAILED
                pack["error"] = str(exc)
                pack["next_hint"] = FAIL_WRITE_NEXT
                journal[PACKS_KEY] = packs
                _write(db, user_key, journal)
        except Exception:
            pass
        return _fail(f"{FAIL_WRITE_COPY} {exc}", FAIL_WRITE_NEXT)
    except Exception as exc:
        return _fail(f"{FAIL_WRITE_COPY} ({exc})", FAIL_WRITE_NEXT)


def format_pack_line(pack: dict[str, Any]) -> str:
    review = pack_review_state(pack)
    return (
        f"{pack.get('id')}  {pack.get('status')}  {pack.get('platform')}  "
        f"job={pack.get('job_id')}  "
        f"required {review['required_filled']}/{review['required_total']}"
    )


def format_slot_line(slot: dict[str, Any]) -> str:
    mark = "✓" if str(slot.get("value_text") or "").strip() else "○"
    src = slot.get("source") or SOURCE_EMPTY
    return (
        f"  {mark}  {slot.get('slot_key')}  {slot.get('map_status')}  "
        f"source={src}  {_preview(str(slot.get('value_text') or ''), 40)}"
    )
