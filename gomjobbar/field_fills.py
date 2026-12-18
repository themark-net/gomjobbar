"""Browser application-field memory (Decision 0023 / T-0024).

One journal entry per field identity. Exact identity pre-fills. A close
label may pre-fill as an assumption. An edit of an assumption is stored
under the page field's own identity and does not change the source.
An edit of an identical field updates that entry's latest value.
Never submits (Decision 0006). Asks/packs still do not Jaccard-bind (0018).
"""

from __future__ import annotations

import re
from typing import Any

from .asks import fingerprint, new_id, now_iso
from .db import ExperienceJournalDB

FILLS_KEY = "field_fills"
VERSION_CAP = 8
ASSUME_MIN = 0.66
ASSUME_MARGIN = 0.12
MAX_FIELDS = 80
MAX_VALUE = 4000

_SECRET_WORDS = ("password", "passcode", "ssn", "social security", "cvv", "cvc", "card number")
_AC_KEYS = {
    "email": "email",
    "tel": "tel",
    "tel-national": "tel",
    "name": "name",
    "given-name": "given-name",
    "additional-name": "additional-name",
    "family-name": "family-name",
    "honorific-prefix": "honorific-prefix",
    "organization": "organization",
    "organization-title": "organization-title",
    "street-address": "street-address",
    "address-line1": "address-line1",
    "address-line2": "address-line2",
    "address-level1": "address-level1",
    "address-level2": "address-level2",
    "postal-code": "postal-code",
    "country": "country",
    "country-name": "country",
    "url": "url",
    "bday": "bday",
}
_SKIP_TYPES = {"password", "hidden", "file", "submit", "button", "reset", "image", "color", "range", "search"}


def field_kind(input_type: str | None) -> str:
    raw = (input_type or "text").strip().lower()
    if raw in _SKIP_TYPES or raw == "password":
        return "skip"
    if raw in {"checkbox"}:
        return "checkbox"
    if raw in {"radio"}:
        return "radio"
    if raw in {"select", "select-one", "select-multiple"}:
        return "select"
    if raw in {"date", "month", "week", "datetime-local"}:
        return "date"
    return "text"


def autocomplete_key(raw: str | None) -> str:
    for part in reversed((raw or "").lower().replace("_", "-").split()):
        mapped = _AC_KEYS.get(part.strip())
        if mapped:
            return mapped
    return ""


def opaque_value(value: str | None) -> bool:
    """True for Workday-style option ids, which are not the words on screen."""
    text = str(value or "").strip()
    if len(text) < 16:
        return False
    return bool(re.fullmatch(r"[0-9a-fA-F-]{16,}", text))


def field_identity(field: dict[str, Any] | None) -> str:
    """Stable identity. Autocomplete wins. Otherwise kind + normalized label."""
    field = field or {}
    kind = field_kind(str(field.get("input_type") or field.get("type") or "text"))
    if kind == "skip" or _looks_secret(field):
        return ""
    ac = autocomplete_key(str(field.get("autocomplete") or ""))
    if ac:
        return f"ac:{ac}"
    label = fingerprint(str(field.get("label") or ""))
    if len(label) >= 3:
        return f"q:{kind}:{label}"
    return ""


def match_fields(fills: list[dict[str, Any]], fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One proposal per input field, same order. Exact, else one unambiguous assumption, else none."""
    indexed = {str(row.get("fingerprint") or ""): row for row in fills if row.get("fingerprint")}
    proposals: list[dict[str, Any]] = []
    for field in (fields or [])[:MAX_FIELDS]:
        identity = field_identity(field)
        if not identity:
            proposals.append(_proposal("", "none", "", "", ""))
            continue
        hit = indexed.get(identity)
        value = str((hit or {}).get("value") or "").strip()
        if opaque_value(value):
            value = ""
        if hit and value:
            proposals.append(_proposal(identity, "exact", value, str(hit.get("id") or ""), str(hit.get("id") or "")))
            continue
        assumed = _assume(fills, field, identity)
        if assumed and opaque_value(str(assumed.get("value") or "")):
            assumed = None
        if assumed:
            proposals.append(
                _proposal(
                    identity,
                    "assumed",
                    str(assumed.get("value") or "").strip(),
                    str(assumed.get("id") or ""),
                    str(assumed.get("id") or ""),
                )
            )
            continue
        proposals.append(_proposal(identity, "none", "", "", ""))
    return proposals


def commit_fields(
    db: ExperienceJournalDB,
    user_key: str,
    observations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Write edits. Identical identity updates latest. A new identity is a new entry."""
    journal = db.get(user_key) or {}
    fills = [row for row in (journal.get(FILLS_KEY) or []) if isinstance(row, dict)]
    by_fp = {str(row.get("fingerprint") or ""): row for row in fills if row.get("fingerprint")}
    created = updated = skipped = 0
    for obs in (observations or [])[:MAX_FIELDS]:
        if not isinstance(obs, dict):
            skipped += 1
            continue
        identity = field_identity(obs) or str(obs.get("fingerprint") or "").strip()
        value = str(obs.get("value") or "").strip()[:MAX_VALUE]
        if not identity or not value or _looks_secret(obs) or opaque_value(value):
            skipped += 1
            continue
        mode = str(obs.get("mode") or "typed").strip().lower()
        previous = str(obs.get("previous_value") or "")
        if mode in {"exact", "assumed"} and value == previous:
            skipped += 1
            continue
        existing = by_fp.get(identity)
        context = _context(obs.get("context"))
        label = str(obs.get("label") or "").strip()[:240]
        now = now_iso()
        if existing:
            old = str(existing.get("value") or "")
            if old == value:
                skipped += 1
                continue
            versions = [item for item in (existing.get("versions") or []) if isinstance(item, dict)]
            versions.append(
                {
                    "value": old,
                    "at": str(existing.get("updated_at") or now),
                    "url": str((existing.get("context") or {}).get("url") or ""),
                }
            )
            existing["versions"] = versions[-VERSION_CAP:]
            existing["value"] = value
            existing["updated_at"] = now
            if label:
                existing["label"] = label
            if context:
                existing["context"] = context
            updated += 1
            continue
        entry = {
            "id": new_id("fld"),
            "fingerprint": identity,
            "label": label,
            "input_type": field_kind(str(obs.get("input_type") or obs.get("type") or "text")),
            "value": value,
            "context": context,
            "created_at": now,
            "updated_at": now,
            "versions": [],
        }
        fills.append(entry)
        by_fp[identity] = entry
        created += 1
    journal[FILLS_KEY] = fills
    db.insert_or_update(user_key, journal)
    return {"ok": True, "created": created, "updated": updated, "skipped": skipped, "count": len(fills)}


def list_fills(journal: dict[str, Any] | None) -> list[dict[str, Any]]:
    rows = [row for row in ((journal or {}).get(FILLS_KEY) or []) if isinstance(row, dict)]
    return sorted(rows, key=lambda row: str(row.get("updated_at") or ""), reverse=True)


def _proposal(identity: str, mode: str, value: str, entry_id: str, source_id: str) -> dict[str, Any]:
    return {
        "fingerprint": identity,
        "mode": mode,
        "value": value,
        "entry_id": entry_id,
        "source_id": source_id,
    }


def _assume(fills: list[dict[str, Any]], field: dict[str, Any], identity: str) -> dict[str, Any] | None:
    label = _label_part(identity)
    kind = identity.split(":", 2)[1] if identity.startswith("q:") else ""
    if not label or not kind:
        return None
    ranked: list[tuple[float, dict[str, Any]]] = []
    for row in fills:
        other = str(row.get("fingerprint") or "")
        if not other.startswith(f"q:{kind}:") or other == identity:
            continue
        if not str(row.get("value") or "").strip():
            continue
        score = _jaccard(label, _label_part(other))
        if score >= ASSUME_MIN:
            ranked.append((score, row))
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[0], reverse=True)
    if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < ASSUME_MARGIN:
        return None
    return ranked[0][1]


def _label_part(identity: str) -> str:
    if not identity.startswith("q:"):
        return ""
    parts = identity.split(":", 2)
    return parts[2] if len(parts) == 3 else ""


def _jaccard(left: str, right: str) -> float:
    a = {tok for tok in left.split() if len(tok) > 2}
    b = {tok for tok in right.split() if len(tok) > 2}
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _context(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    return {key: str(raw.get(key) or "")[:500] for key in ("url", "host", "title")}


def _looks_secret(field: dict[str, Any]) -> bool:
    kind = field_kind(str(field.get("input_type") or field.get("type") or ""))
    if kind == "skip":
        return True
    blob = " ".join(
        str(field.get(key) or "")
        for key in ("label", "name", "autocomplete", "fingerprint")
    ).lower()
    return any(word in blob for word in _SECRET_WORDS)
