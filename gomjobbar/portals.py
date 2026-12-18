"""Read-only LinkedIn guest and freehire search.

Request shapes follow Mads Lorentzen's linkedin-search and freehire-search
skills (ai-job-search, MIT, commit 0f6480d). Personal use, low volume.
GET only. No cookies, no login, no apply (Decision 0006 / 0025).
"""

from __future__ import annotations

import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any, Callable
from urllib.parse import urlencode, urlsplit, urlunsplit

UA = (
    "gom-jabbar/ajs-port (read-only GET; personal use, low volume; "
    "+https://github.com/themark-net/gomjobbar)"
)
LINKEDIN_SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
LINKEDIN_DETAIL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting"
FREEHIRE_SEARCH = "/api/v1/agent/jobs/search"
_PAGE = 10
_TRIES = 3
_ATS_SUFFIXES = (
    "linkedin.com",
    "indeed.com",
    "greenhouse.io",
    "lever.co",
    "myworkdayjobs.com",
    "myworkday.com",
    "workday.com",
    "ashbyhq.com",
    "smartrecruiters.com",
    "icims.com",
    "jobvite.com",
    "bamboohr.com",
    "freehire.me",
)

Transport = Callable[..., dict[str, Any]]
Sleeper = Callable[[float], None]


class PortalError(Exception):
    def __init__(self, message: str, recovery: str, *, requested: bool = True) -> None:
        super().__init__(message)
        self.recovery = recovery
        # False only when the error was raised before any request went out.
        self.requested = requested


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style"}:
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style"} and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        self.parts.append(data)

    def text(self) -> str:
        return " ".join(" ".join(self.parts).split())


def _clean(fragment: str) -> str:
    parser = _Text()
    parser.feed(fragment or "")
    parser.close()
    return parser.text()


def _text_field(value: Any) -> str:
    """Portal JSON fields are strings. A list or object is missing, not a literal."""
    if isinstance(value, str):
        return value
    return ""


def _http_url(url: str) -> str:
    raw = (url or "").strip()
    parts = urlsplit(raw)
    if parts.scheme.lower() in {"http", "https"} and parts.netloc:
        return raw
    return ""


def _norm_url(url: str) -> str:
    parts = urlsplit((url or "").strip())
    if not parts.scheme or not parts.netloc:
        return (url or "").strip().rstrip("/")
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), "", ""))


def _remote(location: str, work_mode: str = "") -> bool:
    mode = (work_mode or "").strip().lower()
    if mode == "remote":
        return True
    if mode in {"onsite", "on-site", "on site", "hybrid"}:
        return False
    return "remote" in (location or "").lower()


def _lead(
    *,
    source: str,
    portal_id: str,
    title: str,
    company: str,
    location: str,
    url: str,
    posted_at: str,
    description: str = "",
    work_mode: str = "",
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "title": title.strip(),
        "company": company.strip(),
        "location": location.strip(),
        "url": url.strip(),
        "source_url": url.strip(),
        "source": source,
        "remote": _remote(location, work_mode),
        "posted_at": posted_at.strip(),
        "portal_id": portal_id.strip(),
    }
    if description.strip():
        row["description"] = description.strip()
    return row


def parse_linkedin_cards(html: str) -> list[dict[str, Any]]:
    """Parse guest search cards. One bad card does not drop the rest."""
    cards: list[dict[str, Any]] = []
    chunks = (html or "").split('data-entity-urn="urn:li:jobPosting:')[1:]
    for chunk in chunks:
        id_chars: list[str] = []
        for char in chunk:
            if char.isdigit():
                id_chars.append(char)
            else:
                break
        portal_id = "".join(id_chars)
        if not portal_id:
            continue
        link = _match(chunk, r'class="base-card__full-link[^"]*"[^>]*href="([^"]+)"')
        url = _http_url(_clean(link).split("?", 1)[0]) if link else ""
        if not url:
            url = f"https://www.linkedin.com/jobs/view/{portal_id}"
        title = _clean(_match(chunk, r'class="base-search-card__title"[^>]*>([\s\S]*?)</h3>') or "")
        if not title:
            title = _clean(_match(chunk, r'class="sr-only"[^>]*>([\s\S]*?)</span>') or "")
        if not title:
            continue
        company = _clean(_match(chunk, r'class="base-search-card__subtitle"[^>]*>([\s\S]*?)</h4>') or "")
        location = _clean(_match(chunk, r'class="job-search-card__location"[^>]*>([\s\S]*?)</span>') or "")
        posted = _match(chunk, r'class="job-search-card__listdate[^"]*"[^>]*datetime="([^"]+)"') or ""
        cards.append(
            _lead(
                source="linkedin",
                portal_id=portal_id,
                title=title,
                company=company,
                location=location,
                url=url,
                posted_at=posted,
            )
        )
    return cards


def parse_linkedin_detail(html: str) -> str:
    """Description text from a guest detail page. Empty when the block is absent."""
    for marker in ("show-more-less-html__markup", "description__text"):
        block = _match(html or "", rf'class="[^"]*{marker}[^"]*"[^>]*>([\s\S]*?)</div>')
        if block:
            return _clean(block)
    return ""


def parse_freehire_envelope(body: str | dict[str, Any]) -> list[dict[str, Any]]:
    """Parse a `{data, meta, error}` envelope. An error string is a failure."""
    if isinstance(body, str):
        try:
            payload = json.loads(body)
        except json.JSONDecodeError as exc:
            raise PortalError(
                "malformed freehire payload",
                "FAIL: freehire payload is not JSON. Recovery: retry later, or set FREEHIRE_API_URL "
                "to an instance that returns the {data, meta, error} envelope. Do not treat this as zero jobs.",
            ) from exc
    else:
        payload = body
    if not isinstance(payload, dict):
        raise PortalError(
            "malformed freehire payload",
            "FAIL: freehire payload is not an object. Recovery: retry later. Do not treat this as zero jobs.",
        )
    error = payload.get("error")
    if isinstance(error, str) and error.strip():
        message = error.strip()
        raise PortalError(
            message,
            f"FAIL: freehire error envelope: {message}. Recovery: change the query and retry. "
            "Do not treat an empty data list as success.",
        )
    data = payload.get("data")
    if not isinstance(data, list):
        raise PortalError(
            "malformed freehire payload",
            "FAIL: freehire data is not a list. Recovery: retry later. Do not treat this as zero jobs.",
        )
    leads: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        posted = _text_field(item.get("posted_at"))
        date = posted[:10] if len(posted) >= 10 and posted[4:5] == "-" else ""
        raw_url = _text_field(item.get("url")).strip()
        url = _http_url(raw_url)
        if raw_url and not url:
            continue
        portal_id = _text_field(item.get("public_slug")).strip()
        title = _clean(_text_field(item.get("title")))
        if not title.strip():
            continue
        if not url and not portal_id:
            continue
        leads.append(
            _lead(
                source="freehire",
                portal_id=portal_id,
                title=title,
                company=_text_field(item.get("company")),
                location=_text_field(item.get("location")),
                url=url,
                posted_at=date,
                description=_text_field(item.get("description")),
                work_mode=_text_field(item.get("work_mode")),
            )
        )
    return leads


def _match(text: str, pattern: str) -> str:
    import re

    found = re.search(pattern, text, re.I)
    return found.group(1) if found else ""


def lead_keys(lead: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    portal_id = str(lead.get("portal_id") or "").strip()
    source = str(lead.get("source") or "").strip()
    if portal_id:
        keys.add(f"{source}:{portal_id}")
    url = _norm_url(str(lead.get("url") or lead.get("source_url") or ""))
    if url:
        keys.add("url:" + url)
    return keys


def _keep(lead: dict[str, Any], *, include_onsite: bool, location: str) -> bool:
    if not include_onsite and not lead.get("remote"):
        return False
    wanted = (location or "").strip().lower()
    if wanted and wanted not in str(lead.get("location") or "").lower() and wanted not in str(lead.get("title") or "").lower():
        return False
    return True


def _fail(message: str, recovery: str) -> dict[str, Any]:
    return {
        "status": "FAIL",
        "leads": [],
        "skipped_existing": 0,
        "recovery": recovery if recovery.startswith("FAIL") else f"FAIL: {message}. {recovery}",
        "submitted": False,
    }


def _header(headers: dict[str, Any] | None, name: str) -> str:
    for key, value in (headers or {}).items():
        if str(key).lower() == name.lower():
            return str(value).strip()
    return ""


def _retry_after(headers: dict[str, Any] | None) -> float:
    """Delta-seconds or an HTTP date, never more than 60 seconds."""
    raw = _header(headers, "Retry-After")
    if not raw:
        return 0.0
    try:
        seconds = float(raw)
    except ValueError:
        seconds = _http_date_delay(raw)
    if seconds < 0:
        return 0.0
    return min(60.0, seconds)


def _http_date_delay(raw: str) -> float:
    from email.utils import parsedate_to_datetime

    try:
        when = parsedate_to_datetime(raw)
    except (TypeError, ValueError, IndexError, OverflowError):
        return 0.0
    if when is None:
        return 0.0
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return (when - datetime.now(timezone.utc)).total_seconds()


def host_is_ats(host: str) -> bool:
    """True for job-board and ATS hosts."""
    name = (host or "").strip().lower().rstrip(".")
    if name.startswith("www."):
        name = name[4:]
    if not name:
        return False
    labels = name.split(".")
    if "glassdoor" in labels or "workday" in labels or "myworkday" in labels:
        return True
    for suffix in _ATS_SUFFIXES:
        if name == suffix or name.endswith("." + suffix):
            return True
    return False


def _polite_headers() -> dict[str, str]:
    return {
        "User-Agent": UA,
        "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
    }


def _invoke(fetch: Transport, url: str, timeout: float) -> dict[str, Any]:
    """Call ``fetch`` with the gom-jabbar UA. Older doubles that omit ``headers`` still run."""
    try:
        return fetch(url, timeout=timeout, headers=_polite_headers())
    except TypeError:
        return fetch(url, timeout=timeout)


def polite_get(
    url: str,
    *,
    fetch: Transport,
    pause: Sleeper,
    now: Callable[[], float],
    roll: Callable[[], float],
    gap: float,
    last_at: float | None,
    timeout: float = 15,
    strict: bool = True,
    mention_delay: bool = True,
) -> tuple[dict[str, Any], float]:
    """One spaced GET. Retries 429 and 5xx. ``strict`` raises unless status is 200.

    The returned clock value is the time after this attempt. Callers stamp that
    value on success and on failure so the next GET still waits ``gap``.
    """
    gap = max(1.0, float(gap))
    retry_after = 0.0
    status = 0
    stamped = last_at
    for attempt in range(_TRIES):
        if attempt == 0 and stamped is not None:
            _wait(gap, pause, now, stamped)
        elif attempt > 0:
            backoff = min(8.0, float(2 ** (attempt - 1))) + roll() * 0.5
            _wait(max(gap, backoff, retry_after), pause, now, now())
        try:
            response = _invoke(fetch, url, timeout)
        except Exception as exc:
            raise PortalError(
                exc.__class__.__name__,
                f"FAIL: portal request failed ({exc.__class__.__name__}). "
                "Recovery: check the network and retry. Nothing was saved.",
            ) from exc
        status = int(response.get("status") or 0)
        stamped = now()
        if status == 429 or status >= 500:
            retry_after = _retry_after(response.get("headers") if isinstance(response.get("headers"), dict) else {})
            continue
        if strict and status != 200:
            raise PortalError(
                f"HTTP {status}",
                f"FAIL: portal returned HTTP {status}. Recovery: retry later. Nothing was saved.",
            )
        return response, stamped
    if mention_delay:
        recovery = (
            f"FAIL: portal answered {status or 429} after {_TRIES} tries. "
            "Recovery: wait, then retry with a higher --delay and a smaller --limit. Nothing was saved."
        )
    else:
        recovery = (
            f"FAIL: portal answered {status or 429} after {_TRIES} tries. "
            "Recovery: wait and retry later, or rank without --fetch. Nothing was saved."
        )
    raise PortalError(f"HTTP {status or 429}", recovery)


def _default_transport(url: str, timeout: float = 15, headers: dict[str, str] | None = None) -> dict[str, Any]:
    merged = _polite_headers()
    if headers:
        merged.update(headers)
    request = urllib.request.Request(
        url,
        headers=merged,
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(500_000)
            headers = dict(response.headers.items()) if response.headers else {}
            return {
                "status": int(getattr(response, "status", 200)),
                "text": raw.decode("utf-8", "replace"),
                "headers": headers,
            }
    except urllib.error.HTTPError as exc:
        payload = exc.read(200_000).decode("utf-8", "replace")
        headers = dict(exc.headers.items()) if exc.headers else {}
        return {"status": int(exc.code), "text": payload, "headers": headers}


def _freehire_base() -> str:
    raw = (os.getenv("FREEHIRE_API_URL") or "https://freehire.me").strip()
    return raw.rstrip("/")


def _search_url(portal: str, query: str, *, location: str, start: int, limit: int, include_onsite: bool) -> str:
    if portal == "linkedin":
        params: dict[str, str] = {"keywords": query, "start": str(start), "f_TPR": "r604800"}
        if location:
            params["location"] = location
        if not include_onsite:
            params["f_WT"] = "2"
        return LINKEDIN_SEARCH + "?" + urlencode(params)
    params = {
        "q": query,
        "limit": str(limit),
        "offset": str(start),
        "description_format": "text",
    }
    if not include_onsite:
        params["work_mode"] = "remote"
    return _freehire_base() + FREEHIRE_SEARCH + "?" + urlencode(params)


def search_portal(
    portal: str,
    query: str,
    *,
    location: str = "",
    limit: int = 25,
    include_onsite: bool = False,
    details: bool = False,
    delay: float = 2.0,
    existing: list[dict[str, Any]] | None = None,
    transport: Transport | None = None,
    sleep: Sleeper | None = None,
    clock: Callable[[], float] | None = None,
    rng: Callable[[], float] | None = None,
) -> dict[str, Any]:
    """Search one portal. Remote-only unless include_onsite. Never submits."""
    if portal not in {"linkedin", "freehire"}:
        return _fail(portal, "Recovery: use --portal linkedin or --portal freehire.")
    if not str(query or "").strip():
        return _fail("missing query", "Recovery: pass --query with the role words.")
    if limit < 1 or limit > 100:
        return _fail(
            f"limit {limit} is outside 1..100",
            "Recovery: pass --limit between 1 and 100.",
        )
    gap = max(1.0, float(delay))
    fetch = transport or _default_transport
    pause = sleep or time.sleep
    now = clock or time.monotonic
    roll = rng or random.random
    seen = {key for lead in (existing or []) for key in lead_keys(lead)}
    found: list[dict[str, Any]] = []
    parsed_total = 0
    skipped = 0
    last_at: float | None = None
    start = 0
    page_size = _PAGE if portal == "linkedin" else limit

    while len(found) < limit:
        url = _search_url(
            portal,
            query.strip(),
            location=location,
            start=start,
            limit=min(page_size, limit),
            include_onsite=include_onsite,
        )
        try:
            response = _request(url, fetch=fetch, pause=pause, now=now, roll=roll, gap=gap, last_at=last_at)
        except PortalError as exc:
            return _fail(str(exc), exc.recovery)
        last_at = now()
        try:
            page = _parse_page(portal, str(response.get("text") or ""))
        except PortalError as exc:
            return _fail(str(exc), exc.recovery)
        parsed_total += len(page)
        room = limit - len(found)
        selected: list[dict[str, Any]] = []
        for lead in page:
            if not _keep(lead, include_onsite=include_onsite, location=location):
                continue
            if lead_keys(lead) & seen:
                skipped += 1
                continue
            selected.append(lead)
            if len(selected) >= room:
                break
        if details and portal == "linkedin" and selected:
            selected = _attach_linkedin_details(
                selected, fetch=fetch, pause=pause, now=now, roll=roll, gap=gap, last_at=last_at
            )
            last_at = now()
        for lead in selected:
            seen.update(lead_keys(lead))
            found.append(lead)
        if len(page) < page_size:
            break
        start += page_size
        if start > 100:
            break

    if portal == "linkedin" and parsed_total == 0:
        return {
            "status": "FAIL",
            "leads": [],
            "skipped_existing": skipped,
            "recovery": (
                "FAIL: LinkedIn guest search parsed 0 leads. "
                "Recovery: the body was an authwall, empty, or not a guest search result. "
                "Retry later. Do not treat this as zero jobs."
            ),
            "submitted": False,
        }

    return {
        "status": "PASS",
        "leads": found,
        "skipped_existing": skipped,
        "recovery": "",
        "submitted": False,
    }


def _parse_page(portal: str, text: str) -> list[dict[str, Any]]:
    if portal == "linkedin":
        return parse_linkedin_cards(text)
    return parse_freehire_envelope(text)


def linkedin_guest_url(url: str, portal_id: str = "") -> str | None:
    """Guest detail URL for a LinkedIn lead, or None when the URL is not LinkedIn.

    Returns an empty string when the host is LinkedIn but no job id is present.
    Callers must not fall through to ``/jobs/view``.
    """
    parts = urlsplit(url or "")
    host = (parts.hostname or "").lower()
    if "linkedin.com" not in host:
        return None
    path = parts.path or ""
    job_id = ""
    if "/jobs/view/" in path:
        segment = path.split("/jobs/view/", 1)[1].split("/")[0]
        match = re.search(r"(\d+)$", segment)
        job_id = match.group(1) if match else ""
    elif "/jobPosting/" in path:
        segment = path.split("/jobPosting/", 1)[1].split("/")[0]
        job_id = segment if segment.isdigit() else ""
    if not job_id and str(portal_id or "").isdigit():
        job_id = str(portal_id)
    if not job_id:
        return ""
    return f"{LINKEDIN_DETAIL}/{job_id}"


def _freehire_detail_text(body: str) -> str:
    """Plain text is the detail. An error envelope is not a description, so rank can retry."""
    raw = body or ""
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        payload = None
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, str) and error.strip():
            return ""
    return _clean(raw)[:6000]


def _freehire_api_url(url: str) -> str:
    """The freehire public API URL, or empty when this lead is not that API."""
    parts = urlsplit(url or "")
    host = (parts.hostname or "").lower().removeprefix("www.")
    if host != "freehire.me" and not host.endswith(".freehire.me"):
        return ""
    if not parts.path.startswith("/api/"):
        return ""
    if parts.scheme.lower() not in {"http", "https"}:
        return ""
    return url


def fetch_posting(
    url: str,
    *,
    portal_id: str = "",
    transport: Transport | None = None,
    pause: Sleeper | None = None,
    now: Callable[[], float] | None = None,
    roll: Callable[[], float] | None = None,
    last_at: float | None = None,
) -> tuple[dict[str, str], float | None]:
    """Load a thin posting.

    Decision 0025 allows the LinkedIn guest detail endpoint and the freehire
    API only. Every other URL raises before any request. Never requests
    ``linkedin.com/jobs/view``.
    """
    fetch = transport or _default_transport
    pause_fn = pause or time.sleep
    clock = now or time.monotonic
    roll_fn = roll or random.random
    guest = linkedin_guest_url(url, portal_id)
    if guest is not None:
        if not guest:
            raise PortalError(
                "no LinkedIn job id",
                "FAIL: LinkedIn lead has no job id. Recovery: rank without --fetch.",
                requested=False,
            )
        response, stamped = polite_get(
            guest,
            fetch=fetch,
            pause=pause_fn,
            now=clock,
            roll=roll_fn,
            gap=1.0,
            last_at=last_at,
            timeout=15,
            strict=True,
            mention_delay=False,
        )
        description = parse_linkedin_detail(str(response.get("text") or ""))
        return {"title": "", "description": description, "requirements": ""}, stamped

    allowed = _freehire_api_url(url)
    if allowed:
        response, stamped = polite_get(
            allowed,
            fetch=fetch,
            pause=pause_fn,
            now=clock,
            roll=roll_fn,
            gap=1.0,
            last_at=last_at,
            timeout=15,
            strict=True,
            mention_delay=False,
        )
        body = str(response.get("text") or "")
        description = _freehire_detail_text(body)
        return {
            "title": "",
            "description": description,
            "requirements": "",
        }, stamped

    raise PortalError(
        "fetch skipped",
        "WARN: rank --fetch only loads the LinkedIn guest detail endpoint and the freehire API. "
        "Recovery: rank without --fetch. Nothing was requested.",
        requested=False,
    )


def _request(
    url: str,
    *,
    fetch: Transport,
    pause: Sleeper,
    now: Callable[[], float],
    roll: Callable[[], float],
    gap: float,
    last_at: float | None,
) -> dict[str, Any]:
    response, _stamped = polite_get(
        url,
        fetch=fetch,
        pause=pause,
        now=now,
        roll=roll,
        gap=gap,
        last_at=last_at,
        timeout=15,
        strict=True,
    )
    return response


def _wait(seconds: float, pause: Sleeper, now: Callable[[], float], since: float) -> None:
    remaining = seconds - max(0.0, now() - since)
    if remaining > 0:
        pause(remaining)


def _attach_linkedin_details(
    page: list[dict[str, Any]],
    *,
    fetch: Transport,
    pause: Sleeper,
    now: Callable[[], float],
    roll: Callable[[], float],
    gap: float,
    last_at: float | None,
) -> list[dict[str, Any]]:
    stamped = last_at
    detailed: list[dict[str, Any]] = []
    for lead in page:
        portal_id = str(lead.get("portal_id") or "")
        if not portal_id:
            detailed.append(lead)
            continue
        try:
            response = _request(
                f"{LINKEDIN_DETAIL}/{portal_id}",
                fetch=fetch,
                pause=pause,
                now=now,
                roll=roll,
                gap=gap,
                last_at=stamped,
            )
        except PortalError:
            # Stamp this attempt even though it failed, so the next GET waits the gap.
            stamped = now()
            detailed.append(lead)
            continue
        stamped = now()
        text = parse_linkedin_detail(str(response.get("text") or ""))
        if text:
            lead = {**lead, "description": text}
        detailed.append(lead)
    return detailed
