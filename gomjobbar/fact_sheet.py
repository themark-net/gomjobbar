"""Offline fact sheet for one posting.

Bullets are copied from the posting and the journal. This module does not
call a model. A missing LLM still returns this sheet. Nothing is submitted.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Any

_BULLET = re.compile(r"^(?:[-*•]+|\d+[.)\]])\s+")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
# Internal dots stay (node.js). A sentence period does not.
_WORD = re.compile(r"[a-z0-9][a-z0-9+#]*(?:\.[a-z0-9][a-z0-9+#]*)*")
_LEADING_AND = re.compile(r"^(?:and|or)\s+", re.IGNORECASE)

# Shared tokens shorter than this, and these words, do not count as a match.
_MIN_SHARED = 5
_STOP = frozenset(
    {
        "about",
        "after",
        "again",
        "along",
        "among",
        "around",
        "because",
        "before",
        "being",
        "build",
        "built",
        "could",
        "every",
        "first",
        "have",
        "having",
        "must",
        "need",
        "needs",
        "other",
        "required",
        "should",
        "their",
        "there",
        "these",
        "those",
        "under",
        "using",
        "where",
        "which",
        "while",
        "would",
        "years",
    }
)

_OFFLINE_LABEL = "_offline stub: built from the journal and this posting (no LLM)._"


class _Fact:
    """Journal bullets plus the strings used to decide they match."""

    def __init__(self, bullets: list[str], match_texts: list[str]) -> None:
        self.bullets = [item for item in bullets if item.strip()]
        self.match_texts = [item for item in match_texts if item.strip()]


def artifact_slug(job: dict[str, Any] | None) -> str:
    """Directory name under the default artifacts folder."""
    job = job or {}
    raw = str(job.get("id") or job.get("title") or "job")
    slug = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")[:60]
    return slug or "job"


def write_text_atomic(path: Path, text: str) -> None:
    """Replace one file in the same directory. A failed replace leaves the previous file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def write_fact_sheet_file(directory: Path, markdown: str) -> Path:
    """Write fact_sheet.md. Creates the directory. Does not submit."""
    directory = Path(directory)
    path = directory / "fact_sheet.md"
    text = markdown if markdown.endswith("\n") else markdown + "\n"
    write_text_atomic(path, text)
    return path


def build_fact_sheet(journal: dict[str, Any] | None, job: dict[str, Any] | None) -> str:
    """Bullet sheet. Job and requirements come from the posting. Facts come from the journal.

    A requirement with no journal overlap is a gap. No sentence is invented.
    """
    journal = journal if isinstance(journal, dict) else {}
    job = job if isinstance(job, dict) else {}
    requirements = extract_requirements(job)
    facts = collect_facts(journal)
    lines = [
        "# Fact sheet",
        "",
        _OFFLINE_LABEL,
        "",
    ]
    lines.extend(_section("Job", _job_bullets(job)))
    lines.extend(_section("Requirements", requirements))
    lines.extend(_section("Matching facts", _matching_bullets(facts, requirements)))
    lines.extend(_section("Gaps", [req for req in requirements if not _requirement_matched(facts, req)]))
    return "\n".join(lines).rstrip() + "\n"


def extract_requirements(job: dict[str, Any]) -> list[str]:
    """Phrases already in the title, description, or requirements. Nothing new."""
    found: list[str] = []
    seen: set[str] = set()

    def add(text: str) -> None:
        clean = " ".join(text.split()).strip()
        if len(clean) < 2:
            return
        key = clean.casefold()
        if key in seen:
            return
        seen.add(key)
        found.append(clean)

    title = " ".join(str(job.get("title") or "").split())
    if title:
        add(title)
    for field in ("description", "requirements"):
        for piece in _pieces(_as_text(job.get(field)), lists=True):
            add(piece)
    return found


def collect_facts(journal: dict[str, Any]) -> list[_Fact]:
    """Visible experience and project text, skill names, and evidence. Journal order.

    Experiences and projects marked journal or private are not facts.
    Unset visibility stays. A non-string visibility stays out.
    """
    from .draft_sources import draft_visible

    facts: list[_Fact] = []
    for exp in journal.get("experiences") or []:
        if isinstance(exp, dict) and draft_visible(exp):
            facts.extend(_experience_facts(exp))
    for proj in journal.get("projects") or []:
        if isinstance(proj, dict) and draft_visible(proj):
            facts.extend(_project_facts(proj))
    raw_skills = journal.get("skills") or []
    if isinstance(raw_skills, list):
        for raw in raw_skills:
            fact = _skill_fact(raw)
            if fact is not None:
                facts.append(fact)
    return facts


def _experience_facts(exp: dict[str, Any]) -> list[_Fact]:
    facts: list[_Fact] = []
    _add_line(facts, str(exp.get("title") or ""))
    _add_line(facts, str(exp.get("company") or ""))
    for piece in _pieces(_as_text(exp.get("description")), lists=False):
        _add_line(facts, piece)
    achievements = exp.get("achievements") or []
    if isinstance(achievements, str):
        achievements = [achievements]
    if isinstance(achievements, list):
        for item in achievements:
            for piece in _pieces(_as_text(item), lists=False):
                _add_line(facts, piece)
    skills = exp.get("skills") or []
    if isinstance(skills, str):
        skills = [skills]
    if isinstance(skills, list):
        for raw in skills:
            name = raw.get("name") if isinstance(raw, dict) else raw
            _add_line(facts, str(name or ""))
    for key in ("situation", "action", "outcome"):
        _add_line(facts, str(exp.get(key) or ""))
    return facts


def _project_facts(proj: dict[str, Any]) -> list[_Fact]:
    facts: list[_Fact] = []
    for key in ("name", "summary", "situation", "action", "outcome"):
        _add_line(facts, str(proj.get(key) or ""))
    return facts


def _skill_fact(raw: Any) -> _Fact | None:
    if isinstance(raw, str):
        name = " ".join(raw.split())
        aliases: list[str] = []
        evidence: list[Any] = []
    elif isinstance(raw, dict):
        name = " ".join(str(raw.get("name") or "").split())
        alias_raw = raw.get("aliases") or []
        if isinstance(alias_raw, str):
            alias_raw = [alias_raw]
        aliases = []
        if isinstance(alias_raw, list):
            aliases = [" ".join(str(item).split()) for item in alias_raw if str(item).strip()]
        evidence_raw = raw.get("evidence") or []
        if isinstance(evidence_raw, dict):
            evidence = [evidence_raw]
        elif isinstance(evidence_raw, list):
            evidence = evidence_raw
        else:
            evidence = []
    else:
        return None
    if not name:
        return None
    evidence_bullets = _evidence_bullets(evidence)
    match = [name, *aliases]
    for item in evidence:
        if isinstance(item, str) and item.strip():
            match.append(" ".join(item.split()))
        elif isinstance(item, dict):
            for key in ("date", "repo", "commit", "link", "context"):
                value = " ".join(str(item.get(key) or "").split())
                if value:
                    match.append(value)
    return _Fact([name, *evidence_bullets], match)


def _evidence_bullets(evidence: list[Any]) -> list[str]:
    bullets: list[str] = []
    for item in evidence:
        if isinstance(item, str):
            text = " ".join(item.split())
            if text:
                bullets.append(text)
            continue
        if not isinstance(item, dict):
            continue
        bits: list[str] = []
        date = " ".join(str(item.get("date") or "").split())
        repo = " ".join(str(item.get("repo") or "").split())
        commit = " ".join(str(item.get("commit") or "").split())
        link = " ".join(str(item.get("link") or "").split())
        context = " ".join(str(item.get("context") or "").split())
        if date:
            bits.append(date)
        if repo:
            bits.append("repo " + repo)
        if commit:
            bits.append("commit " + commit)
        if link:
            bits.append("link " + link)
        if context:
            bits.append(context)
        if bits:
            bullets.append("; ".join(bits))
    return bullets


def _add_line(facts: list[_Fact], text: str) -> None:
    clean = " ".join(str(text or "").split())
    if clean:
        facts.append(_Fact([clean], [clean]))


def _matching_bullets(facts: list[_Fact], requirements: list[str]) -> list[str]:
    if not requirements:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for fact in facts:
        if not any(_matches(req, text) for req in requirements for text in fact.match_texts):
            continue
        for bullet in fact.bullets:
            key = bullet.casefold()
            if key in seen:
                continue
            seen.add(key)
            found.append(bullet)
    return found


def _requirement_matched(facts: list[_Fact], requirement: str) -> bool:
    return any(_matches(requirement, text) for fact in facts for text in fact.match_texts)


def _matches(requirement: str, fact_text: str) -> bool:
    req_words = _words(requirement)
    fact_words = _words(fact_text)
    if not req_words or not fact_words:
        return False
    if _contains_phrase(req_words, fact_words):
        return True
    if _contains_phrase(fact_words, req_words):
        return True
    req_set = set(req_words)
    return any(word in req_set for word in fact_words if len(word) >= _MIN_SHARED and word not in _STOP)


def _contains_phrase(haystack: list[str], needle: list[str]) -> bool:
    if not needle or len(needle) > len(haystack):
        return False
    width = len(needle)
    return any(haystack[index : index + width] == needle for index in range(len(haystack) - width + 1))


def _words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def _job_bullets(job: dict[str, Any]) -> list[str]:
    rows: list[str] = []
    title = " ".join(str(job.get("title") or "").split())
    company = " ".join(str(job.get("company") or "").split())
    url = ""
    for key in ("url", "source_url", "job_url"):
        url = " ".join(str(job.get(key) or "").split())
        if url:
            break
    if title:
        rows.append("Title: " + title)
    if company:
        rows.append("Company: " + company)
    if url:
        rows.append("URL: " + url)
    return rows


def _section(heading: str, bullets: list[str]) -> list[str]:
    lines = ["## " + heading, ""]
    for item in bullets or ["(none)"]:
        # One line per bullet. A journal fact cannot open a new "## " section.
        lines.append("- " + (" ".join(str(item).split()) or "(none)"))
    lines.append("")
    return lines


def _pieces(text: str, *, lists: bool) -> list[str]:
    pieces: list[str] = []
    for raw in (text or "").splitlines():
        line = " ".join(raw.strip().split())
        if not line:
            continue
        line = _BULLET.sub("", line).strip()
        if not line:
            continue
        for sentence in _SENTENCE.split(line) or [line]:
            sentence = sentence.strip()
            if not sentence:
                continue
            chunks = _list_chunks(sentence) if lists else [sentence]
            for chunk in chunks:
                cleaned = _LEADING_AND.sub("", " ".join(chunk.split())).strip(" ;")
                if len(cleaned) >= 2:
                    pieces.append(cleaned)
    return pieces


def _list_chunks(sentence: str) -> list[str]:
    if ";" in sentence:
        return [part.strip() for part in sentence.split(";") if part.strip()]
    if sentence.count(",") >= 1:
        parts = [part.strip() for part in sentence.split(",") if part.strip()]
        if parts and all(1 <= len(part.split()) <= 8 for part in parts):
            return parts
    return [sentence]


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(str(item) for item in value if item is not None and str(item).strip())
    return str(value)
