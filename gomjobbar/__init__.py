"""Gom-Jobbar Grok4 public API.

After the Decision 0010 package refactor, prefer:
    from gomjobbar import GomJobbar, ExperienceJournalDB, load_journal_from, ...
    from gomjobbar.cli import main_cli

A root-level gom_jobbar.py shim (see below) keeps legacy `from gom_jobbar import ...`
and `python -m gom_jobbar` working during transition.
"""

from __future__ import annotations

import os

# Before any DSPy or LiteLLM import. Otherwise constructing an LM fetches the price map.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

__version__ = "0.2.0"  # post-refactor bump

# Core public surface
from .ats import audit_job_against_journal, format_ats_markdown
from .db import ExperienceJournalDB
from .intelligence import GomJobbar, configure_llm
from .importers import load_journal_from
from .intake import (
    load_job_from_url,
    load_discovered_jobs_from_career_ops,
    list_job_leads,
    resolve_job_from_lead,
)
from .models import (
    JournalData,
    Experience,
    Skill,
    Education,
    TailoredApplication,
    JobPosting,
    Ask,
    StickyAnswer,
    StickyCategory,
    CaptureItem,
    FillPack,
    PackModule,
    PackSlot,
)
from .job_control import JobControl, LLMTimeoutError, LLMBudgetExceeded, preflight_llm

# Convenience: the main CLI entry (used by pyproject console_script)
from .cli import main_cli

__all__ = [
    "GomJobbar",
    "ExperienceJournalDB",
    "JournalData",
    "Experience",
    "Skill",
    "Education",
    "TailoredApplication",
    "JobPosting",
    "Ask",
    "StickyAnswer",
    "StickyCategory",
    "CaptureItem",
    "FillPack",
    "PackModule",
    "PackSlot",
    "load_journal_from",
    "load_job_from_url",
    "load_discovered_jobs_from_career_ops",
    "list_job_leads",
    "resolve_job_from_lead",
    "configure_llm",
    "JobControl",
    "LLMTimeoutError",
    "LLMBudgetExceeded",
    "preflight_llm",
    "main_cli",
    "audit_job_against_journal",
    "format_ats_markdown",
]
