"""Journal skill graph against a posting, plus a local evidence log.

Each skill is one record (name, category, proficiency) plus aliases.
Employers use many names for the same skill. A pin adds a skill, or an
alias on the near match. Nothing is written into a resume.

record_observed_skill appends evidence on that same record. It does not
submit an application and it does not create a second store.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import date as _date
from typing import Any

from .db import ExperienceJournalDB
from .term_scan import text_has_banned_term

_SPLIT = re.compile(r"[,;/|•]|\n|(?:\s+-\s+)")
_HEAD = re.compile(
    r"\b(skills|requirements|qualifications|tech stack|what you.?ll bring|nice to have)\b",
    re.I,
)


def absorb_known_phrases(db: ExperienceJournalDB, user_key: str, description: str) -> int:
    """Attach posting phrases that are clearly another name for a journal skill.

    Unknown phrases are left for the person to answer. Known ones are not asked.
    """
    if not description:
        return 0
    added = 0
    skills = _journal_skills(db.get(user_key) or {})
    for phrase in extract_skill_phrases(description):
        near = _near(phrase, skills)
        if not near or _norm(near) == _norm(phrase):
            continue
        result = pin_skill(db, user_key, phrase, same_as=near)
        if result.get("ok") and result.get("alias"):
            added += 1
            skills = _journal_skills(db.get(user_key) or {})
    return added


def journal_skill_match(journal: dict[str, Any] | None, description: str) -> dict[str, Any]:
    skills = _journal_skills(journal or {})
    text = description or ""
    folded = text.lower()
    matched: list[dict[str, str]] = []
    quiet: list[str] = []
    pins = posting_pins(journal or {}, text)
    for skill in skills:
        hit = next((label for label in _labels(skill) if _mentioned(label, folded)), "")
        if text and hit:
            row = dict(skill)
            row["via"] = hit
            matched.append(row)
        else:
            quiet.append(skill["name"])
    return {
        "matched": matched[:24],
        "quiet": quiet[:16],
        "matched_count": len(matched),
        "journal_count": len(skills),
        "pins": pins,
        "asks": [pin for pin in pins if pin.get("pinned") != "yes" and not pin.get("near")],
    }


def posting_pins(journal: dict[str, Any], description: str) -> list[dict[str, str]]:
    """Indeed-style pins: one row per skill, duplicates collapsed."""
    skills = _journal_skills(journal)
    folded = (description or "").lower()
    rows: list[dict[str, str]] = []
    seen: set[str] = set()

    def mark_seen(skill: dict[str, str]) -> None:
        for label in _labels(skill):
            seen.add(_norm(label))

    for skill in skills:
        hit = next((label for label in _labels(skill) if folded and _mentioned(label, folded)), "")
        if not hit:
            continue
        rows.append(
            {
                "name": skill["name"],
                "pinned": "yes",
                "near": "",
                "via": hit if hit.lower() != skill["name"].lower() else "",
            }
        )
        mark_seen(skill)
    for phrase in extract_skill_phrases(description):
        key = _norm(phrase)
        if not key or key in seen:
            continue
        near = _near(phrase, skills)
        if near and _norm(near) in seen:
            # Another name for a skill already listed.
            seen.add(key)
            continue
        rows.append({"name": phrase, "pinned": "", "near": near, "via": ""})
        seen.add(key)
        if len(rows) >= 28:
            break
    return rows


def extract_skill_phrases(text: str) -> list[str]:
    """Short skill-like phrases from a posting. Sentences are not skills."""
    if not text:
        return []
    lines = text.splitlines()
    chosen: list[str] = []
    capture = False
    blank = 0
    for line in lines:
        stripped = line.strip()
        if _HEAD.search(stripped) and len(stripped) < 80:
            capture = True
            blank = 0
            continue
        if capture and not stripped:
            blank += 1
            if blank > 1:
                capture = False
            continue
        blank = 0
        if capture and len(stripped) > 160:
            capture = False
            continue
        bullet = stripped[:1] in "-*•"
        if bullet or capture or (stripped.count(",") >= 2 and len(stripped) < 180):
            chosen.append(stripped.lstrip("-*• ").strip())
    phrases: list[str] = []
    seen: set[str] = set()
    for chunk in chosen:
        for part in _SPLIT.split(chunk):
            phrase = " ".join(part.split()).strip(" .:-")
            words = phrase.split()
            if not (1 <= len(words) <= 5) or not (2 <= len(phrase) <= 40):
                continue
            if phrase.endswith("."):
                continue
            key = _norm(phrase)
            if len(key) < 2 or key in seen:
                continue
            seen.add(key)
            phrases.append(phrase)
            if len(phrases) >= 24:
                return phrases
    return phrases


def pin_skill(
    db: ExperienceJournalDB,
    user_key: str,
    name: str,
    *,
    same_as: str = "",
) -> dict[str, Any]:
    """Add a skill, or attach this name as an alias of an existing one."""
    clean = " ".join((name or "").split())
    if len(clean) < 2:
        return {"ok": False, "error": "Name the skill."}
    journal = db.get(user_key) or {}
    if isinstance(journal, dict) and isinstance(journal.get("skills"), str):
        return _string_skills_result()
    skills = _as_skill_dicts(journal.get("skills") if isinstance(journal, dict) else None)
    target_name = (same_as or "").strip() or _near(clean, _journal_skills({"skills": skills}))
    target = _find(skills, target_name) if target_name else _find(skills, clean)
    if target is not None and _norm(str(target.get("name") or "")) != _norm(clean):
        aliases = [str(item) for item in (target.get("aliases") or []) if str(item).strip()]
        if clean not in aliases:
            aliases.append(clean)
        target["aliases"] = aliases[:24]
        journal["skills"] = skills
        db.insert_or_update(user_key, journal)
        return {"ok": True, "created": False, "skill": target.get("name"), "alias": clean}
    if target is not None:
        return {"ok": True, "created": False, "skill": target.get("name"), "alias": ""}
    skills.append(
        {"name": clean, "category": "technical", "proficiency": "intermediate", "aliases": []}
    )
    journal["skills"] = skills
    db.insert_or_update(user_key, journal)
    return {"ok": True, "created": True, "skill": clean, "alias": ""}


def record_observed_skill(
    db: ExperienceJournalDB,
    user_key: str,
    skill: str,
    *,
    date: str = "",
    repo: str = "",
    commit: str = "",
    link: str = "",
    context: str = "",
) -> dict[str, Any]:
    """Append one evidence row for a skill the user demonstrated.

    The date defaults to today in the local timezone (``YYYY-MM-DD``).
    At least one of repo, commit, or link is required. The same skill and
    the same evidence key do not add a second row: commit if present, else
    link, else repo + context + date. A match is the skill name or an alias,
    not a pin near-match. An unwritable journal path reuses the database
    FAIL + Recovery text.
    """
    clean = " ".join((skill or "").split())
    if len(clean) < 2:
        return _skill_log_fail(
            "Skill name is missing.",
            "Pass --skill with the name, for example Python.",
        )
    repo_s = (repo or "").strip()
    commit_s = (commit or "").strip()
    link_s = (link or "").strip()
    context_s = (context or "").strip()
    if not (repo_s or commit_s or link_s):
        return _skill_log_fail(
            "No evidence.",
            "Pass at least one of --repo, --commit, or --link. A note alone is not evidence.",
        )
    when = (date or "").strip()
    if not when:
        when = _today_iso()
    elif not _valid_iso_date(when):
        return _skill_log_fail(
            "Date is not YYYY-MM-DD.",
            "Pass --date as YYYY-MM-DD, or omit it to use today's date.",
        )
    if any(text_has_banned_term(part) for part in (clean, repo_s, context_s)):
        return _skill_log_fail(
            "that skill log contains a banned term.",
            "remove the term from --skill, --repo, or --context, then run skills log again. Nothing was written.",
        )
    row = {
        "date": when,
        "repo": repo_s,
        "commit": commit_s,
        "link": link_s,
        "context": context_s,
    }
    try:
        journal = db.get(user_key) or {}
    except (OSError, sqlite3.OperationalError) as exc:
        return _skill_log_db_fail(exc)
    if not isinstance(journal, dict):
        journal = {}
    if isinstance(journal.get("skills"), str):
        return _string_skills_result()
    skills = _as_skill_dicts(journal.get("skills"))
    target = _find(skills, clean)
    if target is None:
        target = {
            "name": clean,
            "category": "technical",
            "proficiency": "intermediate",
            "aliases": [],
            "evidence": [],
        }
        skills.append(target)
    evidence = target.get("evidence")
    if not isinstance(evidence, list):
        evidence = []
        target["evidence"] = evidence
    key = _evidence_key(row)
    for existing in evidence:
        if isinstance(existing, dict) and _evidence_key(existing) == key:
            return {
                "ok": True,
                "created": False,
                "skill": str(target.get("name") or clean),
                "evidence": _evidence_view(existing),
            }
    evidence.append(row)
    journal["skills"] = skills
    try:
        db.insert_or_update(user_key, journal)
    except (OSError, sqlite3.OperationalError) as exc:
        return _skill_log_db_fail(exc)
    return {
        "ok": True,
        "created": True,
        "skill": str(target.get("name") or clean),
        "evidence": row,
    }


def list_observed_skills(db: ExperienceJournalDB, user_key: str) -> dict[str, Any]:
    """Skills on the journal record, each with its evidence list (possibly empty)."""
    journal = db.get(user_key) or {}
    if not isinstance(journal, dict):
        journal = {}
    if isinstance(journal.get("skills"), str):
        failed = _string_skills_result()
        failed["user"] = user_key
        failed["skills"] = []
        return failed
    rows: list[dict[str, Any]] = []
    for skill in _as_skill_dicts(journal.get("skills")):
        raw = skill.get("evidence")
        copied = dict(skill)
        if isinstance(raw, list):
            copied["evidence"] = [dict(item) for item in raw if isinstance(item, dict)]
        else:
            copied["evidence"] = []
        rows.append(copied)
    return {"user": user_key, "skills": rows}


def _today_iso() -> str:
    """Today as YYYY-MM-DD in the local timezone."""
    return _date.today().isoformat()


def _valid_iso_date(value: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        _date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _evidence_key(item: dict[str, Any]) -> str:
    commit = str(item.get("commit") or "").strip().lower()
    if commit:
        return "commit:" + commit
    link = str(item.get("link") or "").strip()
    if link:
        return "link:" + link
    repo = str(item.get("repo") or "").strip()
    context = str(item.get("context") or "").strip()
    when = str(item.get("date") or "").strip()
    return f"repo:{repo}|{context}|{when}"


def _evidence_view(item: dict[str, Any]) -> dict[str, str]:
    return {
        "date": str(item.get("date") or ""),
        "repo": str(item.get("repo") or ""),
        "commit": str(item.get("commit") or ""),
        "link": str(item.get("link") or ""),
        "context": str(item.get("context") or ""),
    }


def _skill_log_fail(error: str, recovery: str) -> dict[str, Any]:
    hint = recovery if recovery.startswith("Recovery:") else f"Recovery: {recovery}"
    return {"ok": False, "created": False, "error": error, "recovery": hint}


def _skill_log_db_fail(exc: BaseException) -> dict[str, Any]:
    text = str(exc)
    return {"ok": False, "created": False, "error": text, "recovery": text}


def _journal_skills(journal: dict[str, Any]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(name: str, category: str, proficiency: str, aliases: list[str]) -> None:
        clean = " ".join(name.split())
        key = clean.lower()
        if len(key) < 2 or key in seen:
            return
        seen.add(key)
        found.append(
            {
                "name": clean,
                "category": category or "technical",
                "proficiency": proficiency,
                "aliases": aliases,
            }
        )

    for raw in _as_skill_dicts(journal.get("skills")):
        aliases = [str(item).strip() for item in (raw.get("aliases") or []) if str(item).strip()]
        add(str(raw.get("name") or ""), str(raw.get("category") or "technical"), str(raw.get("proficiency") or ""), aliases)
    from .draft_sources import draft_visible

    for exp in journal.get("experiences") or []:
        if not isinstance(exp, dict) or not draft_visible(exp):
            continue
        for raw in exp.get("skills") or []:
            if isinstance(raw, str):
                add(raw, "experience", "", [])
            elif isinstance(raw, dict):
                add(str(raw.get("name") or ""), "experience", str(raw.get("proficiency") or ""), [])
    return found


def _string_skills_result() -> dict[str, Any]:
    return _skill_log_fail(
        "journal skills is a string, not a list.",
        "store skills as a list of objects with a name, then run skills list or skills log again.",
    )


def _as_skill_dicts(raw_skills: Any) -> list[dict[str, Any]]:
    """Skill records. A string is not a list of skills and is not split into letters."""
    if isinstance(raw_skills, str) or not isinstance(raw_skills, list):
        return []
    skills: list[dict[str, Any]] = []
    for raw in raw_skills:
        if isinstance(raw, str) and raw.strip():
            skills.append({"name": raw.strip(), "category": "technical", "proficiency": "intermediate", "aliases": []})
        elif isinstance(raw, dict) and str(raw.get("name") or "").strip():
            item = dict(raw)
            item["aliases"] = [str(alias) for alias in (item.get("aliases") or []) if str(alias).strip()]
            skills.append(item)
    return skills


def _find(skills: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    want = _norm(name)
    if not want:
        return None
    for skill in skills:
        labels = [str(skill.get("name") or "")] + [str(alias) for alias in (skill.get("aliases") or [])]
        if any(_norm(label) == want for label in labels):
            return skill
    return None


def _near(name: str, skills: list[dict[str, Any]]) -> str:
    """Same skill under a longer or shorter name. Token subset, not raw substring."""
    want = _tokens(name)
    if not want or min(len(token) for token in want) < 4 and len(want) < 2:
        return ""
    for skill in skills:
        for label in _labels(skill):
            have = _tokens(label)
            if not have or have == want:
                continue
            short, long = (want, have) if len(want) <= len(have) else (have, want)
            if all(token in long for token in short) and any(len(token) >= 4 for token in short):
                return str(skill.get("name") or "")
    return ""


def _tokens(name: str) -> list[str]:
    return [token for token in re.split(r"[^a-z0-9+#]+", (name or "").lower()) if token]


def _labels(skill: dict[str, Any]) -> list[str]:
    labels = [str(skill.get("name") or "")]
    labels.extend(str(alias) for alias in (skill.get("aliases") or []) if str(alias).strip())
    return [label for label in labels if label.strip()]


def _mentioned(name: str, text: str) -> bool:
    token = re.escape(name.lower())
    return re.search(rf"(?<![a-z0-9]){token}(?![a-z0-9])", text) is not None


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9+#]", "", (name or "").lower())
