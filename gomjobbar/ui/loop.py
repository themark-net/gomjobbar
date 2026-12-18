"""Pipeline loop state — Streamlit-free (Decision 0013).

Derives Setup ▸ Seed ▸ Job ▸ Fit ▸ Tailor ▸ Handoff from journal + session
inputs. Used by the UI chrome and by unit tests. Does not call LLMs or IMAP.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

Status = Literal["READY", "SKIP", "FAIL", "REVIEW", "IDLE"]

NAV_PLACES = ("today", "setup", "journal", "catch", "jobs", "fit", "tailor", "handoff")
LOOP_STAGE_KEYS = ("setup", "seed", "job", "fit", "tailor", "handoff")
LOOP_LABELS = {
    "setup": "Setup",
    "seed": "Seed",
    "job": "Job",
    "fit": "Fit",
    "tailor": "Tailor",
    "handoff": "Handoff",
}

# career-ops user-layer names we must never write (Decision 0005)
SACRED_BASENAMES = frozenset(
    {
        "cv.md",
        "profile.yml",
        "profile.yaml",
        "_profile.md",
        "article-digest.md",
    }
)

CONSUMABLE_NAMES = (
    "tracker_addition.tsv",
    "report_seed.md",
    "tailored_resume.md",
    "synthesis.json",
)
PACK_CONSUMABLE_NAMES = (
    "fill_pack.json",
    "fill_pack.md",
)

FAIL_COMPUTE_COPY = "FAIL compute tier — LM call blocked (smoke mode / budget / timeout)."
FAIL_COMPUTE_NEXT = (
    "Setup → Retest; unset GOMJOBBAR_SMOKE / raise LLM_MAX_CALLS or LLM_TIMEOUT_SEC; "
    "or continue with offline stub where allowed (Tailor)."
)
OFFLINE_STUB_CAPTION = "offline / compute-limited stub — not full LM quality"


@dataclass
class Stage:
    key: str
    label: str
    status: Status
    detail: str = ""
    locked: bool = False
    lock_reason: str = ""


@dataclass
class HealthRow:
    name: str
    status: Status
    detail: str
    next_hint: str = ""


@dataclass
class NextAction:
    place: str
    cta: str
    why: str
    secondary_place: str | None = None
    secondary_cta: str | None = None


@dataclass
class LoopState:
    user_key: str
    stages: dict[str, Stage] = field(default_factory=dict)
    next: NextAction = field(default_factory=lambda: NextAction("setup", "Open Setup", "Check environment"))
    journal_ready: bool = False
    needs_judgment: bool = False
    judgment_reason: str = ""
    where: str = ""


DEFAULT_OPERATOR_KEY = "default"


@dataclass
class PipelineSnapshot:
    """Inputs the UI gathers; loop derivation stays pure."""

    user_key: str = DEFAULT_OPERATOR_KEY
    journal: dict[str, Any] | None = None
    llm_ok: bool = False
    llm_detail: str = ""
    current_job: dict[str, Any] | None = None
    score: dict[str, Any] | None = None
    fit_approved: bool = False
    tailor_package: dict[str, Any] | None = None
    tailor_approved: bool = False
    artifacts: dict[str, str] | None = None  # filename -> path


def journal_counts(journal: dict[str, Any] | None) -> dict[str, Any]:
    j = journal or {}
    experiences = j.get("experiences") or []
    skills = j.get("skills") or []
    catches = j.get("raw_catches") or []
    items = j.get("capture_items") or []
    stored = 0
    if isinstance(items, list):
        stored = sum(1 for i in items if isinstance(i, dict) and i.get("status") == "stored")
    return {
        "experiences": len(experiences) if isinstance(experiences, list) else 0,
        "skills": len(skills) if isinstance(skills, list) else 0,
        "raw_catches": len(catches) if isinstance(catches, list) else 0,
        "capture_total": len(items) if isinstance(items, list) else 0,
        "capture_stored": stored,
        "last_distill": j.get("last_distill") or "",
        "last_import": j.get("last_import") or "",
        "name": j.get("name") or "",
    }


def journal_is_seeded(journal: dict[str, Any] | None) -> bool:
    if not journal:
        return False
    c = journal_counts(journal)
    if c["experiences"] or c["skills"] or c["raw_catches"]:
        return True
    raw = str(journal.get("raw_text") or journal.get("raw_source") or "").strip()
    return len(raw) > 0


def journal_ready_to_score(journal: dict[str, Any] | None) -> bool:
    if not journal:
        return False
    c = journal_counts(journal)
    if c["experiences"] >= 1:
        return True
    raw = str(journal.get("raw_text") or journal.get("raw_source") or "").strip()
    return len(raw) >= 200


def journal_gap_hints(journal: dict[str, Any] | None) -> list[str]:
    """Hint-only gaps — not a second scoring system."""
    if not journal:
        return ["No journal yet — land a capture or Poll email."]
    hints: list[str] = []
    c = journal_counts(journal)
    if c["experiences"] < 3:
        hints.append("Few experiences — land a fuller CV in Capture or Apply inbox items.")
    exps = journal.get("experiences") or []
    if isinstance(exps, list) and exps:
        with_ach = 0
        for e in exps:
            if isinstance(e, dict) and (e.get("achievements") or []):
                with_ach += 1
        if with_ach == 0:
            hints.append("Sparse achievement bullets (hint only).")
    if c["skills"] == 0:
        hints.append("No skills listed yet.")
    return hints


def job_label(job: dict[str, Any] | None) -> str:
    if not job:
        return ""
    title = str(job.get("title") or "Untitled role").strip()
    company = job.get("company")
    if not company and isinstance(job.get("hiringOrganization"), dict):
        company = job["hiringOrganization"].get("name")
    company_s = str(company or "").strip()
    if company_s:
        return f"{title} @ {company_s}"
    return title


def needs_judgment(score: dict[str, Any] | None) -> tuple[bool, str]:
    if not score:
        return False, ""
    reasons: list[str] = []
    method = str(score.get("assessment_method") or "")
    if method == "heuristic_fallback":
        reasons.append("Score used heuristic fallback (LM unavailable or errored).")
    missing = score.get("missing_skills") or []
    if isinstance(missing, list) and missing:
        shown = ", ".join(str(m) for m in missing[:4])
        reasons.append(f"Gaps cited: {shown}.")
    reasoning = str(score.get("reasoning") or "").strip()
    if len(reasoning) < 40:
        reasons.append("Thin reasoning — review evidence before tailoring.")
    overall = score.get("overall_score")
    try:
        if overall is not None and float(overall) < 50:
            reasons.append(f"Low overall score ({overall}).")
    except (TypeError, ValueError):
        pass
    return bool(reasons), " ".join(reasons)


def lm_health_from_config(config: dict[str, Any]) -> HealthRow:
    if config.get("use_ollama"):
        model = config.get("ollama_model") or "ollama"
        return HealthRow(
            "LLM",
            "IDLE",
            f"Ollama selected ({model}) — probe on Retest",
            "Start Ollama, then Retest all.",
        )
    if config.get("grok_api_key"):
        model = str(config.get("default_model") or "xai/grok-4")
        return HealthRow("LLM", "READY", model, "")
    return HealthRow(
        "LLM",
        "FAIL",
        "No GROK_API_KEY / XAI_API_KEY and USE_OLLAMA is false",
        "Edit .env: set GROK_API_KEY (or XAI_API_KEY) or USE_OLLAMA=true, then Retest.",
    )


def ollama_health_from_config(
    config: dict[str, Any],
    probe: dict[str, Any] | None = None,
) -> HealthRow:
    if not config.get("use_ollama"):
        return HealthRow("Ollama", "SKIP", "not used", "")
    if probe is None:
        return HealthRow("Ollama", "IDLE", "not probed yet", "Retest all to probe the local host.")
    if probe.get("ok"):
        model = probe.get("model") or config.get("ollama_model") or "ollama"
        return HealthRow("Ollama", "READY", str(model), "")
    err = str(probe.get("error") or "unreachable")
    return HealthRow(
        "Ollama",
        "FAIL",
        err,
        "Start Ollama (`ollama serve`) and pull the model, then Retest.",
    )


def catchbox_health(
    config: dict[str, Any],
    test_result: dict[str, Any] | None = None,
) -> HealthRow:
    user = config.get("gmx_imap_user")
    pw = config.get("gmx_imap_password")
    if not user or not pw:
        return HealthRow(
            "Catchbox",
            "SKIP",
            "IMAP not configured",
            "Optional: set GMX_IMAP_USER and GMX_IMAP_PASSWORD in .env.",
        )
    if test_result is None:
        return HealthRow("Catchbox", "IDLE", "credentials present — not tested", "Retest all or open Capture → Poll email.")
    if test_result.get("ok"):
        return HealthRow("Catchbox", "READY", "IMAP test passed", "")
    err = str(test_result.get("error") or "test failed")
    return HealthRow(
        "Catchbox",
        "FAIL",
        err,
        "Edit .env IMAP_* then Retest. Catchbox is optional if you land a file in Capture.",
    )


def journal_home_health(db_path: str | None) -> HealthRow:
    """User-space home: journal path missing parent or unwritable → FAIL + next."""
    from gomjobbar.capture import home_status

    gate = home_status(db_path)
    raw_status = str(gate.get("status") or "FAIL")
    status: Status = raw_status if raw_status in ("READY", "SKIP", "FAIL", "REVIEW", "IDLE") else "FAIL"
    return HealthRow(
        "user-space home",
        status,
        str(gate.get("detail") or ""),
        str(gate.get("next") or ""),
    )


def land_endpoint_health(token: str | None, db_path: str | None) -> HealthRow:
    """Mobile land endpoint: unpaired / unwritable home → FAIL. READY means a fixture land can succeed."""
    from gomjobbar.land_api import land_endpoint_status

    gate = land_endpoint_status(token, db_path)
    raw_status = str(gate.get("status") or "FAIL")
    status: Status = raw_status if raw_status in ("READY", "SKIP", "FAIL", "REVIEW", "IDLE") else "FAIL"
    return HealthRow(
        "Mobile land endpoint",
        status,
        str(gate.get("detail") or ""),
        str(gate.get("next") or ""),
    )


def compute_tier_fail(exc: BaseException | str | None = None) -> tuple[str, str]:
    """Copy for smoke / budget / timeout blocks on score or tailor."""
    detail = FAIL_COMPUTE_COPY
    if exc:
        detail = f"{FAIL_COMPUTE_COPY} ({exc})"
    return detail, FAIL_COMPUTE_NEXT


def is_compute_limited(payload: dict[str, Any] | None) -> bool:
    if not payload:
        return False
    method = str(payload.get("synthesis_method") or payload.get("assessment_method") or "")
    return method in {"offline_stub", "heuristic_fallback"} or "fallback" in method


def career_ops_health(config: dict[str, Any]) -> HealthRow:
    raw = config.get("career_ops_path") or ""
    path = Path(raw) if raw else None
    if path and path.exists():
        return HealthRow("career-ops path", "READY", str(path), "")
    return HealthRow(
        "career-ops path",
        "FAIL",
        f"missing ({raw or 'unset'})",
        "Set CAREER_OPS_PATH to the sibling checkout. Discover is blocked; URL + file import still work. Local consumables still write here.",
    )


def derive_loop(snap: PipelineSnapshot) -> LoopState:
    journal = snap.journal
    seeded = journal_is_seeded(journal)
    ready = journal_ready_to_score(journal)
    job = snap.current_job
    score = snap.score
    judge, judge_why = needs_judgment(score)

    setup_status: Status = "READY" if snap.llm_ok else "FAIL"
    setup_detail = snap.llm_detail or ("LM ready" if snap.llm_ok else "LM not configured")

    if not seeded:
        seed_status: Status = "IDLE"
        seed_detail = "No journal yet"
    elif not ready:
        seed_status = "REVIEW"
        seed_detail = "Seeded but thin — add experiences before scoring"
    else:
        seed_status = "READY"
        seed_detail = f"{journal_counts(journal)['experiences']} experiences"

    if job:
        job_status: Status = "READY"
        job_detail = job_label(job)
    else:
        job_status = "IDLE"
        job_detail = "No job selected"

    if not job:
        fit_status: Status = "IDLE"
        fit_detail = "Needs a job"
        fit_locked = True
        fit_lock = "Pick a job first."
    elif not score:
        fit_status = "IDLE"
        fit_detail = "Fit not run yet"
        fit_locked = not snap.llm_ok
        fit_lock = "" if snap.llm_ok else "Fix LM on Setup before scoring."
    elif not snap.fit_approved:
        fit_status = "REVIEW"
        fit_detail = "Needs your judgment" if judge else "Score ready — approve to continue"
        fit_locked = False
        fit_lock = ""
    else:
        fit_status = "READY"
        fit_detail = "Approved"
        fit_locked = False
        fit_lock = ""

    if not snap.fit_approved:
        tailor_status: Status = "IDLE"
        tailor_detail = "Waiting on Fit approve"
        tailor_locked = True
        tailor_lock = "Approve fit (or continue anyway) before tailoring."
        if not job:
            tailor_lock = "Pick a job and approve fit first."
    elif not snap.tailor_package:
        tailor_status = "IDLE"
        tailor_detail = "Artifacts not generated"
        tailor_locked = not snap.llm_ok
        tailor_lock = "" if snap.llm_ok else "Fix LM on Setup before tailoring."
    elif not snap.tailor_approved:
        tailor_status = "REVIEW"
        tailor_detail = "Artifacts ready — approve for handoff"
        tailor_locked = False
        tailor_lock = ""
    else:
        tailor_status = "READY"
        tailor_detail = "Approved"
        tailor_locked = False
        tailor_lock = ""

    if not snap.tailor_approved:
        hand_status: Status = "IDLE"
        hand_detail = "Waiting on Tailor approve"
        hand_locked = True
        hand_lock = "Approve artifacts before writing handoff files."
    elif not snap.artifacts:
        hand_status = "IDLE"
        hand_detail = "Consumables not written"
        hand_locked = False
        hand_lock = ""
    else:
        hand_status = "READY"
        hand_detail = "Local consumables written"
        hand_locked = False
        hand_lock = ""

    stages = {
        "setup": Stage("setup", "Setup", setup_status, setup_detail),
        "seed": Stage("seed", "Seed", seed_status, seed_detail),
        "job": Stage("job", "Job", job_status, job_detail),
        "fit": Stage("fit", "Fit", fit_status, fit_detail, fit_locked, fit_lock),
        "tailor": Stage("tailor", "Tailor", tailor_status, tailor_detail, tailor_locked, tailor_lock),
        "handoff": Stage("handoff", "Handoff", hand_status, hand_detail, hand_locked, hand_lock),
    }

    nxt = _next_action(stages, snap, ready, judge)
    where = _where_line(stages, snap)
    return LoopState(
        user_key=snap.user_key,
        stages=stages,
        next=nxt,
        journal_ready=ready,
        needs_judgment=judge,
        judgment_reason=judge_why,
        where=where,
    )


def _where_line(stages: dict[str, Stage], snap: PipelineSnapshot) -> str:
    job = job_label(snap.current_job) or "no job"
    fit = stages["fit"]
    if stages["seed"].status == "IDLE":
        return "Nothing seeded yet"
    if stages["job"].status != "READY":
        return "Journal seeded · no job selected"
    if fit.status == "IDLE":
        return f"Job selected ({job}) · Fit not run yet"
    if fit.status == "REVIEW":
        return f"Job selected ({job}) · Fit needs your judgment"
    if stages["tailor"].status == "REVIEW":
        return f"{job} · Artifacts need review"
    if stages["handoff"].status == "READY":
        return f"{job} · Handoff files ready (you submit in career-ops)"
    if stages["tailor"].status == "READY":
        return f"{job} · Artifacts approved · write handoff"
    return f"{job} · {fit.detail}"


def _next_action(
    stages: dict[str, Stage],
    snap: PipelineSnapshot,
    ready: bool,
    judge: bool,
) -> NextAction:
    if stages["setup"].status == "FAIL":
        return NextAction("setup", "Fix environment", stages["setup"].detail)
    if stages["seed"].status == "IDLE":
        return NextAction(
            "catch",
            "Go to Capture",
            "Land a capture in Capture / Home — or Poll email.",
        )
    stored = journal_counts(snap.journal).get("capture_stored") or 0
    if stored and stages["job"].status != "READY":
        from gomjobbar.intake import list_job_leads

        if not list_job_leads(snap.journal):
            return NextAction(
                "catch",
                "Go to Capture",
                f"Review inbox and Apply — {stored} item(s) ready.",
            )
    if not ready:
        return NextAction(
            "catch",
            "Go to Capture",
            stages["seed"].detail,
            "journal",
            "Review journal",
        )
    if stages["job"].status != "READY":
        return NextAction(
            "jobs",
            "Pick a job",
            "Use a mailbox lead, load a URL, or Discover from career-ops.",
        )
    if stages["fit"].status == "IDLE" and not snap.score:
        label = job_label(snap.current_job) or "this job"
        return NextAction("fit", "Run fit review", f"Run fit score for “{label}”.", "jobs", "Change job")
    if stages["fit"].status == "REVIEW":
        why = "Needs your judgment — thin evidence." if judge else "Approve fit to unlock Tailor."
        return NextAction("fit", "Approve & continue to tailor", why, "jobs", "Pick another job")
    if stages["tailor"].status == "IDLE":
        return NextAction("tailor", "Generate artifacts", "Fit approved — produce resume / synthesis / cover.")
    if stages["tailor"].status == "REVIEW":
        return NextAction("tailor", "Approve artifacts", "Review tabs, then approve for handoff.", "fit", "Back to fit")
    if stages["handoff"].status != "READY":
        return NextAction("handoff", "Write handoff files", "Write local tracker TSV + seeds. Never auto-submit.")
    return NextAction(
        "jobs",
        "Start another job",
        "This loop is complete. Merge in career-ops; you submit.",
        "handoff",
        "Review paths",
    )


def is_under(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def refuse_sacred_write(dest: Path, career_ops_path: str | Path | None) -> str | None:
    """Return an error string if dest would mutate career-ops user layer."""
    dest_r = dest.resolve()
    if dest_r.name in SACRED_BASENAMES:
        return f"Refusing to write sacred filename {dest_r.name} (Decision 0005)."
    if career_ops_path:
        root = Path(str(career_ops_path))
        if root.exists() and is_under(dest_r, root):
            return (
                "Refusing to write inside CAREER_OPS_PATH "
                "(Decision 0005 — sacred user layer is read-only; consumables stay local)."
            )
    return None


def slug_for_job(job: dict[str, Any] | None, package: dict[str, Any] | None = None) -> str:
    raw = ""
    if package:
        raw = str(package.get("job_id") or "")
    if not raw and job:
        raw = job_label(job) or str(job.get("title") or "job")
    slug = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")[:60]
    return slug or "job"


def write_consumables(
    package: dict[str, Any],
    dest_dir: Path,
    *,
    career_ops_path: str | Path | None = None,
    format_tsv=None,
    fill_pack: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Write tracker/seed/resume files under dest_dir. Never writes career-ops user files.

    When `fill_pack` is provided, also emit fill_pack.json + fill_pack.md (Phase H).
    The original three consumables always write; packs extend, they do not replace.
    """
    dest_dir = Path(dest_dir)
    err = refuse_sacred_write(dest_dir, career_ops_path)
    if err:
        raise PermissionError(err)
    dest_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, str] = {}

    resume = dest_dir / "tailored_resume.md"
    seed = dest_dir / "report_seed.md"
    synth = dest_dir / "synthesis.json"
    tsv_path = dest_dir / "tracker_addition.tsv"
    pack_json = dest_dir / "fill_pack.json"
    pack_md = dest_dir / "fill_pack.md"
    paths = [resume, seed, synth, tsv_path]
    if fill_pack is not None:
        paths.extend([pack_json, pack_md])
    for p in paths:
        blocked = refuse_sacred_write(p, career_ops_path)
        if blocked:
            raise PermissionError(blocked)

    resume.write_text(package.get("targeted_resume_md") or "", encoding="utf-8")
    written["tailored_resume.md"] = str(resume.resolve())
    seed.write_text(package.get("career_ops_report_seed") or "", encoding="utf-8")
    written["report_seed.md"] = str(seed.resolve())
    synth.write_text(json.dumps(package, indent=2, default=str), encoding="utf-8")
    written["synthesis.json"] = str(synth.resolve())

    addition = package.get("tracker_addition") or {}
    if format_tsv is not None:
        tsv = format_tsv(addition)
    else:
        cols = [
            "",
            addition.get("date", ""),
            addition.get("company", ""),
            addition.get("role", ""),
            addition.get("status", "Evaluated"),
            addition.get("score", ""),
            addition.get("pdf", ""),
            addition.get("report", ""),
            addition.get("notes", ""),
        ]
        tsv = "\t".join(str(c) for c in cols)
    tsv_path.write_text(tsv.rstrip("\n") + "\n", encoding="utf-8")
    written["tracker_addition.tsv"] = str(tsv_path.resolve())

    if fill_pack is not None:
        from gomjobbar.packs import HITL_NEVER_SUBMIT, render_pack_md

        payload = dict(fill_pack)
        payload.setdefault("hitl", HITL_NEVER_SUBMIT)
        payload.setdefault("never_submit", True)
        pack_json.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        written["fill_pack.json"] = str(pack_json.resolve())
        pack_md.write_text(render_pack_md(payload), encoding="utf-8")
        written["fill_pack.md"] = str(pack_md.resolve())
    return written


def tailor_partial_flags(package: dict[str, Any] | None) -> list[str]:
    if not package:
        return ["No artifacts generated."]
    flags: list[str] = []
    if not (package.get("targeted_resume_md") or "").strip():
        flags.append("Resume markdown is empty.")
    if not (package.get("career_ops_report_seed") or "").strip():
        flags.append("Report seed is empty.")
    if not package.get("tracker_addition"):
        flags.append("Tracker row missing.")
    method = str(package.get("synthesis_method") or "")
    if "fallback" in method:
        flags.append(f"Partial generation ({method}).")
    if package.get("error"):
        flags.append(str(package["error"]))
    return flags


CLI_BY_PLACE: dict[str, str] = {
    "today": "uv run gomjobbar --help",
    "setup": (
        "cp .env.example .env   # then edit keys\n"
        "uv run gomjobbar catch --test"
    ),
    "journal": "uv run gomjobbar journal USER --get",
    "catch": (
        "uv run gomjobbar capture land USER --file ./note.pdf\n"
        "uv run gomjobbar capture land USER --file ./note.wav --source mobile-fixture --dedupe-key phone-1\n"
        "uv run gomjobbar capture list USER\n"
        "uv run gomjobbar capture process USER --id cap_01\n"
        "uv run gomjobbar capture apply USER --ids cap_01 --confirm\n"
        "uv run gomjobbar capture serve USER\n"
        "uv run gomjobbar catch USER --poll"
    ),
    "jobs": (
        "uv run gomjobbar leads list USER\n"
        "uv run gomjobbar job load USER --from-lead 0\n"
        "uv run gomjobbar discover --from-career-ops\n"
        "uv run gomjobbar score USER --job-url 'https://...'"
    ),
    "fit": (
        "uv run gomjobbar score USER --job-url 'https://...'\n"
        "uv run gomjobbar ats-audit USER --job-url 'https://...'\n"
        "uv run gomjobbar asks identify USER --job-url 'https://...'\n"
        "uv run gomjobbar asks fill USER --from-store --ask-id ASK --sticky-id STY\n"
        "# near candidates require --sticky-id (no auto-fill); exact fingerprint may omit it\n"
        "uv run gomjobbar asks create USER --category CAT --text '…' --ask-id ASK\n"
        "uv run gomjobbar asks file USER --ask-id ASK\n"
        "uv run gomjobbar asks list USER"
    ),
    "tailor": (
        "uv run gomjobbar tailor USER --job-url 'https://...' --output ./artifacts/job --print-tracker\n"
        "uv run gomjobbar asks fill USER --from-store --ask-id ASK --sticky-id STY\n"
        "# near candidates require --sticky-id (no auto-fill)\n"
        "uv run gomjobbar asks create USER --category why-us --text '…' --ask-id ASK\n"
        "uv run gomjobbar asks file USER --ask-id ASK\n"
        "uv run gomjobbar asks list USER"
    ),
    "handoff": (
        "uv run gomjobbar tailor USER --job-url 'https://...' --output ./artifacts/job --print-tracker\n"
        "uv run gomjobbar packs assemble USER --job-url 'https://...' --platform greenhouse "
        "--module core_contact --module ats_generic_form\n"
        "uv run gomjobbar packs list USER\n"
        "uv run gomjobbar packs show USER\n"
        "uv run gomjobbar packs write USER --output ./artifacts/ui-handoff/SLUG/\n"
        "# Then merge tracker TSV in career-ops (merge-tracker.mjs). You submit. Never auto-submit."
    ),
}
