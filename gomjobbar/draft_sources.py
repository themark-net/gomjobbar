"""Roles and saved answers that match one posting.

The tailored draft is built from these, not from the whole journal.
Opaque ids (Workday option values) are not answers.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from .term_scan import answer_is_restricted, text_has_banned_term

_WORD = re.compile(r"[a-z0-9+#]{4,}")
_OPAQUE = re.compile(r"^[0-9a-f-]{16,}$", re.I)
_STOP = {
    "with",
    "from",
    "this",
    "that",
    "your",
    "have",
    "will",
    "role",
    "team",
    "work",
    "years",
    "experience",
    "using",
    "including",
}
_TRIVIAL = {"yes", "no", "true", "false", "y", "n", "on"}


def draft_context(journal: dict[str, Any] | None, job: dict[str, Any] | None) -> dict[str, Any]:
    journal = journal or {}
    job = job or {}
    roles = matching_roles(journal, job)
    answers = matching_answers(journal, job)
    skills = matching_skill_names(journal, job)
    lines = [
        "Use only these matching roles and saved answers.",
        "Do not invent other employers, projects, or skills.",
    ]
    # Journal and private records stay out of model context (Decision 0034).
    # `roles` is the visible cap. The scan uses every match, including hidden
    # roles that did not fit in that cap. Swapping the scan to `roles` would
    # let a private role with a restricted term through.
    shown = [exp for exp in roles if draft_visible(exp)]
    scan_roles = _ranked_role_matches(journal, job)
    matched_projects = _matching_projects(journal, job, visible_only=False)
    projects = [proj for proj in matched_projects if draft_visible(proj)][:4]
    if shown:
        lines.append("\nMatching roles:")
        for exp in shown:
            lines.append(_role_line(exp))
    elif not projects:
        lines.append("\nNo journal role matches this posting.")
    if projects:
        lines.append("\nMatching projects:")
        for proj in projects:
            lines.append(_project_line(proj))
    if skills:
        lines.append("\nSkills already in the journal and named by the posting: " + ", ".join(skills))
    if answers:
        lines.append("\nSaved answers for this posting:")
        for answer in answers:
            lines.append(f"- {answer['label']}: {answer['value']}")
    text = "\n".join(lines).strip()
    return {
        "roles": shown,
        "answers": answers,
        "skills": skills,
        "text": text,
        "restricted_source": model_input_restricted_source(
            scan_roles, answers, skills, matched_projects
        ),
    }


def model_input_restricted_source(
    roles: list[dict[str, Any]],
    answers: list[dict[str, str]],
    skills: list[str],
    projects: list[dict[str, Any]] | None = None,
) -> str:
    """Scan journal text before it can reach a model (Decision 0030).

    Returns "model_input" when a matching role, project, skill, or saved
    answer is restricted. Hidden records are included: a private role or
    project still blocks, and no model call is made.
    """
    parts = [_role_line(exp) for exp in roles]
    parts.extend(_role_blob(exp) for exp in roles)
    parts.extend(skills)
    parts.extend(f"{row['label']}: {row['value']}" for row in answers)
    for proj in projects or []:
        if not isinstance(proj, dict):
            continue
        parts.append(_project_line(proj))
        parts.append(_project_blob(proj))
    for part in parts:
        if part and text_has_banned_term(part):
            return "model_input"
    return ""


def append_role(journal: dict[str, Any], *, title: str, company: str = "") -> dict[str, Any]:
    """Add one role to the journal. Same title and company is left as-is."""
    clean_title = " ".join((title or "").split())
    clean_company = " ".join((company or "").split())
    if len(clean_title) < 2:
        return {"ok": False, "error": "Name the role."}
    experiences = [row for row in (journal.get("experiences") or []) if isinstance(row, dict)]
    for exp in experiences:
        same_title = str(exp.get("title") or "").strip().lower() == clean_title.lower()
        same_company = str(exp.get("company") or "").strip().lower() == clean_company.lower()
        if same_title and same_company:
            return {"ok": True, "created": False}
    experiences.append(
        {
            "title": clean_title,
            "company": clean_company,
            "current": True,
            "description": "",
            "achievements": [],
            "skills": [],
        }
    )
    journal["experiences"] = experiences
    return {"ok": True, "created": True}


def role_needs_sentence(exp: dict[str, Any] | None) -> bool:
    """True when a role has no description, achievement, or story part."""
    if not isinstance(exp, dict):
        return False
    if str(exp.get("description") or "").strip():
        return False
    if any(str(exp.get(key) or "").strip() for key in ("situation", "action", "outcome")):
        return False
    return not any(str(item).strip() for item in (exp.get("achievements") or []))


def first_role_needing_sentence(journal: dict[str, Any] | None, job: dict[str, Any] | None) -> dict[str, Any] | None:
    """The first matching role that still has no sentence.

    Returns nothing when any matching role already has a description or an achievement.
    """
    roles = [exp for exp in matching_roles(journal or {}, job or {}) if draft_visible(exp)]
    if not roles or any(not role_needs_sentence(exp) for exp in roles):
        return None
    return roles[0]


def set_role_sentence(
    journal: dict[str, Any],
    *,
    title: str,
    company: str = "",
    sentence: str,
) -> dict[str, Any]:
    """Store one sentence on the matching role's description."""
    text = " ".join((sentence or "").split())
    if len(text) < 8:
        return {"ok": False, "error": "Add a sentence about what you did."}
    want_title = " ".join((title or "").split()).lower()
    want_company = " ".join((company or "").split()).lower()
    for exp in journal.get("experiences") or []:
        if not isinstance(exp, dict):
            continue
        same_title = str(exp.get("title") or "").strip().lower() == want_title
        same_company = str(exp.get("company") or "").strip().lower() == want_company
        if same_title and same_company:
            exp["description"] = text
            return {"ok": True}
    return {"ok": False, "error": "That role is not on the journal."}


def _ranked_role_matches(journal: dict[str, Any], job: dict[str, Any]) -> list[dict[str, Any]]:
    """Every experience that shares words with the posting, best overlap first.

    Hidden roles stay in this list. The restricted scan reads them even when
    they are not one of the six drafted roles.
    """
    posting = _tokens(_posting_text(job)) - _STOP
    if not posting:
        return []
    ranked: list[tuple[int, dict[str, Any]]] = []
    for exp in journal.get("experiences") or []:
        if not isinstance(exp, dict):
            continue
        overlap = _tokens(_role_blob(exp)) & posting
        if not overlap:
            continue
        ranked.append((len(overlap), exp))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [exp for _, exp in ranked]


def matching_roles(journal: dict[str, Any], job: dict[str, Any]) -> list[dict[str, Any]]:
    """Visible matches, best first, at most six.

    Hidden roles are dropped before the cap (Decision 0034). A private role
    cannot push a visible role out of the resume, the context roles, or
    draft_roles.
    """
    visible = [exp for exp in _ranked_role_matches(journal, job) if draft_visible(exp)]
    return visible[:6]


def matching_answers(journal: dict[str, Any], job: dict[str, Any]) -> list[dict[str, str]]:
    posting = _posting_text(job).lower()
    posting_tokens = _tokens(posting) - _STOP
    url = str(job.get("source_url") or job.get("url") or "").strip()
    host = ""
    if url:
        try:
            host = (urlparse(url).hostname or "").lower()
        except Exception:
            host = ""
    rows: list[dict[str, str]] = []
    seen: set[str] = set()

    def add(label: Any, value: Any, *, force: bool = False) -> None:
        clean_label = " ".join(str(label or "").split())[:180]
        clean_value = " ".join(str(value or "").split())[:500]
        if not clean_label or not clean_value:
            return
        if clean_value.lower() in _TRIVIAL or _OPAQUE.match(clean_value):
            return
        if answer_is_restricted(clean_label, clean_value):
            return
        key = clean_label.lower()
        if key in seen:
            return
        mentioned = force or key in posting or bool(_tokens(clean_label) & posting_tokens)
        if not mentioned:
            return
        seen.add(key)
        rows.append({"label": clean_label, "value": clean_value})

    for app in journal.get("applications") or []:
        if not isinstance(app, dict) or not _application_matches(app, url, host):
            continue
        for page in app.get("pages") or []:
            if not isinstance(page, dict):
                continue
            for field in page.get("fields") or []:
                if isinstance(field, dict):
                    add(field.get("label"), field.get("value"), force=True)
    for fill in journal.get("field_fills") or []:
        if isinstance(fill, dict):
            add(fill.get("label"), fill.get("value"))
    return rows[:12]


def matching_skill_names(journal: dict[str, Any], job: dict[str, Any]) -> list[str]:
    posting = _posting_text(job).lower()
    names: list[str] = []
    seen: set[str] = set()
    raw_skills = journal.get("skills") or []
    if not isinstance(raw_skills, list):
        return []
    for raw in raw_skills:
        name = raw.get("name") if isinstance(raw, dict) else raw
        clean = " ".join(str(name or "").split())
        key = clean.lower()
        if len(key) < 2 or key in seen:
            continue
        if key in posting:
            seen.add(key)
            names.append(clean)
    return names[:12]


def _application_matches(app: dict[str, Any], url: str, host: str) -> bool:
    if not url and not host:
        return False
    urls = {str(app.get("url") or "").strip()}
    for page in app.get("pages") or []:
        if isinstance(page, dict):
            urls.add(str(page.get("url") or "").strip())
    if url and url in urls:
        return True
    return bool(host) and str(app.get("host") or "").lower() == host


def _role_line(exp: dict[str, Any]) -> str:
    title = str(exp.get("title") or "Role").strip()
    company = str(exp.get("company") or "").strip()
    header = title + (f" at {company}" if company else "")
    story = [
        f"{key}: {text}"
        for key in ("situation", "action", "outcome")
        if (text := str(exp.get(key) or "").strip())
    ]
    achs = [str(item).strip() for item in (exp.get("achievements") or []) if str(item).strip()]
    legacy = "; ".join(achs) if achs else str(exp.get("description") or "").strip()
    parts = ["; ".join(story)] if story else []
    if legacy:
        parts.append(legacy)
    body = ". ".join(parts)
    return f"• {header}: {body}" if body else f"• {header}"


def _role_blob(exp: dict[str, Any]) -> str:
    skills = []
    for raw in exp.get("skills") or []:
        skills.append(raw if isinstance(raw, str) else str((raw or {}).get("name") or ""))
    return " ".join(
        [
            str(exp.get("title") or ""),
            str(exp.get("company") or ""),
            str(exp.get("description") or ""),
            str(exp.get("situation") or ""),
            str(exp.get("action") or ""),
            str(exp.get("outcome") or ""),
            " ".join(str(item) for item in (exp.get("achievements") or [])),
            " ".join(skills),
        ]
    )


def _posting_text(job: dict[str, Any]) -> str:
    return "\n".join(str(job.get(key) or "") for key in ("title", "company", "description", "requirements"))


def _tokens(text: str) -> set[str]:
    return set(_WORD.findall((text or "").lower()))


_DRAFT_VISIBLE = frozenset({"", "resume", "public"})


def draft_visible(record: dict[str, Any] | None) -> bool:
    """True when a record may be drafted.

    Resume, public, and unset stay visible. Journal and private stay out.
    Surrounding space and case do not matter. A non-string visibility
    (false, 0) is hidden. Missing visibility stays visible.
    """
    if not isinstance(record, dict):
        return False
    value = record.get("visibility")
    if value is None:
        return True
    if not isinstance(value, str):
        return False
    return value.strip().casefold() in _DRAFT_VISIBLE


def matching_projects(journal: dict[str, Any], job: dict[str, Any]) -> list[dict[str, Any]]:
    """Resume/public projects that share words with the posting, best first."""
    return [proj for proj in _matching_projects(journal, job, visible_only=False) if draft_visible(proj)]


def _matching_projects(
    journal: dict[str, Any], job: dict[str, Any], *, visible_only: bool
) -> list[dict[str, Any]]:
    """Projects that share words with the posting, best first.

    The restricted scan passes visible_only=False so a private project can
    still block. Draft text uses the visible subset.
    """
    posting = _tokens(_posting_text(job)) - _STOP
    if not posting:
        return []
    ranked: list[tuple[int, dict[str, Any]]] = []
    for proj in journal.get("projects") or []:
        if not isinstance(proj, dict):
            continue
        if visible_only and not draft_visible(proj):
            continue
        overlap = _tokens(_project_blob(proj)) & posting
        if overlap:
            ranked.append((len(overlap), proj))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [proj for _, proj in ranked]


def _project_blob(proj: dict[str, Any]) -> str:
    return " ".join(
        str(proj.get(key) or "")
        for key in ("name", "summary", "scope", "description", "situation", "action", "outcome")
    )


def _project_line(proj: dict[str, Any]) -> str:
    name = str(proj.get("name") or "Project").strip() or "Project"
    story = [
        f"{key}: {text}"
        for key in ("situation", "action", "outcome")
        if (text := str(proj.get(key) or "").strip())
    ]
    parts = ["; ".join(story).rstrip(".")] if story else []
    summary = str(proj.get("summary") or "").strip().rstrip(".")
    if summary:
        parts.append(summary)
    body = ". ".join(parts) + ("." if parts else "")
    return f"• {name}: {body}" if body else f"• {name}"
