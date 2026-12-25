"""Tracked applications. Local stages, captured fill pages. Never submits.

Inbox job links leave the inbox once tracked, filling, ready, submitted,
or dismissed. Page snapshots are what we would fill, so a company-site
logout does not drop the draft.

A submitted row stores follow_up_due five local calendar days after
submitted_at. followed_up_at records that the operator followed up.
Nothing is sent. submitted_at stays a UTC timestamp.

A row that was rejected or withdrawn is closed: its stage may be
``rejected`` or ``withdrawn``, or it may stay ``submitted`` with an
``outcome`` object whose ``status`` is ``rejected`` or ``withdrawn``.
Closed rows are never due for follow-up.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from .asks import new_id, now_iso
from .db import ExperienceJournalDB
from .intake import http_job_url, list_job_leads

APPLICATIONS_KEY = "applications"
STAGES = ("tracked", "filling", "ready", "submitted", "dismissed")
_ACTIVE = ("tracked", "filling", "ready", "submitted")
FOLLOW_UP_DAYS = 5
CLOSED_STAGES = ("rejected", "withdrawn")
CLOSED_OUTCOMES = frozenset({"rejected", "withdrawn"})


def utc_now() -> datetime:
    """UTC clock for submit stamps and due checks. Tests may replace this."""
    return datetime.now(timezone.utc)


def format_operator_stamp(value: str) -> str:
    """Local clock time with a short zone label. A calendar day stays that day."""
    text = (value or "").strip()
    if not text:
        return ""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return f"{text} {_zone_label_on(text)}"
    raw = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        moment = datetime.fromisoformat(raw)
    except ValueError:
        return text
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    local = moment.astimezone()
    label = local.tzname() or local.strftime("%Z") or _local_zone_label()
    return f"{local.strftime('%Y-%m-%d %H:%M')} {label}"


def _local_zone_label() -> str:
    return datetime.now().astimezone().tzname() or "UTC"


def _zone_label_on(day_text: str) -> str:
    """Zone label in effect on that local calendar day (PDT in summer, PST in winter)."""
    try:
        day = date.fromisoformat(day_text)
    except ValueError:
        return _local_zone_label()
    noon = datetime(day.year, day.month, day.day, 12, 0)
    return noon.astimezone().tzname() or _local_zone_label()


def hidden_job_urls(journal: dict[str, Any] | None) -> set[str]:
    urls: set[str] = set()
    for app in _apps(journal or {}):
        if app.get("stage") not in STAGES:
            continue
        for key in ("url",):
            url = str(app.get(key) or "").strip()
            if url:
                urls.add(url)
        for page in app.get("pages") or []:
            if isinstance(page, dict):
                page_url = str(page.get("url") or "").strip()
                if page_url:
                    urls.add(page_url)
    return urls


LIST_VIEWS = ("open", "closed", "all")


def list_applications(journal: dict[str, Any] | None, *, view: str = "open") -> list[dict[str, Any]]:
    """Rows for ```applications list```.

    ```view="open"``` (the default) lists rows whose stage is tracked, filling,
    ready, or submitted, including submitted rows closed by a rejected or
    withdrawn outcome. ```view="closed"``` lists only closed rows: rows whose
    stage is rejected or withdrawn, and rows closed by a rejected or withdrawn
    outcome. ```view="all"``` lists the open rows plus rows whose stage is
    rejected or withdrawn. Dismissed rows are never listed. Any other view
    raises ```ValueError```.
    """
    if view not in LIST_VIEWS:
        raise ValueError(f"Unknown applications list view {view!r}. Use one of: {', '.join(LIST_VIEWS)}.")
    rows: list[dict[str, Any]] = []
    for app in _apps(journal or {}):
        stage = str(app.get("stage") or "").strip().lower()
        if view == "closed":
            keep = stage != "dismissed" and is_closed(app)
        elif view == "all":
            keep = app.get("stage") in _ACTIVE or stage in CLOSED_STAGES
        else:
            keep = app.get("stage") in _ACTIVE
        if keep:
            rows.append(_public(app))
    for row in rows:
        if is_closed(row):
            # A rejected or withdrawn row is never due, so it shows no due date.
            row["follow_up_due"] = ""
    rows.sort(key=lambda row: str(row.get("updated_at") or ""), reverse=True)
    return rows


def application_for_url(journal: dict[str, Any] | None, url: str) -> dict[str, Any] | None:
    app = _find(journal or {}, url)
    if app is None or app.get("stage") == "dismissed":
        return None
    return _public(app)


def track_job(
    db: ExperienceJournalDB,
    user_key: str,
    *,
    url: str,
    title: str = "",
    description: str = "",
    company: str = "",
) -> dict[str, Any]:
    clean = (url or "").strip()
    if not http_job_url(clean):
        return {"ok": False, "error": "Save needs a job page URL."}
    journal = db.get(user_key) or {}
    lead = _lead_for_url(journal, clean)
    if lead:
        if not (title or "").strip():
            title = str(lead.get("title") or "")
        if not (company or "").strip():
            company = str(lead.get("company") or "")
        if not (description or "").strip():
            description = str(lead.get("description") or "")
    apps = _apps(journal)
    app = _find_in(apps, clean)
    now = now_iso()
    if app is None:
        app = {
            "id": new_id("app"),
            "url": clean,
            "host": _host(clean),
            "title": (title or clean)[:180],
            "company": (company or "")[:180],
            "description": (description or "")[:12000],
            "stage": "tracked",
            "pages": [],
            "created_at": now,
            "updated_at": now,
            "submitted_at": "",
        }
        apps.append(app)
    else:
        if app.get("stage") == "dismissed":
            app["stage"] = "tracked"
        if title and (not app.get("title") or app.get("title") == app.get("url")):
            app["title"] = title[:180]
        if description and len(description) >= len(str(app.get("description") or "")):
            app["description"] = description[:12000]
        if company and not str(app.get("company") or "").strip():
            app["company"] = company[:180]
        app["updated_at"] = now
    _store(db, user_key, journal, apps)
    return {"ok": True, "application": _public(app)}


def dismiss_job(db: ExperienceJournalDB, user_key: str, url: str) -> dict[str, Any]:
    clean = (url or "").strip()
    if not http_job_url(clean):
        return {"ok": False, "error": "Dismiss needs a URL."}
    journal = db.get(user_key) or {}
    apps = _apps(journal)
    app = _find_in(apps, clean)
    now = now_iso()
    if app is None:
        app = {
            "id": new_id("app"),
            "url": clean,
            "host": _host(clean),
            "title": clean[:180],
            "description": "",
            "stage": "dismissed",
            "pages": [],
            "created_at": now,
            "updated_at": now,
            "submitted_at": "",
        }
        apps.append(app)
    else:
        app["stage"] = "dismissed"
        app["updated_at"] = now
    _store(db, user_key, journal, apps)
    return {"ok": True, "application": _public(app)}


def set_stage(
    db: ExperienceJournalDB, user_key: str, url: str, stage: str, *, app_id: str = ""
) -> dict[str, Any]:
    """Set a row's stage. Selects the row by app_id when given, else by url."""
    if stage not in STAGES:
        return {"ok": False, "error": "Unknown stage."}
    clean = (url or "").strip()
    wanted_id = (app_id or "").strip()
    if not wanted_id and not http_job_url(clean):
        return {"ok": False, "error": "Stage needs an http:// or https:// job page URL."}
    journal = db.get(user_key) or {}
    apps = _apps(journal)
    if wanted_id:
        app = _find_id(apps, wanted_id)
        if app is None:
            return {"ok": False, "error": f"No application has id {wanted_id}.", "reason": "id"}
    else:
        app = _find_in(apps, clean)
        if app is None:
            return {"ok": False, "error": "Save the job before changing its stage."}
    app["stage"] = stage
    app["updated_at"] = utc_now().isoformat()
    if stage == "submitted":
        app["submitted_at"] = app["updated_at"]
        app["follow_up_due"] = _due_date(str(app["submitted_at"]))
        app["followed_up_at"] = ""
    _store(db, user_key, journal, apps)
    return {"ok": True, "application": _public(app)}


OUTCOMES = (
    "pending",
    "interview",
    "offer",
    "no_response",
    "rejected",
    "withdrawn",
)


def record_outcome(
    db: ExperienceJournalDB, user_key: str, url: str, status: str, *, app_id: str = ""
) -> dict[str, Any]:
    """Store a local outcome on a tracked row. Never submits and never sends mail.

    The stage is left as it is, so company caps and lists keep counting the row
    the same way. A ``rejected`` or ``withdrawn`` outcome closes a submitted row
    for follow-up (see ``is_closed``). Selects the row by ``app_id`` when given,
    else by ``url``.
    """
    clean_status = (status or "").strip().lower()
    if clean_status not in OUTCOMES:
        return {"ok": False, "error": f"Unknown outcome {status}.", "reason": "status"}
    clean = (url or "").strip()
    wanted_id = (app_id or "").strip()
    if not wanted_id and not http_job_url(clean):
        return {
            "ok": False,
            "error": "Outcome needs an http:// or https:// job page URL.",
            "reason": "url",
        }
    journal = db.get(user_key) or {}
    apps = _apps(journal)
    if wanted_id:
        app = _find_id(apps, wanted_id)
        if app is None:
            return {"ok": False, "error": f"No application has id {wanted_id}.", "reason": "id"}
    else:
        app = _find_in(apps, clean)
        if app is None:
            return {"ok": False, "error": "Save the job before recording its outcome.", "reason": "missing"}
    now = utc_now().isoformat()
    app["outcome"] = {"status": clean_status, "date": now[:10]}
    app["updated_at"] = now
    _store(db, user_key, journal, apps)
    public = _public(app)
    public["outcome"] = clean_status
    return {"ok": True, "application": public}


def record_fill_page(
    db: ExperienceJournalDB,
    user_key: str,
    *,
    url: str,
    page_url: str,
    title: str = "",
    fields: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Store this page's field values on the application. Does not submit."""
    page = (page_url or url or "").strip()
    job = (url or page).strip()
    if not page.lower().startswith("http"):
        return {"ok": False, "error": "Page URL required."}
    kept = []
    for field in (fields or [])[:80]:
        if not isinstance(field, dict):
            continue
        value = str(field.get("value") or "").strip()[:500]
        if not value:
            continue
        kept.append(
            {
                "label": str(field.get("label") or "")[:180],
                "fingerprint": str(field.get("fingerprint") or "")[:200],
                "value": value,
            }
        )
    if not kept:
        return {"ok": True, "stored": False}
    journal = db.get(user_key) or {}
    apps = _apps(journal)
    app = _find_in(apps, job, allow_host=True) or _find_in(apps, page, allow_host=True)
    if app is not None and app.get("stage") == "dismissed":
        return {"ok": True, "stored": False, "application": _public(app)}
    now = now_iso()
    if app is None:
        app = {
            "id": new_id("app"),
            "url": job,
            "host": _host(job),
            "title": (title or job)[:180],
            "description": "",
            "stage": "filling",
            "pages": [],
            "created_at": now,
            "updated_at": now,
            "submitted_at": "",
        }
        apps.append(app)
    pages = [row for row in (app.get("pages") or []) if isinstance(row, dict)]
    snapshot = {"url": page, "title": (title or page)[:180], "updated_at": now, "fields": kept}
    replaced = False
    for index, row in enumerate(pages):
        if str(row.get("url") or "") == page:
            pages[index] = snapshot
            replaced = True
            break
    if not replaced:
        pages.append(snapshot)
    app["pages"] = pages[-12:]
    if app.get("stage") in ("tracked", "", None):
        app["stage"] = "filling"
    app["updated_at"] = now
    _store(db, user_key, journal, apps)
    return {"ok": True, "stored": True, "application": _public(app)}


def list_due_follow_ups(journal: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Submitted rows whose follow-up date has arrived and is not recorded yet.

    Rejected and withdrawn rows are never listed.
    """
    rows = [_public(app) for app in _apps(journal or {}) if is_follow_up_due(app)]
    rows.sort(key=lambda row: str(row.get("updated_at") or ""), reverse=True)
    return rows


def record_follow_up(db: ExperienceJournalDB, user_key: str, url: str) -> dict[str, Any]:
    """Record that the operator followed up. Does not change the stage or send mail."""
    clean = (url or "").strip()
    if not http_job_url(clean):
        return {"ok": False, "error": "Follow-up needs a job page URL."}
    journal = db.get(user_key)
    if journal is None:
        return {"ok": False, "error": "No journal for that user."}
    apps = _apps(journal)
    app = _find_in(apps, clean)
    if app is None:
        return {"ok": False, "error": "That job is not in the application list."}
    if app.get("stage") != "submitted":
        return {"ok": False, "error": "Record the application as submitted before a follow-up."}
    app["followed_up_at"] = utc_now().isoformat()
    app["updated_at"] = app["followed_up_at"]
    _store(db, user_key, journal, apps)
    return {"ok": True, "application": _public(app)}


def is_closed(app: dict[str, Any]) -> bool:
    """True when a row is rejected or withdrawn.

    Closed means the stage is ``rejected`` or ``withdrawn``, or the row stays
    ``submitted`` and carries an ``outcome`` whose ``status`` is ``rejected``
    or ``withdrawn``. The status match ignores case and surrounding spaces.
    Other outcomes (for example ``no_response``) do not close a row.
    """
    if str(app.get("stage") or "").strip().lower() in CLOSED_STAGES:
        return True
    outcome = app.get("outcome")
    if isinstance(outcome, dict):
        status = outcome.get("status")
    elif isinstance(outcome, str):
        status = outcome
    else:
        return False
    return isinstance(status, str) and status.strip().lower() in CLOSED_OUTCOMES


def unparseable_submitted_rows(journal: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Submitted rows whose submitted_at is present and not a date. Empty is not an error.

    Rejected and withdrawn rows are left out: they are never due, so a bad
    date on one of them does not block the follow-up list.
    """
    rows: list[dict[str, Any]] = []
    for app in _apps(journal or {}):
        if str(app.get("stage") or "") != "submitted":
            continue
        if is_closed(app):
            continue
        raw = str(app.get("submitted_at") or "").strip()
        if raw and _as_local_date(raw) is None:
            rows.append(_public(app))
    return rows


def is_follow_up_due(app: dict[str, Any]) -> bool:
    """True when a submitted row is waiting and today's local date is on or after the due date.

    A rejected or withdrawn row is never due, even when its stage is still
    ``submitted`` (see :func:`is_closed`).
    """
    if str(app.get("stage") or "") != "submitted":
        return False
    if is_closed(app):
        return False
    if not str(app.get("submitted_at") or "").strip():
        return False
    if str(app.get("followed_up_at") or "").strip():
        return False
    due = _as_local_date(_resolved_due(app))
    if due is None:
        return False
    return utc_now().astimezone().date() >= due


def _apps(journal: dict[str, Any]) -> list[dict[str, Any]]:
    return [row for row in (journal.get(APPLICATIONS_KEY) or []) if isinstance(row, dict)]


def _find_id(apps: list[dict[str, Any]], app_id: str) -> dict[str, Any] | None:
    wanted = (app_id or "").strip()
    if not wanted:
        return None
    for app in apps:
        if str(app.get("id") or "").strip() == wanted:
            return app
    return None


def _find(journal: dict[str, Any], url: str, *, allow_host: bool = False) -> dict[str, Any] | None:
    return _find_in(_apps(journal), url, allow_host=allow_host)


def _find_in(apps: list[dict[str, Any]], url: str, *, allow_host: bool = False) -> dict[str, Any] | None:
    clean = (url or "").strip()
    if not clean:
        return None
    for app in apps:
        if str(app.get("url") or "").strip() == clean:
            return app
        for page in app.get("pages") or []:
            if isinstance(page, dict) and str(page.get("url") or "").strip() == clean:
                return app
    if not allow_host:
        return None
    host = _host(clean)
    hits = [
        app
        for app in apps
        if host and app.get("host") == host and app.get("stage") not in ("dismissed", "submitted")
    ]
    if len(hits) == 1:
        return hits[0]
    return None


def _normalize_lead_url(url: str) -> str:
    """Compare mailbox-lead URLs without trailing slash or scheme/host case."""
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if not parsed.scheme or not parsed.netloc:
        return raw.rstrip("/").casefold()
    path = parsed.path.rstrip("/")
    query = f"?{parsed.query}" if parsed.query else ""
    return f"{parsed.scheme.casefold()}://{parsed.netloc.casefold()}{path}{query}"


def _lead_for_url(journal: dict[str, Any] | None, url: str) -> dict[str, Any] | None:
    """Mailbox lead whose url or source_url matches. Used to fill company on track."""
    target = _normalize_lead_url(url)
    if not target:
        return None
    for lead in list_job_leads(journal):
        for key in ("url", "source_url"):
            if _normalize_lead_url(str(lead.get(key) or "")) == target:
                return lead
    return None


def _store(db: ExperienceJournalDB, user_key: str, journal: dict[str, Any], apps: list[dict[str, Any]]) -> None:
    journal[APPLICATIONS_KEY] = apps
    db.insert_or_update(user_key, journal)


def _public(app: dict[str, Any]) -> dict[str, Any]:
    pages = []
    for page in app.get("pages") or []:
        if not isinstance(page, dict):
            continue
        fields = page.get("fields") or []
        pages.append(
            {
                "url": page.get("url") or "",
                "title": page.get("title") or "",
                "updated_at": page.get("updated_at") or "",
                "field_count": len(fields) if isinstance(fields, list) else 0,
            }
        )
    return {
        "id": app.get("id") or "",
        "url": app.get("url") or "",
        "title": app.get("title") or "",
        "stage": app.get("stage") or "tracked",
        "updated_at": app.get("updated_at") or "",
        "submitted_at": app.get("submitted_at") or "",
        "follow_up_due": _resolved_due(app),
        "followed_up_at": app.get("followed_up_at") or "",
        "outcome": app.get("outcome"),
        "pages": pages,
    }


def _resolved_due(app: dict[str, Any]) -> str:
    """Stored due date, or the 5-day date when a submitted row never got one."""
    stored = str(app.get("follow_up_due") or "").strip()
    submitted = str(app.get("submitted_at") or "").strip()
    if submitted and _as_local_date(submitted) is None:
        # An unparseable submit date has no due date. Do not show a stale one.
        return ""
    if stored:
        return stored
    if str(app.get("stage") or "") != "submitted":
        return ""
    return _due_date(str(app.get("submitted_at") or ""))


def _due_date(submitted_at: str) -> str:
    day = _as_local_date(submitted_at)
    if day is None:
        return ""
    return (day + timedelta(days=FOLLOW_UP_DAYS)).isoformat()


def _as_local_date(value: str) -> date | None:
    """Calendar day in the local zone. A date-only value keeps that day."""
    text = (value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        if len(text) == 10:
            return date.fromisoformat(text)
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone().date()


def _host(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except Exception:
        return ""
