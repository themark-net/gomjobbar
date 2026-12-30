"""DSPy / LLM configuration + main GomJobbar orchestrator.

Real DSPy assess + synthesize (with heuristic fallback).
Tracker interop, journal import facade, catchbox integration on the instance.
"""

from __future__ import annotations

import imaplib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


# Local package imports (avoid root monolith)
from .ats import audit_job_against_journal, format_ats_markdown, format_ats_prompt_suffix
from .catchbox import _extract_catch_from_message
from .config import CONFIG, logger
from .db import ExperienceJournalDB
from .importers import load_journal_from
from .intake import load_job_from_url
from .job_control import JobControl, LLMBudgetExceeded, LLMTimeoutError, run_with_timeout
from .models import TailoredApplication
from .niche_sources import apply_platform_boost

# --- DSPy / LLM setup (litellm + DSPy) ---
def configure_llm(control: JobControl | None = None) -> Any:
    """Configure DSPy LM. Prefers Ollama when USE_OLLAMA=true, else Grok-4 via xAI.

    Uses JobControl for smoke-model selection, max_tokens, and logging.
    """
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    import dspy  # local import so the module is usable even if dspy not yet needed for DB-only tests

    jc = control or JobControl.from_env(CONFIG)
    max_tokens = jc.effective_max_tokens()

    if CONFIG["use_ollama"]:
        model_name = jc.effective_ollama_model()
        lm = dspy.LM(
            model=f"ollama/{model_name}",
            api_base=jc.ollama_host,
            temperature=jc.temperature,
            max_tokens=max_tokens,
        )
        logger.info(
            "using ollama",
            model=model_name,
            smoke=jc.smoke_mode,
            max_tokens=max_tokens,
            timeout_sec=jc.llm_timeout_sec,
        )
    else:
        if not CONFIG["grok_api_key"]:
            logger.warning("no GROK_API_KEY found; DSPy calls will fail until set")
        lm = dspy.LM(
            model=CONFIG["default_model"],
            api_key=CONFIG["grok_api_key"],
            temperature=jc.temperature,
            max_tokens=max_tokens,
        )
        logger.info("using grok", model=CONFIG["default_model"], max_tokens=max_tokens)

    dspy.settings.configure(lm=lm)
    return lm


def _attach_matches(assessment: Dict[str, Any], focused: Dict[str, Any]) -> None:
    """Record which roles and answers the score used. Cap experience when none match."""
    assessment["matched_roles"] = [
        " at ".join(
            part
            for part in (str(exp.get("title") or "").strip(), str(exp.get("company") or "").strip())
            if part
        )
        for exp in focused.get("roles") or []
    ]
    assessment["matched_answers"] = [str(answer.get("label") or "") for answer in focused.get("answers") or []]
    if not focused.get("roles"):
        assessment["experience_match"] = min(float(assessment.get("experience_match") or 0), 25.0)


def matched_roles_caption(assessment: Dict[str, Any] | None) -> str | None:
    """Line under the fit score.

    None means no role matched, so the number is not evidence.
    An empty string means this score did not record roles.
    """
    if not isinstance(assessment, dict) or "matched_roles" not in assessment:
        return ""
    roles = [str(role).strip() for role in assessment.get("matched_roles") or [] if str(role).strip()]
    if not roles:
        return None
    return "Matched roles: " + " · ".join(roles)


def offline_resume_from_experiences(
    journal: Dict[str, Any] | None,
    job: Dict[str, Any] | None = None,
) -> str:
    """Heuristic `tailored_resume.md` stub from journal experiences.

    Used when LLM/Grok/Ollama is unavailable. Never claims LLM quality.
    Empty file is FAIL when experiences exist (Phase E DoD).
    """
    j = journal or {}
    job = job or {}
    name = str(j.get("name") or "Candidate").strip() or "Candidate"
    title = str(job.get("title") or "Target role").strip() or "Target role"
    company = str(job.get("company") or "").strip()
    heading = f"{title}" + (f" @ {company}" if company else "")
    lines: list[str] = [
        f"# {name} — {heading}",
        "",
        "_offline stub — built from journal experiences (no LLM)._",
        "",
        "## Summary",
        f"{name} applying for {heading}. Experience below is the journal roles that match this posting.",
        "",
        "## Experience",
    ]
    from .draft_sources import (
        draft_visible,
        matching_answers,
        matching_projects,
        matching_roles,
        matching_skill_names,
    )

    scoped = bool(job.get("description") or job.get("requirements"))
    experiences = matching_roles(j, job) if scoped else (j.get("experiences") or [])
    wrote_exp = False
    for exp in experiences:
        if not isinstance(exp, dict) or not draft_visible(exp):
            continue
        etitle = str(exp.get("title") or "Role").strip() or "Role"
        ecompany = str(exp.get("company") or "").strip()
        start = str(exp.get("start_date") or "").strip()
        end = "present" if exp.get("current") else str(exp.get("end_date") or "").strip()
        dates = " – ".join(p for p in (start, end) if p)
        header = etitle + (f" · {ecompany}" if ecompany else "")
        if dates:
            header = f"{header} ({dates})"
        lines.append(f"### {header}")
        desc = str(exp.get("description") or "").strip()
        if desc:
            lines.append(desc)
        for ach in exp.get("achievements") or []:
            text = str(ach).strip()
            if text:
                lines.append(f"- {text}")
        lines.append("")
        wrote_exp = True
    if not wrote_exp:
        lines.append("_No matching roles for this posting._")
        lines.append("")
    if scoped:
        projects = matching_projects(j, job)
    else:
        projects = [row for row in (j.get("projects") or []) if isinstance(row, dict) and draft_visible(row)]
    if projects:
        lines.append("## Projects")
        for proj in projects:
            name = str(proj.get("name") or "Project").strip() or "Project"
            lines.append(f"### {name}")
            for key in ("summary", "situation", "action", "outcome"):
                text = str(proj.get(key) or "").strip()
                if text:
                    lines.append(text)
            lines.append("")
    skill_names = matching_skill_names(j, job) if scoped else []
    if not scoped:
        raw_skills = j.get("skills") or []
        if isinstance(raw_skills, list):
            for s in raw_skills:
                n = str(s.get("name") or "").strip() if isinstance(s, dict) else str(s).strip()
                if n:
                    skill_names.append(n)
    if skill_names:
        lines.append("## Skills")
        lines.append(", ".join(skill_names))
        lines.append("")
    for answer in matching_answers(j, job) if scoped else []:
        if not any(line.startswith("## Saved answers") for line in lines):
            lines.append("## Saved answers")
        lines.append(f"- {answer['label']}: {answer['value']}")
    if any(line.startswith("## Saved answers") for line in lines):
        lines.append("")
    md = "\n".join(lines).strip() + "\n"
    return md


def offline_cover_letter(
    journal: Dict[str, Any] | None,
    job: Dict[str, Any] | None = None,
) -> str:
    """Heuristic cover letter from one or two journal stories.

    Used when no LLM wrote a letter. Never claims LLM quality.
    Does not paste achievement bullets or invent an outcome.
    """
    from .story_letter import build_offline_cover_letter

    return build_offline_cover_letter(journal, job)


def _restricted_input_package(job: Dict[str, Any]) -> Dict[str, Any]:
    """FAIL package. Journal text matching this posting is restricted, so no model ran."""
    from .term_scan import restricted_recovery

    return {
        "job_id": job.get("id") or job.get("title", "unknown"),
        "assessment": {},
        "tailored_summary": "",
        "suggested_bullets": [],
        "key_themes": [],
        "gaps_and_mitigation": [],
        "targeted_resume_md": "",
        "cover_letter_draft": "",
        "fact_sheet_draft": "",
        "qa_answers": [],
        "tracker_addition": {},
        "career_ops_report_seed": "",
        "raw_sources_used": [],
        "draft_roles": [],
        "draft_answers": [],
        "synthesis_method": "blocked_restricted_input",
        "ats_audit": {},
        "ats_audit_md": "",
        "outreach_variants": [],
        "submitted": False,
        "status": "FAIL",
        "recovery": restricted_recovery("model_input"),
    }


def _role_sentence_package(
    user_key: str,
    job: Dict[str, Any],
    role: Dict[str, Any],
    assessment: Dict[str, Any],
) -> Dict[str, Any]:
    """REVIEW package. Does not invent a sentence and is not a passing draft."""
    title = str(role.get("title") or "").strip()
    company = str(role.get("company") or "").strip()
    who = f"{title} at {company}" if company else title or "This role"
    cmd = f"gomjobbar role sentence {user_key} --title {json.dumps(title)}"
    if company:
        cmd += f" --company {json.dumps(company)}"
    cmd += " --sentence TEXT"
    recovery = (
        f"REVIEW: {who} has no description and no achievement, so no sentence was invented "
        "and no passing package was written. "
        f"Recovery: save one with `{cmd}`, or save it in the Home form, then run tailor or prepare again. "
        "Nothing was submitted."
    )
    return {
        "job_id": job.get("id") or job.get("title", "unknown"),
        "assessment": assessment,
        "tailored_summary": "",
        "suggested_bullets": [],
        "key_themes": [],
        "gaps_and_mitigation": [],
        "targeted_resume_md": "",
        "cover_letter_draft": "",
        "fact_sheet_draft": "",
        "qa_answers": [],
        "tracker_addition": {},
        "career_ops_report_seed": "",
        "raw_sources_used": ["matching_roles"],
        "draft_roles": [who] if title or company else [],
        "draft_answers": [],
        "synthesis_method": "role_sentence_required",
        "ats_audit": assessment.get("ats_audit") or {},
        "ats_audit_md": "",
        "outreach_variants": [],
        "submitted": False,
        "status": "REVIEW",
        "recovery": recovery,
        "send_check": {},
    }


def draft_outreach_variants(
    job: Dict[str, Any],
    journal: Dict[str, Any] | None = None,
) -> list[Dict[str, Any]]:
    """Three outreach drafts. Text only. Nothing is sent (Decision 0006).

    ``submitted`` is false on every variant. There is no SMTP, POST, or apply call.
    """
    title = str(job.get("title") or "this role").strip() or "this role"
    company = str(job.get("company") or "the hiring team").strip() or "the hiring team"
    who = str((journal or {}).get("name") or "I").strip() or "I"
    platform = str(job.get("platform_name") or job.get("source_platform") or "the board").strip() or "the board"
    drafts = [
        (
            "direct_technical",
            f"{title} — technical note",
            (
                "Draft only — not sent.\n\n"
                f"Hello {company},\n\n"
                f"{who} saw {title} on {platform}. "
                "The production work in the journal is what I would walk through. "
                "This tool does not submit the application.\n"
            ),
        ),
        (
            "resilience",
            f"{title} — context",
            (
                "Draft only — not sent.\n\n"
                f"Hello {company},\n\n"
                f"{title} needs someone who can keep a system up while the plan changes. "
                f"{who} can share one concrete episode from the journal if that is useful.\n"
            ),
        ),
        (
            "proof_of_work",
            f"{title} — proof of work",
            (
                "Draft only — not sent.\n\n"
                f"Hello {company},\n\n"
                f"For {title}, I would rather point at something already shipped than send a generic note. "
                "This draft is for a human to edit and send.\n"
            ),
        ),
    ]
    return [
        {
            "tone": tone,
            "subject": subject,
            "body": body,
            "channel": "draft",
            "submitted": False,
        }
        for tone, subject, body in drafts
    ]


def format_outreach_markdown(variants: list[Dict[str, Any]]) -> str:
    """Human-readable drafts. The file is not a send."""
    lines = [
        "# Outreach drafts",
        "",
        "Draft text only. Nothing was sent. submitted=false (Decision 0006).",
        "",
    ]
    for variant in variants:
        lines.append(f"## {variant.get('tone', 'draft')}")
        lines.append(f"Subject: {variant.get('subject', '')}")
        lines.append("")
        lines.append(str(variant.get("body") or "").rstrip())
        lines.append("")
        lines.append("submitted: false")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def draft_qa_answers(
    journal: Dict[str, Any] | None = None,
    job: Dict[str, Any] | None = None,
) -> list[Dict[str, Any]]:
    """Offline answers stay empty. A model path may append rows before the scan."""
    del journal, job
    return []


def apply_banned_draft_status(
    package: Dict[str, Any],
    job: Dict[str, Any] | None = None,
    *extra_texts: str,
) -> Dict[str, Any]:
    """FAIL when user or model text is restricted. Does not write a file.

    Posting sections and posting-only echoes are not a hit. A clean journal
    stays PASS when the posting itself names a level or a pay range. On PASS,
    REVIEW warnings for ambiguous hits are recorded on the package (rc-8).
    """
    from .model_guard import collect_review_warnings
    from .term_scan import package_restricted_source, restricted_recovery

    source = package_restricted_source(package, job)
    if source:
        package["status"] = "FAIL"
        package["recovery"] = restricted_recovery(source)
        package.pop("warnings", None)
        return package
    package["status"] = "PASS"
    package["recovery"] = ""
    blobs = [
        str(package.get("targeted_resume_md") or ""),
        str(package.get("cover_letter_draft") or ""),
        str(package.get("fact_sheet_draft") or ""),
        *extra_texts,
    ]
    package["warnings"] = collect_review_warnings(*blobs)
    return package


def required_skill_gaps(audit: Dict[str, Any]) -> list[str]:
    """Display text of required ATS terms the journal does not evidence.

    Uses the T-0026 audit (``missing`` rows with weight ``required``). Preferred
    misses stay off the list. Order follows the audit. Does not invent evidence.
    """
    names: list[str] = []
    seen: set[str] = set()
    for item in audit.get("missing") or []:
        if item.get("weight") != "required":
            continue
        display = str(item.get("display") or item.get("term") or "").strip()
        key = display.casefold()
        if not display or key in seen:
            continue
        seen.add(key)
        names.append(display)
    return names


# --- Core GomJobbar orchestrator ---
@dataclass
class GomJobbar:
    """HITL job-application intelligence orchestrator (never auto-submit).

    Journal, capture/catchbox, fit assessment (DSPy + heuristic fallback),
    synthesis/tailor, asks/packs, and career-ops-compatible tracker output.

    See docs/DECISIONS.md and docs/ARCHITECTURE.md before modifying.
    """

    db: ExperienceJournalDB = field(default_factory=ExperienceJournalDB)
    config: Dict[str, Any] = field(default_factory=lambda: CONFIG)
    job_control: JobControl = field(default_factory=lambda: JobControl.from_env(CONFIG))
    _lm: Any = field(default=None, init=False, repr=False)

    @property
    def lm(self):
        if self._lm is None:
            self._lm = configure_llm(self.job_control)
        return self._lm
    # See Decision 0004: lazy configuration so pure journal commands never pull dspy/litellm

    def _llm_backend_ready(self) -> bool:
        """True when a real backend or a test-injected LM is available.

        Missing GROK/XAI key and USE_OLLAMA=false used to still construct
        ``dspy.LM(xai/grok-4)`` and hit the network before heuristic fallback.
        Tests inject ``self._lm``. Offline dogfood skips DSPy entirely.
        """
        if self._lm is not None:
            return True
        cfg = self.config or {}
        if cfg.get("use_ollama"):
            return True
        if cfg.get("grok_api_key"):
            return True
        return False

    def _dspy_call(self, label: str, fn, *input_texts: str, inputs: list[str] | None = None):
        """Charge budget + timeout around one model call after a pre-model scan.

        ``inputs`` (or positional text) is required so a new caller cannot skip
        the Decision 0030 scan. Restricted text raises RestrictedModelInput and
        never reaches the model. Returns ``(result, warnings)`` so each call
        carries its own REVIEW warnings and nothing is stored on the instance.
        """
        from .model_guard import require_clear_for_model

        blobs = list(input_texts)
        if inputs is not None:
            blobs.extend(inputs)
        if not blobs:
            raise TypeError("model call is missing inputs to scan")
        warns = list(require_clear_for_model(*blobs))
        self.job_control.charge_call(label)
        return run_with_timeout(fn, self.job_control.llm_timeout_sec, label=label), warns

    def get_journal(self, user_key: str) -> Optional[Dict[str, Any]]:
        return self.db.get(user_key)

    def update_journal(self, user_key: str, data: Dict[str, Any]) -> None:
        self.db.insert_or_update(user_key, data)

    def asks_identify(
        self,
        user_key: str,
        job: Dict[str, Any],
        *,
        score: Dict[str, Any] | None = None,
        package: Dict[str, Any] | None = None,
        run_score: bool = False,
    ) -> Dict[str, Any]:
        """Identify gap-driven asks for this job (Phase C). Thin wrap of gomjobbar.asks."""
        from . import asks as asks_mod

        if score is None and run_score:
            score = self.assess_job_fit(user_key, job)
        return asks_mod.identify(self.db, user_key, job, score=score, package=package)

    def asks_fill(self, user_key: str, ask_id: str, *, sticky_id: str | None = None) -> Dict[str, Any]:
        from . import asks as asks_mod

        return asks_mod.fill_from_store(self.db, user_key, ask_id, sticky_id=sticky_id)

    def asks_create(
        self,
        user_key: str,
        *,
        answer_text: str,
        category: str,
        prompt_text: str = "",
        ask_id: str | None = None,
        tags: list[str] | None = None,
    ) -> Dict[str, Any]:
        from . import asks as asks_mod

        return asks_mod.create_once(
            self.db,
            user_key,
            answer_text=answer_text,
            category=category,
            prompt_text=prompt_text,
            ask_id=ask_id,
            tags=tags,
        )

    def asks_file(self, user_key: str, ask_id: str, *, answer_text: str | None = None) -> Dict[str, Any]:
        from . import asks as asks_mod

        return asks_mod.file_sticky(self.db, user_key, ask_id, answer_text=answer_text)

    def asks_list(self, user_key: str, *, job_id: str | None = None) -> Dict[str, Any]:
        from . import asks as asks_mod

        return asks_mod.list_store(self.db, user_key, job_id=job_id)

    def asks_dismiss(self, user_key: str, ask_id: str) -> Dict[str, Any]:
        from . import asks as asks_mod

        return asks_mod.dismiss_ask(self.db, user_key, ask_id)

    def capture_land(
        self,
        user_key: str,
        *,
        kind: str | None = None,
        title: str = "",
        filename: str | None = None,
        source_path: str | Path | None = None,
        raw_bytes: bytes | None = None,
        provenance: Dict[str, Any] | None = None,
        catch: Dict[str, Any] | None = None,
        text: str | None = None,
        dedupe_key: str | None = None,
    ) -> Dict[str, Any]:
        from . import capture as capture_mod

        return capture_mod.land(
            self.db,
            user_key,
            kind=kind,
            title=title,
            filename=filename,
            source_path=source_path,
            raw_bytes=raw_bytes,
            provenance=provenance,
            catch=catch,
            text=text,
            dedupe_key=dedupe_key,
        )

    def capture_list(self, user_key: str) -> Dict[str, Any]:
        from . import capture as capture_mod

        return capture_mod.list_items(self.db, user_key)

    def capture_process(
        self,
        user_key: str,
        item_id: str,
        *,
        require_full: bool = False,
        edited_extract: str | None = None,
    ) -> Dict[str, Any]:
        from . import capture as capture_mod

        return capture_mod.process(
            self.db,
            user_key,
            item_id,
            job_control=self.job_control,
            require_full=require_full,
            edited_extract=edited_extract,
        )

    def capture_apply(
        self,
        user_key: str,
        item_ids: list[str],
        *,
        confirm: bool = False,
    ) -> Dict[str, Any]:
        from . import capture as capture_mod

        return capture_mod.apply(self.db, user_key, item_ids, confirm=confirm)

    def capture_preview_apply(self, user_key: str, item_ids: list[str]) -> Dict[str, Any]:
        from . import capture as capture_mod

        return capture_mod.preview_apply(self.db, user_key, item_ids)

    def packs_assemble(
        self,
        user_key: str,
        job: Dict[str, Any],
        *,
        platform: str | None = None,
        module_ids: list[str] | None = None,
        package: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        from . import packs as packs_mod

        return packs_mod.assemble(
            self.db,
            user_key,
            job,
            platform=platform,
            module_ids=module_ids,
            package=package,
        )

    def packs_list(self, user_key: str, *, job_id: str | None = None) -> Dict[str, Any]:
        from . import packs as packs_mod

        return packs_mod.list_packs(self.db, user_key, job_id=job_id)

    def packs_show(
        self,
        user_key: str,
        pack_id: str | None = None,
        *,
        job_id: str | None = None,
    ) -> Dict[str, Any]:
        from . import packs as packs_mod

        return packs_mod.show_pack(self.db, user_key, pack_id, job_id=job_id)

    def packs_write(
        self,
        user_key: str,
        dest_dir: str | Path,
        *,
        pack_id: str | None = None,
        job: Dict[str, Any] | None = None,
        package: Dict[str, Any] | None = None,
        career_ops_path: str | Path | None = None,
        continue_warn: bool = False,
        format_tsv=None,
    ) -> Dict[str, Any]:
        from . import packs as packs_mod

        return packs_mod.write_pack(
            self.db,
            user_key,
            dest_dir,
            pack_id=pack_id,
            job=job,
            package=package,
            career_ops_path=career_ops_path or self.config.get("career_ops_path"),
            continue_warn=continue_warn,
            format_tsv=format_tsv,
        )

    def packs_pick(
        self,
        user_key: str,
        pack_id: str,
        slot_key: str,
        sticky_id: str,
    ) -> Dict[str, Any]:
        from . import packs as packs_mod

        return packs_mod.pick_slot(self.db, user_key, pack_id, slot_key, sticky_id)

    def packs_set_platform(
        self,
        user_key: str,
        pack_id: str,
        platform: str,
        *,
        confirm: bool = False,
        job: Dict[str, Any] | None = None,
        package: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        from . import packs as packs_mod

        return packs_mod.set_platform(
            self.db,
            user_key,
            pack_id,
            platform,
            confirm=confirm,
            job=job,
            package=package,
        )

    def packs_set_modules(
        self,
        user_key: str,
        pack_id: str,
        module_ids: list[str],
        *,
        job: Dict[str, Any] | None = None,
        package: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        from . import packs as packs_mod

        return packs_mod.set_modules(
            self.db,
            user_key,
            pack_id,
            module_ids,
            job=job,
            package=package,
        )

    def packs_add_module(
        self,
        user_key: str,
        *,
        module_id: str,
        name: str,
        slot_defs: list[Dict[str, Any]],
        platform_affinity: list[str] | None = None,
    ) -> Dict[str, Any]:
        from . import packs as packs_mod

        return packs_mod.add_module(
            self.db,
            user_key,
            module_id=module_id,
            name=name,
            slot_defs=slot_defs,
            platform_affinity=platform_affinity,
        )

    def catchbox_poll(
        self,
        user_key: str,
        *,
        dry_run: bool = False,
        limit: int = 20,
        delete: bool = False,
        force: bool = False,
    ) -> Dict[str, Any]:
        """Real catchbox poller for the GMX IMAP inbox.

        Fetches messages (preferring UNSEEN), converts them to timestamped
        raw_catch records (full original email preserved in raw_source + rich
        metadata), appends to the user's journal under "raw_catches".

        Messages are left on the server by default (delete=False). This is safe
        thanks to Message-ID deduplication in processed_message_ids. Use
        delete=True only when you want to remove them from the IMAP server after
        successful ingest (e.g. to keep the inbox clean for Thunderbird or other
        clients).

        Use force=True to ignore Message-ID deduplication and always ingest the
        most recent messages found by the search (useful for troubleshooting
        recent forwards).

        **Metadata capture priority (per current project vision):**
        - Message-ID deduplication / tracking is first-class (processed_message_ids
          maintained at journal root for safe, idempotent repeated polls).
        - Each catch now includes: message_id, in_reply_to, references, full
          interesting headers, has_attachments, size, etc.
        - raw_source is always the complete original email.

        Designed for low-friction capture: send short accomplishment notes to the
        catchbox address; run this periodically (or via future scheduled job).
        Later work can run DSPy over the raw_catches to synthesize structured
        achievements.

        See the catchbox discussion and .env setup.
        """
        gmx_user = self.config.get("gmx_imap_user")
        gmx_pw = self.config.get("gmx_imap_password")
        host = self.config.get("gmx_imap_host", "imap.gmx.com")
        port = self.config.get("gmx_imap_port", 993)

        if not gmx_user or not gmx_pw:
            return {
                "ok": False,
                "error": "Missing GMX_IMAP_USER or GMX_IMAP_PASSWORD in CONFIG/.env",
            }

        # Redaction for logs
        local = gmx_user.split("@")[0] if "@" in gmx_user else gmx_user[:3]
        domain = gmx_user.split("@")[-1] if "@" in gmx_user else "gmx.com"
        redacted = f"{local[:3]}***@{domain}"

        caught: list[Dict[str, Any]] = []
        errors: list[str] = []
        uids_to_delete: list[str] = []

        try:
            M = imaplib.IMAP4_SSL(host, port)
            M.login(gmx_user, gmx_pw)

            # Must SELECT a mailbox before SEARCH / UID SEARCH (IMAP protocol rule)
            M.select("INBOX")  # write state so we can delete later; use readonly=True only for dry-run if desired

            # To focus on recent forwards (avoiding old messages that are deduped and stay in inbox because delete is off),
            # first try a date-based search for the last 14 days. This ensures new fw emails are in the window even if INBOX has many old ones.
            from datetime import date, timedelta
            recent_date = (date.today() - timedelta(days=14)).strftime("%d-%b-%Y")
            typ, data = M.uid("SEARCH", f'SINCE {recent_date}')
            if typ != "OK" or not data or not data[0]:
                # Fallback to previous logic for unseen or all
                typ, data = M.uid("SEARCH", "UNSEEN")
                if typ != "OK" or not data or not data[0]:
                    typ, data = M.uid("SEARCH", "ALL")

            if typ != "OK" or not data or not data[0]:
                M.logout()
                return {
                    "ok": True,
                    "caught": 0,
                    "message": "No messages found (or search failed)",
                    "dry_run": dry_run,
                    "user_redacted": redacted,
                }

            uids = data[0].split()
            uids = uids[-limit:] if len(uids) > limit else uids  # newest-ish

            # Load existing seen Message-IDs for deduplication (idempotent / safe re-runs)
            journal_before = self.get_journal(user_key) or {}
            seen_ids = set(journal_before.get("processed_message_ids", []) or [])
            new_ids_this_run: list[str] = []

            for uid in uids:
                uid_str = uid.decode() if isinstance(uid, (bytes, bytearray)) else str(uid)
                try:
                    typ, msgdata = M.uid("FETCH", uid_str, "(RFC822)")
                    if typ != "OK" or not msgdata or not msgdata[0]:
                        errors.append(f"fetch failed for UID {uid_str}")
                        continue

                    # msgdata[0] is (flags, (header, body)) or similar; body is the RFC822
                    raw_bytes: bytes | None = None
                    if isinstance(msgdata[0], tuple) and len(msgdata[0]) > 1:
                        candidate = msgdata[0][1]
                        if isinstance(candidate, (bytes, bytearray)):
                            raw_bytes = bytes(candidate)
                    elif isinstance(msgdata[0], (bytes, bytearray)):
                        raw_bytes = bytes(msgdata[0])
                    else:
                        # sometimes the structure is [b'1 (RFC822 {N}', b'....']
                        for item in msgdata:
                            if isinstance(item, (bytes, bytearray)) and len(item) > 200:
                                raw_bytes = bytes(item)
                                break

                    if not raw_bytes:
                        errors.append(f"no body for UID {uid_str}")
                        continue

                    catch = _extract_catch_from_message(raw_bytes)
                    catch["uid"] = uid_str
                    catch["deleted"] = False

                    mid = catch.get("message_id", "").strip()
                    if not force and mid and mid in seen_ids:
                        # Already processed in a previous successful poll — skip (metadata tracking win)
                        errors.append(f"duplicate skipped (message_id already seen): {mid}")
                        continue

                    caught.append(catch)
                    if mid:
                        new_ids_this_run.append(mid)

                    if delete and not dry_run:
                        uids_to_delete.append(uid_str)

                except Exception as e:
                    errors.append(f"UID {uid_str}: {type(e).__name__}: {str(e)[:120]}")

            # Ingest into journal (raw append, preserving existing data per Decision 0002)
            if caught and not dry_run:
                journal = self.get_journal(user_key) or {}
                raw_catches = journal.setdefault("raw_catches", [])
                # Dedup by message_id to avoid storing the same forwarded email multiple times
                existing_mids = {c.get("message_id") for c in raw_catches if c.get("message_id")}
                new_caught = [c for c in caught if not c.get("message_id") or c.get("message_id") not in existing_mids]
                raw_catches.extend(new_caught)

                # Update seen Message-IDs for future dedup (core metadata tracking improvement)
                all_seen = set(journal.get("processed_message_ids", []) or [])
                all_seen.update(new_ids_this_run)
                journal["processed_message_ids"] = sorted(all_seen)  # stable list for JSON

                # convenience counter
                journal["raw_catches_count"] = len(raw_catches)
                self.update_journal(user_key, journal)
                # Phase G: same poll also lands email CaptureItems (unified inbox).
                if new_caught:
                    from . import capture as capture_mod

                    capture_mod.bridge_raw_catches(self.db, user_key, new_caught)
            elif new_ids_this_run and dry_run:
                # In dry-run we still surface what we *would* have marked seen
                pass

            # Deletion phase (only after successful ingest when not dry_run)
            deleted_count = 0
            if uids_to_delete and not dry_run and delete:
                for uid_str in uids_to_delete:
                    try:
                        M.uid("STORE", uid_str, "+FLAGS", "\\Deleted")
                        deleted_count += 1
                    except Exception as e:
                        errors.append(f"delete UID {uid_str} failed: {str(e)[:100]}")
                try:
                    M.expunge()
                except Exception:
                    pass

            M.logout()

            logger.info(
                "catchbox poll complete",
                user_key=user_key,
                caught=len(caught),
                deleted=deleted_count,
                dry_run=dry_run,
                user_redacted=redacted,
            )

            return {
                "ok": True,
                "caught": len(caught),
                "deleted": deleted_count,
                "dry_run": dry_run,
                "duplicates_skipped": len([e for e in errors if "duplicate skipped" in e]),
                "errors": errors,
                "user_redacted": redacted,
                "sample_subjects": [c.get("subject") for c in caught[:3]],
                "new_message_ids": new_ids_this_run[:5],
                "message": "Poll complete. Messages appended to raw_catches (if any). Messages left on server by default (use --delete to remove). Message-ID dedup active.",
            }

        except imaplib.IMAP4.error as e:
            err = str(e)
            if gmx_pw and gmx_pw in err:
                err = err.replace(gmx_pw, "***REDACTED***")
            logger.error("catchbox poll auth/protocol error", user_redacted=redacted, error=err[:300])
            return {"ok": False, "error": f"IMAP error: {err}", "user_redacted": redacted, "caught": len(caught)}
        except Exception as e:
            logger.error("catchbox poll unexpected error", error=type(e).__name__)
            return {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}", "caught": len(caught)}

    # See Decision 0003 (heuristic was Phase 0 only) and Decision 0007 (Pydantic + DSPy structured output).
    def assess_job_fit(self, user_key: str, job: Dict[str, Any]) -> Dict[str, Any]:
        """Return a Gom-Jabbar style fit assessment.

        Uses real DSPy structured prediction when possible (lazy LM). Falls back to
        the original keyword heuristic on any error (no key, LLM failure, etc.).
        """
        journal = self.get_journal(user_key) or {}
        from .draft_sources import draft_context

        focused = draft_context(journal, job)

        if focused["restricted_source"]:
            # Restricted journal text never reaches the model (Decision 0030).
            blocked = self._heuristic_assess(user_key, job)
            blocked["model_input_blocked"] = True
            return blocked
        if not self._llm_backend_ready():
            return self._heuristic_assess(user_key, job)

        try:
            # Trigger lazy LM (Decision 0004) — this is the only path that pulls dspy/litellm
            _ = self.lm
            import dspy

            class AssessJobFit(dspy.Signature):
                """Expert talent assessor for Gom-Jabbar Fit Scores.

                Score only the matching roles and saved answers in the context.
                Do not credit employers or projects that are not listed there.
                """
                candidate_journal: str = dspy.InputField(
                    desc="Matching journal roles and saved answers for this posting only"
                )
                job_posting: str = dspy.InputField(
                    desc="Job title + full description + requirements + company context"
                )

                overall_score: int = dspy.OutputField(desc="0-100 Gom-Jabbar Fit Score. Be strict — high scores require clear evidence of relevant impact.")
                skills_match: int = dspy.OutputField(desc="0-100 skills alignment")
                experience_match: int = dspy.OutputField(desc="0-100 relevance and seniority of experience")
                qualification_match: int = dspy.OutputField(desc="0-100 education/qualifications fit")
                reasoning: str = dspy.OutputField(desc="Evidence-based analysis citing specific journal items vs. the job")
                recommendations: list[str] = dspy.OutputField(desc="Actionable suggestions for the candidate")
                missing_skills: list[str] = dspy.OutputField()
                strength_areas: list[str] = dspy.OutputField()

            journal_text = focused["text"]
            job_text = (
                f"Title: {job.get('title', '')}\n"
                f"Description: {job.get('description', '')}\n"
                f"Requirements: {job.get('requirements', '') or job.get('description', '')}"
            )

            predictor = dspy.Predict(AssessJobFit)
            pred, warns = self._dspy_call(
                "assess_job_fit",
                lambda: predictor(candidate_journal=journal_text, job_posting=job_text),
                inputs=[journal_text],
            )

            assessment = {
                "job_id": job.get("id") or job.get("title", "unknown"),
                "overall_score": int(getattr(pred, "overall_score", 50)),
                "skills_match": int(getattr(pred, "skills_match", 50)),
                "experience_match": int(getattr(pred, "experience_match", 50)),
                "qualification_match": int(getattr(pred, "qualification_match", 50)),
                "reasoning": getattr(pred, "reasoning", "DSPy assessment completed."),
                "recommendations": pred.recommendations if isinstance(getattr(pred, "recommendations", None), list) else [str(getattr(pred, "recommendations", "Review manually"))],
                "missing_skills": getattr(pred, "missing_skills", []) if isinstance(getattr(pred, "missing_skills", None), list) else [],
                "strength_areas": getattr(pred, "strength_areas", []) if isinstance(getattr(pred, "strength_areas", None), list) else [],
                "assessment_method": "dspy",
            }
            _attach_matches(assessment, focused)
            assessment["warnings"] = list(warns)
            logger.info("job fit assessed (dspy)", user_key=user_key, score=assessment["overall_score"])
            return self._finish_assessment(assessment, user_key, job)

        except (LLMTimeoutError, LLMBudgetExceeded) as exc:
            logger.warning("job control stopped assess; heuristic fallback", error=str(exc)[:200])
            return self._heuristic_assess(user_key, job)
        except Exception as exc:
            # Any failure (missing key, dspy not installed/configured, LLM error, parse error) → safe fallback
            logger.warning("DSPy job fit assessment failed; using heuristic fallback", error=str(exc)[:200])
            return self._heuristic_assess(user_key, job)

    def _serialize_journal_for_assessment(self, journal: Dict[str, Any], *, max_catches: int = 15) -> str:
        """Create a compact, evidence-rich text for the LLM from the journal.

        Prioritizes achievements, raw_* source material, and recent raw_catches
        from the catchbox (the low-friction accomplishment inbox).

        This is the main bridge from the catchbox metadata work into the
        intelligence/synthesis layer.
        """
        parts: list[str] = []
        if name := journal.get("name"):
            parts.append(f"Candidate: {name}")

        if raw := (journal.get("raw_text") or journal.get("raw_linkedin") or journal.get("raw_source")):
            parts.append("RAW SOURCE CONTEXT (use for accuracy):\n" + str(raw)[:2500])

        from .draft_sources import draft_visible

        visible_exps = [
            exp
            for exp in (journal.get("experiences") or [])
            if isinstance(exp, dict) and draft_visible(exp)
        ]
        for exp in visible_exps[:8]:
            title = exp.get("title", "")
            company = exp.get("company", "")
            achs = exp.get("achievements") or []
            desc = "; ".join(achs) if achs else exp.get("description", "")
            parts.append(f"• {title} at {company}: {desc}")

        skills = journal.get("skills", [])
        if skills:
            skill_names: list[str] = []
            for s in skills[:12]:
                if isinstance(s, dict):
                    skill_names.append(str(s.get("name") or ""))
                else:
                    skill_names.append(str(s))
            parts.append(f"Skills: {', '.join(skill_names)}")

        # Bring in recent catchbox notes (the new primary source of fresh, quantifiable accomplishments)
        catches = journal.get("raw_catches", []) or []
        recent_catches = catches[-max_catches:] if catches else []
        if recent_catches:
            parts.append("\nRECENT ACCOMPLISHMENT NOTES (from catchbox — raw, near-real-time):")
            for c in recent_catches:
                ts = c.get("ts", "")[:10]
                subj = c.get("subject") or ""
                body = (c.get("body") or "")[:600].replace("\n", " ")
                thread_hint = ""
                if c.get("in_reply_to") or c.get("references"):
                    thread_hint = " [threaded]"
                line = f"- [{ts}] {subj}{thread_hint}: {body}"
                parts.append(line.strip())

        return "\n".join(parts)

    def _heuristic_assess(self, user_key: str, job: Dict[str, Any]) -> Dict[str, Any]:
        """Keyword fallback scored from matching roles and skills, not the whole journal."""
        journal = self.get_journal(user_key) or {}
        from .draft_sources import draft_context

        focused = draft_context(journal, job)
        roles = focused["roles"]
        skill_names = focused["skills"]
        if skill_names:
            skills_match = min(95.0, 50.0 + 15.0 * len(skill_names))
        else:
            skills_match = 20.0
        if roles:
            experience_match = min(90.0, 45.0 + 15.0 * len(roles))
            reasoning = (
                "Heuristic fallback from matching roles only: "
                + ", ".join(str(exp.get("title") or "Role") for exp in roles)
                + "."
            )
            recommendations = ["Ensure GROK_API_KEY or Ollama is configured for full DSPy scoring."]
        else:
            experience_match = 15.0
            reasoning = "No journal role matches this posting. Unrelated roles were not scored."
            recommendations = ["Add a role that matches this posting before treating the score as evidence."]
        overall = round((skills_match + experience_match) / 2, 1)
        assessment = {
            "job_id": job.get("id") or job.get("title", "unknown"),
            "overall_score": overall,
            "skills_match": skills_match,
            "experience_match": experience_match,
            "qualification_match": 50.0 if roles else 20.0,
            "reasoning": reasoning,
            "recommendations": recommendations,
            "missing_skills": [],  # _with_ats replaces this with required ATS gaps
            "strength_areas": skill_names[:3],
            "assessment_method": "heuristic_fallback",
        }
        _attach_matches(assessment, focused)
        if not focused.get("restricted_source") and focused.get("text"):
            from .model_guard import require_clear_for_model

            assessment["warnings"] = list(require_clear_for_model(focused["text"]))
        logger.info("job fit assessed (heuristic fallback)", user_key=user_key, score=assessment["overall_score"])
        return self._finish_assessment(assessment, user_key, job)

    def _finish_assessment(
        self,
        assessment: Dict[str, Any],
        user_key: str,
        job: Dict[str, Any],
    ) -> Dict[str, Any]:
        """ATS audit, then the niche tier boost. Synthesize reuses this dict as-is."""
        return apply_platform_boost(self._with_ats(assessment, user_key, job), job)

    def _with_ats(self, assessment: Dict[str, Any], user_key: str, job: Dict[str, Any]) -> Dict[str, Any]:
        """Attach deterministic ATS gap report. Does not change overall_score.

        Heuristic fallback has no model-written gaps. ``missing_skills`` becomes
        the required lexicon terms the journal does not evidence, so asks
        identify can emit ``Can you cite Go?``. A DSPy list is left as returned.
        """
        journal = self.get_journal(user_key) or {}
        audit = audit_job_against_journal(job, journal)
        assessment["ats_audit"] = audit
        if assessment.get("assessment_method") == "heuristic_fallback":
            assessment["missing_skills"] = required_skill_gaps(audit)
        return assessment

    def ats_audit(self, user_key: str, job: Dict[str, Any]) -> Dict[str, Any]:
        """T-0026: keyword/ATS coverage vs journal. No LLM. Safe for CI and pre-send checks."""
        return audit_job_against_journal(job, self.get_journal(user_key) or {})

    def synthesize_for_job(
        self,
        user_key: str,
        job: Dict[str, Any],
        *,
        max_catches: int = 15,
    ) -> Dict[str, Any]:
        """
        First version of synthesis: produce job-specific tailored materials.

        Takes the full journal (including recent raw_catches from the catchbox)
        and a target job posting, then generates actionable tailoring guidance
        and draft content.

        This is the beginning of the "synthesized data pipeline" — moving from
        raw capture to tailored output for a specific opportunity.

        Currently returns:
        - The fit assessment (for grounding)
        - A tailored positioning / summary statement
        - Suggested achievement bullets rewritten for this role
        - Key themes to emphasize
        - Notable gaps / how to address them

        The job posting is accepted as a dict (same contract as assess_job_fit).
        Job fetching / URL ingestion can be added later as a thin layer on top.
        """
        journal = self.get_journal(user_key) or {}
        from .draft_sources import draft_context

        focused = draft_context(journal, job)

        # Fit score, including the niche tier boost, lives only on this dict.
        # Do not add platform_boost again here.
        assessment = self.assess_job_fit(user_key, job)

        if focused["restricted_source"] or not self._llm_backend_ready():
            blocked = bool(focused["restricted_source"])
            return {
                "job_id": job.get("id") or job.get("title", "unknown"),
                "assessment": assessment,
                "tailored_summary": "",
                "suggested_bullets": [],
                "key_themes": [],
                "gaps_and_mitigation": [],
                "synthesis_method": "blocked_restricted_input" if blocked else "assessment_only_fallback",
                "error": "restricted journal text; no model call" if blocked else "no LLM backend configured",
            }

        try:
            _ = self.lm  # trigger lazy DSPy config
            import dspy

            class SynthesizeTailoring(dspy.Signature):
                """Expert resume/application tailor.

                Given a candidate's journal (including recent raw accomplishment
                notes) and a specific job posting, produce concise, high-signal
                tailored materials that are truthful to the source data.
                """
                candidate_context: str = dspy.InputField(
                    desc="Serialized journal + recent raw_catches from the catchbox"
                )
                job_posting: str = dspy.InputField(
                    desc="Target job title, description, requirements, and company context"
                )
                fit_assessment: str = dspy.InputField(
                    desc="Existing fit assessment reasoning for this role"
                )

                tailored_summary: str = dspy.OutputField(
                    desc="2-4 sentence positioning statement optimized for this specific role"
                )
                suggested_bullets: list[str] = dspy.OutputField(
                    desc="4-7 strong, quantified achievement bullets rewritten to align with the job (stay truthful to source)"
                )
                key_themes: list[str] = dspy.OutputField(
                    desc="3-5 themes or strengths to lead with in applications and interviews for this role"
                )
                gaps_and_mitigation: list[str] = dspy.OutputField(
                    desc="Notable gaps for this role and brief, honest ways to address them"
                )

            journal_text = focused["text"]
            job_text = (
                f"Title: {job.get('title', '')}\n"
                f"Description: {job.get('description', '')}\n"
                f"Requirements: {job.get('requirements', '') or job.get('description', '')}"
            )
            assessment_text = assessment.get("reasoning", "") + format_ats_prompt_suffix(
                assessment.get("ats_audit")
            )

            predictor = dspy.Predict(SynthesizeTailoring)
            pred, _warns = self._dspy_call(
                "synthesize_for_job",
                lambda: predictor(
                    candidate_context=journal_text,
                    job_posting=job_text,
                    fit_assessment=assessment_text,
                ),
                inputs=[journal_text],
            )

            synthesis = {
                "job_id": job.get("id") or job.get("title", "unknown"),
                "assessment": assessment,
                "tailored_summary": getattr(pred, "tailored_summary", ""),
                "suggested_bullets": pred.suggested_bullets if isinstance(getattr(pred, "suggested_bullets", None), list) else [],
                "key_themes": pred.key_themes if isinstance(getattr(pred, "key_themes", None), list) else [],
                "gaps_and_mitigation": pred.gaps_and_mitigation if isinstance(getattr(pred, "gaps_and_mitigation", None), list) else [],
                "synthesis_method": "dspy",
            }

            logger.info("synthesis generated", user_key=user_key, job=synthesis["job_id"])
            return synthesis

        except (LLMTimeoutError, LLMBudgetExceeded) as exc:
            logger.warning("job control stopped synthesize; assessment-only fallback", error=str(exc)[:200])
            return {
                "job_id": job.get("id") or job.get("title", "unknown"),
                "assessment": assessment,
                "tailored_summary": "",
                "suggested_bullets": [],
                "key_themes": [],
                "gaps_and_mitigation": [],
                "synthesis_method": "assessment_only_fallback",
                "error": str(exc)[:200],
            }
        except Exception as exc:
            logger.warning("DSPy synthesis failed; returning assessment-only result", error=str(exc)[:200])
            return {
                "job_id": job.get("id") or job.get("title", "unknown"),
                "assessment": assessment,
                "tailored_summary": "",
                "suggested_bullets": [],
                "key_themes": [],
                "gaps_and_mitigation": [],
                "synthesis_method": "assessment_only_fallback",
                "error": str(exc)[:200],
            }

    def to_career_ops_tracker_addition(
        self,
        synthesis: Dict[str, Any],
        job: Dict[str, Any],
        *,
        date: str | None = None,
        status: str = "Evaluated",
        pdf_link: str = "",
        report_link: str = "",
        notes: str = "",
    ) -> Dict[str, str]:
        """
        Format a synthesis result into a row compatible with career-ops
        tracker additions (batch/tracker-additions/ and merge-tracker.mjs).

        This is the starting point for "A" in the integration plan:
        making gomjobbar synthesis output consumable by career-ops.

        Returns a dict with keys suitable for TSV or markdown table output.
        """
        from datetime import datetime as _dt, timezone as _tz

        if date is None:
            date = _dt.now(_tz.utc).strftime("%Y-%m-%d")

        company = job.get("company") or job.get("hiringOrganization", {}).get("name") or ""
        role = synthesis.get("job_id") or job.get("title", "")

        assessment = synthesis.get("assessment", {})
        score = assessment.get("overall_score", "")

        # Normalize status to something career-ops likes
        canonical = {
            "evaluated": "Evaluated",
            "applied": "Applied",
            "responded": "Responded",
            "interview": "Interview",
            "offer": "Offer",
            "rejected": "Rejected",
            "discarded": "Discarded",
            "skip": "SKIP",
        }
        status = canonical.get(status.lower(), "Evaluated")

        return {
            "date": date,
            "company": company.strip(),
            "role": role.strip(),
            "status": status,
            "score": str(score) if score else "",
            "pdf": pdf_link,
            "report": report_link,
            "notes": notes,
        }

    def format_tracker_addition_tsv(self, addition: Dict[str, str], num: str = "") -> str:
        """Return a TSV line suitable for batch/tracker-additions/."""
        cols = [
            num,
            addition.get("date", ""),
            addition.get("company", ""),
            addition.get("role", ""),
            addition.get("status", "Evaluated"),
            addition.get("score", ""),
            addition.get("pdf", ""),
            addition.get("report", ""),
            addition.get("notes", ""),
        ]
        return "\t".join(str(c) for c in cols)

    def to_career_ops_report_seed(
        self,
        package: Dict[str, Any],
        job: Dict[str, Any],
        *,
        date: str | None = None,
        report_num: str = "",
    ) -> str:
        """
        Generate a richer markdown "report seed" compatible with career-ops
        reports/ format. This is additive (Gom-Jabbar fast 0-100 + tailored
        synthesis) and can be consumed or extended by career-ops modes (e.g.
        as input to personalization plan in E, gaps in B, or interview prep in F).

        Never replaces the full A-F evaluation that career-ops performs.
        Output can be written as `gom-report-seed-{slug}.md` or pasted into jds/
        or a reports/ stub.

        See plan Phase C and ARCHITECTURE handoff notes.
        """
        from datetime import datetime, timezone

        if date is None:
            date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        assessment = package.get("assessment", {}) or {}
        title = job.get("title", package.get("job_id", "Unknown Role"))
        company = job.get("company", job.get("hiringOrganization", {}).get("name", ""))
        url = job.get("source_url", job.get("url", ""))

        score = assessment.get("overall_score", "")
        skills = assessment.get("skills_match", "")
        exp = assessment.get("experience_match", "")
        qual = assessment.get("qualification_match", "")

        summary = package.get("tailored_summary", "")
        bullets = package.get("suggested_bullets", [])
        themes = package.get("key_themes", [])
        gaps = package.get("gaps_and_mitigation", [])

        seed = f"""# Gom-Jabbar Report Seed: {company + " -- " if company else ""}{title}

**Date:** {date}
**Gom-Jabbar Score:** {score}/100 (Skills: {skills}, Experience: {exp}, Qualification: {qual})
**URL:** {url}
**Source:** gom-jobbar (additive to career-ops A-F scoring){self._niche_score_line(assessment)}

---

## Gom-Jabbar Fit Assessment

**Overall (0-100):** {score}
**Skills Match:** {skills}
**Experience Match:** {exp}
**Qualification Match:** {qual}

**Reasoning:**
{assessment.get("reasoning", "(see full package)")}

**Strength Areas:**
{chr(10).join(f"- {s}" for s in assessment.get("strength_areas", [])) or "- (none surfaced)"}

**Missing Skills (for B Gaps / E Personalization):**
{chr(10).join(f"- {s}" for s in assessment.get("missing_skills", [])) or "- (none surfaced)"}

**Recommendations:**
{chr(10).join(f"- {r}" for r in assessment.get("recommendations", [])) or "- (none surfaced)"}

**ATS keyword coverage (T-0026, additive):** { (assessment.get("ats_audit") or {}).get("ats_score", "n/a") }/100
- Matched: {", ".join((m.get("display") or m.get("term", "")) for m in (assessment.get("ats_audit") or {}).get("matched", [])) or "(none)"}
- Missing (do not invent): {", ".join((m.get("display") or m.get("term", "")) for m in (assessment.get("ats_audit") or {}).get("missing", [])) or "(none)"}

---

## Tailored Synthesis (for E Personalization Plan & F Interview Prep)

**Positioning / Summary (use in E or as CV summary seed):**
{summary or "(see tailored_summary in synthesis.json)"}

**Prioritized Bullets (rewrite relevant CV bullets with these):**
{chr(10).join(f"- {b}" for b in bullets) or "(see suggested_bullets)"}

**Key Themes to Lead With:**
{chr(10).join(f"- {t}" for t in themes) or "(see key_themes)"}

**Gaps & Mitigation (direct input to B Gaps table):**
{chr(10).join(f"- {g}" for g in gaps) or "(see gaps_and_mitigation)"}

---

**Keywords Extracted (Gom synthesis):**
{", ".join(themes + assessment.get("missing_skills", []))[:300] or "N/A"}

**Raw Sources Used:** {", ".join(package.get("raw_sources_used", ["journal"]))}

**Next (human + career-ops):** 
- Feed the bullets/themes/gaps into your Personalization Plan (E).
- Use strengths + gaps for CV Match (B) and Interview Plan (F).
- Run full career-ops A-F evaluation for canonical report + PDF.
- Update tracker with this Gom score as additive data point.
"""

        return seed.strip()

    @staticmethod
    def _niche_score_line(assessment: Dict[str, Any]) -> str:
        """Show the shared niche boost. Empty when the posting has no catalog platform."""
        platform = assessment.get("source_platform")
        if not platform:
            return ""
        tier = assessment.get("tier")
        tier_label = tier if tier else "unset"
        return (
            f"\n**Niche source:** {platform} tier {tier_label}"
            f" · boost +{assessment.get('platform_boost', 0)}"
            f" (withheld {assessment.get('platform_boost_withheld', 0)})"
            f" · fit read {assessment.get('fit_read', '')}"
            f" · platform read {assessment.get('platform_read', '')}"
        )

    def import_journal(
        self,
        user_key: str,
        source: str | Path,
        format: str = "auto",
        merge: bool = False,
    ) -> Dict[str, Any]:
        """
        Import experience data from LinkedIn exports, PDFs, text documents, DOCX,
        or career-ops files and store it in the journal for `user_key`.

        See `load_journal_from` and docs/DECISIONS.md for supported formats and rationale.
        """
        data = load_journal_from(source, format_hint=format if format != "auto" else None)

        if merge:
            existing = self.get_journal(user_key) or {}
            # naive merge (skills union, experiences append, etc.)
            for k in ("skills", "experiences", "education"):
                if k in data:
                    existing.setdefault(k, [])
                    existing[k].extend(data[k])
            if "raw_text" in data:
                existing["raw_text"] = (existing.get("raw_text", "") + "\n---\n" + data["raw_text"])[:50000]
            data = existing

        self.update_journal(user_key, data)
        logger.info("journal imported", user_key=user_key, source=str(source), format=format)
        return data

    def generate_tailored_application(
        self,
        user_key: str,
        job: Dict[str, Any],
        *,
        max_catches: int = 15,
        generate_outreach: bool = False,
    ) -> Dict[str, Any]:
        """
        Produce the full tailored application artifact package.

        This is the primary deliverable for the project vision (Decision 0010):
        a machine-readable + human-reviewable set of materials synthesized
        from the journal (including fresh raw_catches) for a specific target job.

        Reuses assess + synthesize for grounding, then runs a dedicated DSPy
        step (inspired by retired generateTargetedResume.ts) to emit a full
        targeted resume markdown draft + optional cover/qa elements.

        Returns a dict compatible with TailoredApplication (plus the nested
        assessment and a ready tracker_addition).
        """
        # Fresh budget for this orchestration (assess + synthesize + targeted materials)
        self.job_control.reset_budget()

        journal = self.get_journal(user_key) or {}
        from .draft_sources import draft_context as _draft_context
        from .draft_sources import first_role_needing_sentence

        if _draft_context(journal, job)["restricted_source"]:
            # Scan before any model call (Decision 0030). Nothing is sent or written.
            logger.info("tailored application blocked before the model", user_key=user_key)
            return _restricted_input_package(job)

        needing = first_role_needing_sentence(journal, job)
        if needing:
            assessment = self.assess_job_fit(user_key, job)
            logger.info(
                "tailored application blocked pending a role sentence",
                user_key=user_key,
                role=str(needing.get("title") or ""),
            )
            return _role_sentence_package(user_key, job, needing, assessment)

        # Base synthesis (already pulls rich context + catches + fit)
        synthesis = self.synthesize_for_job(user_key, job, max_catches=max_catches)
        assessment = synthesis.get("assessment", {}) or self.assess_job_fit(user_key, job)

        journal = self.get_journal(user_key) or {}
        from .draft_sources import draft_context

        focused = draft_context(journal, job)
        journal_text = focused["text"]
        job_text = (
            f"Title: {job.get('title', '')}\n"
            f"Description: {job.get('description', '')}\n"
            f"Requirements: {job.get('requirements', '') or job.get('description', '')}"
        )

        tailored_md = ""
        cover_draft = ""
        qa: list[Dict[str, Any]] = draft_qa_answers(journal, job)

        def _offline_md(note: str) -> str:
            stub = offline_resume_from_experiences(journal, job)
            extra: list[str] = []
            summary = str(synthesis.get("tailored_summary") or "").strip()
            if summary:
                extra.append("## Positioning (synthesis)\n" + summary)
            bullets = synthesis.get("suggested_bullets") or []
            if isinstance(bullets, list) and bullets:
                extra.append(
                    "## Key achievements for this role\n" + "\n".join(f"- {b}" for b in bullets)
                )
            if extra:
                stub = stub.rstrip() + "\n\n" + "\n\n".join(extra) + "\n"
            if note:
                stub = stub.rstrip() + f"\n\n_{note}_\n"
            return stub

        if not self._llm_backend_ready():
            tailored_md = _offline_md("offline stub — LLM unavailable.")
            cover_draft = offline_cover_letter(journal, job)
            synthesis_method = "offline_stub"
        else:
            try:
                _ = self.lm
                import dspy

                class GenerateTargetedMaterials(dspy.Signature):
                    """Expert ATS-aware resume + application materials generator.

                    Port/adapt key principles from retired-code/calude-ts/src/dspy/generateTargetedResume.ts
                    and applicationQuestionAnswerer.ts:
                    - Natural keyword optimization for ATS + human appeal
                    - Prioritize most relevant quantified achievements on the resume
                    - Truthful to source journal/raw_catches (no fabrication)
                    - Clean simple markdown sections
                    - Cover letter: 1-2 stories, each situation then action then outcome,
                      from facts whose visibility is resume, public, or unset.
                      Never invent a situation or an outcome. If the outcome is missing,
                      skip that story or ask. No skill lists, no "I am writing to apply"
                      or "I am writing about", no pasted resume bullets. Leave numbers
                      on the resume unless the journal outcome already states that number.
                    - 1-2 example Q&A
                    """
                    candidate_context: str = dspy.InputField(
                        desc="Matching journal roles and saved answers for this posting only. A role may include visibility and situation, action, outcome."
                    )
                    job_posting: str = dspy.InputField(desc="Target job title + full description + requirements")
                    fit_assessment: str = dspy.InputField(desc="Fit reasoning, missing skills, strength areas")

                    targeted_resume_md: str = dspy.OutputField(
                        desc="Complete, self-contained Markdown resume draft tailored to this job. Use ## Summary, ## Experience (rewritten bullets for relevance), ## Skills (prioritized), ## Education. Keep truthful and quantified."
                    )
                    cover_letter_draft: str = dspy.OutputField(
                        desc=(
                            "Cover letter of 1-2 stories. Each story is situation, then action, then outcome, "
                            "using only journal facts whose visibility is resume, public, or unset. "
                            "Do not use a fact marked journal or private. "
                            "Do not invent a situation or an outcome. If the outcome is missing, skip that story "
                            "or ask the person, and do not make one up. "
                            "No skill or tool list, no formulaic opener such as 'I am writing to apply' or "
                            "'I am writing about', and no pasted resume bullets. "
                            "Leave metrics on the resume unless one number is already the stated outcome."
                        )
                    )
                    example_qa: list[str] = dspy.OutputField(
                        desc="1-3 example answers to typical application questions (e.g. 'Why us?', 'Tell us about a challenge'). Each as a short string 'Q: ... A: ...'."
                    )

                predictor = dspy.Predict(GenerateTargetedMaterials)
                pred, _warns = self._dspy_call(
                    "generate_targeted_materials",
                    lambda: predictor(
                        candidate_context=journal_text,
                        job_posting=job_text,
                        fit_assessment=assessment.get("reasoning", "") + format_ats_prompt_suffix(
                            assessment.get("ats_audit")
                        ),
                    ),
                    inputs=[journal_text],
                )

                tailored_md = getattr(pred, "targeted_resume_md", "") or ""
                cover_draft = getattr(pred, "cover_letter_draft", "") or ""
                raw_qa = getattr(pred, "example_qa", []) or []
                for item in raw_qa:
                    if isinstance(item, str) and "A:" in item:
                        qa.append({"raw": item})

                synthesis_method = "dspy"
            except (LLMTimeoutError, LLMBudgetExceeded) as exc:
                logger.warning(
                    "job control stopped targeted materials; offline experience stub",
                    error=str(exc)[:200],
                )
                tailored_md = _offline_md(f"offline stub — generation stopped by job control ({exc}).")
                cover_draft = offline_cover_letter(journal, job)
                synthesis_method = "offline_stub"
            except Exception as exc:
                logger.warning(
                    "DSPy targeted materials generation failed; using offline experience stub",
                    error=str(exc)[:200],
                )
                tailored_md = _offline_md("offline stub — LLM unavailable.")
                cover_draft = offline_cover_letter(journal, job)
                synthesis_method = "offline_stub"

        if not (tailored_md or "").strip():
            tailored_md = _offline_md("offline stub — LLM returned empty resume.")
            synthesis_method = "offline_stub"
        if not (cover_draft or "").strip():
            cover_draft = offline_cover_letter(journal, job)

        from .fact_sheet import build_fact_sheet

        fact_sheet = build_fact_sheet(journal, job)

        # Build tracker row (reuse existing helper)
        tracker = self.to_career_ops_tracker_addition(synthesis, job)

        # Richer report seed for career-ops (additive)
        report_seed = self.to_career_ops_report_seed(
            {"assessment": assessment, **synthesis}, job
        )

        ats = assessment.get("ats_audit") or {}
        ats_md = format_ats_markdown(ats, title=str(job.get("title") or "")) if ats else ""

        package = {
            "job_id": synthesis.get("job_id") or job.get("title", "unknown"),
            "assessment": assessment,
            "tailored_summary": synthesis.get("tailored_summary", ""),
            "suggested_bullets": synthesis.get("suggested_bullets", []),
            "key_themes": synthesis.get("key_themes", []),
            "gaps_and_mitigation": synthesis.get("gaps_and_mitigation", []),
            "targeted_resume_md": tailored_md,
            "cover_letter_draft": cover_draft,
            "fact_sheet_draft": fact_sheet,
            "qa_answers": qa,
            "tracker_addition": tracker,
            "career_ops_report_seed": report_seed,
            "raw_sources_used": ["matching_roles", "saved_answers", "job_source"],
            "draft_roles": [
                " at ".join(
                    part
                    for part in (str(exp.get("title") or "").strip(), str(exp.get("company") or "").strip())
                    if part
                )
                for exp in focused["roles"]
            ],
            "draft_answers": [answer["label"] for answer in focused["answers"]],
            "synthesis_method": synthesis_method,
            "ats_audit": ats,
            "ats_audit_md": ats_md,
            "outreach_variants": draft_outreach_variants(job, journal) if generate_outreach else [],
            "submitted": False,
        }

        # Best-effort validation shape (the Pydantic model)
        try:
            _ = TailoredApplication(**package)
        except Exception:
            pass  # shape is best effort for now; consumers can coerce

        from .resume_check import send_check

        package["send_check"] = send_check(tailored_md, job=job, journal=journal)
        apply_banned_draft_status(package, job, journal_text)

        logger.info("tailored application generated", user_key=user_key, job=package["job_id"], method=synthesis_method)
        return package

    def distill_catches(
        self,
        user_key: str,
        *,
        limit: int = 50,
        dry_run: bool = True,
        apply: bool = False,
        include_job_leads: bool = True,
        reprocess_existing: bool = False,
    ) -> Dict[str, Any]:
        """
        Distill raw_catches (and optionally existing journal content from imported
        resumes/PDFs/Word/cv.md) into structured Experience entries and job leads.

        This is the "cheap win" from the plan: turns low-friction IMAP notes
        (accomplishments like "setup ceph cluster...") + forwarded job URLs into
        high-quality, mergeable journal data for better future synthesis/tailoring.

        Supports:
        - Additive ingestion from catchbox poller (main use).
        - Re-evaluation/enrichment of existing imported resume data.
        - Auto-detection and loading of job posting URLs (Indeed, LinkedIn, ATS, etc.).

        Always safe by default (--dry-run shows proposals). --apply performs the merge
        (deduplicates by title+company, user can review first).

        Returns detailed report with proposed_experiences, job_leads, changes, etc.
        """
        journal = self.get_journal(user_key) or {}
        catches = (journal.get("raw_catches", []) or [])[-limit:]

        proposed_experiences: list[Dict[str, Any]] = []
        proposed_job_leads: list[Dict[str, Any]] = []
        errors: list[str] = []
        report_blocked = False
        scan_warnings: list[str] = []

        # 1. Process raw_catches (accomplishments + job forwards)
        for c in catches:
            text = f"{c.get('subject', '')}\n{c.get('body', '')}".strip()
            if not text:
                continue

            # Detect job lead URLs (broader + robust even if full fetch fails)
            if include_job_leads:
                urls = re.findall(r"https?://[^\s\"'<>)]+", text)  # tolerant of markdown/forward junk
                job_keywords = [
                    "indeed.com", "linkedin.com/jobs", "greenhouse.io", "lever.co",
                    "workday", "careers.", "jobs.", "jobvite", "myworkday", "breezy.hr",
                    "ashbyhq.com", "teamtailor.com", "recruitee.com", "applytojob.com",
                    "ziprecruiter.com", "glassdoor.com", "monster.com"
                ]
                job_like = []
                for u in urls:
                    u_clean = u.rstrip(").,;\"'")
                    # Strip common tracking/query junk
                    if "?" in u_clean:
                        base = u_clean.split("?")[0]
                        if any(k in base.lower() for k in job_keywords):
                            u_clean = base
                    if any(k in u_clean.lower() for k in job_keywords):
                        job_like.append(u_clean)

                for ju in job_like:
                    if ju not in [jl.get("source_url") for jl in proposed_job_leads]:
                        lead = {
                            "source_url": ju,
                            "source": "catchbox",
                            "caught_ts": c.get("ts"),
                            "from_catch_subject": c.get("subject"),
                            "title": None,
                            "description": None,
                        }

                        # Best title candidates:
                        # 1. Subject for LinkedIn/Indeed "Fw:" job alert forwards (the title is usually in the subject)
                        # 2. Text immediately before the URL in body (for manual "Title https://..." forwards)
                        cleaned_subject = c.get("subject", "")
                        for prefix in ["Fw: ", "Re: ", "Fwd: "]:
                            if cleaned_subject.lower().startswith(prefix.lower()):
                                cleaned_subject = cleaned_subject[len(prefix):].strip()
                        subject_candidate = cleaned_subject if len(cleaned_subject) > 5 else ""

                        # Body before URL
                        before = text.split(ju)[0] if ju in text else text
                        for marker in ["Sent from [Proton Mail]", "Sent from", "Forwarded message from", "On ", "wrote:"]:
                            idx = before.lower().rfind(marker.lower())
                            if idx > 0:
                                before = before[:idx]
                        lines = [
                            ln.strip()
                            for ln in before.splitlines()
                            if ln.strip() and len(ln.strip()) > 3
                        ]
                        body_candidate = ""
                        if lines:
                            for ln in reversed(lines[-5:]):
                                if not ln.lower().startswith(("http", "www.", "mailto:", "-")) and len(ln) > 5 and len(ln) < 150:
                                    body_candidate = ln
                                    break
                        if not body_candidate:
                            sentences = re.split(r'[.!?]\s+', before.strip())
                            for s in reversed([s.strip() for s in sentences if s.strip()]):
                                if len(s) > 5 and len(s) < 150 and not s.lower().startswith(("http", "www")):
                                    body_candidate = s
                                    break

                        # Choose best title: prefer subject for LinkedIn job forwards (From: LinkedIn <jobs-listings@linkedin.com> or subject has "Remote role" etc.)
                        from_line = c.get("from", "") or ""
                        is_linkedin_job = "linkedin.com" in from_line.lower() or "jobs-listings@linkedin.com" in from_line.lower() or "Remote role" in c.get("subject", "")
                        if is_linkedin_job and subject_candidate:
                            lead["title"] = subject_candidate[:120]
                        elif body_candidate:
                            lead["title"] = body_candidate[:120]
                        elif subject_candidate:
                            lead["title"] = subject_candidate[:120]

                        # Optional enrichment using playwright to scrape the job page for accurate title/company/desc
                        # (inspired by retired aihawk/linkedinScraper.ts DOM extraction with selectors like .base-search-card__title,
                        # topcard__title, jobs-unified-top-card__job-title etc.). Requires `pip install -e '.[scraping]'`.
                        # Useful when email body is wrapped in forward headers and title extraction is noisy.
                        # Note: LinkedIn often requires login for full views; falls back to email title on failure.
                        if not lead.get("title") or "Fw:" in (lead.get("title") or "") or len(lead.get("title", "")) < 10:
                            try:
                                # Optional dep ([scraping]); importlib avoids pyright failing when playwright is not installed
                                import importlib

                                sync_playwright = importlib.import_module("playwright.sync_api").sync_playwright
                                with sync_playwright() as p:
                                    browser = p.chromium.launch(headless=True)
                                    page = browser.new_page()
                                    page.set_extra_http_headers({
                                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                                    })
                                    page.goto(ju, timeout=15000, wait_until="domcontentloaded")
                                    # LinkedIn job page selectors (ported idea from TS scraper) + generic fallback
                                    title_el = (page.query_selector('h1.jobs-unified-top-card__job-title')
                                                or page.query_selector('.topcard__title')
                                                or page.query_selector('h1')
                                                or page.query_selector('.base-search-card__title'))
                                    if title_el:
                                        scraped_title = title_el.inner_text().strip()
                                        if scraped_title and len(scraped_title) > 5:
                                            lead["title"] = scraped_title[:120]
                                            lead["title_source"] = "playwright_scrape"
                                    company_el = (page.query_selector('a.jobs-unified-top-card__company-name')
                                                  or page.query_selector('.topcard__org-name-link')
                                                  or page.query_selector('.base-search-card__subtitle'))
                                    if company_el:
                                        lead["company"] = company_el.inner_text().strip()
                                    desc_el = page.query_selector('.jobs-description-content') or page.query_selector('#job-details')
                                    if desc_el:
                                        lead["description"] = desc_el.inner_text().strip()[:1500]
                                    lead["load_status"] = "scraped_from_page"
                                    browser.close()
                            except ImportError:
                                pass  # no playwright; install with [scraping] extra if desired
                            except Exception as e:
                                errors.append(f"playwright scrape for lead failed (kept email title): {str(e)[:80]}")

                        try:
                            full_job = load_job_from_url(ju)
                            lead.update({k: full_job.get(k) for k in ["title", "description", "requirements"] if k in full_job})
                            lead["load_status"] = "success"
                        except Exception as e:
                            lead["load_status"] = "fetch_failed"
                            lead["fetch_error"] = str(e)[:120]
                            errors.append(f"job url fetch failed for {ju[:50]} (still recorded as raw lead): {e}")

                        proposed_job_leads.append(lead)

            # Distill the note itself into Experience (DSPy or heuristic)
            from .model_guard import RestrictedModelInput, require_clear_for_model
            from .term_scan import restricted_recovery

            try:
                scan_warnings.extend(require_clear_for_model(text))
            except RestrictedModelInput:
                # Decision 0030: no carve-out. Skip this catch, make no model call.
                errors.append(restricted_recovery("model_input"))
                report_blocked = True
                continue

            try:
                if not self._llm_backend_ready():
                    raise RuntimeError("no LLM backend configured")
                _ = self.lm
                import dspy

                class DistillCatch(dspy.Signature):
                    """Expert at turning a raw accomplishment email/note (or forwarded job lead)
                    into a clean, structured professional experience entry.
                    Be specific, quantify where possible, extract company/title/achievements.
                    For LinkedIn/Indeed job alert forwards (subject often starts with 'Fw:' or 'Fw: ... Remote role', from LinkedIn <jobs-listings@linkedin.com>),
                    the job title is usually the cleaned subject (strip 'Fw: '). Set is_accomplishment=false and fill job_lead fields."""
                    raw_text: str = dspy.InputField(desc="Full subject + body of the catch (email/note). For job forwards, title is often in the subject after 'Fw: '.")
                    is_accomplishment: bool = dspy.OutputField(desc="True if this describes work the candidate did")
                    title: str = dspy.OutputField()
                    company: str = dspy.OutputField()
                    start_date: str = dspy.OutputField(desc="Approximate or 'unknown'")
                    description: str = dspy.OutputField()
                    achievements: list[str] = dspy.OutputField()
                    skills: list[str] = dspy.OutputField()

                    is_job_lead: bool = dspy.OutputField(desc="True if this catch is primarily a forwarded job posting")
                    job_title: str = dspy.OutputField(desc="Title of the forwarded job (prefer cleaned subject for Fw: LinkedIn alerts)")
                    job_url: str = dspy.OutputField(desc="Main job application URL if present")

                predictor = dspy.Predict(DistillCatch)
                pred, catch_warns = self._dspy_call("distill_catch", lambda: predictor(raw_text=text[:3000]), inputs=[text[:3000]])
                scan_warnings.extend(item for item in catch_warns if item not in scan_warnings)

                if getattr(pred, "is_accomplishment", False):
                    exp = {
                        "title": getattr(pred, "title", "Unknown Role"),
                        "company": getattr(pred, "company", "Unknown"),
                        "start_date": getattr(pred, "start_date", "unknown") or "unknown",
                        "description": getattr(pred, "description", text[:500]),
                        "achievements": getattr(pred, "achievements", []),
                        "skills": getattr(pred, "skills", []),
                        "source": "distilled_catch",
                        "catch_ts": c.get("ts"),
                    }
                    proposed_experiences.append(exp)

                # Also use DSPy output for job leads (even for pure forwards)
                if getattr(pred, "is_job_lead", False) or getattr(pred, "job_url", None):
                    lead_url = getattr(pred, "job_url", None)
                    if lead_url and lead_url not in [jl.get("source_url") for jl in proposed_job_leads]:
                        lead = {
                            "source_url": lead_url,
                            "title": getattr(pred, "job_title", None) or getattr(pred, "title", None),
                            "source": "catchbox_dspy",
                            "caught_ts": c.get("ts"),
                            "from_catch_subject": c.get("subject"),
                            "load_status": "dspy_extracted",
                        }
                        proposed_job_leads.append(lead)
            except RestrictedModelInput as exc:
                errors.append(exc.recovery)
                report_blocked = True
                continue
            except Exception:
                # Heuristic fallback
                if " at " in text.lower() or "setup " in text.lower() or "configured" in text.lower():
                    # Very rough parse for demo
                    parts = text.split(".")[0:2]
                    exp = {
                        "title": "IT/Research Engineer",
                        "company": "Unknown employer (from note)",
                        "start_date": "recent",
                        "description": text[:400],
                        "achievements": [p.strip() for p in parts if len(p.strip()) > 20][:3],
                        "skills": ["Ceph", "Ansible", "Linux", "Security"] if "ceph" in text.lower() or "ansible" in text.lower() else [],
                        "source": "heuristic_catch_fallback",
                        "catch_ts": c.get("ts"),
                    }
                    proposed_experiences.append(exp)

        # 2. Optionally reprocess/enrich from existing imported resume data in journal
        if reprocess_existing:
            exps = journal.get("experiences", []) or []
            for e in exps[:5]:  # limit
                # Simple enrichment pass (could be DSPy "enhance" in future)
                if not e.get("achievements"):
                    e["achievements"] = [e.get("description", "")[:200]] if e.get("description") else []
                e["source"] = e.get("source", "reprocessed_import")
                proposed_experiences.append(e)

        # Dedup proposed experiences (by title+company rough match)
        seen = set()
        unique_proposed = []
        for e in proposed_experiences:
            key = (e.get("title","").lower()[:30], e.get("company","").lower()[:30])
            if key not in seen:
                seen.add(key)
                unique_proposed.append(e)

        report = {
            "user_key": user_key,
            "dry_run": dry_run and not apply,
            "proposed_new_experiences": unique_proposed,
            "proposed_job_leads": proposed_job_leads,
            "num_catches_processed": len(catches),
            "errors": errors,
            "applied": False,
            "status": "FAIL" if report_blocked else "PASS",
            "recovery": errors[0] if report_blocked and errors else "",
            "warnings": [] if report_blocked else list(dict.fromkeys(scan_warnings)),
        }

        if apply and not dry_run:
            # Merge into journal
            existing_exps = journal.setdefault("experiences", [])
            added = 0
            for prop in unique_proposed:
                # simple dedup
                if not any(
                    (prop.get("title","").lower() in (ex.get("title","").lower() or "") or
                     ex.get("title","").lower() in prop.get("title","").lower())
                    and prop.get("company","").lower() in (ex.get("company","").lower() or "")
                    for ex in existing_exps
                ):
                    existing_exps.append(prop)
                    added += 1

            leads_added = 0
            if include_job_leads and proposed_job_leads:
                leads = journal.setdefault("job_leads", [])
                for jl in proposed_job_leads:
                    if jl.get("source_url") not in [lead.get("source_url") for lead in leads]:
                        leads.append(jl)
                        leads_added += 1

            journal["last_distill"] = datetime.now(timezone.utc).isoformat()
            self.update_journal(user_key, journal)
            report["applied"] = True
            report["new_experiences_added"] = added
            report["new_job_leads_added"] = leads_added
            report["job_leads_total"] = len(journal.get("job_leads") or [])

        logger.info("catches distilled", user=user_key, proposed=len(unique_proposed), jobs=len(proposed_job_leads), applied=report.get("applied"))
        return report

    # Future: generate_resume, application automation helpers, etc. (see docs/DECISIONS.md and the 0010 roadmap)
