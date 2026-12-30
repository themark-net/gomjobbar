"""Starter experience documents and loading them into a journal.

Local files and local journal only. Nothing is submitted.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .experience_schema import SCHEMA_ID, validate_experience_document, validate_experience_file

def starter_document(user: str, name: str = "") -> dict[str, Any]:
    """A minimal, valid gomjobbar.experience/v1 document to fill in."""
    return {
        "schema": SCHEMA_ID,
        "user_key": user,
        "name": name,
        "skills": [],
        "experiences": [],
        "education": [],
        "projects": [],
        "contexts": [],
        "references": [],
    }


def write_starter(path: str | Path, user: str, name: str = "", *, force: bool = False) -> dict[str, Any]:
    target = Path(path)
    if target.exists() and not force:
        return {
            "ok": False,
            "error": f"{target} already exists.",
            "recovery": (
                f"Recovery: edit {target}, or pass --force to replace it with a blank starter. "
                "Nothing was submitted."
            ),
        }
    if target.exists() and target.is_dir():
        return {
            "ok": False,
            "error": f"{target} is a directory.",
            "recovery": "Recovery: pass a file path with --path. Nothing was submitted.",
        }
    doc = starter_document(user, name)
    checked = validate_experience_document(doc)
    if not checked.get("ok"):
        return {
            "ok": False,
            "error": "starter document did not validate.",
            "recovery": "Recovery: report this as a bug. Nothing was submitted.",
        }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "path": str(target)}


def load_document(path: str | Path) -> dict[str, Any]:
    """Read and validate an experience document. Returns ok plus data or errors.

    Visibility is folded the same way as ``journal --set``: surrounding space
    and case do not change the stored value (Decision 0034).
    """
    result = validate_experience_file(path)
    if not result.get("ok"):
        return result
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    from .experience_schema import normalize_visibility_fields

    errors = normalize_visibility_fields(data)
    if errors:
        return {
            "ok": False,
            "errors": errors,
            "recovery": (
                "Recovery: use public, resume, journal, or private, or leave visibility empty. "
                "Nothing was submitted."
            ),
        }
    return {"ok": True, "data": data, "warnings": result.get("warnings") or []}


def merged_journal(existing: dict[str, Any] | None, document: dict[str, Any]) -> dict[str, Any]:
    """Replace the experience part of a journal and keep journal-only keys."""
    prior = existing or {}
    merged = dict(document)
    for key, value in prior.items():
        if key not in merged:
            merged[key] = value
    # An empty or null raw_catches ([]) or raw_linkedin ("") in the document means
    # "nothing here", not "delete what the journal stored". Keep stored captures.
    if "raw_catches" in merged and merged["raw_catches"] is None:
        # Treat an explicit null like an empty list.
        merged["raw_catches"] = []
    if "raw_linkedin" in merged and merged["raw_linkedin"] is None:
        # Treat an explicit null like an empty object.
        merged["raw_linkedin"] = {}
    if merged.get("raw_catches") == [] and prior.get("raw_catches"):
        merged["raw_catches"] = prior["raw_catches"]
    # raw_linkedin is a string in older journals and a dict in newer ones.
    if merged.get("raw_linkedin") in ("", {}) and prior.get("raw_linkedin"):
        merged["raw_linkedin"] = prior["raw_linkedin"]
    catches = merged.get("raw_catches")
    if isinstance(catches, list) and ("raw_catches_count" in merged or catches):
        merged["raw_catches_count"] = len(catches)
    return merged


def looks_like_experience_document(path: str | Path) -> bool:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, UnicodeDecodeError):
        return False
    return isinstance(data, dict) and data.get("schema") == SCHEMA_ID
