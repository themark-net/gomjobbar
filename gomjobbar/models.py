"""Pydantic models for journal data (internal rich representation).

Used for business logic, importers, and future DSPy structured output.
Persistence layer deliberately stores raw caller dicts (see Decision 0002/0007).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field


class Experience(BaseModel):
    title: str
    company: str
    location: Optional[str] = None
    start_date: str
    end_date: Optional[str] = None
    current: bool = False
    description: str
    achievements: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    # Optional cover-letter story. Empty means that part is missing.
    # Pydantic's default extra="ignore" drops undeclared keys on load.
    situation: str = ""
    action: str = ""
    outcome: str = ""
    visibility: str = ""
    references: list[Reference] = Field(default_factory=list)


class SkillEvidence(BaseModel):
    """One observation on a skill. Unused fields stay empty strings (D-0004)."""

    date: str = ""
    repo: str = ""
    commit: str = ""
    link: str = ""
    context: str = ""
    kind: str = ""
    artifact: str = ""


class Reference(BaseModel):
    """A structured pointer that explains a skill, project, experience, or document further.

    Examples: a pull request, a repository, a README, release notes, a doc, or a URL.
    handle is the author handle the reference is under, which may differ from the
    person's usual account. Unused optional fields stay empty strings.
    """

    type: str = ""
    title: str = ""
    url: str = ""
    handle: str = ""
    version: str = ""
    summary: str = ""
    date: str = ""


class DepthYears(BaseModel):
    """Years at one depth on a skill. Unknown years stay unset."""

    depth: str
    years: Optional[int] = None
    note: str = ""


class Skill(BaseModel):
    name: str
    category: str = "technical"
    proficiency: str = "intermediate"
    years_used: Optional[int] = None
    aliases: list[str] = Field(default_factory=list)
    evidence: list[SkillEvidence] = Field(default_factory=list)
    layers: list[str] = Field(default_factory=list)
    depths: list[DepthYears] = Field(default_factory=list)
    scope: str = ""
    integration_role: str = ""
    adjacency: list[str] = Field(default_factory=list)
    visibility: str = ""
    references: list[Reference] = Field(default_factory=list)


class Project(BaseModel):
    """A bounded body of work. Optional third vector with skills and contexts."""

    id: str = ""
    name: str
    summary: str = ""
    # Optional cover-letter story. Same meaning as on Experience.
    situation: str = ""
    action: str = ""
    outcome: str = ""
    layers: list[str] = Field(default_factory=list)
    skill_refs: list[str] = Field(default_factory=list)
    context_refs: list[str] = Field(default_factory=list)
    experience_refs: list[str] = Field(default_factory=list)
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    scope: str = ""
    integration_role: str = ""
    adjacency: list[str] = Field(default_factory=list)
    evidence: list[SkillEvidence] = Field(default_factory=list)
    visibility: str = ""
    references: list[Reference] = Field(default_factory=list)


class Context(BaseModel):
    """An environment or constraint that skills and projects sit in."""

    id: str = ""
    name: str
    summary: str = ""
    layers: list[str] = Field(default_factory=list)
    skill_refs: list[str] = Field(default_factory=list)
    visibility: str = ""


class Education(BaseModel):
    institution: str
    degree: str
    field: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class JournalData(BaseModel):
    """The canonical in-memory shape for a user's Experience Journal."""
    user_key: str
    name: Optional[str] = None
    email: Optional[str] = None
    skills: list[Skill] = Field(default_factory=list)
    experiences: list[Experience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    contexts: list[Context] = Field(default_factory=list)
    references: list[Reference] = Field(default_factory=list)
    raw_linkedin: Optional[Dict[str, Any]] = None
    raw_catches: list[Dict[str, Any]] = Field(default_factory=list)
    last_updated: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @classmethod
    def from_dict(cls, user_key: str, data: Dict[str, Any]) -> "JournalData":
        # Flexible ingestion for the simple test shape + richer future shapes
        raw_skills = data.get("skills", []) or []
        if raw_skills and isinstance(raw_skills[0], str):
            skills = [Skill(name=s) for s in raw_skills]
        else:
            skills = [Skill(**s) if isinstance(s, dict) else s for s in raw_skills]
        return cls(
            user_key=user_key,
            name=data.get("name"),
            email=data.get("email"),
            skills=skills,
            experiences=[Experience(**e) if isinstance(e, dict) else e for e in data.get("experiences", []) or []],
            education=[Education(**ed) if isinstance(ed, dict) else ed for ed in data.get("education", []) or []],
            projects=[Project(**p) if isinstance(p, dict) else p for p in data.get("projects", []) or []],
            contexts=[Context(**c) if isinstance(c, dict) else c for c in data.get("contexts", []) or []],
            references=[Reference(**r) if isinstance(r, dict) else r for r in data.get("references", []) or []],
            raw_linkedin=data.get("raw_linkedin"),
            raw_catches=data.get("raw_catches", []) or [],
        )

    def to_dict(self) -> Dict[str, Any]:
        """Journal-shaped dict. Skills keep aliases, evidence, and optional layer fields."""
        data = self.model_dump()
        data.pop("user_key", None)
        return data


class Ask(BaseModel):
    """Job-scoped application prompt identified on Fit/Tailor (Phase C)."""

    id: str
    job_id: str
    prompt_text: str
    prompt_fingerprint: str = ""
    source: str = "fit_gap"  # fit_gap | posting_form | behavioral | operator
    status: str = "open"  # open | drafted | filed | dismissed
    mapped_fact_refs: list[str] = Field(default_factory=list)
    draft_text: str = ""
    map_status: str = "miss"  # reuse | fact | miss | conflict
    map_note: str = ""
    updated_at: str = ""


class StickyAnswer(BaseModel):
    """Durable application-prompt answer in the career-data store (not qa_answers)."""

    id: str
    prompt_fingerprint: str
    answer_text: str
    prompt_text: str = ""
    category_id: str = ""
    tags: list[str] = Field(default_factory=list)
    source_ask_ids: list[str] = Field(default_factory=list)
    updated_at: str = ""


class StickyCategory(BaseModel):
    """Growing schema — new names allowed at create-once."""

    id: str
    name: str
    created_from: str = ""
    created_at: str = ""


class CaptureItem(BaseModel):
    """Unified inbox/store record (Phase G/I). Persisted as raw journal JSON (Decision 0002/0019/0021).

    Mobile land adds provenance.source (`mobile_pwa`|`mobile_companion`|`mobile_fixture`)
    and optional provenance.dedupe_key — not a second inbox.
    """

    id: str
    kind: str  # voice | photo | pdf | file | email
    status: str = "landed"  # landed | processing | stored | needs_judgment | consumed | failed
    title: str = ""
    snippet: str = ""
    blob_ref: str = ""
    text_extract: str = ""
    provenance: Dict[str, Any] = Field(default_factory=dict)
    compute_tier: str = ""  # full | offline_stub | blocked
    links: Dict[str, Any] = Field(default_factory=dict)
    error: str = ""
    next_hint: str = ""
    created_at: str = ""
    updated_at: str = ""


class PackSlot(BaseModel):
    """One fill-pack field. Persistence is the raw journal dict (Decision 0002 / 0020)."""

    slot_key: str
    prompt_text: str
    required: bool = False
    value_text: str = ""
    source: str = "empty"  # sticky | fact | capture | tailor | operator | empty
    source_refs: list[str] = Field(default_factory=list)
    map_status: str = "miss"  # reuse | miss | conflict | fact | near_pending
    map_candidates: list[Dict[str, Any]] = Field(default_factory=list)
    module_id: str = ""
    map_note: str = ""


class PackModule(BaseModel):
    """ATS / posting schema slice. The module library *is* the emerging atlas (Decision 0020)."""

    id: str
    name: str
    version: int = 1
    platform_affinity: list[str] = Field(default_factory=list)
    slot_defs: list[Dict[str, Any]] = Field(default_factory=list)
    created_from: str = "starter"


class FillPack(BaseModel):
    """Durable platform-aware answer pack for (user, job). Journal key fill_packs (Decision 0020)."""

    id: str
    job_id: str
    platform: str = "unknown"  # greenhouse | lever | ashby | workday | generic | unknown
    module_ids: list[str] = Field(default_factory=list)
    status: str = "draft"  # draft | reviewed | written | failed
    slots: list[PackSlot] = Field(default_factory=list)
    provenance: Dict[str, Any] = Field(default_factory=dict)
    consumable_paths: Dict[str, str] = Field(default_factory=dict)
    error: str = ""
    next_hint: str = ""
    module_versions: list[Dict[str, Any]] = Field(default_factory=list)
    updated_at: str = ""


class JobPosting(BaseModel):
    """Job dict handed to assess / synthesize. Persistence stays raw JSON (Decision 0002/0007).

    ``source_platform`` and ``tier`` are filled from ``data/niche_job_boards.json``
    by ``carry_catalog_onto_posting``. A caller does not invent a board or a tier.
    ``submitted`` stays false (Decision 0006).
    """

    model_config = ConfigDict(extra="allow")

    title: str = ""
    company: str = ""
    description: str = ""
    requirements: str = ""
    url: str = ""
    source_url: str = ""
    source_platform: Optional[str] = None
    tier: Optional[str] = None
    platform_tier: Optional[str] = None
    platform_name: str = ""
    discovered_via: str = ""
    submitted: bool = False


# --- Tailored application artifacts (Decision 0010 / final goal: machine + human readable output) ---

class TailoredApplication(BaseModel):
    """Structured output for a job-specific tailored application package.

    This (plus the synthesis fields it contains) is the concrete realization
    of the project vision: a synthesized pipeline producing ready-to-review
    tailored materials grounded in the user's journal + raw_catches.
    """
    job_id: str
    assessment: Dict[str, Any]
    tailored_summary: str = ""
    suggested_bullets: list[str] = Field(default_factory=list)
    key_themes: list[str] = Field(default_factory=list)
    gaps_and_mitigation: list[str] = Field(default_factory=list)

    # The key new artifact for "tailored application"
    targeted_resume_md: str = ""
    # Optional short cover letter / answer drafts
    cover_letter_draft: str = ""
    # Bullet fact sheet beside the resume and letter. Offline journal wording.
    fact_sheet_draft: str = ""
    qa_answers: list[Dict[str, Any]] = Field(default_factory=list)  # working drafts; durable stickies live on the journal (Decision 0015)

    tracker_addition: Dict[str, str] = Field(default_factory=dict)
    career_ops_report_seed: str = ""  # Richer markdown seed for career-ops reports/ (additive, see plan Decision 0010 + Phase C)
    raw_sources_used: list[str] = Field(default_factory=list)
    synthesis_method: str = "dspy_or_fallback"
    # T-0026: deterministic ATS keyword coverage (additive; never replaces Gom-Jabbar score)
    ats_audit: Dict[str, Any] = Field(default_factory=dict)
    # Issue #24: draft outreach text. Never a send. Decision 0006.
    outreach_variants: list[Dict[str, Any]] = Field(default_factory=list)
    submitted: bool = False

