"""Deterministic cover letters made of one or two stories.

A story is situation, action, and outcome already stored on an experience
or a project. Visibility must be resume, public, or unset. Journal and
private records are omitted. A missing outcome is named as a question.
Nothing here invents a situation or an outcome.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

_STORY_KEYS = ("situation", "action", "outcome")
_VISIBLE = frozenset({"", "resume", "public"})
_WORD = re.compile(r"[a-z0-9+#]{4,}")
_STOP = frozenset(
    {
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
)


@dataclass(frozen=True)
class Story:
    label: str
    situation: str
    action: str
    outcome: str


@dataclass(frozen=True)
class Gap:
    label: str
    missing: tuple[str, ...]
    labeled: tuple[str, ...]


def build_offline_cover_letter(
    journal: dict[str, Any] | None,
    job: dict[str, Any] | None = None,
) -> str:
    """Story letter, or a short letter that names the missing story parts."""
    journal = journal or {}
    job = job or {}
    name = _clean(journal.get("name")) or "Candidate"
    stories, gaps = select_stories(journal, job)
    lines = [
        f"# Cover letter: {name}",
        "",
        "_offline stub: built from the journal and this job (no LLM)._",
        "",
        "Hello,",
        "",
    ]
    phrase = _role_phrase(job)
    if stories:
        lines.append(f"{_cap(phrase)} lines up with this work.")
        lines.append("")
        for story in stories:
            lines.append(_render_story(story))
            lines.append("")
    else:
        lines.append(
            f"{_cap(phrase)} needs a story, and the journal does not have a complete one. "
            "The CV can list the facts. No outcome was invented."
        )
        lines.append("")
    # Once a complete story is told, incomplete candidates are skipped quietly.
    if gaps and not stories:
        lines.append("Missing story parts:")
        for gap in gaps:
            lines.append(f"- {_gap_note(gap)}")
        lines.append("")
        lines.append("Questions for you:")
        for gap in gaps:
            lines.append(f"- {_gap_question(gap)}")
        lines.append("")
    lines.append("Nothing in this file was submitted.")
    lines.append("")
    return "\n".join(lines).strip() + "\n"


def select_stories(
    journal: dict[str, Any] | None,
    job: dict[str, Any] | None = None,
) -> tuple[list[Story], list[Gap]]:
    """Up to two complete stories and two gaps, most relevant first."""
    stories: list[Story] = []
    gaps: list[Gap] = []
    for _score, kind, record in _candidates(journal or {}, job or {}):
        parts = {key: _clean(record.get(key)) for key in _STORY_KEYS}
        label = _label(record, kind)
        if all(parts.values()):
            if len(stories) < 2:
                stories.append(Story(label, parts["situation"], parts["action"], parts["outcome"]))
            continue
        if not _has_substance(record, parts):
            continue
        if len(gaps) < 2:
            labeled = tuple(key for key in _STORY_KEYS if parts[key])
            missing = tuple(key for key in _STORY_KEYS if not parts[key])
            gaps.append(Gap(label, missing, labeled))
    return stories, gaps


def _candidates(
    journal: dict[str, Any], job: dict[str, Any]
) -> list[tuple[int, str, dict[str, Any]]]:
    posting = _tokens(_posting_text(job))
    ranked: list[tuple[int, str, dict[str, Any]]] = []
    for kind, key in (("experience", "experiences"), ("project", "projects")):
        for record in journal.get(key) or []:
            if not isinstance(record, dict) or not _letter_visible(record):
                continue
            overlap = _tokens(_record_blob(record)) & posting
            if posting and not overlap:
                continue
            ranked.append((len(overlap) if posting else 1, kind, record))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return ranked


def _letter_visible(record: dict[str, Any]) -> bool:
    visibility = str(record.get("visibility") or "").strip().casefold()
    return visibility in _VISIBLE


def _has_substance(record: dict[str, Any], parts: dict[str, str]) -> bool:
    if any(parts.values()):
        return True
    if _clean(record.get("description")) or _clean(record.get("summary")):
        return True
    return any(_clean(item) for item in (record.get("achievements") or []))


def _label(record: dict[str, Any], kind: str) -> str:
    if kind == "project":
        return _clean(record.get("name")) or "Project"
    title = _clean(record.get("title")) or "Role"
    company = _clean(record.get("company"))
    return f"{title} at {company}" if company else title


def _record_blob(record: dict[str, Any]) -> str:
    bits = [
        _clean(record.get(key))
        for key in (
            "title",
            "company",
            "name",
            "description",
            "summary",
            "scope",
            "situation",
            "action",
            "outcome",
        )
    ]
    bits.extend(_clean(item) for item in (record.get("achievements") or []))
    return " ".join(bit for bit in bits if bit)


def _posting_text(job: dict[str, Any]) -> str:
    return " ".join(_clean(job.get(key)) for key in ("title", "company", "description", "requirements"))


def _tokens(text: str) -> set[str]:
    return {token for token in _WORD.findall(text.lower()) if token not in _STOP}


def _clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def _cap(text: str) -> str:
    if not text:
        return text
    return text[0].upper() + text[1:]


def _period(text: str) -> str:
    if text[-1:] not in ".!?":
        return text + "."
    return text


def _role_phrase(job: dict[str, Any]) -> str:
    title = _clean(job.get("title")) or "the role"
    company = _clean(job.get("company"))
    if company:
        return f"the {title} role at {company}"
    return f"the {title} role"


def _render_story(story: Story) -> str:
    return f"{_period(story.situation)} {_period(story.action)} The result was: {_period(story.outcome)}"


def _gap_note(gap: Gap) -> str:
    if gap.missing == ("outcome",):
        return f"{gap.label} has a situation and an action, and no outcome."
    if not gap.labeled:
        return f"{gap.label} has resume facts and no outcome."
    missing = ", ".join(gap.missing)
    return f"{gap.label} is missing {missing}."


def _gap_question(gap: Gap) -> str:
    if gap.missing == ("outcome",):
        return f"What was the result of {gap.label}? No outcome was invented."
    if not gap.labeled:
        return (
            f"What was the situation, what did you do, and what changed for {gap.label}? "
            "No outcome was invented."
        )
    missing = ", ".join(gap.missing)
    return f"What is the {missing} for {gap.label}? No outcome was invented."
