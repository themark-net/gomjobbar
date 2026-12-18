"""Unified capture inbox/store (Phase G / Decision 0019; Phase I / Decision 0021).

Voice, photo, PDF, file, and email land as CaptureItems on the journal JSON
blob (Decision 0002) — one inbox, not Import vs Catchbox silos. Phone is a
land modality into this same store (no parallel mobile journal). Process runs
the capture→store compute tier (operate-or-FAIL). Apply/consume writes
experiences and/or job_leads with a confirm gate (HITL, Decision 0006).

Sacred career-ops remains read-only (Decision 0005). Never auto-submit.
"""

from __future__ import annotations

import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .db import ExperienceJournalDB
from .job_control import JobControl, LLMBudgetExceeded, LLMTimeoutError

CAPTURE_KEY = "capture_items"

KIND_VOICE = "voice"
KIND_PHOTO = "photo"
KIND_PDF = "pdf"
KIND_FILE = "file"
KIND_EMAIL = "email"
KINDS = (KIND_VOICE, KIND_PHOTO, KIND_PDF, KIND_FILE, KIND_EMAIL)

STATUS_LANDED = "landed"
STATUS_PROCESSING = "processing"
STATUS_STORED = "stored"
STATUS_NEEDS_JUDGMENT = "needs_judgment"
STATUS_CONSUMED = "consumed"
STATUS_FAILED = "failed"

TIER_FULL = "full"
TIER_OFFLINE_STUB = "offline_stub"
TIER_BLOCKED = "blocked"

PHOTO_EXT = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".gif", ".bmp"}
VOICE_EXT = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac", ".webm"}
PDF_EXT = {".pdf"}

KINDS_NEEDING_TOOLS = {KIND_VOICE, KIND_PHOTO}

SOURCE_UPLOAD = "upload"
SOURCE_CLI = "cli"
SOURCE_IMAP = "imap"
SOURCE_MOBILE_PWA = "mobile_pwa"
SOURCE_MOBILE_COMPANION = "mobile_companion"
SOURCE_MOBILE_FIXTURE = "mobile_fixture"
MOBILE_SOURCES = (SOURCE_MOBILE_PWA, SOURCE_MOBILE_COMPANION, SOURCE_MOBILE_FIXTURE)

FAIL_HOME_COPY = "FAIL user-space home — cannot open journal/store at {path}."
FAIL_HOME_NEXT = (
    "fix JOURNAL_DB_PATH or permissions, then Retest on Setup. Prior drafts elsewhere are unchanged."
)
FAIL_STORE_COPY = "FAIL store write — could not save capture to unified inbox."
FAIL_STORE_NEXT = "retry; check disk space and journal path; item not marked stored/consumed."
FAIL_COMPUTE_COPY = (
    "FAIL compute tier — capture→store blocked (smoke mode / budget / timeout / missing STT|OCR)."
)
FAIL_COMPUTE_NEXT = (
    "Setup → Retest; unset GOMJOBBAR_SMOKE / raise LLM_MAX_CALLS or LLM_TIMEOUT_SEC; retry Process."
)
FAIL_LAND_COPY = "FAIL — could not land capture."
FAIL_LAND_NEXT = "check path / format / size / IMAP. Prior store unchanged."
FAIL_CONFIRM_COPY = "FAIL — Apply requires confirm. Next: pass --confirm / check the review box."
OFFLINE_STUB_CAPTION = (
    "REVIEW — offline / compute-limited extract — not full LM quality. Text layer used."
)
EMPTY_INBOX_COPY = (
    "Nothing in your inbox yet. Drop a voice note, photo, PDF, or file — Poll email — or land from your phone."
)
NEEDS_JUDGMENT_COPY = "REVIEW — extraction thin / ambiguous. Edit extract or retry."
LOADING_LAND = "Landing in inbox…"
LOADING_POLL = "Polling inbox…"
LOADING_PROCESS = "Processing capture (compute tier)…"
LOADING_APPLY = "Applying to journal…"
LAND_PASS_CAPTION = "Landed in inbox. Continue in Jobbar lab: Process → Apply → Jobs."
QUEUED_COPY = "Queued locally — not landed until host confirms."
REVIEW_DEDUPE_COPY = (
    "REVIEW — same dedupe_key already landed. Showing existing id. Not a second insert."
)
FAIL_AUTH_COPY = "FAIL auth — cannot land to Jobbar store."
FAIL_AUTH_NEXT = "re-pair token / open companion on lab host."
FAIL_LAND_UNREACHABLE = "FAIL land — host unreachable."
FAIL_LAND_UNREACHABLE_NEXT = (
    "check VPN/LAN/companion; retry. Item not marked landed."
)

JOB_URL_HINTS = (
    "indeed.com",
    "linkedin.com/jobs",
    "greenhouse.io",
    "lever.co",
    "workday",
    "careers.",
    "jobs.",
    "jobvite",
    "myworkday",
    "breezy.hr",
    "ashbyhq.com",
    "teamtailor.com",
    "recruitee.com",
    "applytojob.com",
    "ziprecruiter.com",
    "glassdoor.com",
    "monster.com",
)

_THIN_EXTRACT = 20


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return f"cap_{uuid.uuid4().hex[:10]}"


def _fail(message: str, next_hint: str, **extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"ok": False, "error": message, "next": next_hint}
    out.update(extra)
    return out


def home_status(db_path: str | None) -> dict[str, Any]:
    """User-space home gate: missing/unwritable journal parent → FAIL + next."""
    if not db_path or db_path == ":memory:":
        return {
            "ok": True,
            "status": "READY",
            "detail": "in-memory journal",
            "next": "",
            "path": db_path or ":memory:",
        }
    path = Path(db_path)
    parent = path.parent if str(path.parent) not in ("", ".") else Path(".")
    try:
        resolved = parent.resolve()
    except OSError:
        return {
            "ok": False,
            "status": "FAIL",
            "detail": f"cannot open journal at {path}",
            "next": FAIL_HOME_NEXT,
            "path": str(path),
        }
    if not resolved.exists():
        return {
            "ok": False,
            "status": "FAIL",
            "detail": f"cannot open journal at {path}",
            "next": FAIL_HOME_NEXT,
            "path": str(path),
        }
    if not os.access(resolved, os.W_OK):
        return {
            "ok": False,
            "status": "FAIL",
            "detail": f"cannot open journal at {path} (not writable)",
            "next": FAIL_HOME_NEXT,
            "path": str(path),
        }
    return {
        "ok": True,
        "status": "READY",
        "detail": str(path),
        "next": "",
        "path": str(path),
    }


def normalize_source(source: str | None, default: str = SOURCE_UPLOAD) -> str:
    raw = (source or "").strip().replace("-", "_")
    return raw or default


def is_mobile_source(source: str | None) -> bool:
    src = normalize_source(source, default="")
    return src.startswith("mobile") or src in MOBILE_SOURCES


def provenance_label(item: dict[str, Any] | None) -> str:
    prov = (item or {}).get("provenance") or {}
    src = normalize_source(str(prov.get("source") or ""), default="")
    if is_mobile_source(src):
        return "mobile"
    if src in (SOURCE_IMAP, "email_fixture"):
        return "email"
    return src


def find_by_dedupe_key(journal: dict[str, Any] | None, key: str) -> dict[str, Any] | None:
    needle = (key or "").strip()
    if not needle:
        return None
    for item in load_items(journal):
        prov = item.get("provenance") or {}
        if str(prov.get("dedupe_key") or "").strip() == needle:
            return item
    return None


def kind_from_filename(name: str | None, *, declared: str | None = None) -> str:
    if declared and declared in KINDS:
        return declared
    ext = Path(name or "").suffix.lower()
    if ext in PDF_EXT:
        return KIND_PDF
    if ext in PHOTO_EXT:
        return KIND_PHOTO
    if ext in VOICE_EXT:
        return KIND_VOICE
    return KIND_FILE


def load_items(journal: dict[str, Any] | None) -> list[dict[str, Any]]:
    raw = (journal or {}).get(CAPTURE_KEY) or []
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict) and item.get("id")]


def get_item(journal: dict[str, Any] | None, item_id: str) -> dict[str, Any] | None:
    for item in load_items(journal):
        if item.get("id") == item_id:
            return item
    return None


def inbox_counts(journal: dict[str, Any] | None) -> dict[str, int]:
    items = load_items(journal)
    counts = {
        "total": len(items),
        "landed": 0,
        "stored": 0,
        "needs_judgment": 0,
        "consumed": 0,
        "failed": 0,
        "processing": 0,
    }
    for item in items:
        status = str(item.get("status") or "")
        if status in counts:
            counts[status] += 1
    return counts


def _blob_root(db: ExperienceJournalDB) -> Path:
    if getattr(db, "db_path", None) in (None, ":memory:"):
        return Path(os.getenv("TMPDIR") or "/tmp") / "gomjobbar-capture-blobs"
    return Path(db.db_path).expanduser().resolve().parent / "capture_blobs"


def _write_blob(db: ExperienceJournalDB, user_key: str, item_id: str, filename: str, data: bytes) -> str:
    root = _blob_root(db) / user_key
    root.mkdir(parents=True, exist_ok=True)
    ext = Path(filename or "").suffix or ".bin"
    dest = root / f"{item_id}{ext}"
    dest.write_bytes(data)
    return str(dest)


def _persist(db: ExperienceJournalDB, user_key: str, journal: dict[str, Any]) -> dict[str, Any]:
    try:
        db.insert_or_update(user_key, journal)
    except Exception as exc:
        return _fail(f"{FAIL_STORE_COPY} ({exc})", FAIL_STORE_NEXT)
    return {"ok": True, "journal": journal}


def _upsert_item(journal: dict[str, Any], item: dict[str, Any]) -> None:
    items = journal.setdefault(CAPTURE_KEY, [])
    if not isinstance(items, list):
        items = []
        journal[CAPTURE_KEY] = items
    item_id = item.get("id")
    for i, existing in enumerate(items):
        if isinstance(existing, dict) and existing.get("id") == item_id:
            items[i] = item
            return
    items.append(item)


def compute_blocked(
    kind: str,
    job_control: JobControl | None = None,
    *,
    require_full: bool = False,
) -> tuple[bool, str]:
    """Smoke / budget / timeout / missing tool → FAIL compute; item stays landed."""
    jc = job_control
    needs_tool = kind in KINDS_NEEDING_TOOLS or require_full
    if jc is not None and jc.smoke_mode and needs_tool:
        return True, "smoke mode"
    if jc is not None and needs_tool and jc.remaining_calls() <= 0:
        return True, "budget"
    if kind == KIND_VOICE:
        return True, "missing STT"
    if kind == KIND_PHOTO:
        return True, "missing OCR"
    return False, ""


def land(
    db: ExperienceJournalDB,
    user_key: str,
    *,
    kind: str | None = None,
    title: str = "",
    filename: str | None = None,
    source_path: str | Path | None = None,
    raw_bytes: bytes | None = None,
    provenance: dict[str, Any] | None = None,
    catch: dict[str, Any] | None = None,
    text: str | None = None,
    dedupe_key: str | None = None,
) -> dict[str, Any]:
    """Insert a CaptureItem with status=landed. Durable write or FAIL store/home.

    Same-key retry (provenance.dedupe_key) returns the existing row — no silent
    double-insert (Phase I / Decision 0021).
    """
    gate = home_status(getattr(db, "db_path", None))
    if not gate.get("ok"):
        path = gate.get("path") or getattr(db, "db_path", "")
        return _fail(
            FAIL_HOME_COPY.format(path=path),
            gate.get("next") or FAIL_HOME_NEXT,
            landed=False,
        )

    resolved_kind = kind_from_filename(filename or (str(source_path) if source_path else ""), declared=kind)
    if catch is not None:
        resolved_kind = KIND_EMAIL

    data = raw_bytes
    src = Path(source_path) if source_path else None
    if data is None and src is not None:
        if not src.exists():
            return _fail(f"{FAIL_LAND_COPY} File not found: {src}", FAIL_LAND_NEXT, landed=False)
        data = src.read_bytes()
        filename = filename or src.name

    item_id = _new_id()
    now = _now()
    display = title or (filename or "") or (str((catch or {}).get("subject") or "").strip()) or item_id
    snippet = ""
    blob_ref = ""
    prov = dict(provenance or {})
    if prov.get("source"):
        prov["source"] = normalize_source(str(prov.get("source")), default=SOURCE_UPLOAD)
    else:
        prov["source"] = SOURCE_UPLOAD
    if dedupe_key:
        prov["dedupe_key"] = str(dedupe_key).strip()
    prov["landed_at"] = now
    if filename:
        prov["filename"] = filename
    if src is not None:
        prov["source_path"] = str(src)

    if catch is not None:
        display = display or str(catch.get("subject") or "(no subject)")
        body = str(catch.get("body") or "")
        snippet = (str(catch.get("subject") or "") + " " + body).strip()[:180]
        prov["source"] = prov.get("source") or SOURCE_IMAP
        if catch.get("message_id"):
            prov["message_id"] = catch["message_id"]
            prov.setdefault("dedupe_key", f"mid:{catch['message_id']}")
        prov["catch_ts"] = catch.get("ts") or catch.get("fetched_at")
        if text is None:
            text = f"{catch.get('subject') or ''}\n{body}".strip()

    if text:
        snippet = snippet or text.strip()[:180]
    elif data:
        snippet = snippet or f"{len(data)} bytes"

    journal = db.get(user_key) or {}
    existing_key = str(prov.get("dedupe_key") or "").strip()
    if existing_key:
        existing = find_by_dedupe_key(journal, existing_key)
        if existing:
            return {
                "ok": True,
                "item": existing,
                "landed": True,
                "duplicate": True,
                "review": True,
                "caption": REVIEW_DEDUPE_COPY,
            }

    if data is not None and resolved_kind != KIND_EMAIL:
        try:
            blob_ref = _write_blob(db, user_key, item_id, filename or "blob.bin", data)
            prov["blob_bytes"] = len(data)
        except Exception as exc:
            return _fail(f"{FAIL_STORE_COPY} ({exc})", FAIL_STORE_NEXT, landed=False)

    item = {
        "id": item_id,
        "kind": resolved_kind,
        "status": STATUS_LANDED,
        "title": display[:200],
        "snippet": snippet,
        "blob_ref": blob_ref,
        "text_extract": "",
        "provenance": prov,
        "compute_tier": "",
        "links": {},
        "error": "",
        "next_hint": "",
        "created_at": now,
        "updated_at": now,
    }
    if text and resolved_kind == KIND_EMAIL:
        # Keep raw text on provenance for Process; do not mark stored on land.
        item["provenance"]["raw_text"] = text[:20000]

    _upsert_item(journal, item)
    written = _persist(db, user_key, journal)
    if not written.get("ok"):
        return {**written, "landed": False, "item": item}
    caption = LAND_PASS_CAPTION if is_mobile_source(str(prov.get("source") or "")) else ""
    return {"ok": True, "item": item, "landed": True, "caption": caption or LAND_PASS_CAPTION}


def list_items(db: ExperienceJournalDB, user_key: str) -> dict[str, Any]:
    journal = db.get(user_key) or {}
    items = load_items(journal)
    return {"ok": True, "items": items, "counts": inbox_counts(journal)}


def bridge_raw_catches(
    db: ExperienceJournalDB,
    user_key: str,
    catches: Iterable[dict[str, Any]],
) -> dict[str, Any]:
    """Land email CaptureItems for newly ingested raw_catches (Phase D bridge)."""
    journal = db.get(user_key) or {}
    existing = load_items(journal)
    seen_mids = {
        str((item.get("provenance") or {}).get("message_id") or "")
        for item in existing
        if item.get("kind") == KIND_EMAIL
    }
    landed: list[dict[str, Any]] = []
    errors: list[str] = []
    for catch in catches:
        if not isinstance(catch, dict):
            continue
        mid = str(catch.get("message_id") or "")
        if mid and mid in seen_mids:
            continue
        res = land(
            db,
            user_key,
            kind=KIND_EMAIL,
            catch=catch,
            provenance={"source": "imap"},
        )
        if res.get("ok"):
            landed.append(res["item"])
            if mid:
                seen_mids.add(mid)
        else:
            errors.append(str(res.get("error") or "land failed"))
    return {"ok": not errors, "landed": landed, "errors": errors}


def _extract_pdf_text(path: Path) -> tuple[str, dict[str, Any], str]:
    """Return (text, parsed_journal_fragment, error)."""
    try:
        from .importers import load_journal_from

        parsed = load_journal_from(path, format_hint="pdf")
        text = str(parsed.get("raw_text") or "")
        return text, parsed, ""
    except Exception as exc:
        return "", {}, str(exc)


def _extract_file_text(path: Path) -> tuple[str, dict[str, Any], str]:
    try:
        from .importers import load_journal_from

        parsed = load_journal_from(path, format_hint="auto")
        text = str(parsed.get("raw_text") or path.read_text(encoding="utf-8", errors="replace"))
        return text, parsed, ""
    except Exception as exc:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
            return text, {"raw_text": text}, ""
        except Exception:
            return "", {}, str(exc)


def process(
    db: ExperienceJournalDB,
    user_key: str,
    item_id: str,
    *,
    job_control: JobControl | None = None,
    require_full: bool = False,
    edited_extract: str | None = None,
) -> dict[str, Any]:
    """Compute tier: success → stored (or needs_judgment); blocked → stay landed."""
    journal = db.get(user_key) or {}
    item = get_item(journal, item_id)
    if not item:
        return _fail(f"FAIL — capture {item_id} not found.", "gomjobbar capture list USER")

    kind = str(item.get("kind") or KIND_FILE)
    blocked, reason = compute_blocked(kind, job_control, require_full=require_full)
    if blocked:
        item["compute_tier"] = TIER_BLOCKED
        item["status"] = STATUS_LANDED
        item["error"] = f"{FAIL_COMPUTE_COPY} ({reason})"
        item["next_hint"] = FAIL_COMPUTE_NEXT
        item["updated_at"] = _now()
        _upsert_item(journal, item)
        written = _persist(db, user_key, journal)
        if not written.get("ok"):
            return {**written, "item": item, "status": STATUS_LANDED}
        return _fail(item["error"], FAIL_COMPUTE_NEXT, item=item, status=STATUS_LANDED)

    if edited_extract is not None:
        text = edited_extract
        parsed: dict[str, Any] = {"raw_text": text}
        tier = TIER_OFFLINE_STUB
    else:
        text = ""
        parsed = {}
        tier = TIER_OFFLINE_STUB
        blob = str(item.get("blob_ref") or "")
        path = Path(blob) if blob else None
        try:
            if kind == KIND_EMAIL:
                text = str((item.get("provenance") or {}).get("raw_text") or "")
                if not text:
                    mid = str((item.get("provenance") or {}).get("message_id") or "")
                    for catch in journal.get("raw_catches") or []:
                        if isinstance(catch, dict) and str(catch.get("message_id") or "") == mid:
                            text = f"{catch.get('subject') or ''}\n{catch.get('body') or ''}".strip()
                            break
                parsed = {"raw_text": text}
            elif kind == KIND_PDF:
                if path is None or not path.exists():
                    raise RuntimeError("missing PDF blob")
                text, parsed, err = _extract_pdf_text(path)
                if err and not text:
                    raise RuntimeError(err)
            elif kind == KIND_FILE:
                if path is None or not path.exists():
                    raise RuntimeError("missing file blob")
                text, parsed, err = _extract_file_text(path)
                if err and not text:
                    raise RuntimeError(err)
            else:
                raise RuntimeError(f"no local extract path for kind={kind}")
        except (LLMTimeoutError, LLMBudgetExceeded) as exc:
            item["compute_tier"] = TIER_BLOCKED
            item["status"] = STATUS_LANDED
            item["error"] = f"{FAIL_COMPUTE_COPY} ({exc})"
            item["next_hint"] = FAIL_COMPUTE_NEXT
            item["updated_at"] = _now()
            _upsert_item(journal, item)
            written = _persist(db, user_key, journal)
            if not written.get("ok"):
                return {**written, "item": item, "status": STATUS_LANDED}
            return _fail(item["error"], FAIL_COMPUTE_NEXT, item=item, status=STATUS_LANDED)
        except Exception as exc:
            item["compute_tier"] = TIER_BLOCKED
            item["status"] = STATUS_LANDED
            item["error"] = f"{FAIL_COMPUTE_COPY} ({exc})"
            item["next_hint"] = FAIL_COMPUTE_NEXT
            item["updated_at"] = _now()
            _upsert_item(journal, item)
            written = _persist(db, user_key, journal)
            if not written.get("ok"):
                return {**written, "item": item, "status": STATUS_LANDED}
            return _fail(item["error"], FAIL_COMPUTE_NEXT, item=item, status=STATUS_LANDED)

    text = (text or "").strip()
    item["text_extract"] = text
    item["compute_tier"] = tier
    item["error"] = ""
    item["next_hint"] = OFFLINE_STUB_CAPTION if tier == TIER_OFFLINE_STUB else ""
    item["updated_at"] = _now()
    if parsed:
        item["provenance"] = {**(item.get("provenance") or {}), "parsed_keys": sorted(parsed.keys())}
        if parsed.get("experiences"):
            item["provenance"]["parsed_experiences"] = parsed.get("experiences")
        if parsed.get("skills"):
            item["provenance"]["parsed_skills"] = parsed.get("skills")
    if len(text) < _THIN_EXTRACT:
        item["status"] = STATUS_NEEDS_JUDGMENT
        item["error"] = NEEDS_JUDGMENT_COPY
        item["next_hint"] = "Edit extract or retry Process."
    else:
        item["status"] = STATUS_STORED

    _upsert_item(journal, item)
    written = _persist(db, user_key, journal)
    if not written.get("ok"):
        # Persistence miss → do not claim stored.
        item["status"] = STATUS_LANDED
        return {**written, "item": item, "status": STATUS_LANDED}
    return {
        "ok": True,
        "item": item,
        "status": item["status"],
        "compute_tier": tier,
        "offline_stub": tier == TIER_OFFLINE_STUB,
    }


def save_extract(
    db: ExperienceJournalDB,
    user_key: str,
    item_id: str,
    text: str,
) -> dict[str, Any]:
    """HITL edit of a thin extract → stored (still not consumed)."""
    return process(db, user_key, item_id, edited_extract=text)


_INBOX_SKIP = (
    "linkedin.com/in/",
    "linkedin.com/comm/feed",
    "linkedin.com/comm/messaging",
    "linkedin.com/comm/mynetwork",
    "linkedin.com/comm/notifications",
    "proton.me/",
    "unsubscribe",
)
_URL_RE = re.compile(r"https?://[^\s\"'<>)]+")


def is_openable_job_url(url: str) -> bool:
    """Job page worth opening. Skips feed, profile, and mail-client chrome."""
    low = (url or "").strip().lower()
    if not low.startswith("http"):
        return False
    if any(part in low for part in _INBOX_SKIP):
        return False
    if "linkedin.com/comm/jobs" in low or "indeed.com" in low:
        return True
    return any(hint in low for hint in JOB_URL_HINTS)


def inbox_snapshot(journal: dict[str, Any] | None, *, limit: int = 12) -> dict[str, Any]:
    """Notes plus job links already on the journal. No fetch. No kind labels."""
    journal = journal or {}
    cap = max(0, limit)
    items = [row for row in (journal.get("capture_items") or []) if isinstance(row, dict)]
    items.sort(key=lambda row: str(row.get("updated_at") or row.get("created_at") or ""), reverse=True)
    notes = [
        {
            "id": item.get("id"),
            "title": item.get("title") or "Landed file",
            "snippet": str(item.get("snippet") or "")[:180],
        }
        for item in items[:cap]
    ]
    jobs: list[dict[str, str]] = []
    seen: set[str] = set()
    from .applications import hidden_job_urls

    hidden = hidden_job_urls(journal)

    def add(url: str, title: str, via: str, *, force: bool = False) -> None:
        if len(jobs) >= cap:
            return
        clean = (url or "").strip().rstrip(").,;\"'")
        if not clean or clean in seen or clean in hidden:
            return
        if force:
            if not clean.lower().startswith("http"):
                return
        elif not is_openable_job_url(clean):
            return
        seen.add(clean)
        jobs.append({"title": (title or clean)[:180], "url": clean, "via": via})

    leads = [row for row in (journal.get("job_leads") or []) if isinstance(row, dict)]
    for lead in reversed(leads):
        add(
            str(lead.get("source_url") or lead.get("url") or ""),
            str(lead.get("title") or ""),
            "saved",
            force=True,
        )
    catches = [row for row in (journal.get("raw_catches") or []) if isinstance(row, dict)]
    for catch in reversed(catches):
        subject = str(catch.get("subject") or "From mail").strip() or "From mail"
        blob = "\n".join(str(catch.get(key) or "") for key in ("subject", "body", "text", "snippet"))
        for raw in _URL_RE.findall(blob):
            add(raw, subject, "mail")
        if len(jobs) >= cap:
            break
    return {"notes": notes, "jobs": jobs}


def record_pasted_job_url(db: ExperienceJournalDB, user_key: str, url: str) -> dict[str, Any]:
    """Remember a job page URL so the inbox can open it. Does not fetch or submit."""
    clean = (url or "").strip()
    if not clean.lower().startswith("http"):
        return {"ok": False, "error": "Paste a job page URL starting with http."}
    journal = db.get(user_key) or {}
    leads = [row for row in (journal.get("job_leads") or []) if isinstance(row, dict)]
    for lead in leads:
        if str(lead.get("source_url") or lead.get("url") or "") == clean:
            return {"ok": True, "duplicate": True, "lead": lead}
    lead = {"source_url": clean, "title": clean, "source": "paste", "load_status": "recorded"}
    leads.append(lead)
    journal["job_leads"] = leads
    db.insert_or_update(user_key, journal)
    return {"ok": True, "duplicate": False, "lead": lead}


def record_page_posting(
    db: ExperienceJournalDB,
    user_key: str,
    *,
    url: str,
    title: str = "",
    description: str = "",
) -> dict[str, Any]:
    """Store the job description read off the open page. Does not fetch or submit."""
    page = (url or "").strip()
    text = re.sub(r"[ \t]+", " ", (description or "").replace("\r", ""))
    text = re.sub(r"\n{3,}", "\n\n", text).strip()[:12000]
    if not page.lower().startswith("http") or len(text) < 180:
        return {"saved": False, "chars": len(text)}
    heading = (title or page).strip()[:180] or page
    journal = db.get(user_key) or {}
    leads = [row for row in (journal.get("job_leads") or []) if isinstance(row, dict)]
    for lead in leads:
        if str(lead.get("source_url") or lead.get("url") or "") != page:
            continue
        previous = str(lead.get("description") or "")
        if len(text) >= len(previous):
            lead["description"] = text
            if heading and (not lead.get("title") or lead.get("title") == page):
                lead["title"] = heading
        journal["job_leads"] = leads
        db.insert_or_update(user_key, journal)
        stored = str(lead.get("description") or "")
        return {"saved": True, "chars": len(stored), "excerpt": stored[:700], "title": lead.get("title") or heading, "url": page}
    lead = {
        "source_url": page,
        "url": page,
        "title": heading,
        "description": text,
        "source": "extension",
        "load_status": "recorded",
    }
    leads.append(lead)
    journal["job_leads"] = leads
    db.insert_or_update(user_key, journal)
    return {"saved": True, "chars": len(text), "excerpt": text[:700], "title": heading, "url": page}


def extract_job_leads_from_text(text: str, *, source: str = "capture", title_hint: str = "") -> list[dict[str, Any]]:
    leads: list[dict[str, Any]] = []
    if not text:
        return leads
    urls = re.findall(r"https?://[^\s\"'<>)]+", text)
    seen: set[str] = set()
    for raw in urls:
        url = raw.rstrip(").,;\"'")
        if "?" in url:
            base = url.split("?")[0]
            if any(k in base.lower() for k in JOB_URL_HINTS):
                url = base
        if url in seen:
            continue
        if not any(k in url.lower() for k in JOB_URL_HINTS):
            continue
        seen.add(url)
        leads.append(
            {
                "source_url": url,
                "title": title_hint or None,
                "source": source,
                "load_status": "recorded",
            }
        )
    return leads


def _experiences_from_item(item: dict[str, Any]) -> list[dict[str, Any]]:
    text = str(item.get("text_extract") or "").strip()
    parsed_exps = (item.get("provenance") or {}).get("parsed_experiences") or []
    out: list[dict[str, Any]] = []
    if isinstance(parsed_exps, list):
        for exp in parsed_exps:
            if isinstance(exp, dict) and (exp.get("title") or exp.get("description")):
                row = dict(exp)
                row["source"] = row.get("source") or f"capture:{item.get('id')}"
                out.append(row)
    if out:
        return out
    if not text:
        return []
    return [
        {
            "title": item.get("title") or "Captured note",
            "company": "",
            "start_date": "unknown",
            "description": text[:800],
            "achievements": [],
            "source": f"capture:{item.get('id')}",
        }
    ]


def preview_apply(db: ExperienceJournalDB, user_key: str, item_ids: list[str]) -> dict[str, Any]:
    journal = db.get(user_key) or {}
    items: list[dict[str, Any]] = []
    proposed_exps: list[dict[str, Any]] = []
    proposed_leads: list[dict[str, Any]] = []
    missing: list[str] = []
    not_ready: list[str] = []
    for iid in item_ids:
        item = get_item(journal, iid)
        if not item:
            missing.append(iid)
            continue
        if item.get("status") not in (STATUS_STORED, STATUS_NEEDS_JUDGMENT, STATUS_CONSUMED):
            not_ready.append(iid)
            continue
        items.append(item)
        proposed_exps.extend(_experiences_from_item(item))
        proposed_leads.extend(
            extract_job_leads_from_text(
                str(item.get("text_extract") or ""),
                source=f"capture:{item.get('id')}",
                title_hint=str(item.get("title") or ""),
            )
        )
    return {
        "ok": True,
        "items": items,
        "proposed_new_experiences": proposed_exps,
        "proposed_job_leads": proposed_leads,
        "missing": missing,
        "not_ready": not_ready,
    }


def apply(
    db: ExperienceJournalDB,
    user_key: str,
    item_ids: list[str],
    *,
    confirm: bool = False,
) -> dict[str, Any]:
    """Consume stored items → journal experiences / job_leads. Confirm gate required."""
    if not confirm:
        return _fail(FAIL_CONFIRM_COPY, "pass --confirm after reviewing the preview.")
    preview = preview_apply(db, user_key, item_ids)
    if preview.get("missing"):
        return _fail(
            f"FAIL — capture id(s) not found: {', '.join(preview['missing'])}",
            "gomjobbar capture list USER",
        )
    if not preview.get("items"):
        return _fail(
            "FAIL — inbox has nothing ready to apply. Land + Process first.",
            "Process landed items, then Apply.",
            **preview,
        )

    journal = db.get(user_key) or {}
    existing_exps = journal.setdefault("experiences", [])
    if not isinstance(existing_exps, list):
        existing_exps = []
        journal["experiences"] = existing_exps
    added_exp = 0
    for prop in preview["proposed_new_experiences"]:
        title = str(prop.get("title") or "").lower()
        company = str(prop.get("company") or "").lower()
        already = False
        for ex in existing_exps:
            if not isinstance(ex, dict):
                continue
            et = str(ex.get("title") or "").lower()
            ec = str(ex.get("company") or "").lower()
            if title and title == et and company == ec:
                already = True
                break
        if already:
            continue
        existing_exps.append(prop)
        added_exp += 1

    leads = journal.setdefault("job_leads", [])
    if not isinstance(leads, list):
        leads = []
        journal["job_leads"] = leads
    added_leads = 0
    existing_urls = {str(lead.get("source_url") or "") for lead in leads if isinstance(lead, dict)}
    for jl in preview["proposed_job_leads"]:
        url = str(jl.get("source_url") or "")
        if not url or url in existing_urls:
            continue
        leads.append(jl)
        existing_urls.add(url)
        added_leads += 1

    consumed: list[str] = []
    for item in preview["items"]:
        urls = [
            str(jl.get("source_url") or "")
            for jl in preview["proposed_job_leads"]
            if str(jl.get("source") or "").endswith(str(item.get("id") or ""))
            or str(jl.get("source") or "") == f"capture:{item.get('id')}"
        ]
        item["status"] = STATUS_CONSUMED
        item["links"] = {
            "experience_ids": [
                f"title:{e.get('title')}"
                for e in preview["proposed_new_experiences"]
                if str(e.get("source") or "").endswith(str(item.get("id") or ""))
            ],
            "job_lead_urls": urls,
        }
        item["updated_at"] = _now()
        item["error"] = ""
        _upsert_item(journal, item)
        consumed.append(str(item.get("id")))

    journal["last_distill"] = _now()
    written = _persist(db, user_key, journal)
    if not written.get("ok"):
        return {**written, "consumed": False, "applied": False}
    return {
        "ok": True,
        "applied": True,
        "consumed": True,
        "item_ids": consumed,
        "new_experiences_added": added_exp,
        "new_job_leads_added": added_leads,
        "job_leads_total": len(journal.get("job_leads") or []),
        "proposed_new_experiences": preview["proposed_new_experiences"],
        "proposed_job_leads": preview["proposed_job_leads"],
    }


def format_item_line(item: dict[str, Any]) -> str:
    kind = str(item.get("kind") or "?")
    status = str(item.get("status") or "?")
    title = str(item.get("title") or item.get("id") or "")
    tier = str(item.get("compute_tier") or "")
    extra = f"  compute={tier}" if tier else ""
    label = provenance_label(item)
    src = f"  {label}" if label else ""
    return f"{item.get('id')}  {kind:5}  {status:15}  {title}{extra}{src}"
