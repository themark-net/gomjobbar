"""Optional experience graph on top of the journal (Decision 0032).

The journal stays raw JSON (Decision 0002). Skills still keep evidence (D-0004).
This module validates an optional, backward-compatible shape: skills, projects,
and contexts, with layer, depth, years, scope, integration role, adjacency,
evidence, and visibility. Experiences and projects may also carry an optional
situation, action, and outcome for a cover letter, and experiences may carry
visibility. Existing journals without those fields still load.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from .models import Context, Experience, JournalData, Project, Skill
from .term_scan import (
    review_warnings,
    text_has_banned_term,
    text_has_compensation_amount,
    text_has_level_wording,
)

SCHEMA_ID = "gomjobbar.experience/v1"

LAYERS = frozenset(
    {
        "hardware",
        "storage",
        "fs",
        "scheduler",
        "platform",
        "identity",
        "middleware",
        "app",
        "people",
    }
)
DEPTHS = frozenset(
    {
        "used",
        "configured",
        "supported",
        "designed",
        "built",
        "owned-end-to-end",
    }
)
VISIBILITY = frozenset({"public", "resume", "journal", "private"})
EVIDENCE_KINDS = frozenset({"", "pr", "commit", "link", "artifact"})
# Structured references (optional). Closed list of reference types.
REFERENCE_TYPES = frozenset({"pr", "repo", "readme", "release", "doc", "url"})
REFERENCE_FIELDS = ("type", "title", "url", "handle", "version", "summary", "date")
_REFERENCE_URL = re.compile(r"^https?://[^\s/]+(?:[/?#]\S*)?$")
_REFERENCE_HANDLE = re.compile(r"^@?[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")

# Known journal keys plus the optional experience-graph keys.
_ALLOWED_TOP = frozenset(
    {
        "schema",
        "user_key",
        "name",
        "email",
        "skills",
        "experiences",
        "education",
        "projects",
        "contexts",
        "references",
        "raw_linkedin",
        "raw_catches",
        "last_updated",
    }
)


def validate_experience_document(data: dict[str, Any]) -> dict[str, Any]:
    """Return ok/errors for a journal-shaped experience document.

    Does not write. Does not submit. Old journals with only skills and
    experiences are valid. Unknown layers, depths, visibility, or evidence
    kinds are errors. Negative years are errors.
    """
    errors: list[str] = []
    if not isinstance(data, dict):
        return {"ok": False, "errors": ["document must be a JSON object"]}

    data = copy.deepcopy(data)
    errors.extend(normalize_visibility_fields(data))

    unknown = sorted(k for k in data if k not in _ALLOWED_TOP)
    if unknown:
        errors.append("unknown top-level keys: " + ", ".join(unknown))

    schema = data.get("schema")
    if schema not in (None, "", SCHEMA_ID):
        errors.append(f"schema must be {SCHEMA_ID} when set")

    errors.extend(_check_references_raw(data))

    try:
        journal = JournalData.from_dict(str(data.get("user_key") or "user"), data)
    except Exception as exc:  # pydantic validation of the base shape
        errors.append(f"journal shape: {exc}")
        return {"ok": False, "errors": errors}

    for index, skill in enumerate(journal.skills):
        prefix = f"skills[{index}]"
        if not (skill.name or "").strip():
            errors.append(f"{prefix}: name is required")
        errors.extend(_check_layers(skill.layers, prefix))
        errors.extend(_check_depths(skill.depths, prefix))
        errors.extend(_check_visibility(skill.visibility, prefix))
        errors.extend(_check_years(skill.years_used, f"{prefix}.years_used"))
        errors.extend(_check_evidence(skill.evidence, prefix))
        errors.extend(_check_string_list(skill.adjacency, f"{prefix}.adjacency"))

    for index, project in enumerate(journal.projects):
        prefix = f"projects[{index}]"
        if not (project.name or "").strip():
            errors.append(f"{prefix}: name is required")
        errors.extend(_check_layers(project.layers, prefix))
        errors.extend(_check_visibility(project.visibility, prefix))
        errors.extend(_check_evidence(project.evidence, prefix))
        errors.extend(_check_string_list(project.adjacency, f"{prefix}.adjacency"))
        errors.extend(_check_string_list(project.skill_refs, f"{prefix}.skill_refs"))
        errors.extend(_check_string_list(project.context_refs, f"{prefix}.context_refs"))

    for index, context in enumerate(journal.contexts):
        prefix = f"contexts[{index}]"
        if not (context.name or "").strip():
            errors.append(f"{prefix}: name is required")
        errors.extend(_check_layers(context.layers, prefix))
        errors.extend(_check_visibility(context.visibility, prefix))
        errors.extend(_check_string_list(context.skill_refs, f"{prefix}.skill_refs"))

    for index, exp in enumerate(journal.experiences):
        prefix = f"experiences[{index}]"
        if not (exp.company or "").strip():
            errors.append(f"{prefix}: company is required")
        errors.extend(_check_visibility(exp.visibility, prefix))

    return {"ok": not errors, "errors": errors, "document": journal.to_dict() if not errors else None}


def scan_experience_text(text: str) -> dict[str, Any]:
    """Run the frozen B2 privacy scan on document text. Does not write."""
    blocked: list[str] = []
    if text_has_banned_term(text):
        blocked.append("banned term")
    if text_has_level_wording(text):
        blocked.append("level wording")
    if text_has_compensation_amount(text):
        blocked.append("compensation amount")
    warnings = review_warnings(text)
    return {"ok": not blocked, "blocked": blocked, "warnings": warnings}


def scan_experience_document(data: dict[str, Any]) -> dict[str, Any]:
    return scan_experience_text(json.dumps(data, indent=2, default=str))


def validate_experience_file(path: str | Path) -> dict[str, Any]:
    """Load a JSON file, validate the schema, and run the privacy scan."""
    file_path = Path(path)
    recovery = (
        f"Recovery: fix {file_path} so it matches gomjobbar.experience/v1, "
        "remove blocked wording, then run `gomjobbar experience validate` again. "
        "Nothing was submitted."
    )
    if not file_path.is_file():
        return {"ok": False, "errors": [f"file not found: {file_path}"], "scan": None, "recovery": recovery}
    try:
        data = json.loads(file_path.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError:
        return {
            "ok": False,
            "errors": [f"not UTF-8 text: {file_path}"],
            "scan": None,
            "recovery": (
                f"Recovery: save {file_path} as UTF-8 JSON, then run `gomjobbar experience validate` again. "
                "Nothing was submitted."
            ),
        }
    except json.JSONDecodeError as exc:
        return {"ok": False, "errors": [f"invalid JSON: {exc}"], "scan": None, "recovery": recovery}

    checked = validate_experience_document(data)
    scan = scan_experience_document(data if isinstance(data, dict) else {})
    errors = list(checked.get("errors") or [])
    if not scan["ok"]:
        errors.extend(f"privacy scan blocked: {item}" for item in scan["blocked"])
    return {
        "ok": bool(checked.get("ok")) and scan["ok"],
        "errors": errors,
        "warnings": scan.get("warnings") or [],
        "scan": scan,
        "recovery": recovery,
    }


def _check_references_raw(data: dict[str, Any]) -> list[str]:
    """Check optional references lists on the raw document.

    references may sit at the top level (document-wide, for example open-source
    contributions) or on a skill, project, or experience. Each entry needs a
    type from REFERENCE_TYPES, a non-empty title, and an http(s) url. handle,
    version, summary, and date are optional strings. Unknown keys are errors so
    a typo is not silently dropped. Absent references stay valid.
    """
    errors: list[str] = []
    places: list[tuple[str, Any]] = [("references", data.get("references"))]
    for key in ("skills", "projects", "experiences"):
        rows = data.get(key)
        if not isinstance(rows, list):
            continue
        for index, row in enumerate(rows):
            if isinstance(row, dict) and "references" in row:
                places.append((f"{key}[{index}].references", row.get("references")))
    for prefix, refs in places:
        if refs is None:
            continue
        if not isinstance(refs, list):
            errors.append(f"{prefix}: must be a list of reference objects")
            continue
        for index, ref in enumerate(refs):
            here = f"{prefix}[{index}]"
            if not isinstance(ref, dict):
                errors.append(f"{here}: must be an object with type, title, and url")
                continue
            unknown = sorted(str(k) for k in ref if k not in REFERENCE_FIELDS)
            if unknown:
                errors.append(f"{here}: unknown keys " + ", ".join(unknown))
            for field in REFERENCE_FIELDS:
                if field in ref and not isinstance(ref[field], str):
                    errors.append(f"{here}.{field}: must be a string")
            rtype = ref.get("type")
            if not isinstance(rtype, str) or rtype not in REFERENCE_TYPES:
                allowed = ", ".join(sorted(REFERENCE_TYPES))
                errors.append(f"{here}: type must be one of {allowed} (got {rtype!r})")
            title = ref.get("title")
            if not isinstance(title, str) or not title.strip():
                errors.append(f"{here}: title is required")
            url = ref.get("url")
            if not isinstance(url, str) or not _REFERENCE_URL.match(url.strip()):
                errors.append(f"{here}: url must be an http or https URL (got {url!r})")
            handle = ref.get("handle", "")
            if isinstance(handle, str) and handle and not _REFERENCE_HANDLE.match(handle):
                errors.append(f"{here}: handle must be a GitHub-style handle, for example @octocat")
    return errors


def _check_layers(layers: list[str], prefix: str) -> list[str]:
    errors: list[str] = []
    for layer in layers or []:
        if layer not in LAYERS:
            allowed = ", ".join(sorted(LAYERS))
            errors.append(f"{prefix}: unknown layer {layer!r} (allowed: {allowed})")
    return errors


def _check_depths(depths: list[Any], prefix: str) -> list[str]:
    errors: list[str] = []
    for index, row in enumerate(depths or []):
        depth = getattr(row, "depth", None)
        if depth not in DEPTHS:
            allowed = ", ".join(sorted(DEPTHS))
            errors.append(f"{prefix}.depths[{index}]: unknown depth {depth!r} (allowed: {allowed})")
        errors.extend(_check_years(getattr(row, "years", None), f"{prefix}.depths[{index}].years"))
    return errors


def canonical_visibility(value: Any) -> tuple[str, str]:
    """Return (stored value, error). Empty means unset. Case and space fold.

    A non-string is rejected. Unknown text is rejected. The closed list is
    the same one `_check_visibility` uses.
    """
    allowed = ", ".join(sorted(VISIBILITY))
    if isinstance(value, str):
        token = value.strip().casefold()
        if not token:
            return "", ""
        if token in VISIBILITY:
            return token, ""
        return "", f"unknown visibility {value!r} (allowed: {allowed})"
    return "", f"unknown visibility {value!r} (allowed: {allowed})"


def normalize_visibility_fields(data: dict[str, Any]) -> list[str]:
    """Fold visibility on experiences, projects, skills, and contexts.

    Allowed values are rewritten in place. A bad value becomes empty so a
    later shape check can continue, and the error is returned. Callers that
    write the journal must refuse the write when this list is not empty.
    """
    errors: list[str] = []
    if not isinstance(data, dict):
        return errors
    for key in ("experiences", "projects", "skills", "contexts"):
        rows = data.get(key)
        if not isinstance(rows, list):
            continue
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or "visibility" not in row:
                continue
            stored, err = canonical_visibility(row.get("visibility"))
            if err:
                errors.append(f"{key}[{index}]: {err}")
                row["visibility"] = ""
                continue
            row["visibility"] = stored
    return errors


def _check_visibility(value: str, prefix: str) -> list[str]:
    if not value:
        return []
    if value not in VISIBILITY:
        allowed = ", ".join(sorted(VISIBILITY))
        return [f"{prefix}: unknown visibility {value!r} (allowed: {allowed})"]
    return []


def _check_years(value: int | None, prefix: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return [f"{prefix}: years must be a non-negative integer"]
    return []


def _check_evidence(rows: list[Any], prefix: str) -> list[str]:
    errors: list[str] = []
    for index, row in enumerate(rows or []):
        kind = getattr(row, "kind", "") or ""
        if kind not in EVIDENCE_KINDS:
            allowed = ", ".join(sorted(k for k in EVIDENCE_KINDS if k)) or "pr, commit, link, artifact"
            errors.append(f"{prefix}.evidence[{index}]: unknown kind {kind!r} (allowed: {allowed})")
    return errors


def _check_string_list(values: list[str], prefix: str) -> list[str]:
    errors: list[str] = []
    for index, item in enumerate(values or []):
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{prefix}[{index}]: must be a non-empty string")
    return errors


# Imported by tests that want the parsed models without a second import path.
__all__ = [
    "SCHEMA_ID",
    "LAYERS",
    "DEPTHS",
    "VISIBILITY",
    "EVIDENCE_KINDS",
    "REFERENCE_TYPES",
    "Context",
    "Experience",
    "JournalData",
    "Project",
    "Skill",
    "validate_experience_document",
    "validate_experience_file",
    "scan_experience_document",
    "scan_experience_text",
]
