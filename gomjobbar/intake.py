"""Job intake: URL fetcher (JSON-LD + public ATS HTML) and career-ops pipeline discovery.

These feed assess/synthesize/tailor. Lightweight (core deps only).
`parse_job_posting` does no I/O. `load_job_from_url` fetches, then calls it.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlparse

from .config import CONFIG

_SKIP_TAGS = {"script", "style", "noscript", "svg", "template"}
_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
_POSTING_SIGNALS = (
    "you will",
    "we are looking",
    "we're looking",
    "responsibilities",
    "qualifications",
    "about the role",
    "experience with",
    "on-call",
    "on call",
)
_AUTH_PHRASES = (
    "sign in",
    "log in",
    "forgot password",
    "create an account",
    "verify you are human",
    "access denied",
    "authentication required",
    "enter your password",
)
_BOILERPLATE_TITLES = {
    "sign in",
    "signin",
    "log in",
    "login",
    "log-in",
    "sign-in",
    "please sign in",
    "please log in",
    "sign in to continue",
    "log in to continue",
    "sign in to your account",
    "log in to your account",
    "authentication required",
    "access denied",
    "attention required",
    "just a moment",
    "please wait",
    "loading",
    "verify you are human",
    "page not found",
    "not found",
    "forbidden",
    "error",
    "untitled",
    "job application",
    "careers",
    "jobs",
    "apply",
    "403 forbidden",
    "401 unauthorized",
}
_Want = Callable[[str, dict[str, str]], bool]


def http_job_url(url: str) -> bool:
    """True for http(s) URLs with a host. javascript: and other schemes are false."""
    parsed = urlparse((url or "").strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def title_is_boilerplate(title: str) -> bool:
    """True when the title is empty, untitled, or only a login/wall label."""
    raw = (title or "").strip()
    if not raw or raw.casefold().startswith("(untitled"):
        return True
    norm = re.sub(r"\s+", " ", raw).strip().casefold().strip(" .!?:")
    if norm in _BOILERPLATE_TITLES:
        return True
    parts = [part.strip(" .!?:") for part in re.split(r"\s*[|/:\-]\s*", norm) if part.strip()]
    return bool(parts) and all(part in _BOILERPLATE_TITLES for part in parts)


def description_is_authwall(description: str) -> bool:
    """True when the text is a login or empty-wall prompt, not a posting.

    A real posting that says what you will do is kept. Two login phrases in a
    short body, or one phrase in a very short body, is not a job.
    """
    folded = re.sub(r"\s+", " ", description or "").strip().casefold()
    if not folded or any(signal in folded for signal in _POSTING_SIGNALS):
        return False
    hits = sum(1 for phrase in _AUTH_PHRASES if phrase in folded)
    if hits >= 2 and len(folded) < 800:
        return True
    return hits >= 1 and len(folded) < 80


def _html_to_text(value: str) -> str:
    if not value:
        return ""
    text = re.sub(r"(?is)<(script|style|noscript|template)\b[^>]*>.*?</\1>", " ", value)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def _attr_map(attrs: list[tuple[str, str | None]]) -> dict[str, str]:
    return {key.lower(): value or "" for key, value in attrs}


def _classes(attrs: dict[str, str]) -> set[str]:
    return set(attrs.get("class", "").split())


class _RegionText(HTMLParser):
    """Visible text of the first element that matches. Skips script and style."""

    def __init__(self, want: _Want) -> None:
        super().__init__(convert_charrefs=True)
        self._want = want
        self._skip = 0
        self._capture = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in _SKIP_TAGS:
            self._skip += 1
            if self._capture:
                self._capture += 1
            return
        if tag in _VOID_TAGS:
            return
        if self._capture:
            self._capture += 1
            return
        if self._skip:
            return
        if self._want(tag, _attr_map(attrs)):
            self._capture = 1

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in _VOID_TAGS:
            return
        if tag in _SKIP_TAGS and self._skip:
            self._skip -= 1
            if self._capture:
                self._capture -= 1
            return
        if self._capture:
            self._capture -= 1

    def handle_data(self, data: str) -> None:
        if self._capture and not self._skip:
            text = data.strip()
            if text:
                self.parts.append(text)


def _region_text(html: str, want: _Want) -> str:
    parser = _RegionText(want)
    try:
        parser.feed(html)
    except Exception:
        return ""
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()


def _meta_content(html: str, *, prop: str = "", name: str = "") -> str:
    found = ""

    class _Meta(HTMLParser):
        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            nonlocal found
            if found or tag.lower() != "meta":
                return
            mapped = _attr_map(attrs)
            if prop and mapped.get("property", "").casefold() == prop:
                found = mapped.get("content", "")
            elif name and mapped.get("name", "").casefold() == name:
                found = mapped.get("content", "")

    try:
        _Meta().feed(html)
    except Exception:
        return ""
    return unescape(found).strip()


def _strip_hidden(html: str) -> str:
    return re.sub(r"(?is)<(script|style|noscript|template)\b[^>]*>.*?</\1>", " ", html)


def _is_job_type(value: Any) -> bool:
    if isinstance(value, list):
        return any(str(item) in {"JobPosting", "Job"} for item in value)
    return str(value or "") in {"JobPosting", "Job"}


def _as_text(value: Any) -> str:
    if isinstance(value, list):
        return " ".join(str(part) for part in value if part)
    if isinstance(value, dict):
        return str(value.get("text") or value.get("name") or "")
    return str(value or "")


def _org_name(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("name") or "").strip()
    if isinstance(value, str):
        return value.strip()
    return ""


def _json_ld_blocks(html: str) -> list[Any]:
    blocks: list[Any] = []
    pattern = re.compile(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        re.DOTALL | re.IGNORECASE,
    )
    for match in pattern.finditer(html):
        try:
            blocks.append(json.loads(match.group(1).strip()))
        except Exception:
            continue
    return blocks


def _from_json_ld(html: str) -> dict[str, str]:
    title = ""
    description = ""
    requirements = ""
    company = ""
    page_url = ""
    for data in _json_ld_blocks(html):
        candidates = data if isinstance(data, list) else [data]
        if isinstance(data, dict) and "@graph" in data:
            candidates = data["@graph"]
        for item in candidates:
            if not isinstance(item, dict) or not _is_job_type(item.get("@type")):
                continue
            found_title = _as_text(item.get("title")).strip()
            if found_title:
                title = found_title
            desc = _as_text(item.get("description"))
            if desc and len(desc) > len(description):
                description = desc
            qual = item.get("qualifications") or item.get("educationRequirements") or ""
            qual_text = _as_text(qual)
            if qual_text and len(qual_text) > len(requirements):
                requirements = qual_text
            if not requirements:
                skills = _as_text(item.get("skills"))
                if skills:
                    requirements = skills
            found_company = _org_name(item.get("hiringOrganization"))
            if found_company:
                company = found_company
            found_url = str(item.get("url") or "").strip()
            if http_job_url(found_url):
                page_url = found_url
            if title and description:
                break
    return {
        "title": title,
        "description": description,
        "requirements": requirements,
        "company": company,
        "url": page_url,
    }


def posting_facts(html: str) -> dict[str, str]:
    """Location and date strings from JSON-LD or a Workday blob. Empty when absent.

    These fields are optional. A page with no location or dates still parses.
    """
    facts = {"location": "", "date_posted": "", "deadline": ""}
    for data in _json_ld_blocks(html or ""):
        candidates = data if isinstance(data, list) else [data]
        if isinstance(data, dict) and "@graph" in data:
            candidates = data["@graph"]
        for item in candidates:
            if not isinstance(item, dict) or not _is_job_type(item.get("@type")):
                continue
            _copy_fact(facts, "location", _jsonld_location(item))
            _copy_fact(facts, "date_posted", str(item.get("datePosted") or ""))
            _copy_fact(facts, "deadline", str(item.get("validThrough") or ""))
    info = _workday_info(html or "")
    if info:
        _copy_fact(facts, "location", _workday_location(info))
        _copy_fact(facts, "date_posted", str(info.get("startDate") or info.get("postedOn") or ""))
        _copy_fact(facts, "deadline", str(info.get("endDate") or info.get("closeDate") or ""))
    return facts


def _copy_fact(facts: dict[str, str], key: str, value: str) -> None:
    text = _html_to_text(value).strip()
    if text and not facts.get(key):
        facts[key] = text


def _jsonld_location(item: dict[str, Any]) -> str:
    parts: list[str] = []
    parts.extend(_place_bits(item.get("jobLocation")))
    parts.extend(_place_bits(item.get("applicantLocationRequirements")))
    kind = str(item.get("jobLocationType") or "")
    if "TELECOMMUTE" in kind.upper() and "Remote" not in parts:
        parts.append("Remote")
    deduped: list[str] = []
    for part in parts:
        if part and part not in deduped:
            deduped.append(part)
    return ", ".join(deduped)


def _place_bits(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        bits: list[str] = []
        for item in value:
            bits.extend(_place_bits(item))
        return bits
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if not isinstance(value, dict):
        return []
    raw_address = value.get("address")
    address = raw_address if isinstance(raw_address, dict) else value
    bits = []
    for key in (
        "addressLocality",
        "addressRegion",
        "addressCountry",
        "name",
        "city",
        "region",
        "country",
        "descriptor",
    ):
        text = str(address.get(key) or "").strip()
        if text and text not in bits:
            bits.append(text)
    return bits


def _workday_info(html: str) -> dict[str, Any] | None:
    blob = _object_with_key(html, "jobPostingInfo")
    if not blob:
        return None
    info = _dig(blob, "jobPostingInfo")
    return info if isinstance(info, dict) else None


def _workday_location(info: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ("location", "locations", "additionalLocations"):
        parts.extend(_place_bits(info.get(key)))
    deduped: list[str] = []
    for part in parts:
        if part and part not in deduped:
            deduped.append(part)
    return ", ".join(deduped)


def _balanced_object(text: str, start: int) -> str | None:
    if start < 0 or start >= len(text) or text[start] != "{":
        return None
    depth = 0
    in_str = False
    escape = False
    for index in range(start, len(text)):
        char = text[index]
        if in_str:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_str = False
            continue
        if char == '"':
            in_str = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


def _object_with_key(html: str, key: str) -> dict[str, Any] | None:
    needle = f'"{key}"'
    cursor = 0
    while True:
        found = html.find(needle, cursor)
        if found < 0:
            return None
        search_from = found
        window = max(0, found - 20000)
        for _ in range(6):
            brace = html.rfind("{", window, search_from)
            if brace < 0:
                break
            raw = _balanced_object(html, brace)
            if raw and needle in raw:
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    search_from = brace
                    continue
                if isinstance(data, dict):
                    return data
            search_from = brace
        cursor = found + len(needle)


def _dig(data: Any, key: str) -> Any:
    if isinstance(data, dict):
        if key in data:
            return data[key]
        for value in data.values():
            found = _dig(value, key)
            if found is not None:
                return found
    elif isinstance(data, list):
        for item in data:
            found = _dig(item, key)
            if found is not None:
                return found
    return None


def _greenhouse_fields(html: str) -> dict[str, str]:
    title = _region_text(html, lambda tag, attrs: tag == "h1" and "app-title" in _classes(attrs))
    if not title:
        title = _region_text(html, lambda tag, attrs: tag == "h1")
    description = _region_text(html, lambda tag, attrs: "job__description" in _classes(attrs))
    if len(description) < 40:
        description = _region_text(
            html, lambda tag, attrs: attrs.get("id") in {"content", "app_body"}
        )
    company = ""
    match = re.search(r"Job Application for (.+?) at (.+)$", _region_text(html, lambda tag, _a: tag == "title"), re.I)
    if match:
        if title_is_boilerplate(title):
            title = match.group(1).strip()
        company = match.group(2).strip()
    return {"title": title, "description": description, "company": company}


def _img_alt(html: str, class_name: str) -> str:
    found = ""

    class _Img(HTMLParser):
        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            nonlocal found
            if found or tag.lower() != "img":
                return
            mapped = _attr_map(attrs)
            if class_name in _classes(mapped):
                found = mapped.get("alt", "")

    try:
        _Img().feed(html)
    except Exception:
        return ""
    return unescape(found).strip()


def _lever_fields(html: str) -> dict[str, str]:
    title = _region_text(html, lambda tag, attrs: tag == "h2")
    description = _region_text(html, lambda tag, attrs: attrs.get("data-qa") == "job-description")
    if len(description) < 40:
        description = _region_text(html, lambda tag, attrs: "posting-page" in _classes(attrs))
    company = _meta_content(html, prop="og:site_name") or _img_alt(html, "main-header-logo")
    return {"title": title, "description": description, "company": company}


def _ashby_fields(html: str) -> dict[str, str]:
    title = ""
    description = ""
    company = ""
    for key in ("descriptionPlain", "descriptionPlainText", "descriptionHtml"):
        blob = _object_with_key(html, key)
        if not blob:
            continue
        node = _dig(blob, key)
        holder = blob
        parent = _dict_with(blob, key)
        if isinstance(parent, dict):
            holder = parent
        title = str(holder.get("title") or "").strip()
        description = _as_text(node)
        org = holder.get("organization") if isinstance(holder.get("organization"), dict) else blob.get("organization")
        company = _org_name(org) or str(holder.get("companyName") or "").strip()
        break
    if title_is_boilerplate(title):
        heading = _region_text(html, lambda tag, attrs: tag == "h1")
        if heading:
            title = heading
    if len(_html_to_text(description)) < 40:
        visible = _region_text(
            html,
            lambda tag, attrs: any(name.startswith("ashby-job-posting") for name in _classes(attrs)),
        )
        if len(visible) > len(description):
            description = visible
    og_title = _meta_content(html, prop="og:title")
    if " @ " in og_title:
        left, right = og_title.split(" @ ", 1)
        if title_is_boilerplate(title):
            title = left.strip()
        if not company:
            company = right.strip()
    return {"title": title, "description": description, "company": company}


def _dict_with(data: Any, key: str) -> dict[str, Any] | None:
    if isinstance(data, dict):
        if key in data:
            return data
        for value in data.values():
            found = _dict_with(value, key)
            if found is not None:
                return found
    elif isinstance(data, list):
        for item in data:
            found = _dict_with(item, key)
            if found is not None:
                return found
    return None


def _workday_fields(html: str) -> dict[str, str]:
    blob = _object_with_key(html, "jobPostingInfo")
    if not blob:
        return {}
    info = _dig(blob, "jobPostingInfo")
    if not isinstance(info, dict):
        return {}
    page_url = str(info.get("externalUrl") or "").strip()
    fields = {
        "title": str(info.get("title") or "").strip(),
        "description": str(info.get("jobDescription") or info.get("jobDescriptionHtml") or ""),
        "company": str(info.get("companyName") or "").strip(),
    }
    if http_job_url(page_url):
        fields["url"] = page_url
    return fields


def _host_fields(html: str, url: str) -> dict[str, str]:
    host = urlparse(url).netloc.casefold()
    if "greenhouse.io" in host:
        return _greenhouse_fields(html)
    if "lever.co" in host:
        return _lever_fields(html)
    if "ashbyhq.com" in host:
        return _ashby_fields(html)
    if "myworkdayjobs.com" in host or host.endswith("myworkday.com"):
        return _workday_fields(html)
    return {}


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip = 0
        self.title = ""
        self.h1 = ""
        self.parts: list[str] = []
        self._in_title = False
        self._in_h1 = False
        self._title_parts: list[str] = []
        self._h1_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in _SKIP_TAGS:
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "title":
            self._in_title = True
        elif tag == "h1":
            self._in_h1 = True

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in _SKIP_TAGS and self._skip:
            self._skip -= 1
            return
        if tag == "title":
            self._in_title = False
            if not self.title and self._title_parts:
                self.title = " ".join(self._title_parts)
        elif tag == "h1":
            self._in_h1 = False
            if not self.h1 and self._h1_parts:
                self.h1 = " ".join(self._h1_parts)

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        text = data.strip()
        if not text:
            return
        if self._in_title:
            self._title_parts.append(text)
        elif self._in_h1:
            self._h1_parts.append(text)
        else:
            self.parts.append(text)


def _generic_fields(html: str, url: str) -> dict[str, str]:
    visible_html = _strip_hidden(html)
    parser = _VisibleText()
    try:
        parser.feed(visible_html)
    except Exception:
        pass
    title = parser.h1 or parser.title
    description = ""
    lower_html = visible_html.lower()
    for cand in ("job-description", "jobdescription", "description", "posting", "content", "main"):
        start = lower_html.find(cand)
        if start == -1:
            continue
        window = visible_html[max(0, start - 50) : start + 8000]
        clean = _html_to_text(window)
        if len(clean) > len(description):
            description = clean[:6000]
        if len(description) > 1500:
            break
    if not description:
        description = " ".join(parser.parts)[:5000]
    if not str(title or "").strip():
        slug = urlparse(url).path.split("/")[-1].replace("-", " ").replace("_", " ").strip()
        letters = sum(1 for char in slug if char.isalpha())
        if letters >= 4 and len(slug) >= 8 and not title_is_boilerplate(slug):
            title = slug
    return {"title": title, "description": description}


def _description_unusable(description: str) -> bool:
    text = _html_to_text(description)
    return len(text) < 40 or description_is_authwall(text)


def _needs_more(fields: dict[str, str]) -> bool:
    title = _html_to_text(str(fields.get("title") or ""))
    return title_is_boilerplate(title) or _description_unusable(str(fields.get("description") or ""))


def _fill(base: dict[str, str], extra: dict[str, str]) -> dict[str, str]:
    merged = dict(base)
    for key in ("title", "description", "requirements", "company", "url"):
        incoming = str(extra.get(key) or "").strip()
        if not incoming:
            continue
        current = str(merged.get(key) or "").strip()
        if key == "title":
            incoming_text = _html_to_text(incoming)
            if not title_is_boilerplate(incoming_text) and (not current or title_is_boilerplate(current)):
                merged[key] = incoming
            elif not current:
                merged[key] = incoming
        elif key == "description":
            if _description_unusable(current) and not _description_unusable(incoming):
                merged[key] = incoming
            elif not current and description_is_authwall(_html_to_text(incoming)):
                # Keep a login wall so the thin check can refuse it. An empty
                # description would fail on length and hide a disabled wall check.
                merged[key] = incoming
        elif not current:
            merged[key] = incoming
    return merged


def posting_url_from_html(html: str) -> str:
    """http(s) posting URL from a canonical link, og:url, or JSON-LD. Empty if none."""
    patterns = (
        r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)',
        r'<link[^>]+href=["\']([^"\']+)["\'][^>]+rel=["\']canonical["\']',
        r'<meta[^>]+property=["\']og:url["\'][^>]+content=["\']([^"\']+)',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:url["\']',
    )
    for pattern in patterns:
        match = re.search(pattern, html or "", re.IGNORECASE)
        if not match:
            continue
        found = unescape(match.group(1)).strip()
        if http_job_url(found):
            return found
    return _from_json_ld(html or "").get("url") or ""


def parse_job_posting(html: str, url: str = "") -> Dict[str, Any]:
    """Turn posting HTML and a URL into a job dict. No network and no disk I/O.

    JSON-LD JobPosting wins when it has a real title and a description.
    Greenhouse, Lever, Ashby, and a Workday `jobPostingInfo` blob fill gaps
    on those public hosts. Script and style text is not a description.
    """
    page = html or ""
    page_url = (url or "").strip() or posting_url_from_html(page)
    fields = _from_json_ld(page)
    if _needs_more(fields) or not str(fields.get("company") or "").strip():
        fields = _fill(fields, _host_fields(page, page_url))
    if _needs_more(fields):
        fields = _fill(fields, _generic_fields(page, page_url))
    title = _html_to_text(str(fields.get("title") or ""))
    description = _html_to_text(str(fields.get("description") or ""))
    requirements = _html_to_text(str(fields.get("requirements") or ""))
    company = _html_to_text(str(fields.get("company") or ""))
    if title_is_boilerplate(company) or company.casefold() == title.casefold():
        company = ""
    if not requirements:
        for marker in ("requirements", "qualifications", "what you'll need", "you should have"):
            idx = description.lower().find(marker)
            if idx != -1 and idx > 200:
                requirements = description[idx : idx + 2500]
                description = description[:idx].strip()
                break
    found_url = str(fields.get("url") or "").strip()
    final_url = page_url if http_job_url(page_url) else found_url
    result: Dict[str, Any] = {
        "title": title.strip(),
        "description": description.strip(),
        "requirements": requirements.strip(),
        "raw_text": f"Title: {title}\n\n{description}\n\n{requirements}".strip(),
        "source_url": final_url,
        "url": final_url,
    }
    if company:
        result["company"] = company
    facts = posting_facts(page)
    for key in ("location", "date_posted", "deadline"):
        if facts.get(key) and not str(result.get(key) or "").strip():
            result[key] = facts[key]
    return result


def load_job_from_url(url: str) -> Dict[str, Any]:
    """
    Fetch a public job posting URL and return a normalized dict suitable for
    `synthesize_for_job` and `assess_job_fit`.

    Goal: Extract clean title + description/requirements text so we can
    identify matching skills, experiences, and raw_catches from the journal.

    This is intentionally lightweight (uses requests + stdlib HTML parsing).
    No new heavy dependencies. The parse step is `parse_job_posting` (no I/O).
    """
    if not http_job_url(url):
        raise RuntimeError(
            "Refusing a non-http URL. Paste JSON via --job or pass --html of a saved posting."
        )
    try:
        import requests
    except ImportError:
        raise RuntimeError(
            "The job URL helper requires the 'requests' package, which should already "
            "be installed as a core dependency. Try: pip install requests"
        )

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.google.com/",
    }

    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        html = resp.text
    except Exception as e:
        raise RuntimeError(f"Failed to fetch job URL {url}: {e}") from e

    return parse_job_posting(html, url)


def list_job_leads(journal: Dict[str, Any] | None) -> list[Dict[str, Any]]:
    """Read journal['job_leads'] as dict rows. Non-dicts skipped. (Decision 0016)."""
    leads = (journal or {}).get("job_leads") or []
    if not isinstance(leads, list):
        return []
    return [lead for lead in leads if isinstance(lead, dict)]


def lead_label(lead: Dict[str, Any], index: int | None = None) -> str:
    """Operator label: title @ company · source · load_status."""
    title = str(lead.get("title") or lead.get("job_title") or "(untitled)").strip()
    company = str(lead.get("company") or "").strip()
    source = str(lead.get("source") or "mailbox").strip()
    status = str(lead.get("load_status") or "").strip()
    if status == "success":
        status = "OK"
    core = f"{title}" + (f" @ {company}" if company else "")
    bits = [core]
    if source:
        bits.append(source)
    if status:
        bits.append(status)
    label = " · ".join(bits)
    if index is not None:
        return f"[{index}] {label}"
    return label


def saved_job_for_url(journal: Dict[str, Any] | None, url: str) -> Dict[str, Any] | None:
    """Fit-ready job from a description already stored for this URL. No fetch."""
    if not isinstance(journal, dict):
        return None
    target = (url or "").strip()
    if not target:
        return None
    found: list[Dict[str, Any]] = []
    for app in journal.get("applications") or []:
        if not isinstance(app, dict):
            continue
        urls = {str(app.get("url") or "").strip()}
        for page in app.get("pages") or []:
            if isinstance(page, dict):
                urls.add(str(page.get("url") or "").strip())
        if target in urls:
            found.append(app)
    for lead in journal.get("job_leads") or []:
        if not isinstance(lead, dict):
            continue
        if str(lead.get("source_url") or lead.get("url") or "").strip() == target:
            found.append(lead)
    usable = [row for row in found if len(str(row.get("description") or "").strip()) >= 40]
    if not usable:
        return None
    best = max(usable, key=lambda row: len(str(row.get("description") or "")))
    title = str(best.get("title") or "").strip() or target
    job: Dict[str, Any] = {
        "title": title,
        "description": str(best.get("description") or "").strip(),
        "source_url": target,
        "url": target,
        "load_status": "saved",
        "source": "saved",
    }
    if best.get("company"):
        job["company"] = best["company"]
    if best.get("requirements"):
        job["requirements"] = best["requirements"]
    return job


def job_payload_is_thin(job: Dict[str, Any] | None) -> bool:
    """True when title+description are too thin to treat as a usable posting.

    Untitled titles, titles that are only a login or wall label, and
    descriptions shorter than 40 characters are thin. Paste JSON or a saved
    posting instead of accepting the page.
    """
    if not job:
        return True
    title = str(job.get("title") or "").strip()
    desc = str(job.get("description") or "").strip()
    if title_is_boilerplate(title) or description_is_authwall(desc):
        return True
    return len(desc) < 40


def current_job_from_lead(
    lead: Dict[str, Any],
    fetched: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Promote a mailbox lead (+ optional fetch) to gj_current_job. Never empty."""
    job: Dict[str, Any] = {}
    for key in ("title", "company", "description", "requirements", "source_url", "url", "source", "load_status"):
        value = lead.get(key)
        if value:
            job[key] = value
    url = str(lead.get("source_url") or lead.get("url") or "").strip()
    if url:
        job["source_url"] = url
        job.setdefault("url", url)
    if fetched:
        for key, value in fetched.items():
            if value:
                job[key] = value
        if url:
            job["source_url"] = url
            job.setdefault("url", url)
    if not str(job.get("title") or "").strip():
        job["title"] = (
            str(lead.get("title") or lead.get("from_catch_subject") or "").strip()
            or "(untitled mailbox lead)"
        )
    job["from_mailbox_lead"] = True
    return job


def resolve_job_from_lead(
    lead: Dict[str, Any],
    *,
    fetch: bool = True,
    journal: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Load lead → current job. Use a saved description before any fetch.

    Returns dict with keys: job, ok, fetch_failed, thin, error.
    `job` is always a usable dict when the lead has a title or URL.
    """
    url = str(lead.get("source_url") or lead.get("url") or "").strip()
    saved = saved_job_for_url(journal, url) if url else None
    if saved is None:
        own = str(lead.get("description") or "").strip()
        own_title = str(lead.get("title") or "").strip()
        if len(own) >= 40 and own_title and not own_title.lower().startswith("(untitled"):
            saved = current_job_from_lead(lead, None)
            saved["load_status"] = "saved"
            saved["source"] = "saved"
    if saved is not None and not job_payload_is_thin(saved):
        saved["from_mailbox_lead"] = True
        return {"job": saved, "ok": True, "fetch_failed": False, "thin": False, "error": ""}
    fetched: Dict[str, Any] | None = None
    error = ""
    fetch_failed = False
    if fetch and url:
        try:
            fetched = load_job_from_url(url)
        except Exception as exc:
            fetch_failed = True
            error = str(exc)
    job = current_job_from_lead(lead, fetched)
    thin = job_payload_is_thin(job)
    if fetch_failed:
        job["load_status"] = "fetch_failed"
        if error:
            job["fetch_error"] = error[:200]
    elif fetched is not None:
        job["load_status"] = "thin" if thin else "success"
    return {
        "job": job,
        "ok": not fetch_failed and not thin,
        "fetch_failed": fetch_failed,
        "thin": thin,
        "error": error,
    }


def load_discovered_jobs_from_career_ops(career_ops_path: str | None = None) -> list[Dict[str, Any]]:
    """
    Read the career-ops "pipeline inbox" (data/pipeline.md) and return
    structured job entries for jobs that are still pending ("Offen", "Pending", etc.).

    Tertiary Jobs source (Decision 0016): mailbox journal job_leads are primary;
    URL/JSON paste is secondary; career-ops pipeline.md Discover is optional.
    We consume jobs career-ops already listed rather than duplicating scanners.

    Returns a list of dicts with at minimum:
        - url
        - company (best effort)
        - title (best effort, may be empty)
        - raw_line (original line from pipeline.md for traceability)

    This output can be fed directly into synthesize_for_job or processed further.
    """
    import re as _re  # local to avoid polluting

    if career_ops_path is None:
        career_ops_path = CONFIG.get("career_ops_path")

    if not career_ops_path:
        raise ValueError("career_ops_path not provided and CAREER_OPS_PATH not set in env/CONFIG")

    base = Path(career_ops_path).expanduser().resolve()
    pipeline_file = base / "data" / "pipeline.md"

    if not pipeline_file.exists():
        # Fallback for older layouts
        pipeline_file = base / "pipeline.md"

    if not pipeline_file.exists():
        return []

    content = pipeline_file.read_text(encoding="utf-8", errors="replace")

    # Look for the "open/pending" section. Common headers seen in career-ops:
    # ## Offen, ## Pending, ## Pendientes, ## Open, ## Unprocessed, ## Inbox
    section_pattern = _re.compile(
        r'##\s*(Offen|Pending|Pendientes|Open|Unprocessed|Inbox|Jobs|Pipeline)[^\n]*\n(.*?)(?=\n##|\Z)',
        _re.IGNORECASE | _re.DOTALL
    )

    match = section_pattern.search(content)
    if not match:
        # Fallback: find any pending-style list items anywhere in the file (for robustness if headers changed)
        pending_section = content
    else:
        pending_section = match.group(2)

    jobs: list[Dict[str, Any]] = []

    # Match lines like:
    # - [ ] https://example.com/job/123
    # - [ ] https://... | Company | Senior Role
    # - [ ] https://... | Company GmbH | Senior PM
    line_pattern = _re.compile(
        r'-\s*\[\s*[ x]?\s*\]\s*(?P<url>https?://[^\s|]+)(?:\s*\|\s*(?P<company>[^|]+))?(?:\s*\|\s*(?P<title>[^\n]+))?',
        _re.IGNORECASE
    )

    for line in pending_section.splitlines():
        line = line.strip()
        if not line or not line.startswith("-"):
            continue

        m = line_pattern.search(line)
        if not m:
            continue

        url = m.group("url").strip()
        company = (m.group("company") or "").strip() or None
        title = (m.group("title") or "").strip() or None

        # Clean up common artifacts
        if company:
            company = company.strip(" |")
        if title:
            title = title.strip(" |")

        jobs.append({
            "url": url,
            "company": company,
            "title": title,
            "raw_line": line,
            "source": "career-ops-pipeline",
        })

    return jobs
