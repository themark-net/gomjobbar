"""Deterministic eligibility gates. Nothing here submits an application.

Location, deadline, posting age, pack age, rendered-PDF deny-list, title/track,
and per-employer cap checks are pure functions of the posting, the journal,
and an injected clock. A hard failure blocks tailor, intake --track, pack
write, and PDF handoff until a person passes ``--override`` (Decision 0033,
Decision 0006).

Preferences live on the journal key ``eligibility``. This module does not
embed a person's home, employer, or deny-list.
"""

from __future__ import annotations

import os
import re
from datetime import date, datetime, timezone
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

ELIGIBILITY_KEY = "eligibility"

# Rolling defaults. A journal or env value replaces any of these.
DEFAULT_COMPANY_CAP = 2
DEFAULT_COMPANY_WINDOW_DAYS = 30
DEFAULT_POSTING_WARN_DAYS = 21
DEFAULT_POSTING_FAIL_DAYS = 45
DEFAULT_PACK_WARN_DAYS = 7
DEFAULT_PACK_FAIL_DAYS = 14

# Documented defaults for the numeric eligibility fields. A malformed value
# falls back here. It must not become 0, which would turn the company cap off.
_INT_DEFAULTS: dict[str, int] = {
    "company_cap": DEFAULT_COMPANY_CAP,
    "company_window_days": DEFAULT_COMPANY_WINDOW_DAYS,
    "posting_warn_days": DEFAULT_POSTING_WARN_DAYS,
    "posting_fail_days": DEFAULT_POSTING_FAIL_DAYS,
    "pack_warn_days": DEFAULT_PACK_WARN_DAYS,
    "pack_fail_days": DEFAULT_PACK_FAIL_DAYS,
}

_US_NAMES: dict[str, str] = {
    "AL": "alabama",
    "AK": "alaska",
    "AZ": "arizona",
    "AR": "arkansas",
    "CA": "california",
    "CO": "colorado",
    "CT": "connecticut",
    "DE": "delaware",
    "DC": "district of columbia",
    "FL": "florida",
    "GA": "georgia",
    "HI": "hawaii",
    "ID": "idaho",
    "IL": "illinois",
    "IN": "indiana",
    "IA": "iowa",
    "KS": "kansas",
    "KY": "kentucky",
    "LA": "louisiana",
    "ME": "maine",
    "MD": "maryland",
    "MA": "massachusetts",
    "MI": "michigan",
    "MN": "minnesota",
    "MS": "mississippi",
    "MO": "missouri",
    "MT": "montana",
    "NE": "nebraska",
    "NV": "nevada",
    "NH": "new hampshire",
    "NJ": "new jersey",
    "NM": "new mexico",
    "NY": "new york",
    "NC": "north carolina",
    "ND": "north dakota",
    "OH": "ohio",
    "OK": "oklahoma",
    "OR": "oregon",
    "PA": "pennsylvania",
    "RI": "rhode island",
    "SC": "south carolina",
    "SD": "south dakota",
    "TN": "tennessee",
    "TX": "texas",
    "UT": "utah",
    "VT": "vermont",
    "VA": "virginia",
    "WA": "washington",
    "WV": "west virginia",
    "WI": "wisconsin",
    "WY": "wyoming",
}
_CODE_BY_NAME = {name: code for code, name in _US_NAMES.items()}
_NAME_RE = re.compile(
    r"\b(" + "|".join(re.escape(name) for name in sorted(_CODE_BY_NAME, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)
# Lowercase tokens that are also ordinary English words. They count only in
# uppercase, or when the snippet is a comma-separated location list with
# another real state code.
_AMBIGUOUS = frozenset({"OR", "IN", "ME", "OK", "HI", "ID", "LA", "MA", "PA", "DE", "AL"})

_FETCH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; gom-jobbar; +https://github.com/gomjobbar) "
        "eligibility-check"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

_ATS_HOSTS = (
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "myworkdayjobs.com",
    "myworkday.com",
    "linkedin.com",
    "indeed.com",
    "glassdoor.com",
    "smartrecruiters.com",
)

_CLOSED_PHRASES = (
    "no longer accepting applications",
    "no longer accepting applicants",
    "applications are closed",
    "this position has been filled",
    "this job has been filled",
    "this posting has expired",
    "this job has expired",
    "this posting is closed",
    "this job is no longer available",
    "job is no longer open",
    "posting is no longer available",
)

_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}
_MONTH_PAT = (
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
)
_DATE_PAT = (
    rf"(?:"
    rf"\d{{4}}-\d{{2}}-\d{{2}}(?:[T ]\d{{2}}:\d{{2}}(?::\d{{2}})?(?:Z|[+-]\d{{2}}:?\d{{2}})?)?"
    rf"|\d{{1,2}}/\d{{1,2}}/\d{{2,4}}"
    rf"|(?:{_MONTH_PAT})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,)?\s+\d{{4}}"
    rf"|\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{_MONTH_PAT})\.?,?\s+\d{{4}}"
    rf")"
)
_DEADLINE_RES = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        rf"\baccepted at least until\s+({_DATE_PAT})",
        rf"\bapplications?\s+(?:will be\s+)?accepted\s+(?:at least\s+)?until\s+({_DATE_PAT})",
        rf"\bappl(?:y|ications?)\s+by\s+({_DATE_PAT})",
        rf"\bappl(?:y|ication)\s+before\s+({_DATE_PAT})",
        rf"\bclosing date\s*[:\-]?\s*({_DATE_PAT})",
        rf"\bapplication deadline\s*[:\-]?\s*({_DATE_PAT})",
        rf"\bdeadline\s*[:\-]?\s*({_DATE_PAT})",
        rf"\bopen until\s+({_DATE_PAT})",
        rf"\bcloses?\s+(?:on\s+)?({_DATE_PAT})",
        rf"\bvalid through\s*[:\-]?\s*({_DATE_PAT})",
    )
)
_POSTED_RES = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        rf"\bposted(?:\s+on)?\s*[:\-]?\s+({_DATE_PAT})",
        rf"\bdate posted\s*[:\-]?\s*({_DATE_PAT})",
    )
)

_NATIONWIDE = re.compile(
    r"(?i)\b(?:"
    r"remote\s*[-:]\s*(?:the\s+)?(?:us|u\.s\.a?\.?|united states)"
    r"|remote\s*,\s*(?:the\s+)?(?:us|u\.s\.a?\.?|united states)"
    r"|remote\s*\(\s*anywhere in (?:the )?(?:us|u\.s\.a?\.?|united states)\s*\)"
    r"|(?:us|u\.s\.a?\.?|usa|united states)\s*,\s*remote\b"
    r"|anywhere in (?:the )?(?:us|u\.s\.a?\.?|united states)"
    r"|nationwide remote"
    r"|remote\s*[-–]\s*anywhere"
    r")"
)
_REMOTE_STATE_LIST = re.compile(
    r"(?i)\bremote\s*[:\-]\s*((?:[A-Za-z]{2}\s*,\s*){0,24}[A-Za-z]{2})\b"
)
_STATE_LIST_REMOTE = re.compile(
    r"(?i)\b((?:[A-Za-z]{2}\s*,\s*){1,24}[A-Za-z]{2})\s+remote\b"
)
_US_COMMA_STATES_REMOTE = re.compile(
    r"(?i)\b(?:US|U\.S\.|USA)\s*,\s*((?:[A-Za-z]{2}\s*,\s*)+)remote\b"
)
_REMOTE_PAREN = re.compile(
    r"(?i)\bremote\s*\(\s*((?:[A-Za-z]{2}\s*,\s*){0,24}[A-Za-z]{2})\s*(?:only)?\s*\)"
)
_LABELED_LOCATION = re.compile(
    r"(?i)\b(?:locations?|work location|work site|eligible states|remote eligibility)\s*[:\-]\s*([^\n.;]{3,180})"
)
_COMPANY_SUFFIX = re.compile(
    r"\b(incorporated|corporation|company|inc|llc|ltd|corp|co|plc|gmbh)\b",
    re.IGNORECASE,
)
_ACTIVE_STAGES = frozenset({"tracked", "filling", "ready", "submitted"})


def load_eligibility(journal: dict[str, Any] | None) -> tuple[dict[str, Any], set[str]]:
    """Defaults, then the journal key, then env. ``explicit`` is what the user set."""
    explicit: set[str] = set()
    cfg: dict[str, Any] = {
        "company_cap": DEFAULT_COMPANY_CAP,
        "company_window_days": DEFAULT_COMPANY_WINDOW_DAYS,
        "posting_warn_days": DEFAULT_POSTING_WARN_DAYS,
        "posting_fail_days": DEFAULT_POSTING_FAIL_DAYS,
        "pack_warn_days": DEFAULT_PACK_WARN_DAYS,
        "pack_fail_days": DEFAULT_PACK_FAIL_DAYS,
        "deny_terms": [],
        "title_guards": [],
        "allowed_states": [],
        "home_state": "",
        "home_country": "",
        "remote_ok": None,
        "onsite_ok": None,
        "hybrid_ok": None,
    }
    raw = (journal or {}).get(ELIGIBILITY_KEY)
    if isinstance(raw, dict):
        for key, value in raw.items():
            cfg[key] = value
            explicit.add(key)
    env_map = {
        "home_state": "GOMJOBBAR_HOME_STATE",
        "home_country": "GOMJOBBAR_HOME_COUNTRY",
        "company_cap": "GOMJOBBAR_COMPANY_CAP",
        "company_window_days": "GOMJOBBAR_COMPANY_WINDOW_DAYS",
        "posting_warn_days": "GOMJOBBAR_POSTING_WARN_DAYS",
        "posting_fail_days": "GOMJOBBAR_POSTING_FAIL_DAYS",
        "pack_warn_days": "GOMJOBBAR_PACK_WARN_DAYS",
        "pack_fail_days": "GOMJOBBAR_PACK_FAIL_DAYS",
    }
    for key, env in env_map.items():
        value = os.environ.get(env, "").strip()
        if not value:
            continue
        cfg[key] = value
        explicit.add(key)
    allowed = os.environ.get("GOMJOBBAR_ALLOWED_STATES", "").strip()
    if allowed:
        cfg["allowed_states"] = [part.strip() for part in allowed.split(",") if part.strip()]
        explicit.add("allowed_states")
    deny = os.environ.get("GOMJOBBAR_DENY_TERMS", "").strip()
    if deny:
        extra = [part.strip() for part in deny.split(",") if part.strip()]
        cfg["deny_terms"] = _term_list(cfg.get("deny_terms")) + extra
        explicit.add("deny_terms")
    for key, env in (
        ("remote_ok", "GOMJOBBAR_REMOTE_OK"),
        ("onsite_ok", "GOMJOBBAR_ONSITE_OK"),
        ("hybrid_ok", "GOMJOBBAR_HYBRID_OK"),
    ):
        flag = os.environ.get(env, "").strip().lower()
        if flag in {"1", "true", "yes"}:
            cfg[key] = True
            explicit.add(key)
        elif flag in {"0", "false", "no"}:
            cfg[key] = False
            explicit.add(key)
    cfg["deny_terms"] = _term_list(cfg.get("deny_terms"))
    cfg["title_guards"] = cfg.get("title_guards") if isinstance(cfg.get("title_guards"), list) else []
    cfg["allowed_states"] = _string_list(cfg.get("allowed_states"))
    notes: list[str] = []
    for key, default in _INT_DEFAULTS.items():
        raw_value = cfg.get(key)
        parsed = _parse_setting_int(raw_value)
        if parsed is None:
            shown = repr(raw_value)
            if len(shown) > 100:
                shown = shown[:100] + "..."
            notes.append(f"{key}={shown} is not an integer; using default {default}")
            cfg[key] = default
        elif parsed < 0:
            shown = repr(raw_value)
            if len(shown) > 100:
                shown = shown[:100] + "..."
            notes.append(f"{key}={shown} is negative; using default {default}")
            cfg[key] = default
        else:
            cfg[key] = parsed
    cfg["setting_notes"] = notes
    return cfg, explicit


def evaluate_gates(
    journal: dict[str, Any] | None,
    job: dict[str, Any] | None = None,
    *,
    pdf_paths: Sequence[Path | str] | None = None,
    pack: dict[str, Any] | None = None,
    html: str = "",
    http_status: int | None = None,
    fetch_error: str = "",
    today: date | None = None,
    referred: bool = False,
    extra_deny_terms: list[str] | None = None,
) -> dict[str, Any]:
    """Run the configured checks. ``status`` is PASS, WARN, or FAIL. Never submits."""
    cfg, explicit = load_eligibility(journal)
    if extra_deny_terms:
        cfg["deny_terms"] = _term_list(cfg.get("deny_terms")) + _term_list(extra_deny_terms)
    clock = today or datetime.now(timezone.utc).date()
    referral = _is_referred(job or {}, referred)
    checks: list[dict[str, Any]] = []
    if job is not None:
        checks.append(_check_location(job, cfg, explicit, html=html))
        checks.append(_check_deadline(job, clock, html=html))
        checks.append(_check_posting_age(job, cfg, clock))
        checks.append(_check_open(job, html=html, http_status=http_status, fetch_error=fetch_error))
        checks.append(_check_title(job, cfg, referred=referral))
        checks.append(_check_company_cap(journal, job, cfg, clock, referred=referral))
    if pack is not None:
        checks.append(_check_pack_age(pack, cfg, clock))
    if pdf_paths:
        checks.append(_check_pdf_deny(pdf_paths, cfg.get("deny_terms") or []))
    report = _report(checks)
    notes = cfg.get("setting_notes")
    if isinstance(notes, list) and notes:
        report["setting_notes"] = [str(item) for item in notes]
    return report


def eligibility_label(
    journal: dict[str, Any] | None,
    job: dict[str, Any] | None,
    *,
    today: date | None = None,
) -> str:
    """pass, warn, or fail for a ranked lead. Skip-only results are pass."""
    if not isinstance(job, dict):
        return "pass"
    report = evaluate_gates(journal, job, today=today)
    return str(report.get("status") or "PASS").lower()


def format_gate_text(report: dict[str, Any], *, include_pass: bool = False) -> str:
    """Human lines. Pass and skip stay quiet unless ``include_pass`` is set."""
    lines: list[str] = []
    for check in report.get("checks") or []:
        status = str(check.get("status") or "")
        if status == "skip":
            continue
        if status == "pass" and not include_pass:
            continue
        lines.append(f"{check.get('id')}: {status.upper()}  {check.get('detail') or ''}".rstrip())
    notes = report.get("setting_notes")
    if isinstance(notes, list):
        for note in notes:
            text = str(note).strip()
            if text:
                lines.append(f"note: {text}")
    overall = str(report.get("status") or "PASS")
    if include_pass or overall != "PASS":
        lines.append(f"gate: {overall}")
    if overall == "FAIL":
        recovery = str(report.get("recovery") or "")
        if recovery:
            lines.append(recovery)
        lines.append("Nothing was submitted.")
    return "\n".join(lines)


def fetch_posting(
    url: str,
    *,
    transport: Callable[[str], tuple[int, str]] | None = None,
) -> dict[str, Any]:
    """GET a posting. 404 and transport errors are data, not tracebacks."""
    if transport is not None:
        try:
            status, body = transport(url)
        except Exception as exc:
            return {"ok": False, "http_status": None, "html": "", "error": str(exc)}
        code = int(status)
        return {"ok": code < 400, "http_status": code, "html": body or "", "error": ""}
    try:
        import requests
    except ImportError:
        return {"ok": False, "http_status": None, "html": "", "error": "requests is not installed"}
    try:
        response = requests.get(url, headers=_FETCH_HEADERS, timeout=15)
    except Exception as exc:
        return {"ok": False, "http_status": None, "html": "", "error": str(exc)}
    return {
        "ok": response.status_code < 400,
        "http_status": response.status_code,
        "html": response.text or "",
        "error": "",
    }


def parse_date(value: str) -> date | None:
    """ISO, US numeric, and month-name dates. Unparseable text is None."""
    text = (value or "").strip()
    if not text:
        return None
    if len(text) >= 10 and text[4] == "-" and text[7] == "-" and (len(text) == 10 or text[10] in "T "):
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None
    named = re.fullmatch(
        rf"(?i)({_MONTH_PAT})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,)?\s+(\d{{4}})",
        text,
    )
    if named:
        return _ymd(_month_number(named.group(1)), int(named.group(2)), int(named.group(3)))
    named_dmy = re.fullmatch(
        rf"(?i)(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_PAT})\.?,?\s+(\d{{4}})",
        text,
    )
    if named_dmy:
        return _ymd(_month_number(named_dmy.group(2)), int(named_dmy.group(1)), int(named_dmy.group(3)))
    numeric = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", text)
    if numeric:
        month = int(numeric.group(1))
        day = int(numeric.group(2))
        year = int(numeric.group(3))
        if month > 12 and day <= 12:
            month, day = day, month
        if year < 100:
            year += 2000
        return _ymd(month, day, year)
    return None


def parse_location_text(text: str) -> dict[str, Any]:
    """Classify one location snippet. ``mode`` is unknown when nothing is there."""
    raw = re.sub(r"\s+", " ", (text or "").replace("—", " ").replace("–", "-")).strip(" .")
    if not raw:
        return _location("unknown", [], "", "")
    states = _state_codes(raw)
    remote = bool(re.search(r"\b(?:remote|work from home|wfh|telecommute)\b", raw, re.IGNORECASE))
    hybrid = bool(re.search(r"\bhybrid\b", raw, re.IGNORECASE))
    onsite = bool(re.search(r"\b(?:on-?site|in[- ]office)\b", raw, re.IGNORECASE))
    nationwide = bool(_NATIONWIDE.search(raw)) or bool(
        re.search(r"(?i)\b(?:anywhere in (?:the )?(?:us|u\.s\.a?\.?|united states)|nationwide|all 50 states)\b", raw)
    )
    country = "US" if re.search(r"\b(?:us|u\.s\.a?\.?|usa|united states)\b", raw, re.IGNORECASE) else ""
    _foreign = (
        (r"\bcanada\b", "Canada"),
        (r"\b(?:united kingdom|great britain|england|scotland|wales)\b", "United Kingdom"),
        (r"\b(?:uk|u\.k\.)\b", "United Kingdom"),
        (r"\bemea\b", "EMEA"),
        (r"\bapac\b", "APAC"),
        (r"\blatam\b", "LATAM"),
        (r"\bgermany\b", "Germany"),
        (r"\baustralia\b", "Australia"),
        (r"\bfrance\b", "France"),
        (r"\bspain\b", "Spain"),
        (r"\bitaly\b", "Italy"),
        (r"\bnetherlands\b", "Netherlands"),
        (r"\bireland\b", "Ireland"),
        (r"\bsweden\b", "Sweden"),
        (r"\bswitzerland\b", "Switzerland"),
        (r"\bindia\b", "India"),
        (r"\bmexico\b", "Mexico"),
        (r"\bbrazil\b", "Brazil"),
        (r"\bjapan\b", "Japan"),
        (r"\bsingapore\b", "Singapore"),
        (r"\bpoland\b", "Poland"),
        (r"\bportugal\b", "Portugal"),
        (r"\bnew zealand\b", "New Zealand"),
        (r"\bphilippines\b", "Philippines"),
        (r"\bsouth africa\b", "South Africa"),
        (r"\b(?:europe|european union|eu)\b", "Europe"),
    )
    if not country:
        for _pattern, _name in _foreign:
            if re.search(_pattern, raw, re.IGNORECASE):
                country = _name
                break
    if nationwide and not states:
        return _location("remote-us", [], raw, country or "US")
    if remote and states:
        return _location("remote-state", states, raw, country or "US")
    if remote and (country == "US" or nationwide) and not states:
        return _location("remote-us", [], raw, "US")
    if remote and not states:
        return _location("remote-unspecified", [], raw, country)
    if hybrid:
        return _location("hybrid", states, raw, country)
    if onsite or states:
        return _location("onsite", states, raw, country)
    return _location("unknown", [], raw, country)


def location_snippets(job: dict[str, Any] | None, extra_text: str = "") -> list[str]:
    """Location field, labeled lines, and high-confidence remote phrases."""
    found: list[str] = []
    payload = job or {}
    for key in ("location", "locations", "job_location"):
        found.extend(_stringify_location(payload.get(key)))
    blobs = [str(payload.get(key) or "") for key in ("description", "requirements", "raw_text")]
    if extra_text:
        blobs.append(_plain(extra_text) if "<" in extra_text else extra_text)
    text = "\n".join(blobs)
    for match in _LABELED_LOCATION.finditer(text):
        found.append(match.group(1).strip())
    for pattern in (_NATIONWIDE, _US_COMMA_STATES_REMOTE, _REMOTE_PAREN, _REMOTE_STATE_LIST, _STATE_LIST_REMOTE):
        for match in pattern.finditer(text):
            found.append(match.group(0).strip())
    deduped: list[str] = []
    seen: set[str] = set()
    for item in found:
        key = re.sub(r"\s+", " ", item).strip()
        if len(key) < 2 or key.casefold() in seen:
            continue
        seen.add(key.casefold())
        deduped.append(key)
    return deduped


def resolve_location(snippets: list[str]) -> dict[str, Any]:
    """State-restricted remote wins over a nationwide phrase in the same posting."""
    parsed = [parse_location_text(item) for item in snippets]
    parsed = [item for item in parsed if item["mode"] != "unknown"]
    if not parsed:
        return _location("unknown", [], "", "")
    restricted = [item for item in parsed if item["mode"] == "remote-state"]
    if restricted:
        states: list[str] = []
        for item in restricted:
            for code in item["states"]:
                if code not in states:
                    states.append(code)
        best = max(restricted, key=lambda item: len(item["states"]))
        resolved = _location("remote-state", states, str(best["raw"]), "US")
        resolved["snippets"] = [str(item["raw"]) for item in restricted]
        return resolved
    for mode in ("remote-us", "hybrid", "onsite", "remote-unspecified"):
        chosen = [item for item in parsed if item["mode"] == mode]
        if not chosen:
            continue
        states = []
        for item in chosen:
            for code in item["states"]:
                if code not in states:
                    states.append(code)
        best = max(chosen, key=lambda item: (len(item["states"]), len(str(item["raw"]))))
        resolved = _location(mode, states, str(best["raw"]), str(best.get("country") or ""))
        resolved["snippets"] = [str(item["raw"]) for item in chosen]
        return resolved
    return _location("unknown", [], "", "")


def extract_deadline(job: dict[str, Any] | None, extra_text: str = "") -> tuple[date | None, str]:
    """Closing date and the snippet it came from. Missing means ``(None, '')``."""
    payload = job or {}
    for key in ("deadline", "closing_date", "close_date", "valid_through", "validThrough", "apply_by"):
        raw = str(payload.get(key) or "").strip()
        found = parse_date(raw) or _first_date(raw)
        if found:
            return found, raw
    text = _posting_text(payload, extra_text)
    for pattern in _DEADLINE_RES:
        match = pattern.search(text)
        if not match:
            continue
        snippet = match.group(0).strip()
        found = parse_date(match.group(1))
        if found:
            return found, snippet
    return None, ""


def extract_posted_date(job: dict[str, Any] | None) -> tuple[date | None, str]:
    payload = job or {}
    for key in ("posted_at", "date_posted", "datePosted", "posted_on", "posted"):
        raw = str(payload.get(key) or "").strip()
        found = parse_date(raw) or _first_date(raw)
        if found:
            return found, raw
    text = _posting_text(payload, "")
    for pattern in _POSTED_RES:
        match = pattern.search(text)
        if not match:
            continue
        found = parse_date(match.group(1))
        if found:
            return found, match.group(0).strip()
    return None, ""


def check_pdf_deny_list(paths: Sequence[Path | str], terms: list[str]) -> dict[str, Any]:
    """Read rendered PDF text with pypdf and fail when a deny-list term appears."""
    cleaned = [term for term in _term_list(terms) if len(term) >= 2]
    if not cleaned:
        return _check("pdf_deny", "skip", "no deny-list configured")
    matches: list[dict[str, Any]] = []
    errors: list[str] = []
    for raw_path in paths:
        path = Path(raw_path)
        if not path.is_file():
            errors.append(f"{path.name} is missing")
            continue
        pages, error = _pdf_pages(path)
        if error:
            errors.append(f"{path.name}: {error}")
            continue
        if not any(page.strip() for page in pages):
            errors.append(f"{path.name} has no text layer")
            continue
        for index, page in enumerate(pages, start=1):
            for term in cleaned:
                for found in _term_spans(term, page):
                    matches.append(
                        {
                            "term": term,
                            "matched": found["matched"],
                            "page": index,
                            "file": path.name,
                            "context": found["context"],
                        }
                    )
    if errors and not matches:
        detail = "; ".join(errors)
        return _check(
            "pdf_deny",
            "fail",
            f"Could not read the PDF text layer ({detail}).",
            recovery="Recovery: uv pip install -e '.[documents,pdf]' and re-render with gomjobbar pdf.",
        )
    if matches:
        shown = ", ".join(
            f"{item['term']} on {item['file']} p.{item['page']} ({item['context']})" for item in matches[:8]
        )
        return _check(
            "pdf_deny",
            "fail",
            f"Deny-listed term in the rendered PDF: {shown}.",
            matches=matches,
            recovery="Recovery: remove the term from the draft and re-render. Nothing was submitted.",
        )
    names = ", ".join(Path(path).name for path in paths)
    return _check("pdf_deny", "pass", f"no deny-listed term in {names}")


def normalize_state(value: str) -> str:
    """Two-letter USPS code, or empty when the value is not a state."""
    text = (value or "").strip()
    if not text:
        return ""
    if re.fullmatch(r"[A-Za-z]{2}", text):
        code = text.upper()
        return code if code in _US_NAMES else ""
    return _CODE_BY_NAME.get(re.sub(r"\s+", " ", text).casefold(), "")


def normalize_company(name: str) -> str:
    text = _COMPANY_SUFFIX.sub(" ", name or "")
    text = re.sub(r"[^a-z0-9]+", " ", text.casefold())
    return re.sub(r"\s+", " ", text).strip()


_US_COUNTRY_NAMES = frozenset({"us", "usa", "u.s.", "u.s.a.", "united states"})


def _foreign_snippet_country(snippets: list[str]) -> str:
    """Non-US country/region named by a snippet that does not also name the US."""
    for snippet in snippets:
        parsed = parse_location_text(snippet)
        found = str(parsed.get("country") or "").strip()
        if found and found.casefold() not in _US_COUNTRY_NAMES:
            return found
    return ""


def _foreign_remote_check(
    cfg: dict[str, Any],
    explicit: set[str],
    user_states: set[str],
    country: str,
    foreign: str,
    raw: str,
    parsed: dict[str, Any],
) -> dict[str, Any]:
    home_is_us = bool(user_states) or country.casefold() in _US_COUNTRY_NAMES
    if home_is_us:
        return _check(
            "location",
            "fail",
            f"Posting is restricted to {foreign}, outside the US home country. Parsed: {raw!r}.",
            parsed=parsed,
        )
    if not ("remote_ok" in explicit or user_states or country):
        return _check(
            "location",
            "warn",
            f"Posting is restricted to {foreign} and no location preference is configured. Parsed: {raw!r}.",
            parsed=parsed,
        )
    return _check("location", "pass", f"Posting is restricted to {foreign}. Parsed: {raw!r}.", parsed=parsed)


def _check_location(
    job: dict[str, Any],
    cfg: dict[str, Any],
    explicit: set[str],
    *,
    html: str,
) -> dict[str, Any]:
    resolved = resolve_location(location_snippets(job, html))
    mode = str(resolved["mode"])
    raw = str(resolved.get("raw") or "")
    states = [str(code) for code in resolved.get("states") or []]
    user_states = _user_states(cfg)
    country = str(cfg.get("home_country") or "").strip()
    if not country and user_states:
        country = "US"
    parsed = {"mode": mode, "states": states, "raw": raw, "country": resolved.get("country") or ""}
    if _job_has_unreadable_structured_location(job):
        return _check(
            "location",
            "fail",
            "structured location could not be read; failing closed because the location constraint is unreadable.",
            parsed=parsed,
        )
    if mode == "unknown":
        foreign = _foreign_snippet_country(location_snippets(job, html))
        if foreign:
            return _foreign_remote_check(cfg, explicit, user_states, country, foreign, raw or foreign, parsed)
        return _check("location", "skip", "no location constraint parsed", parsed=parsed)
    if mode == "remote-us":
        if _flag_false(cfg, explicit, "remote_ok"):
            return _check("location", "fail", f"Posting is US-wide remote and remote_ok is false. Parsed: {raw!r}.", parsed=parsed)
        if country and country.casefold() not in {"us", "usa", "u.s.", "u.s.a.", "united states"}:
            return _check(
                "location",
                "fail",
                f"Posting is US-wide remote. Home country is {country}. Parsed: {raw!r}.",
                parsed=parsed,
            )
        return _check("location", "pass", f"US-wide remote is eligible. Parsed: {raw!r}.", parsed=parsed)
    if mode == "remote-state":
        if not user_states:
            return _check(
                "location",
                "warn",
                "Posting is state-restricted remote and no home_state or allowed_states is configured. "
                f"Parsed: {raw!r}.",
                parsed=parsed,
            )
        if user_states.isdisjoint(states):
            home = normalize_state(str(cfg.get("home_state") or "")) or "unset"
            return _check(
                "location",
                "fail",
                f"Posting is remote only in {', '.join(states)}. Configured location {home} "
                f"(allowed: {', '.join(sorted(user_states))}) is not eligible. Parsed: {raw!r}.",
                parsed=parsed,
            )
        return _check(
            "location",
            "pass",
            f"State-restricted remote includes configured location. Parsed: {raw!r}.",
            parsed=parsed,
        )
    if mode == "remote-unspecified":
        if _flag_false(cfg, explicit, "remote_ok"):
            return _check("location", "fail", f"Posting is remote and remote_ok is false. Parsed: {raw!r}.", parsed=parsed)
        resolved_country = str(resolved.get("country") or "").strip()
        if not resolved_country or resolved_country.casefold() in _US_COUNTRY_NAMES:
            resolved_country = _foreign_snippet_country([str(x) for x in resolved.get("snippets") or []])
        _us_names = {"us", "usa", "u.s.", "u.s.a.", "united states"}
        home_is_us = bool(user_states) or country.casefold() in _us_names
        is_foreign = bool(resolved_country) and resolved_country.casefold() not in _us_names
        if is_foreign and home_is_us:
            return _check(
                "location",
                "fail",
                f"Posting is remote restricted to {resolved_country} and home country is US. Parsed: {raw!r}.",
                parsed=parsed,
            )
        if is_foreign and not ("remote_ok" in explicit or user_states or country):
            return _check(
                "location",
                "warn",
                f"Posting is remote restricted to {resolved_country} and no location preference configured. Parsed: {raw!r}.",
                parsed=parsed,
            )
        if "remote_ok" in explicit or user_states or country:
            return _check("location", "pass", f"Remote posting with no state list. Parsed: {raw!r}.", parsed=parsed)
        return _check("location", "skip", f"Remote posting and no location preference configured. Parsed: {raw!r}.", parsed=parsed)
    place = "hybrid" if mode == "hybrid" else "onsite"
    flag = "hybrid_ok" if mode == "hybrid" else "onsite_ok"
    if _flag_false(cfg, explicit, flag):
        return _check("location", "fail", f"Posting is {place} and {flag} is false. Parsed: {raw!r}.", parsed=parsed)
    if not states:
        foreign = _foreign_snippet_country(resolved.get("snippets") or [])
        if not foreign:
            _resolved_country = str(resolved.get("country") or country or "").strip()
            if _resolved_country and _resolved_country.casefold() not in _US_COUNTRY_NAMES:
                foreign = _resolved_country
        if foreign:
            return _foreign_remote_check(cfg, explicit, user_states, country, foreign, raw, parsed)
    if states and user_states and user_states.isdisjoint(states):
        return _check(
            "location",
            "fail",
            f"Posting is {place} in {', '.join(states)}. Configured location "
            f"{', '.join(sorted(user_states))} is not eligible. Parsed: {raw!r}.",
            parsed=parsed,
        )
    if states and not user_states:
        return _check(
            "location",
            "warn",
            f"Posting is {place} in {', '.join(states)} and no home_state is configured. Parsed: {raw!r}.",
            parsed=parsed,
        )
    return _check("location", "pass", f"{place.capitalize()} location is eligible. Parsed: {raw!r}.", parsed=parsed)


def _check_deadline(job: dict[str, Any], today: date, *, html: str) -> dict[str, Any]:
    found, raw = extract_deadline(job, html)
    phrase = _closed_phrase(_posting_text(job, html))
    if phrase and found is None:
        return _check("deadline", "fail", f"Posting says it is closed ({phrase}).")
    if found is None:
        return _check("deadline", "skip", "no application deadline parsed")
    if found < today:
        return _check(
            "deadline",
            "fail",
            f"Deadline {found.isoformat()} has passed (today is {today.isoformat()}). Parsed: {raw!r}.",
            parsed={"deadline": found.isoformat(), "raw": raw},
        )
    return _check(
        "deadline",
        "pass",
        f"Deadline {found.isoformat()} is still open. Parsed: {raw!r}.",
        parsed={"deadline": found.isoformat(), "raw": raw},
    )


def _check_posting_age(job: dict[str, Any], cfg: dict[str, Any], today: date) -> dict[str, Any]:
    found, raw = extract_posted_date(job)
    if found is None:
        return _check("posting_age", "skip", "no posting date parsed")
    return _age_check(
        "posting_age",
        (today - found).days,
        warn_days=int(cfg["posting_warn_days"]),
        fail_days=int(cfg["posting_fail_days"]),
        label="Posting",
        raw=raw,
        when=found,
    )


def _check_pack_age(pack: dict[str, Any], cfg: dict[str, Any], today: date) -> dict[str, Any]:
    found, raw = _pack_day(pack)
    if found is None:
        return _check("pack_age", "skip", "pack has no created_at or assembled_at")
    return _age_check(
        "pack_age",
        (today - found).days,
        warn_days=int(cfg["pack_warn_days"]),
        fail_days=int(cfg["pack_fail_days"]),
        label="Pack",
        raw=raw,
        when=found,
    )


def _check_open(
    job: dict[str, Any],
    *,
    html: str,
    http_status: int | None,
    fetch_error: str,
) -> dict[str, Any]:
    phrase = _closed_phrase(_posting_text(job, html))
    if phrase:
        return _check("posting_open", "fail", f"Posting looks closed ({phrase}).")
    if http_status in {404, 410}:
        return _check(
            "posting_open",
            "fail",
            f"Posting returned HTTP {http_status}.",
            recovery="Recovery: the listing is gone. Pick another posting. Nothing was submitted.",
        )
    if fetch_error and not (html or str(job.get("description") or "").strip()):
        return _check(
            "posting_open",
            "fail",
            f"Could not fetch the posting ({fetch_error}).",
            recovery="Recovery: pass --html of a saved page or --job JSON. Nothing was submitted.",
        )
    if http_status is not None and http_status >= 400:
        return _check("posting_open", "warn", f"Posting returned HTTP {http_status}.")
    if fetch_error:
        return _check("posting_open", "warn", f"Live fetch failed ({fetch_error}). Stored text was still checked.")
    if http_status is not None:
        return _check("posting_open", "pass", f"Posting returned HTTP {http_status}.")
    return _check("posting_open", "skip", "live posting was not checked")


def _check_title(job: dict[str, Any], cfg: dict[str, Any], *, referred: bool) -> dict[str, Any]:
    rules = [rule for rule in (cfg.get("title_guards") or []) if isinstance(rule, dict)]
    if referred:
        return _check("title_track", "pass", "Referred or recruiter-invited. Title guard was not applied.")
    if not rules:
        return _check("title_track", "skip", "no title guard configured")
    title = str(job.get("title") or "")
    body = _posting_text(job, "")
    rank = {"fail": 3, "warn": 2, "pass": 1}
    worst = "pass"
    detail = "Title does not match a guarded track."
    matched_rule = False
    recorded = False
    for rule in rules:
        pattern = str(rule.get("pattern") or "").strip()
        if not pattern or not _phrase_found(pattern, title):
            continue
        matched_rule = True
        required = _string_list(rule.get("require_any") or rule.get("require_any_skills"))
        hits = [skill for skill in required if _phrase_found(skill, body)]
        if hits:
            status = "pass"
            rule_detail = f"Title matches {pattern!r} and the posting names {', '.join(hits)}."
        else:
            severity = str(rule.get("severity") or "block").strip().lower()
            status = "warn" if severity == "warn" else "fail"
            if required:
                rule_detail = f"Title matches {pattern!r} and none of {', '.join(required)} appear in the posting."
            else:
                rule_detail = f"Title matches excluded track {pattern!r}."
        # Keep the detail of the worst status. A later pass must not replace a warn or fail.
        if (not recorded) or rank[status] > rank[worst]:
            worst = status
            detail = rule_detail
            recorded = True
        if status == "fail":
            break
    if not matched_rule:
        return _check("title_track", "pass", "Title does not match a guarded track.")
    return _check("title_track", worst, detail)


def _check_company_cap(
    journal: dict[str, Any] | None,
    job: dict[str, Any],
    cfg: dict[str, Any],
    today: date,
    *,
    referred: bool,
) -> dict[str, Any]:
    cap = int(cfg.get("company_cap") or 0)
    if cap <= 0:
        return _check("company_cap", "skip", "company cap is disabled")
    if referred:
        return _check("company_cap", "pass", "Referred or recruiter-invited. Company cap was not applied.")
    company = str(job.get("company") or "").strip()
    if not company and not _job_host(job):
        return _check("company_cap", "skip", "no company name to compare")
    if not company:
        return _check("company_cap", "skip", "no company name to compare")
    window = int(cfg.get("company_window_days") or DEFAULT_COMPANY_WINDOW_DAYS)
    job_urls = {
        str(job.get("url") or "").strip(),
        str(job.get("source_url") or "").strip(),
    }
    job_urls.discard("")
    peers: list[str] = []
    apps = (journal or {}).get("applications") if isinstance(journal, dict) else None
    if not isinstance(apps, list):
        apps = []
    for app in apps:
        if not isinstance(app, dict):
            continue
        if str(app.get("stage") or "") not in _ACTIVE_STAGES:
            continue
        if str(app.get("url") or "").strip() in job_urls:
            continue
        if not _same_employer(job, app):
            continue
        latest = _latest_day(app)
        if latest is not None and (today - latest).days > window:
            continue
        label = str(app.get("company") or app.get("title") or app.get("url") or "application")
        peers.append(label)
    if len(peers) >= cap:
        return _check(
            "company_cap",
            "fail",
            f"{len(peers)} applications to {company} in the last {window} days "
            f"(cap {cap}). A referral or --referred overrides this.",
            parsed={"count": len(peers), "cap": cap, "company": company},
        )
    return _check(
        "company_cap",
        "pass",
        f"{len(peers)} applications to {company} in the last {window} days (cap {cap}).",
        parsed={"count": len(peers), "cap": cap, "company": company},
    )


def _check_pdf_deny(paths: Sequence[Path | str], terms: list[str]) -> dict[str, Any]:
    if not _term_list(terms):
        return _check("pdf_deny", "skip", "no deny-list configured")
    if not paths:
        return _check(
            "pdf_deny",
            "fail",
            "Deny-list is configured and no PDF was found to read.",
            recovery="Recovery: render the PDF with gomjobbar pdf, then rerun the gate.",
        )
    return check_pdf_deny_list(paths, terms)


def _age_check(
    check_id: str,
    age: int,
    *,
    warn_days: int,
    fail_days: int,
    label: str,
    raw: str,
    when: date,
) -> dict[str, Any]:
    if age < 0:
        age = 0
    parsed = {"date": when.isoformat(), "age_days": age, "raw": raw}
    if age > fail_days:
        return _check(
            check_id,
            "fail",
            f"{label} date {when.isoformat()} is {age} days old, past the {fail_days}-day limit. Parsed: {raw!r}.",
            parsed=parsed,
        )
    if age > warn_days:
        return _check(
            check_id,
            "warn",
            f"{label} date {when.isoformat()} is {age} days old, past the {warn_days}-day warning. Parsed: {raw!r}.",
            parsed=parsed,
        )
    return _check(
        check_id,
        "pass",
        f"{label} date {when.isoformat()} is {age} days old. Parsed: {raw!r}.",
        parsed=parsed,
    )


def _report(checks: list[dict[str, Any]]) -> dict[str, Any]:
    rank = {"fail": 3, "warn": 2, "pass": 1, "skip": 0}
    worst = "skip"
    for check in checks:
        status = str(check.get("status") or "skip")
        if rank.get(status, 0) > rank.get(worst, 0):
            worst = status
    overall = {"fail": "FAIL", "warn": "WARN", "pass": "PASS", "skip": "PASS"}[worst]
    failures = [check for check in checks if check.get("status") == "fail"]
    recovery = ""
    if failures:
        recovery = str(failures[0].get("recovery") or "")
        if not recovery:
            recovery = (
                "Recovery: pick another posting, fix the listed check, or rerun with --override "
                "if you intend to continue. A referral flag overrides only the title guard and "
                "the company cap. Nothing was submitted."
            )
    return {
        "status": overall,
        "checks": checks,
        "hard_fail": overall == "FAIL",
        "recovery": recovery,
        "submitted": False,
    }


def _check(
    check_id: str,
    status: str,
    detail: str,
    *,
    parsed: dict[str, Any] | None = None,
    matches: list[dict[str, Any]] | None = None,
    recovery: str = "",
) -> dict[str, Any]:
    row: dict[str, Any] = {"id": check_id, "status": status, "detail": detail}
    if parsed is not None:
        row["parsed"] = parsed
    if matches is not None:
        row["matches"] = matches
    if recovery:
        row["recovery"] = recovery
    return row


def _location(mode: str, states: list[str], raw: str, country: str) -> dict[str, Any]:
    return {"mode": mode, "states": list(states), "raw": raw, "country": country, "snippets": [raw] if raw else []}


def _state_codes(text: str) -> list[str]:
    found: list[str] = []

    def add(code: str) -> None:
        if code in _US_NAMES and code not in found:
            found.append(code)

    for match in _NAME_RE.finditer(text):
        add(_CODE_BY_NAME[match.group(1).casefold()])
    listy = bool(re.search(r"[,:;]", text)) and len(text) <= 220
    strong: list[str] = []
    weak: list[str] = []
    for match in re.finditer(r"(?<![A-Za-z])([A-Za-z]{2})(?![A-Za-z])", text):
        token = match.group(1)
        code = token.upper()
        if code not in _US_NAMES or code == "US":
            continue
        if token.isupper():
            strong.append(code)
        elif listy:
            weak.append(code)
    for code in strong:
        add(code)
    clear = [code for code in weak if code not in _AMBIGUOUS]
    if clear or len(weak) >= 2:
        for code in weak:
            add(code)
    else:
        for code in clear:
            add(code)
    if re.search(r"\bd\.?\s*c\.?\b", text, re.IGNORECASE) and re.search(r"\bwashington\b|\bdc\b", text, re.IGNORECASE):
        add("DC")
    if re.search(r"\bwashington,?\s+d\.?c\.?\b", text, re.IGNORECASE):
        without = re.sub(r"\bwashington,?\s+d\.?c\.?\b", " ", text, flags=re.IGNORECASE)
        if not re.search(r"\bwashington\b", without, re.IGNORECASE) and "WA" in found:
            found = [code for code in found if code != "WA"]
        add("DC")
    return found


def _user_states(cfg: dict[str, Any]) -> set[str]:
    states: set[str] = set()
    home = normalize_state(str(cfg.get("home_state") or ""))
    if home:
        states.add(home)
    for item in _string_list(cfg.get("allowed_states")):
        code = normalize_state(item)
        if code:
            states.add(code)
    return states


def _flag_false(cfg: dict[str, Any], explicit: set[str], key: str) -> bool:
    return key in explicit and cfg.get(key) is False


def _is_referred(job: dict[str, Any], flag: bool) -> bool:
    if flag:
        return True
    for key in ("referred", "recruiter_invited"):
        if _truthy(job.get(key)):
            return True
    source = str(job.get("source") or "").strip().casefold()
    return source in {"referral", "recruiter", "recruiter-invited"}


def _truthy(value: Any) -> bool:
    if value is True:
        return True
    if isinstance(value, str) and value.strip().casefold() in {"1", "true", "yes", "referred", "invited", "recruiter-invited"}:
        return True
    return False


def _same_employer(job: dict[str, Any], app: dict[str, Any]) -> bool:
    left = normalize_company(str(job.get("company") or ""))
    right = normalize_company(str(app.get("company") or ""))
    if left and right:
        return left == right or left.startswith(right + " ") or right.startswith(left + " ")
    return False


def _job_host(job: dict[str, Any]) -> str:
    url = str(job.get("url") or job.get("source_url") or "")
    host = urlparse(url).netloc.casefold()
    if host.startswith("www."):
        host = host[4:]
    if any(marker in host for marker in _ATS_HOSTS):
        return ""
    return host


def _latest_day(app: dict[str, Any]) -> date | None:
    found: list[date] = []
    for key in ("created_at", "updated_at", "submitted_at"):
        day = parse_date(str(app.get(key) or ""))
        if day:
            found.append(day)
    return max(found) if found else None


def _pack_day(pack: dict[str, Any]) -> tuple[date | None, str]:
    raw_provenance = pack.get("provenance")
    provenance = raw_provenance if isinstance(raw_provenance, dict) else {}
    for raw in (pack.get("created_at"), provenance.get("assembled_at"), pack.get("assembled_at")):
        text = str(raw or "").strip()
        day = parse_date(text)
        if day:
            return day, text
    return None, ""


def _posting_text(job: dict[str, Any], extra: str) -> str:
    parts = [str(job.get(key) or "") for key in ("title", "location", "description", "requirements", "raw_text")]
    if extra:
        parts.append(_plain(extra) if "<" in extra else extra)
    return "\n".join(parts)


def _plain(html: str) -> str:
    text = re.sub(r"(?is)<(script|style|noscript|template)\b[^>]*>.*?</\1>", " ", html or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text)


def _closed_phrase(text: str) -> str:
    folded = (text or "").casefold()
    for phrase in _CLOSED_PHRASES:
        if phrase in folded:
            return phrase
    return ""


def _first_date(text: str) -> date | None:
    match = re.search(_DATE_PAT, text or "", re.IGNORECASE)
    if not match:
        return None
    return parse_date(match.group(0))


def _month_number(token: str) -> int:
    key = token.casefold().rstrip(".")
    if key in _MONTHS:
        return _MONTHS[key]
    return _MONTHS.get(key[:3], 0)


def _ymd(month: int, day: int, year: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _structured_location_snippet(value: dict[str, Any]) -> str | None:
    parts: list[str] = []
    for nested_key in ("name", "address"):
        nested = value.get(nested_key) if isinstance(value.get(nested_key), dict) else None
        if nested:
            inner = _structured_location_snippet(nested)
            if inner:
                parts.append(inner)
    key_map = (
        ("city", "addressLocality", "locality"),
        ("state", "province", "addressRegion", "administrativeArea", "region"),
        ("country", "addressCountry", "countryName"),
    )
    for keys in key_map:
        for key in keys:
            item = value.get(key)
            if isinstance(item, str) and item.strip():
                parts.append(item.strip())
                break
            if isinstance(item, dict):
                inner = _structured_location_snippet(item)
                if inner:
                    parts.append(inner)
                    break
    if value.get("remote") is True or str(value.get("remote") or "").strip().casefold() in {"true", "yes", "remote"}:
        parts.insert(0, "Remote")
    if parts:
        return ", ".join(parts)
    return None


def _has_unreadable_structured_location(value: Any) -> bool:
    if isinstance(value, dict):
        return _structured_location_snippet(value) is None
    if isinstance(value, list):
        return any(_has_unreadable_structured_location(item) for item in value)
    return False


def _job_has_unreadable_structured_location(job: dict[str, Any]) -> bool:
    return any(
        _has_unreadable_structured_location(job.get(key))
        for key in ("location", "locations", "job_location")
    )


def _stringify_location(value: Any) -> list[str]:
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    if isinstance(value, dict):
        snippet = _structured_location_snippet(value)
        return [snippet] if snippet else []
    if isinstance(value, list):
        # Plain strings keep the historical join ("Austin", "TX" -> "Austin, TX").
        # Structured entries become their own snippets so each one is evaluated.
        out: list[str] = []
        plain: list[str] = []
        for item in value:
            if isinstance(item, (dict, list)):
                if plain:
                    out.append(", ".join(plain))
                    plain = []
                out.extend(_stringify_location(item))
                continue
            text = str(item).strip()
            if text:
                plain.append(text)
        if plain:
            out.append(", ".join(plain))
        return out
    return []


def _term_list(value: Any) -> list[str]:
    if isinstance(value, str):
        items = [part.strip() for part in value.split(",")]
    elif isinstance(value, list):
        items = [str(part).strip() for part in value]
    else:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if len(item) < 2 or item.casefold() in seen:
            continue
        seen.add(item.casefold())
        out.append(item)
    return out


def _string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    if isinstance(value, list):
        return [str(part).strip() for part in value if str(part).strip()]
    return []


def _parse_setting_int(value: Any) -> int | None:
    """An integer setting, or None when the value is not one.

    Booleans are not numbers. Numeric strings such as ``"3"`` and ``"0"`` are.
    """
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        return None
    if isinstance(value, int):
        return value
    text = value.strip()
    if re.fullmatch(r"[+-]?\d+", text):
        return int(text)
    return None


def _phrase_found(phrase: str, text: str) -> bool:
    needle = phrase.strip()
    if len(needle) < 2 or not text:
        return False
    pattern = re.compile(r"(?<![A-Za-z0-9])" + re.escape(needle) + r"(?![A-Za-z0-9])", re.IGNORECASE)
    return pattern.search(text) is not None


def _term_spans(term: str, text: str) -> list[dict[str, str]]:
    pattern = re.compile(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", re.IGNORECASE)
    found: list[dict[str, str]] = []
    for match in pattern.finditer(text or ""):
        left = max(0, match.start() - 40)
        right = min(len(text), match.end() + 40)
        context = re.sub(r"\s+", " ", text[left:right]).strip()
        found.append({"matched": match.group(0), "context": context})
    return found


def _pdf_pages(path: Path) -> tuple[list[str], str]:
    try:
        from pypdf import PdfReader
    except ImportError:
        return [], "pypdf is not installed"
    try:
        reader = PdfReader(str(path))
        return [(page.extract_text() or "") for page in reader.pages], ""
    except Exception as exc:
        return [], str(exc)
