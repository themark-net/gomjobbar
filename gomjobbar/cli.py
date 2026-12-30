"""Minimal CLI (console_script entry + python -m support).

Commands: journal, skills, role, applications, score, synthesize, tailor, fact-sheet, prepare, import, catch, discover, distill, asks, leads, job, capture, packs, ats-audit, pdf, review, rank, gate.
- `discover --niche`: seeded niche boards (T-0024 / #24). Offline unless `--fetch` (read-only GET, never submits).
- `tailor`: full tailored application artifacts for a single job.
- `asks`: identify / fill / create / file / list sticky application-prompt answers (Phase C / Decision 0015).
- `leads` / `job load`: mailbox job_leads list + load (Phase D / Decision 0016).
- `job intake`: public posting to a structured job. `--track` records it. Does not submit.
- `capture`: land / list / process / apply / serve unified inbox (Phase G / Decision 0019; Phase I land API).
- `packs`: assemble / list / show / write fill packs (Phase H / Decision 0020).
- `prepare`: thin end-to-end orchestration over one or more jobs (esp. --from-career-ops).
"""

from __future__ import annotations

import argparse
import os
import json
import re
import sqlite3
import sys
from typing import Any
from pathlib import Path

from .asks import FAIL_NEAR_FILL_COPY, format_near_cli_line, has_near_candidates
from .capture import FAIL_COMPUTE_COPY, FAIL_HOME_COPY, LAND_PASS_CAPTION, format_item_line
from .packs import FAIL_OPEN_REQUIRED_COPY, HITL_NEVER_SUBMIT, format_pack_line, format_slot_line
from .fact_sheet import artifact_slug, build_fact_sheet, write_fact_sheet_file, write_text_atomic
from .intelligence import GomJobbar, format_outreach_markdown
from .intake import (
    http_job_url,
    job_payload_is_thin,
    lead_label,
    list_job_leads,
    load_discovered_jobs_from_career_ops,
    load_job_from_url,
    parse_job_posting,
    posting_url_from_html,
    resolve_job_from_lead,
    saved_job_for_url,
)
from .niche_sources import NicheFetchError, fetch_board, load_catalog, select_boards
from .draft_sources import set_role_sentence
from .skill_match import list_observed_skills, record_observed_skill


def _resolve_job_from_args(args: argparse.Namespace, jb: GomJobbar | None = None) -> tuple[dict | None, int | None]:
    """Shared --job / --job-url resolution for score, synthesize, tailor.

    A description already stored for the URL is used as-is. Fetch is the fallback.
    Returns (job_dict, None) on success, or (None, exit_code) on failure.
    """
    if getattr(args, "job_url", None):
        journal = None
        if jb is not None and getattr(args, "user", None):
            journal = jb.get_journal(args.user)
        saved = saved_job_for_url(journal, args.job_url)
        if saved:
            print(f"[saved posting] Using stored description: {saved.get('title', 'Unknown title')}")
            return saved, None
        try:
            job = load_job_from_url(args.job_url)
            print(f"[job-url-helper] Loaded posting: {job.get('title', 'Unknown title')}")
            return job, None
        except Exception as e:
            print(f"Failed to load job from URL: {e}")
            return None, 1
    if getattr(args, "job", None):
        try:
            return json.loads(args.job), None
        except json.JSONDecodeError as e:
            print(f"Bad --job JSON: {e}")
            return None, 1
    print("Error: either --job '...' or --job-url https://... is required")
    return None, 1


def _print_application_rows(rows: list[dict]) -> None:
    from .applications import format_operator_stamp

    for row in rows:
        row_id = str(row.get("id") or "").strip()
        if row_id:
            print(f"id: {row_id}")
        print(f"title: {row.get('title') or ''}")
        print(f"stage: {row.get('stage') or ''}")
        print(f"url: {row.get('url') or ''}")
        outcome = row.get("outcome")
        if isinstance(outcome, dict):
            outcome = outcome.get("status")
        if isinstance(outcome, str) and outcome.strip():
            print(f"outcome: {outcome.strip()}")
        for key in ("submitted_at", "follow_up_due", "followed_up_at"):
            raw = str(row.get(key) or "").strip()
            if not raw:
                continue
            print(f"{key}: {format_operator_stamp(raw)}")
        print()


def _print_bad_submitted(rows: list[dict]) -> None:
    print("FAIL: submitted_at is not a date or timestamp.")
    print(
        "Recovery: set submitted_at to YYYY-MM-DD or an ISO timestamp, "
        "then run the command again. Nothing was sent."
    )
    _print_application_rows(rows)


def _add_gate_flags(parser: argparse.ArgumentParser, *, referred: bool = True) -> None:
    """Human override for a hard eligibility failure. Never submits."""
    parser.add_argument(
        "--override",
        action="store_true",
        help="Record a hard eligibility failure and continue. Does not submit.",
    )
    if referred:
        parser.add_argument(
            "--referred",
            action="store_true",
            help="Referred or recruiter-invited. Overrides the title guard and the company cap only.",
        )


def _pipeline_gate(
    jb: GomJobbar,
    user: str,
    job: dict | None,
    *,
    override: bool = False,
    referred: bool = False,
    html: str = "",
    pack: dict | None = None,
    pdf_paths: list[Path] | None = None,
    http_status: int | None = None,
    fetch_error: str = "",
    extra_deny_terms: list[str] | None = None,
    narrate: bool = False,
) -> tuple[dict, int]:
    """Print warn/fail lines. Return ``(report, 1)`` when a hard failure blocks the caller."""
    from .gates import evaluate_gates, format_gate_text

    journal = jb.get_journal(user) or {}
    report = evaluate_gates(
        journal,
        job,
        pdf_paths=pdf_paths,
        pack=pack,
        html=html,
        http_status=http_status,
        fetch_error=fetch_error,
        referred=referred,
        extra_deny_terms=extra_deny_terms,
    )
    text = format_gate_text(report, include_pass=narrate)
    if text:
        print(text)
    if report.get("status") == "FAIL" and override:
        print(
            "override: --override set. The failure stands and this command continues. "
            "Nothing was submitted by the gate."
        )
        return report, 0
    if report.get("status") == "FAIL":
        return report, 1
    return report, 0


def _journal_pack(journal: dict | None, pack_id: str | None) -> dict | None:
    if not isinstance(journal, dict):
        return None
    raw = journal.get("fill_packs") or []
    if not isinstance(raw, list):
        return None
    packs = [row for row in raw if isinstance(row, dict)]
    if pack_id:
        for row in packs:
            if str(row.get("id") or "") == pack_id:
                return row
        return None
    return packs[-1] if packs else None


def _missing_journal(user: str) -> int:
    print(
        f"FAIL: no journal for {user}.\n"
        f"Recovery: create one with `gomjobbar experience init {user}`, fill in "
        f"experience/{user}.json, then run `gomjobbar experience load {user} experience/{user}.json`. "
        f"You can also use `gomjobbar import {user} --file resume.md`. Then run the command again. "
        "Nothing was submitted."
    )
    return 1


def _application_selector(args: argparse.Namespace, command: str) -> tuple[str, str] | None:
    """Return (url, app_id) when exactly one of --url or --id is given, else print and return None."""
    url = str(getattr(args, "url", "") or "").strip()
    app_id = str(getattr(args, "app_id", "") or "").strip()
    user = args.user
    hint = f"the id from `gomjobbar applications list {user}`"
    if url and app_id:
        print(f"FAIL: {command} takes --url or --id, not both.")
        print(f"Recovery: pass one of --url URL or --id ID ({hint}). Nothing was written.")
        return None
    if getattr(args, "app_id", None) is not None and not app_id:
        print("FAIL: --id is empty.")
        print(f"Recovery: pass {hint}. Nothing was written.")
        return None
    if not url and not app_id:
        print(f"FAIL: {command} needs --url or --id.")
        print(f"Recovery: pass --url URL or --id ID ({hint}). Nothing was written.")
        return None
    return url, app_id


def _cmd_applications(args: argparse.Namespace, jb: GomJobbar) -> int:
    """Application list and 5-day follow-up. Records locally. Does not submit or send mail."""
    from .applications import (
        STAGES,
        list_applications,
        list_due_follow_ups,
        record_follow_up,
        set_stage,
        track_job,
        unparseable_submitted_rows,
    )

    user = args.user
    journal = jb.get_journal(user)
    if journal is None:
        return _missing_journal(user)
    op = args.applications_cmd
    if op == "list":
        want_closed = bool(getattr(args, "closed", False))
        want_all = bool(getattr(args, "list_all", False))
        if want_closed and want_all:
            print("FAIL: --closed and --all cannot be used together.")
            print(
                "Recovery: use --closed for closed applications only, --all for every application, "
                "or neither for the default list. Nothing was written."
            )
            return 1
        view = "closed" if want_closed else "all" if want_all else "open"
        bad = unparseable_submitted_rows(journal)
        rows = list_applications(journal, view=view)
        bad_urls = {str(row.get("url") or "") for row in bad}
        clean_rows = [row for row in rows if str(row.get("url") or "") not in bad_urls]
        if clean_rows:
            _print_application_rows(clean_rows)
        if bad:
            _print_bad_submitted(bad)
            return 1
        if not rows:
            print("No closed applications." if view == "closed" else "No applications.")
            return 0
        return 0
    if op == "track":
        result = track_job(jb.db, user, url=args.url, title=getattr(args, "title", "") or "")
        if not result.get("ok"):
            print(f"FAIL: {result.get('error') or 'Could not track that job.'}")
            print("Recovery: pass --url starting with http:// or https://, then run track again. Nothing was submitted.")
            return 1
        _print_application_rows([result["application"]])
        print("Tracked locally. Nothing was submitted.")
        return 0
    if op == "stage":
        stage = str(args.stage or "").strip()
        selector = _application_selector(args, "stage")
        if selector is None:
            return 1
        url, app_id = selector
        if not app_id and not http_job_url(url):
            print("FAIL: stage needs a job page URL.")
            print("Recovery: pass --url starting with http:// or https://. Nothing was submitted.")
            return 1
        if stage not in STAGES:
            print(f"FAIL: unknown stage {stage}.")
            print(
                "Recovery: use tracked, filling, ready, submitted, or dismissed. "
                "submitted only records that you already applied. "
                + (
                    f"To record rejected or withdrawn, use `gomjobbar applications outcome {user} "
                    f"--url URL --status {stage.lower()}`. "
                    if stage.lower() in ("rejected", "withdrawn")
                    else ""
                )
                + "Nothing was submitted."
            )
            return 1
        result = set_stage(jb.db, user, url, stage, app_id=app_id)
        if not result.get("ok"):
            print(f"FAIL: {result.get('error') or 'Could not change the stage.'}")
            if app_id:
                print(
                    f"Recovery: run `gomjobbar applications list {user}` and use an id it prints. "
                    "Nothing was submitted."
                )
            else:
                print(
                    "Recovery: track it first with "
                    f"`gomjobbar applications track {user} --url {url}`, then set the stage. "
                    "Nothing was submitted."
                )
            return 1
        _print_application_rows([result["application"]])
        if stage == "submitted":
            print("Recorded locally as submitted. Nothing was submitted.")
        else:
            print("Stage updated. Nothing was submitted.")
        return 0
    if op == "follow-up":
        bad = unparseable_submitted_rows(journal)
        if bad:
            _print_bad_submitted(bad)
            return 1
        rows = list_due_follow_ups(journal)
        if not rows:
            print("No follow-ups due.")
            return 0
        _print_application_rows(rows)
        print("These are local records. Nothing was sent.")
        return 0
    if op == "followed-up":
        result = record_follow_up(jb.db, user, args.url)
        if not result.get("ok"):
            error = str(result.get("error") or "Could not record the follow-up.")
            print(f"FAIL: {error}")
            if "not in the application list" in error or "URL" in error:
                print(
                    "Recovery: track the job, mark it submitted after you apply, "
                    f"then run `gomjobbar applications followed-up {user} --url URL`. "
                    "Nothing was sent."
                )
            else:
                print(
                    "Recovery: mark the row submitted with "
                    f"`gomjobbar applications stage {user} --url {args.url} --stage submitted` "
                    "after you apply. This command does not submit and does not send mail."
                )
            return 1
        _print_application_rows([result["application"]])
        print("Recorded the follow-up. The stage is still submitted. Nothing was sent.")
        return 0
    if op == "outcome":
        from .applications import OUTCOMES, record_outcome

        selector = _application_selector(args, "outcome")
        if selector is None:
            return 1
        url, app_id = selector
        result = record_outcome(jb.db, user, url, args.status, app_id=app_id)
        if not result.get("ok"):
            print(f"FAIL: {result.get('error')}")
            if result.get("reason") == "status":
                allowed = ", ".join(OUTCOMES)
                print(f"Recovery: use one of {allowed}. Nothing was written.")
            elif result.get("reason") == "url":
                print("Recovery: pass --url starting with http:// or https://. Nothing was written.")
            elif result.get("reason") == "id":
                print(
                    f"Recovery: run `gomjobbar applications list {user}` and use an id it prints. "
                    "Nothing was written."
                )
            else:
                print(
                    "Recovery: track it first with "
                    f"`gomjobbar applications track {user} --url {url}`, then record the outcome. "
                    "Nothing was written."
                )
            return 1
        row = result["application"]
        _print_application_rows([row])
        print("Recorded the outcome locally. The stage is unchanged. Nothing was sent.")
        return 0
    print("applications commands: list | track | stage | outcome | follow-up | followed-up")
    return 1


def _cmd_fact_sheet(args: argparse.Namespace, jb: GomJobbar) -> int:
    """Write fact_sheet.md. Does not require a role sentence and does not submit."""
    journal = jb.get_journal(args.user)
    if journal is None:
        print(
            f"FAIL: no journal for {args.user}.\n"
            f"Recovery: create one with `gomjobbar import {args.user} --file resume.md` "
            f"or `gomjobbar journal {args.user} --set '{{...}}'`, then run fact-sheet again. "
            "Nothing was submitted."
        )
        return 1

    job, err = _resolve_job_from_args(args, jb)
    if err is not None or not isinstance(job, dict):
        print(
            "Recovery: pass --job JSON or a --job-url this command can read, "
            "then run fact-sheet again. Nothing was submitted."
        )
        return err if err is not None else 1

    from .config import artifacts_dir
    from .term_scan import fact_sheet_has_restricted_term, restricted_recovery

    sheet = build_fact_sheet(journal, job)
    if fact_sheet_has_restricted_term(sheet):
        print(restricted_recovery("fact_sheet_draft"))
        return 1
    if getattr(args, "output", None):
        dest = Path(args.output)
    else:
        dest = artifacts_dir() / artifact_slug(job)
    try:
        path = write_fact_sheet_file(dest, sheet)
    except OSError as exc:
        print(f"FAIL: could not write the fact sheet ({exc}).")
        print(
            "Recovery: choose a writable --output directory, then run fact-sheet again. "
            "Nothing was submitted."
        )
        return 1
    print(path)
    return 0


_STORE_RECOVERY = (
    "Recovery: move or back up the corrupt database, or set GOMJOBBAR_DATA_DIR "
    "or JOURNAL_DB_PATH to a fresh writable folder. Nothing was submitted."
)


def _print_cli_failure(exc: BaseException) -> None:
    text = str(exc).strip() or exc.__class__.__name__
    if "FAIL:" in text:
        print(text)
        if "Recovery:" not in text:
            print(_STORE_RECOVERY)
        return
    print(f"FAIL: {text}")
    print(_STORE_RECOVERY)


def _print_skill_failure(result: dict) -> None:
    error = str(result.get("error") or "Could not log that skill.")
    recovery = str(result.get("recovery") or "")
    if error.startswith("FAIL:"):
        print(error)
    else:
        print(f"FAIL: {error}")
    if "Recovery:" not in error:
        print(recovery if recovery.startswith("Recovery:") else f"Recovery: {recovery}")


def _print_skill_logged(user: str, result: dict) -> None:
    print(f"Logged {result.get('skill') or 'skill'} for {user}.")
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    for key in ("date", "repo", "commit", "link", "context"):
        value = str((evidence or {}).get(key) or "").strip()
        if value:
            print(f"{key}: {value}")
    print("Nothing was submitted.")


def _print_skill_list(payload: dict) -> None:
    skills = payload.get("skills") or []
    if not skills:
        print("No skills.")
        return
    for skill in skills:
        print(str(skill.get("name") or "skill"))
        evidence = skill.get("evidence") or []
        if not evidence:
            print("  no evidence")
            continue
        for item in evidence:
            if not isinstance(item, dict):
                continue
            bits = []
            for key in ("date", "repo", "commit", "link", "context"):
                value = str(item.get(key) or "").strip()
                if value:
                    bits.append(f"{key}: {value}")
            if bits:
                print("  " + " | ".join(bits))


def _write_package_dir(directory: Path, package: dict, jb: GomJobbar, *, outreach: bool) -> list[Path]:
    """Write one passing package. Each file is replaced atomically."""
    directory.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    def put(name: str, text: str) -> None:
        path = directory / name
        write_text_atomic(path, text)
        written.append(path)

    put("tailored_resume.md", str(package.get("targeted_resume_md") or ""))
    put("cover_letter.md", str(package.get("cover_letter_draft") or ""))
    written.append(write_fact_sheet_file(directory, str(package.get("fact_sheet_draft") or "")))
    put("synthesis.json", json.dumps(package, indent=2))
    put("report_seed.md", str(package.get("career_ops_report_seed") or ""))
    tsv = jb.format_tracker_addition_tsv(package.get("tracker_addition") or {})
    put("tracker_addition.tsv", tsv if tsv.endswith("\n") else tsv + "\n")
    if package.get("ats_audit"):
        put("ats_audit.json", json.dumps(package["ats_audit"], indent=2))
        put("ats_audit.md", str(package.get("ats_audit_md") or ""))
    if outreach:
        put("outreach_variants.md", format_outreach_markdown(package.get("outreach_variants") or []))
    return written


def _draft_recovery(package: dict, status: str) -> str:
    text = str(package.get("recovery") or "").strip()
    if text:
        return text
    return (
        f"{status}: drafts are not a passing package. "
        "Recovery: fix the draft and run the command again. Nothing was submitted."
    )


def _reject_bad_visibility(data: dict) -> int:
    """Normalize visibility or refuse the write. Returns 1 when nothing was written."""
    from .experience_schema import normalize_visibility_fields

    errors = normalize_visibility_fields(data)
    if not errors:
        return 0
    print("FAIL: visibility is not in the closed list.")
    for err in errors:
        print(f"  {err}")
    print(
        "Recovery: use public, resume, journal, or private, or leave visibility empty. "
        "Nothing was written."
    )
    return 1


def _journal_json_arg(raw: str) -> Any:
    """Parse inline JSON, or read it from a file when the value starts with @."""
    text = raw
    if raw.startswith("@"):
        name = raw[1:]
        if not name.strip():
            raise ValueError(
                "FAIL: @ needs a file path, for example @experience/alex.json.\n"
                "Recovery: pass @FILE or inline JSON. Nothing was written and nothing was submitted."
            )
        try:
            text = Path(name).read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            raise ValueError(
                f"FAIL: file not found: {name}\n"
                "Recovery: check the @FILE path, then run the command again. "
                "Nothing was written and nothing was submitted."
            ) from None
        except UnicodeDecodeError:
            raise ValueError(
                f"FAIL: {name} is not UTF-8 text.\n"
                "Recovery: save the file as UTF-8 JSON, then run the command again. "
                "Nothing was written and nothing was submitted."
            ) from None
        except OSError as exc:
            raise ValueError(
                f"FAIL: could not read {name} ({exc.strerror or exc}).\n"
                "Recovery: pass a readable JSON file, then run the command again. "
                "Nothing was written and nothing was submitted."
            ) from None
    return json.loads(text)


def _cmd_experience_setup(args: argparse.Namespace, jb: GomJobbar) -> int:
    from .experience_setup import load_document, merged_journal, write_starter

    op = args.experience_cmd
    if op == "init":
        if not args.path and ("/" in args.user or "\\" in args.user or args.user in (".", "..")):
            print(f"FAIL: {args.user!r} cannot be used as a file name.")
            print("Recovery: pass --path for where to write the starter. Nothing was written.")
            return 1
        path = args.path or str(Path("experience") / f"{args.user}.json")
        result = write_starter(path, args.user, args.name or "", force=bool(args.force))
        if not result.get("ok"):
            print(f"FAIL: {result.get('error')}")
            print(result.get("recovery"))
            return 1
        print(f"Wrote starter experience document: {result['path']}")
        print("Next: fill in your skills and roles, then run:")
        print(f"  gomjobbar experience validate {result['path']}")
        print(f"  gomjobbar experience load {args.user} {result['path']}")
        print("Nothing was submitted.")
        return 0
    if op == "load":
        result = load_document(args.path)
        if not result.get("ok"):
            print(f"FAIL: {args.path} did not pass validation.")
            for err in result.get("errors") or []:
                print(f"  {err}")
            print(
                result.get("recovery")
                or "Recovery: fix the file and run experience validate again. Nothing was submitted."
            )
            return 1
        existing = jb.get_journal(args.user)
        merged = merged_journal(existing, result["data"])
        doc_user = result["data"].get("user_key")
        if isinstance(doc_user, str) and doc_user and doc_user != args.user:
            # Warn before writing, and keep the target user as the stored user_key.
            print(
                f"Warning: {args.path} has user_key {doc_user!r}, which differs from {args.user!r}. "
                f"Loading into the journal for {args.user} with user_key={args.user!r}."
            )
            merged["user_key"] = args.user
        jb.update_journal(args.user, merged)
        kept = sorted(k for k in (existing or {}) if k not in result["data"])
        print(f"Loaded {args.path} into the journal for {args.user}.")
        if kept:
            print(f"Kept journal keys: {', '.join(kept)}.")
        print("Nothing was submitted.")
        return 0
    if op == "eligibility":
        journal = jb.get_journal(args.user)
        if journal is None:
            return _missing_journal(args.user)
        rules = {} if args.clear else dict(journal.get("eligibility") or {})
        changed = bool(args.clear)
        for attr, key in (
            ("home_state", "home_state"),
            ("home_country", "home_country"),
        ):
            value = getattr(args, attr)
            if value is not None:
                rules[key] = value.strip().upper()
                changed = True
        if args.allowed_states is not None:
            rules["allowed_states"] = [s.strip().upper() for s in args.allowed_states.split(",") if s.strip()]
            changed = True
        if args.deny_terms is not None:
            rules["deny_terms"] = [s.strip() for s in args.deny_terms.split(",") if s.strip()]
            changed = True
        for flag in ("remote", "onsite", "hybrid"):
            value = getattr(args, f"{flag}_ok")
            if value is not None:
                rules[f"{flag}_ok"] = value == "true"
                changed = True
        if args.company_cap is not None:
            if args.company_cap < 0:
                print("FAIL: --company-cap cannot be negative.")
                print("Recovery: pass 0 to turn the cap off, or a positive number. Nothing was written.")
                return 1
            rules["company_cap"] = args.company_cap
            changed = True
        if changed:
            journal = dict(journal)
            journal["eligibility"] = rules
            jb.update_journal(args.user, journal)
            print(f"Saved eligibility rules for {args.user}.")
        print(json.dumps({"eligibility": rules}, indent=2))
        print("Nothing was submitted.")
        return 0
    print("experience commands: init | validate | load | eligibility")
    return 1


def _experience_validate(path: str) -> int:
    from .experience_schema import validate_experience_file

    result = validate_experience_file(path)
    payload = {
        "ok": result.get("ok"),
        "errors": result.get("errors") or [],
        "warnings": result.get("warnings") or [],
    }
    print(json.dumps(payload, indent=2))
    if result.get("ok"):
        return 0
    if any(str(e).startswith("file not found") for e in payload["errors"]):
        print(
            "Recovery: check the path, or create a starter with `gomjobbar experience init USER` "
            "(writes experience/USER.json). Nothing was submitted."
        )
        return 1
    print(result.get("recovery") or "Recovery: fix the file and run experience validate again. Nothing was submitted.")
    return 1


def main_cli(argv: list[str] | None = None) -> int:
    try:
        return _dispatch_cli(argv)
    except UnicodeDecodeError:
        print("FAIL: that file is not UTF-8 text.")
        print(
            "Recovery: save the file as UTF-8, then run the command again. "
            "Nothing was written and nothing was submitted."
        )
        return 1
    except json.JSONDecodeError as exc:
        print(f"FAIL: the JSON you passed could not be read ({exc}).")
        print(
            "Recovery: check the JSON quoting, or pass a file as @path/to/file.json. "
            "Nothing was written and nothing was submitted."
        )
        return 1
    except (OSError, sqlite3.Error) as exc:
        _print_cli_failure(exc)
        return 1
    except ValueError as exc:
        if "FAIL:" in str(exc):
            _print_cli_failure(exc)
            return 1
        raise


_DB_VALUES = "_db_values"


def _normalize_db_compare_key(value: object) -> str:
    """Canonical key for comparing repeated --db arguments."""
    text = str(value).strip()
    if not text or text == ":memory:":
        return text
    return str(Path(text).expanduser().resolve())


def _db_values_seen(parser: argparse.ArgumentParser) -> list[object]:
    """Every --db value parsed, across the top-level parser and all subparsers."""
    found: list[object] = []
    stack: list[argparse.Action] = list(parser._actions)
    seen_parsers: set[int] = {id(parser)}
    while stack:
        action = stack.pop()
        if isinstance(action, _CollectDb):
            found.extend(action.seen)
        choices = getattr(action, "choices", None)
        if isinstance(choices, dict):
            for sub_parser in choices.values():
                if isinstance(sub_parser, argparse.ArgumentParser) and id(sub_parser) not in seen_parsers:
                    seen_parsers.add(id(sub_parser))
                    stack.extend(sub_parser._actions)
    return found


class _CollectDb(argparse.Action):
    """Record every --db value so conflicting repeats can be rejected."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)  # type: ignore[arg-type]
        self.seen = []

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: object,
        option_string: str | None = None,
    ) -> None:
        # Subparsers parse into their own namespace, so keep the record on the action.
        seen = list(self.seen)
        seen.append(values)
        self.seen = seen
        setattr(namespace, _DB_VALUES, seen)
        setattr(namespace, self.dest, values)


def _dispatch_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gomjobbar",
        description="Gom-Jobbar — HITL job-application intelligence (never auto-submit)",
    )
    parser.add_argument(
        "--db",
        metavar="PATH",
        action=_CollectDb,
        default=None,
        help=(
            "Journal database file for this run. May also go after the subcommand. "
            "Overrides JOURNAL_DB_PATH. Default: JOURNAL_DB_PATH, or the data folder."
        ),
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    def add_db_flag(target: argparse.ArgumentParser) -> None:
        target.add_argument(
            "--db",
            metavar="PATH",
            action=_CollectDb,
            default=argparse.SUPPRESS,
            help="Journal database file for this run. Overrides JOURNAL_DB_PATH.",
        )

    p_j = sub.add_parser("journal", help="Inspect or update the experience journal")
    p_j.add_argument("user", help="user key (e.g. email or id)")
    p_j.add_argument(
        "--set",
        metavar="JSON",
        help="replace the whole journal for user with this JSON blob (inline JSON or @FILE)",
    )
    p_j.add_argument(
        "--merge",
        metavar="JSON",
        help="merge top-level keys into the journal (inline JSON or @FILE); other keys stay",
    )
    p_j.add_argument("--get", action="store_true", help="print current journal")

    p_sk = sub.add_parser(
        "skills",
        help="Log or list skills on the experience journal. Local write only. Does not submit.",
    )
    sk_sub = p_sk.add_subparsers(dest="skills_cmd", required=True)
    p_log = sk_sub.add_parser("log", help="Append evidence for one demonstrated skill")
    p_log.add_argument("user", help="user key, same as journal")
    p_log.add_argument("--skill", default="", help="Skill name. Required.")
    p_log.add_argument("--date", default="", help="YYYY-MM-DD. Default is today in the local timezone.")
    p_log.add_argument("--repo", default="", help="Repository the evidence came from")
    p_log.add_argument("--commit", default="", help="Commit id. Same skill and commit is one row.")
    p_log.add_argument("--link", default="", help="URL evidence, used as the key when there is no commit")
    p_log.add_argument("--context", default="", help="Short note of what was done. Do not put secrets here.")
    p_list = sk_sub.add_parser("list", help="Print skills and their evidence")
    p_list.add_argument("user", help="user key, same as journal")

    p_ex = sub.add_parser(
        "experience",
        help=(
            "Start, validate, or load an experience document, or set eligibility rules. "
            "Local only. Does not submit."
        ),
    )
    add_db_flag(p_ex)
    ex_sub = p_ex.add_subparsers(dest="experience_cmd", required=True)
    p_val = ex_sub.add_parser("validate", help="Validate a JSON file. Local read only. Does not submit.")
    p_val.add_argument("path", help="Path to an experience JSON document")
    p_init = ex_sub.add_parser(
        "init",
        help="Write a blank starter experience/USER.json to fill in. Does not overwrite unless --force.",
    )
    p_init.add_argument("user", help="user key, same as journal")
    p_init.add_argument("--path", help="Where to write the starter (default: experience/USER.json)")
    p_init.add_argument("--name", default="", help="Your name for the document")
    p_init.add_argument("--force", action="store_true", help="Replace an existing file with a blank starter")
    p_load = ex_sub.add_parser(
        "load",
        help=(
            "Validate an experience document and store it as the journal for USER. "
            "Keeps applications, eligibility, and leads already on the journal."
        ),
    )
    p_load.add_argument("user", help="user key, same as journal")
    p_load.add_argument("path", help="Path to an experience JSON document")
    add_db_flag(p_load)
    p_elig = ex_sub.add_parser(
        "eligibility",
        help="Show or change the journal eligibility rules the gate uses. Merges; never replaces the journal.",
    )
    p_elig.add_argument("user", help="user key, same as journal")
    p_elig.add_argument("--home-state", help="Two-letter home state, for example WA")
    p_elig.add_argument("--home-country", help="Home country, for example US")
    p_elig.add_argument("--allowed-states", help="Comma-separated states you will work in")
    for flag in ("remote", "onsite", "hybrid"):
        p_elig.add_argument(f"--{flag}-ok", choices=["true", "false"], help=f"Whether {flag} roles are OK")
    p_elig.add_argument("--deny-terms", help="Comma-separated deny-list terms for rendered PDFs")
    p_elig.add_argument("--company-cap", type=int, help="Max active applications per company in the window (0 turns it off)")
    p_elig.add_argument("--clear", action="store_true", help="Remove all eligibility rules before applying the flags")
    add_db_flag(p_elig)

    p_role = sub.add_parser(
        "role",
        help="Save a sentence on a journal role. Local write only. Does not submit.",
    )
    role_sub = p_role.add_subparsers(dest="role_cmd", required=True)
    p_sentence = role_sub.add_parser(
        "sentence",
        help="Store one sentence as that role's description. Does not invent text and does not submit.",
    )
    p_sentence.add_argument("user", help="user key, same as journal")
    p_sentence.add_argument("--title", required=True, help="Role title already on the journal")
    p_sentence.add_argument("--company", default="", help="Company on that role. Omit only when the role has none.")
    p_sentence.add_argument("--sentence", required=True, help="What you did in this role. At least 8 characters.")

    p_app = sub.add_parser(
        "applications",
        help="List tracked applications and a 5-day follow-up. Local record only. Does not submit.",
    )
    add_db_flag(p_app)
    app_sub = p_app.add_subparsers(dest="applications_cmd", required=True)
    p_app_list = app_sub.add_parser("list", help="Print active applications (not dismissed)")
    p_app_list.add_argument("user", help="user key, same as journal")
    p_app_list.add_argument(
        "--closed",
        action="store_true",
        help=(
            "Print only closed applications: stage rejected or withdrawn, or a rejected or "
            "withdrawn outcome. Cannot be combined with --all."
        ),
    )
    p_app_list.add_argument(
        "--all",
        dest="list_all",
        action="store_true",
        help="Print every application, including rows whose stage is rejected or withdrawn.",
    )
    add_db_flag(p_app_list)
    p_app_track = app_sub.add_parser("track", help="Track a job URL on the journal. Does not submit.")
    p_app_track.add_argument("user", help="user key, same as journal")
    p_app_track.add_argument("--url", required=True, help="Job page URL (http or https)")
    p_app_track.add_argument("--title", default="", help="Title to store when the row is new or untitled")
    add_db_flag(p_app_track)
    p_app_stage = app_sub.add_parser(
        "stage",
        help="Set a local stage. submitted records that you already applied. It does not submit.",
    )
    p_app_stage.add_argument("user", help="user key, same as journal")
    p_app_stage.add_argument("--url", help="Job page URL already on the list. Use --url or --id.")
    p_app_stage.add_argument("--id", dest="app_id", metavar="ID", help="Row id from `applications list`. Use --url or --id.")
    add_db_flag(p_app_stage)
    p_app_stage.add_argument(
        "--stage",
        required=True,
        help="tracked, filling, ready, submitted, or dismissed",
    )
    p_app_due = app_sub.add_parser(
        "follow-up",
        help="List submitted rows whose follow-up date has arrived. Does not send mail.",
    )
    p_app_due.add_argument("user", help="user key, same as journal")
    p_app_due.add_argument(
        "--due",
        action="store_true",
        help="List due follow-ups. This is the default.",
    )
    add_db_flag(p_app_due)
    p_app_did = app_sub.add_parser(
        "followed-up",
        help="Record that you followed up. Does not change the stage and does not send mail.",
    )
    p_app_did.add_argument("user", help="user key, same as journal")
    p_app_out = app_sub.add_parser(
        "outcome",
        help=(
            "Record a local outcome (pending, interview, offer, no_response, rejected, withdrawn). "
            "Leaves the stage. rejected and withdrawn stop follow-up reminders. Does not send mail."
        ),
    )
    p_app_out.add_argument("user", help="user key, same as journal")
    p_app_out.add_argument("--url", help="Job page URL already on the list. Use --url or --id.")
    p_app_out.add_argument("--id", dest="app_id", metavar="ID", help="Row id from `applications list`. Use --url or --id.")
    add_db_flag(p_app_out)
    p_app_out.add_argument("--status", required=True, help="pending, interview, offer, no_response, rejected, or withdrawn")
    p_app_did.add_argument("--url", required=True, help="Job page URL on the list")
    add_db_flag(p_app_did)

    p_s = sub.add_parser("score", help="Run Gom-Jabbar fit assessment on a job for a user")
    p_s.add_argument("user", help="user key with existing journal")
    p_s.add_argument("--job", metavar="JSON", help='job posting as JSON, e.g. \'{"title":"...","description":"..."}\'')
    p_s.add_argument(
        "--job-url",
        metavar="URL",
        help="Fetch + parse a public job posting (same helper as synthesize/tailor) then score",
    )

    p_syn = sub.add_parser("synthesize", help="Generate tailored materials (summary, bullets, themes) for a specific job using journal + recent raw_catches")
    p_syn.add_argument("user", help="user key with existing journal (including raw_catches)")
    p_syn.add_argument("--job", metavar="JSON", help='job posting as JSON (same format as --score)')
    p_syn.add_argument("--job-url", metavar="URL", help="Fetch + parse a public job posting (Greenhouse, Lever, Workday, company career pages, etc.) and auto-extract title/description for synthesis")
    p_syn.add_argument("--print-tracker", action="store_true", help="After synthesis, also output a career-ops compatible tracker addition row (for batch/tracker-additions/)")

    p_t = sub.add_parser("tailor", help="Generate full tailored application artifacts (targeted resume MD + synthesis + tracker) for a job. This advances the core vision of a synthesized pipeline to machine/human-readable tailored materials.")
    p_t.add_argument("user", help="user key with existing journal (including raw_catches preferred)")
    p_t.add_argument("--job", metavar="JSON", help='job posting as JSON')
    p_t.add_argument("--job-url", metavar="URL", help="Fetch a public job posting and use for tailoring")
    p_t.add_argument("--print-tracker", action="store_true", help="Also emit a career-ops compatible tracker addition TSV row")
    p_t.add_argument(
        "--output",
        metavar="DIR",
        help="Write artifacts (tailored_resume.md, cover_letter.md, fact_sheet.md, synthesis.json, tracker_addition.tsv) to this directory",
    )
    p_t.add_argument(
        "--outreach",
        action="store_true",
        help="Draft outreach text variants into the package (and outreach_variants.md when --output is set). Does not send. submitted stays false (Decision 0006 / #24).",
    )
    p_t.add_argument(
        "--smoke",
        action="store_true",
        help="Smoke mode: small model + short LLM timeouts (or set LLM_SMOKE_MODE=true). Preflights Ollama before calling.",
    )
    p_t.add_argument(
        "--skip-preflight",
        action="store_true",
        help="Skip Ollama reachability/model preflight (not recommended).",
    )
    p_t.add_argument(
        "--review",
        action="store_true",
        help="After writing drafts, run the fresh-context reviewer (requires --output). Does not submit.",
    )
    p_t.add_argument(
        "--heuristic",
        action="store_true",
        help="With --review, force the offline reviewer. Do not call Ollama.",
    )
    _add_gate_flags(p_t)

    p_fs = sub.add_parser(
        "fact-sheet",
        help="Write fact_sheet.md for one posting from the journal. Does not require a role sentence. Does not submit.",
        description=(
            "Write a bullet fact sheet the operator can edit. "
            "Facts come from the journal. Requirements come from the posting. "
            "Nothing is submitted. Does not require a role sentence. "
            "With --output DIR, write fact_sheet.md in that directory (created if needed). "
            "Without --output, write it under <data-dir>/artifacts/<slug>/ and print the path."
        ),
    )
    p_fs.add_argument("user", help="user key with a journal")
    p_fs.add_argument("--job", metavar="JSON", help="job posting as JSON")
    p_fs.add_argument("--job-url", metavar="URL", help="Fetch a public job posting and use it for the sheet")
    p_fs.add_argument(
        "--output",
        metavar="DIR",
        help=(
            "Directory for fact_sheet.md. Created if needed. "
            "Omit to write under <data-dir>/artifacts/<slug>/ and print the path."
        ),
    )

    p_p = sub.add_parser("prepare", help="Thin end-to-end orchestration: for one or more jobs (via --from-career-ops discover or single --job/--job-url), run the full chain (journal + tailor) and write per-job artifacts + tracker rows. This hardens the synthesized pipeline (Phase C). Human always reviews the output before career-ops merge/PDF/submit.")
    p_p.add_argument("user", help="user key with journal (raw_catches help quality)")
    p_p.add_argument("--from-career-ops", action="store_true", help="Discover pending jobs from sibling career-ops data/pipeline.md (primary recommended source)")
    p_p.add_argument("--job", metavar="JSON", help="Process a single job given as JSON")
    p_p.add_argument("--job-url", metavar="URL", help="Process a single job fetched from URL")
    p_p.add_argument("--limit", type=int, default=10, help="Max number of jobs to process when using --from-career-ops (default 10)")
    p_p.add_argument(
        "--artifacts-dir",
        metavar="DIR",
        default=None,
        help="Base dir for per-job artifacts. Default is <data-dir>/artifacts.",
    )
    p_p.add_argument("--print-tracker", action="store_true", help="Print tracker addition TSV rows (in addition to writing per-job files)")
    _add_gate_flags(p_p)

    p_i = sub.add_parser("import", help="Import LinkedIn export, PDF, TXT, DOCX, or career-ops cv into the journal")
    p_i.add_argument("user", help="user key (e.g. email)")
    p_i.add_argument("--file", "-f", required=True, help="Path to LinkedIn JSON, PDF, .txt, .md, .docx, or cv.md")
    p_i.add_argument("--format", default="auto", choices=["auto", "linkedin", "pdf", "txt", "docx", "md", "career-ops"])
    p_i.add_argument("--merge", action="store_true", help="Merge into existing journal instead of replacing")

    p_c = sub.add_parser("catch", help="Catchbox IMAP inbox (accomplishments → raw_catches). Use --test for safe credential check. Messages are left on the server by default (safe due to Message-ID dedup); use --delete only if you want to remove them after ingest.")
    p_c.add_argument("--test", action="store_true", help="Test IMAP connect + retrieval only (no mutations, uses GMX_* from .env)")
    p_c.add_argument("--view", action="store_true", help="View the current state of stored raw_catches for the user (no polling, no deletion). Useful for troubleshooting what was ingested.")
    p_c.add_argument("--poll", action="store_true", help="Poll inbox and append messages as raw_catches to the journal (leaves messages on server by default)")
    p_c.add_argument("user", nargs="?", help="user key (required for --poll and --view)")
    p_c.add_argument("--dry-run", action="store_true", help="Show what would be caught but do not write to journal")
    p_c.add_argument("--delete", action="store_true", help="Delete successfully processed messages from the IMAP server (opt-in; not recommended for normal use or Thunderbird)")
    p_c.add_argument("--force", action="store_true", help="Ignore Message-ID dedup and force ingest of the most recent messages found (for troubleshooting recent forwards that poll reports as 0)")
    p_c.add_argument("--limit", type=int, default=20, help="Maximum messages to process this poll (default 20)")

    p_d = sub.add_parser("discover", help="Job discovery layer — find jobs to feed into synthesis")
    p_d.add_argument("--from-career-ops", action="store_true", help="Read pending jobs from career-ops data/pipeline.md (recommended primary source)")
    p_d.add_argument("--niche", action="store_true", help="List seeded niche boards (T-0024 / #24). Offline unless --fetch.")
    p_d.add_argument("--tier", choices=["S", "A", "B", "C", "D"], help="Filter the niche catalog by strategy tier")
    p_d.add_argument("--board", help="Niche board id. Required with --fetch (one board, no spray).")
    p_d.add_argument("--fetch", action="store_true", help="Read-only GET of that board's public feed. Never submits (#24).")
    p_d.add_argument(
        "--portal",
        choices=["linkedin", "freehire"],
        help="Read-only public search into job_leads (Decision 0025). No login. Remote-only unless --include-onsite.",
    )
    p_d.add_argument("--query", help="Keywords for --portal")
    p_d.add_argument("--location", default="", help="Location text for --portal")
    p_d.add_argument("--include-onsite", action="store_true", help="Include on-site and hybrid portal hits")
    p_d.add_argument("--details", action="store_true", help="LinkedIn only: also GET the guest detail page")
    p_d.add_argument("--delay", type=float, default=2.0, help="Seconds between portal requests (minimum 1)")
    p_d.add_argument("--to-leads", metavar="USER", help="Append new deduped leads to this journal. Does not load or apply.")
    p_d.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Max jobs. Niche fetch default 20. Career-ops default 50. Portal search default 25, max 100.",
    )

    p_di = sub.add_parser("distill", help="Distill raw_catches (from IMAP poller) + existing imported resume data into structured Experience entries and job leads. Use --dry-run (default) to preview, --apply to merge into journal. Great for turning email notes and forwarded job URLs into high-quality journal data.")
    p_di.add_argument("user", help="user key")
    p_di.add_argument("--dry-run", action="store_true", default=True, help="Show proposals only (default)")
    p_di.add_argument("--apply", action="store_true", help="Actually merge proposed experiences/job leads into the journal (deduped)")
    p_di.add_argument("--limit", type=int, default=50, help="Max recent catches to process")
    p_di.add_argument("--include-job-leads", action="store_true", default=True, help="Extract and load job posting URLs found in catches")
    p_di.add_argument("--reprocess-existing", action="store_true", help="Also re-evaluate/enrich experiences from previously imported resumes/PDFs/cv.md in the journal")

    p_asks = sub.add_parser(
        "asks",
        help="Identify / fill / create / file / list sticky application-prompt answers (Phase C/E/F). Near candidates need --sticky-id.",
    )
    asks_sub = p_asks.add_subparsers(dest="asks_cmd", required=True)

    p_ai = asks_sub.add_parser("identify", help="Identify gap-driven asks for a job (from score gaps + posting signals)")
    p_ai.add_argument("user")
    p_ai.add_argument("--job", metavar="JSON", help="job posting as JSON")
    p_ai.add_argument("--job-url", metavar="URL", help="fetch a public job posting then identify")

    p_af = asks_sub.add_parser(
        "fill",
        help="Fill an ask draft from the sticky store. Exact reuse may omit --sticky-id; near candidates require it.",
    )
    p_af.add_argument("user")
    p_af.add_argument("--from-store", action="store_true", help="reuse a mapped sticky (required for this verb)")
    p_af.add_argument("--ask-id", required=True, help="ask id from identify/list")
    p_af.add_argument(
        "--sticky-id",
        help="Pick sticky by id (near / miss / conflict). Required when only near candidates exist — not fuzzy auto-fill.",
    )

    p_ac = asks_sub.add_parser("create", help="Create-once + categorize a sticky (schema may grow)")
    p_ac.add_argument("user")
    p_ac.add_argument("--category", required=True, help="existing or new category name")
    p_ac.add_argument("--text", required=True, help="answer text")
    p_ac.add_argument("--ask-id", help="link and file this ask")
    p_ac.add_argument("--prompt", help="prompt text when not linking an ask")
    p_ac.add_argument("--tags", default="", help="comma-separated tags")

    p_afile = asks_sub.add_parser("file", help="File the ask draft as a durable sticky (journal write, not qa_answers)")
    p_afile.add_argument("user")
    p_afile.add_argument("--ask-id", required=True)
    p_afile.add_argument("--answer", help="override draft text")

    p_al = asks_sub.add_parser("list", help="List asks and sticky answers in the journal store")
    p_al.add_argument("user")
    p_al.add_argument("--job-id", help="filter asks to this job id")

    p_leads = sub.add_parser(
        "leads",
        help="Mailbox job_leads from Catch distill (Phase D). Primary Jobs source (Decision 0016).",
    )
    leads_sub = p_leads.add_subparsers(dest="leads_cmd", required=True)
    p_ll = leads_sub.add_parser("list", help="List journal job_leads for the user")
    p_ll.add_argument("user")

    p_job = sub.add_parser(
        "job",
        help="Load or intake a job (mailbox lead, public posting, or JSON). Does not submit.",
    )
    job_sub = p_job.add_subparsers(dest="job_cmd", required=True)
    p_jl = job_sub.add_parser("load", help="Load from mailbox lead index or --job-url")
    p_jl.add_argument("user")
    p_jl.add_argument("--from-lead", type=int, metavar="N", help="Index from `leads list`")
    p_jl.add_argument("--job-url", metavar="URL", help="Fetch a public posting instead")
    p_jl.add_argument(
        "--no-fetch",
        action="store_true",
        help="Use stored mailbox-lead fields only (no HTTP). Offline sim dogfood / dummy URLs.",
    )
    p_ji = job_sub.add_parser(
        "intake",
        help="Structure a public posting from a URL, saved HTML, or JSON. Does not submit.",
    )
    p_ji.add_argument("user")
    p_ji.add_argument("--job-url", metavar="URL", help="Fetch one public posting with the existing loader")
    p_ji.add_argument("--html", metavar="FILE", help="Parse a saved posting file. Does not open the network")
    p_ji.add_argument("--job", metavar="JSON", help="Pasted job JSON")
    p_ji.add_argument(
        "--track",
        action="store_true",
        help="Record the job on the application list. Does not submit.",
    )
    _add_gate_flags(p_ji)

    p_cap = sub.add_parser(
        "capture",
        help="Unified Capture inbox: land / list / process / apply / serve (Phase G+I). Same store as Capture/Home.",
    )
    cap_sub = p_cap.add_subparsers(dest="capture_cmd", required=True)
    p_cland = cap_sub.add_parser("land", help="Land a file (or --email-fixture) into the unified inbox")
    p_cland.add_argument("user")
    p_cland.add_argument("--file", "-f", help="Path to voice / photo / PDF / file")
    p_cland.add_argument("--kind", choices=["voice", "photo", "pdf", "file", "email"], help="Override kind detection")
    p_cland.add_argument("--title", default="", help="Operator-facing title")
    p_cland.add_argument(
        "--email-fixture",
        metavar="TEXT",
        help="Land an email CaptureItem from fixture text (no IMAP). Optional job URL in the body.",
    )
    p_cland.add_argument("--subject", default="fixture email", help="Subject when using --email-fixture")
    p_cland.add_argument(
        "--source",
        default="",
        help="provenance source (mobile-fixture | mobile_pwa | cli | upload). Fixture land matches phone payload.",
    )
    p_cland.add_argument("--dedupe-key", default="", help="client retry key; same key does not double-insert")
    p_cland.add_argument("--device", default="", help="optional device label (phone land)")

    p_clist = cap_sub.add_parser("list", help="List unified inbox CaptureItems")
    p_clist.add_argument("user")

    p_cproc = cap_sub.add_parser("process", help="Run capture→store compute tier for one item")
    p_cproc.add_argument("user")
    p_cproc.add_argument("--id", required=True, help="Capture item id from `capture list`")

    p_capply = cap_sub.add_parser("apply", help="Apply stored item(s) to journal experiences / job_leads (HITL confirm)")
    p_capply.add_argument("user")
    p_capply.add_argument("--ids", required=True, help="Comma-separated capture ids")
    p_capply.add_argument("--confirm", action="store_true", help="Required. Apply is not submit (Decision 0006).")

    p_cserve = cap_sub.add_parser(
        "serve",
        help="Serve land API, capture PWA, and browser field fills (Phase I / Decision 0023).",
    )
    p_cserve.add_argument("user", nargs="?", default=None, help="user key (default: GOMJOBBAR_LAND_USER or default)")
    p_cserve.add_argument("--host", default=None, help="bind host (default: GOMJOBBAR_LAND_HOST)")
    p_cserve.add_argument("--port", type=int, default=None, help="bind port (default: GOMJOBBAR_LAND_PORT)")

    p_fills = sub.add_parser(
        "fills",
        help="Saved application fields from the browser (Decision 0023). Never submit.",
    )
    fills_sub = p_fills.add_subparsers(dest="fills_cmd", required=True)
    p_fl = fills_sub.add_parser("list", help="List field identities and their latest values")
    p_fl.add_argument("user")

    p_packs = sub.add_parser(
        "packs",
        help="Fill packs: assemble / list / show / write (Phase H). Same store as Handoff. Never submit.",
    )
    packs_sub = p_packs.add_subparsers(dest="packs_cmd", required=True)
    p_pa = packs_sub.add_parser("assemble", help="Assemble a draft pack from the sticky store for a job")
    p_pa.add_argument("user")
    p_pa.add_argument("--job", metavar="JSON", help="job posting as JSON")
    p_pa.add_argument("--job-url", metavar="URL", help="fetch a public posting then assemble")
    p_pa.add_argument(
        "--platform",
        choices=["greenhouse", "lever", "ashby", "workday", "generic", "unknown"],
        help="Confirm platform (default: URL hint)",
    )
    p_pa.add_argument(
        "--module",
        action="append",
        dest="modules",
        help="Pack module id (repeatable). Default set follows platform.",
    )

    p_pl = packs_sub.add_parser("list", help="List fill packs for the user")
    p_pl.add_argument("user")
    p_pl.add_argument("--job-id", help="filter to this job id")

    p_ps = packs_sub.add_parser("show", help="Show pack slots + provenance")
    p_ps.add_argument("user")
    p_ps.add_argument("--pack-id", help="pack id from list/assemble")
    p_ps.add_argument("--job-id", help="show the pack for this job if --pack-id omitted")

    p_pw = packs_sub.add_parser(
        "write",
        help="Write fill_pack.json/md alongside tracker TSV / report_seed / tailored_resume. Not submit.",
    )
    p_pw.add_argument("user")
    p_pw.add_argument("--output", required=True, metavar="DIR", help="local artifacts directory")
    p_pw.add_argument("--pack-id", help="pack id (default: latest / job pack)")
    p_pw.add_argument("--job", metavar="JSON", help="job posting JSON (to locate pack + tracker row)")
    p_pw.add_argument("--job-url", metavar="URL", help="fetch posting to locate pack")
    p_pw.add_argument(
        "--continue-warn",
        action="store_true",
        help="Write even with open required slots (explicit Continue-warn). Never silent.",
    )
    _add_gate_flags(p_pw)
    p_ats = sub.add_parser(
        "ats-audit",
        help="Deterministic ATS keyword coverage vs journal (no LLM). Additive to Gom-Jabbar score — never fabricates missing terms.",
    )
    p_ats.add_argument("user", help="user key with existing journal")
    p_ats.add_argument("--job", metavar="JSON", help='job posting as JSON, e.g. \'{"title":"...","description":"..."}\'')
    p_ats.add_argument("--job-url", metavar="URL", help="Fetch + parse a public job posting then audit")
    p_ats.add_argument("--output", metavar="DIR", help="Write ats_audit.json and ats_audit.md to this directory")
    p_ats.add_argument("--pdf", metavar="FILE", help="Also audit this PDF's text layer (no new verb)")
    p_ats.add_argument(
        "--markdown",
        metavar="FILE",
        help="Resume markdown to compare with the PDF text layer (default: tailored_resume.md beside the PDF)",
    )

    p_pdf = sub.add_parser(
        "pdf",
        help="Render tailored_resume.md and cover_letter.md to PDF and verify page counts. Does not submit.",
    )
    p_pdf.add_argument("user", help="user key (recorded only; the PDF is rendered from the artifacts directory)")
    p_pdf.add_argument("--artifacts", required=True, metavar="DIR", help="Directory with tailored_resume.md and cover_letter.md")
    p_pdf.add_argument("--job", metavar="JSON", help="Job JSON used to score which bullets are least relevant")
    p_pdf.add_argument("--job-url", metavar="URL", help="Fetch a public posting and use it for bullet relevance")
    p_pdf.add_argument("--cv-pages", type=int, default=None, help="Expected CV pages (default 2, or GOMJOBBAR_CV_PAGES)")
    p_pdf.add_argument("--letter-pages", type=int, default=None, help="Expected letter pages (default 1, or GOMJOBBAR_LETTER_PAGES)")
    p_pdf.add_argument(
        "--deny-term",
        action="append",
        default=[],
        help="Extra rendered-PDF deny-list term for this run. Repeatable. Does not submit.",
    )
    p_pdf.add_argument(
        "--override",
        action="store_true",
        help="Record a deny-list failure and exit 0. Does not submit.",
    )

    p_review = sub.add_parser(
        "review",
        help="Review tailored_resume.md and cover_letter.md with a fresh context. Writes revised drafts. Does not submit.",
    )
    p_review.add_argument("user", help="user key whose journal grounds the review")
    p_review.add_argument("--artifacts", required=True, metavar="DIR", help="Directory with tailored_resume.md and cover_letter.md")
    p_review.add_argument("--job", metavar="JSON", help="Job JSON for targeting and grounding")
    p_review.add_argument("--job-url", metavar="URL", help="Fetch a public posting and use it for the review")
    p_review.add_argument(
        "--heuristic",
        action="store_true",
        help="Force the offline reviewer. Do not call Ollama.",
    )
    p_review.add_argument(
        "--strict",
        action="store_true",
        help="Exit 2 when the review status is REVIEW. Default stays exit 0 so a heuristic pass can still be read. FAIL stays exit 1.",
    )

    p_rank = sub.add_parser(
        "rank",
        help="Score journal job_leads and print them best-first. Does not tailor or submit.",
    )
    p_rank.add_argument("user", help="user key with a journal")
    p_rank.add_argument("--limit", type=int, default=None, help="Print at most N rows after sorting")
    p_rank.add_argument(
        "--source",
        choices=["mailbox", "linkedin", "freehire", "all"],
        default="all",
        help="mailbox includes catchbox leads. Default all.",
    )
    p_rank.add_argument("--remote-only", action="store_true", help="Keep remote leads only")
    p_rank.add_argument("--rescore", action="store_true", help="Score again even when the job key is unchanged")
    p_rank.add_argument("--write", action="store_true", help="Store scores on the journal key job_rank")
    p_rank.add_argument(
        "--fetch",
        action="store_true",
        help="Load a thin LinkedIn guest posting or a freehire API URL. Other hosts are skipped. Off unless set.",
    )
    p_rank.add_argument(
        "--cloud",
        action="store_true",
        help="Score with Grok. Default is local Ollama when it is up, otherwise the heuristic.",
    )

    p_gate = sub.add_parser(
        "gate",
        help="Deterministic eligibility gate (location, deadline, freshness, PDF deny-list, title, company cap). Does not submit.",
    )
    p_gate.add_argument("user", help="user key whose journal holds eligibility preferences")
    p_gate.add_argument("--job", metavar="JSON", help="Job posting as JSON")
    p_gate.add_argument("--job-url", metavar="URL", help="Fetch one public posting and gate it. 404 is a hard failure.")
    p_gate.add_argument("--html", metavar="FILE", help="Saved posting HTML. Does not open the network.")
    p_gate.add_argument("--pdf", action="append", default=[], metavar="FILE", help="Rendered PDF to scan. Repeatable.")
    p_gate.add_argument("--artifacts", metavar="DIR", help="Directory with cv.pdf, cover_letter.pdf, or fill_pack.json")
    p_gate.add_argument("--pack-id", help="Journal fill pack to age-check")
    p_gate.add_argument("--deny-term", action="append", default=[], help="Extra deny-list term for this run. Repeatable.")
    p_gate.add_argument("--json", action="store_true", help="Print the gate report as JSON")
    add_db_flag(p_gate)
    _add_gate_flags(p_gate)

    args = parser.parse_args(argv)
    db_override = getattr(args, "db", None)
    given = _db_values_seen(parser)
    if len({_normalize_db_compare_key(value) for value in given}) > 1:
        shown = ", ".join(repr(str(value)) for value in given)
        print(f"FAIL: --db was passed more than once with different paths ({shown}).")
        print("Recovery: pass --db once, or repeat it with the same path. Nothing was written.")
        return 1
    if db_override is not None:
        chosen = str(db_override).strip()
        if not chosen:
            print("FAIL: --db needs a database file path.")
            print("Recovery: pass --db PATH, for example --db ./journal.db. Nothing was written.")
            return 1
        # The journal path is read from CONFIG when the database opens, so set both.
        from . import config

        resolved = chosen if chosen == ":memory:" else str(Path(chosen).expanduser())
        if resolved != ":memory:":
            parent = Path(resolved).parent
            if not parent.is_dir():
                print(f"FAIL: the folder for --db {chosen} does not exist: {parent}")
                print(
                    "Recovery: create that folder, or pass --db with a path in an existing folder. "
                    "Nothing was written."
                )
                return 1
        os.environ["JOURNAL_DB_PATH"] = resolved
        config.CONFIG["db_path"] = resolved
    jb = GomJobbar()

    if args.cmd == "journal":
        wrote = False
        if args.set:
            data = _journal_json_arg(args.set)
            if not isinstance(data, dict):
                print("FAIL: the journal must be a JSON object.")
                print("Recovery: pass a JSON object such as '{...}' or @file.json. Nothing was written.")
                return 1
            if _reject_bad_visibility(data):
                return 1
            jb.update_journal(args.user, data)
            print(f"Journal for {args.user} updated.")
            wrote = True
        if args.merge:
            patch = _journal_json_arg(args.merge)
            if not isinstance(patch, dict):
                print("FAIL: --merge needs a JSON object.")
                print("Recovery: pass a JSON object such as '{...}' or @file.json. Nothing was written.")
                return 1
            if _reject_bad_visibility(patch):
                return 1
            current = dict(jb.get_journal(args.user) or {})
            current.update(patch)
            jb.update_journal(args.user, current)
            merged_keys = ", ".join(sorted(patch)) or "no keys"
            print(f"Journal for {args.user} merged: {merged_keys}.")
            wrote = True
        if args.get or not wrote:
            j = jb.get_journal(args.user)
            print(json.dumps(j, indent=2) if j else "No journal found.")
        return 0

    if args.cmd == "skills":
        if args.skills_cmd == "list":
            listed = list_observed_skills(jb.db, args.user)
            if listed.get("ok") is False:
                _print_skill_failure(listed)
                return 1
            _print_skill_list(listed)
            return 0
        result = record_observed_skill(
            jb.db,
            args.user,
            args.skill,
            date=args.date,
            repo=args.repo,
            commit=args.commit,
            link=args.link,
            context=args.context,
        )
        if not result.get("ok"):
            _print_skill_failure(result)
            return 1
        _print_skill_logged(args.user, result)
        return 0

    if args.cmd == "experience":
        if args.experience_cmd == "validate":
            return _experience_validate(args.path)
        return _cmd_experience_setup(args, jb)

    if args.cmd == "role":
        journal = jb.get_journal(args.user) or {}
        result = set_role_sentence(
            journal,
            title=args.title,
            company=args.company or "",
            sentence=args.sentence,
        )
        if not result.get("ok"):
            error = str(result.get("error") or "Could not save the sentence.")
            if "not on the journal" in error.lower():
                recovery = (
                    "Recovery: use the title and company already on the journal "
                    f"(`gomjobbar journal {args.user} --get`), then run the command again."
                )
            else:
                recovery = "Recovery: pass --sentence with at least 8 characters, then run the command again."
            print(f"FAIL: {error}\n{recovery}")
            return 1
        jb.update_journal(args.user, journal)
        title = str(args.title or "").strip()
        company = str(args.company or "").strip()
        where = f"{title} at {company}" if company else title
        print(f"Saved a sentence for {where}.")
        print("Nothing was submitted.")
        return 0

    if args.cmd == "applications":
        return _cmd_applications(args, jb)

    if args.cmd == "score":
        job, err = _resolve_job_from_args(args, jb)
        if err is not None:
            return err
        assert job is not None
        result = jb.assess_job_fit(args.user, job)
        for warning in result.get("warnings") or []:
            print(warning)
        print(json.dumps(result, indent=2))
        return 0

    if args.cmd == "synthesize":
        job, err = _resolve_job_from_args(args, jb)
        if err is not None:
            return err
        assert job is not None

        result = jb.synthesize_for_job(args.user, job)
        print(json.dumps(result, indent=2))

        if getattr(args, "print_tracker", False):
            addition = jb.to_career_ops_tracker_addition(result, job)
            tsv = jb.format_tracker_addition_tsv(addition)
            print("\n# career-ops tracker addition (paste into batch/tracker-additions/ or pipe to merge-tracker.mjs)")
            print(tsv)
        return 0

    if args.cmd == "fact-sheet":
        return _cmd_fact_sheet(args, jb)

    if args.cmd == "tailor":
        job, err = _resolve_job_from_args(args, jb)
        if err is not None:
            return err
        assert job is not None

        if getattr(args, "review", False) and not getattr(args, "output", None):
            print(
                "FAIL: tailor --review needs --output DIR so the drafts can be reviewed on disk. "
                "Recovery: rerun with --output ./artifacts/job."
            )
            return 1

        _gate_report, gate_code = _pipeline_gate(
            jb,
            args.user,
            job,
            override=bool(getattr(args, "override", False)),
            referred=bool(getattr(args, "referred", False)),
        )
        if gate_code:
            return gate_code

        if getattr(args, "smoke", False):
            from .job_control import JobControl

            jb.job_control = JobControl.from_env({**jb.config, "llm_smoke_mode": True})
            jb.job_control.smoke_mode = True
            jb._lm = None  # force reconfigure with smoke model
            print(
                f"[job-control] smoke mode: model={jb.job_control.effective_ollama_model()} "
                f"timeout={jb.job_control.llm_timeout_sec}s max_calls={jb.job_control.max_llm_calls}"
            )

        if not getattr(args, "skip_preflight", False) and jb.config.get("use_ollama"):
            from .job_control import preflight_llm

            pf = preflight_llm(jb.job_control, require_model=True)
            print(f"[preflight] {json.dumps({k: pf[k] for k in ('ok','model','timeout_sec','model_available','error') if k in pf})}")
            if not pf.get("ok"):
                print(
                    "Preflight failed — refusing to start a long tailor run. "
                    "Fix Ollama/model or pass --skip-preflight / use heuristic-only offline tests."
                )
                return 2

        outreach = bool(getattr(args, "outreach", False))
        package = jb.generate_tailored_application(
            args.user,
            job,
            generate_outreach=outreach,
        )
        draft_status = str(package.get("status") or "")
        if draft_status in {"FAIL", "REVIEW"}:
            print(_draft_recovery(package, draft_status))
            return 1
        for warning in package.get("warnings") or []:
            print(warning)

        written: list[Path] = []
        out_dir = getattr(args, "output", None)
        if out_dir:
            od = Path(out_dir)
            try:
                written = _write_package_dir(od, package, jb, outreach=outreach)
            except OSError as exc:
                print(f"FAIL: could not write drafts ({exc}).")
                print(
                    "Recovery: choose a writable --output directory, then run tailor again. "
                    "Nothing was submitted."
                )
                return 1
            if getattr(args, "review", False):
                if (
                    _run_review_on_dir(
                        jb,
                        args.user,
                        od,
                        job,
                        heuristic=bool(getattr(args, "heuristic", False)),
                    )
                    == "FAIL"
                ):
                    return 1

        title = str(job.get("title") or package.get("job_id") or "job")
        score = (package.get("assessment") or {}).get("overall_score", "?")
        print(f"Job: {title}")
        print(f"Fit: {score}/100")
        print(f"Status: {draft_status or 'PASS'}")
        for path in written:
            print(f"Wrote: {path}")
        print("Nothing was submitted.")
        if outreach:
            variants = package.get("outreach_variants") or []
            print(f"Outreach drafts: {len(variants)}. submitted=false. Nothing was sent.")

        if getattr(args, "print_tracker", False):
            addition = package.get("tracker_addition", {})
            tsv = jb.format_tracker_addition_tsv(addition)
            print("\n# career-ops tracker addition (paste into batch/tracker-additions/ or pipe to merge-tracker.mjs)")
            print(tsv)
        return 0

    if args.cmd == "prepare":
        jb = GomJobbar()

        jobs: list[dict] = []
        if getattr(args, "from_career_ops", False):
            try:
                discovered = load_discovered_jobs_from_career_ops()
                jobs = discovered[: getattr(args, "limit", 10)]
                print(f"Discovered {len(jobs)} pending job(s) from career-ops pipeline.")
            except Exception as e:
                print(f"Failed to load from career-ops pipeline: {e}")
                return 1
        elif args.job_url:
            try:
                saved = saved_job_for_url(jb.get_journal(args.user), args.job_url)
                if saved:
                    print(f"[saved posting] Using stored description: {saved.get('title', 'Unknown')}")
                    j = saved
                else:
                    j = load_job_from_url(args.job_url)
                    print(f"[job-url-helper] Loaded: {j.get('title', 'Unknown')}")
                jobs = [j]
            except Exception as e:
                print(f"Failed to load job from URL: {e}")
                return 1
        elif args.job:
            try:
                jobs = [json.loads(args.job)]
            except Exception as e:
                print(f"Bad --job JSON: {e}")
                return 1
        else:
            print("Error: provide --from-career-ops (recommended) or --job / --job-url for a single target.")
            return 1

        if not jobs:
            print("No jobs to process.")
            return 0

        blocked = False
        from .config import artifacts_dir

        chosen = getattr(args, "artifacts_dir", None)
        artifacts_base = Path(chosen) if chosen else artifacts_dir()
        print(f"\nPreparing artifacts under {artifacts_base} (per-job subdirs).")
        print("Review all generated materials. Human decides next steps (copy TSVs to career-ops batch/, run PDF gen, submit manually).")

        for i, job in enumerate(jobs, 1):
            title = job.get("title") or job.get("url", "unknown-job")
            print(f"\n--- [{i}/{len(jobs)}] {title} ---")
            try:
                _gate_report, gate_code = _pipeline_gate(
                    jb,
                    args.user,
                    job,
                    override=bool(getattr(args, "override", False)),
                    referred=bool(getattr(args, "referred", False)),
                )
                if gate_code:
                    blocked = True
                    continue
                package = jb.generate_tailored_application(args.user, job)
                draft_status = str(package.get("status") or "")
                print(f"Status: {draft_status or 'PASS'}")
                if draft_status in {"FAIL", "REVIEW"}:
                    print(_draft_recovery(package, draft_status or "FAIL"))
                    blocked = True
                    continue
                for warning in package.get("warnings") or []:
                    print(warning)

                slug = (package.get("job_id") or title).lower()
                slug = re.sub(r"[^a-z0-9-]+", "-", slug)[:60].strip("-")
                job_dir = artifacts_base / (slug or "job")
                try:
                    _write_package_dir(job_dir, package, jb, outreach=False)
                except OSError as exc:
                    print(f"FAIL: could not write drafts ({exc}).")
                    print(
                        "Recovery: choose a writable artifacts directory, then run prepare again. "
                        "Nothing was submitted."
                    )
                    blocked = True
                    continue
                score = (package.get("assessment") or {}).get("overall_score", "?")
                print(f"Fit: {score}/100")
                print(f"Wrote: {job_dir}")

                if getattr(args, "print_tracker", False):
                    tsv = jb.format_tracker_addition_tsv(package.get("tracker_addition") or {})
                    print(tsv)

            except (OSError, sqlite3.Error, json.JSONDecodeError, ValueError) as exc:
                text = str(exc)
                if "FAIL:" in text:
                    print(text)
                else:
                    print(f"FAIL: {text}")
                    print(_STORE_RECOVERY)
                blocked = True
                continue
            except Exception as exc:
                print(f"FAIL: {exc}")
                print("Recovery: fix that job and run prepare again. Nothing was submitted.")
                blocked = True
                continue

        print("\n=== prepare complete ===")
        print("Next (human): inspect the MD/JSON in the artifacts subdirs, optionally copy *.tsv into career-ops/batch/tracker-additions/, then use career-ops tooling for final PDF + tracker merge + submission.")
        if blocked:
            print("FAIL: one or more jobs did not produce a passing package. Nothing was submitted.")
            return 1
        return 0

    if args.cmd == "import":
        from .experience_setup import looks_like_experience_document

        if looks_like_experience_document(args.file):
            print(f"FAIL: {args.file} is a gomjobbar experience document, not a resume export.")
            print(
                "Recovery: load it with "
                f"`gomjobbar experience load {args.user} {args.file}`. "
                "Nothing was written and nothing was submitted."
            )
            return 1
        result = jb.import_journal(
            args.user,
            args.file,
            format=args.format,
            merge=args.merge,
        )
        print(f"Imported into journal for {args.user}.")
        print(f"  Skills: {len(result.get('skills', []))}")
        print(f"  Experiences: {len(result.get('experiences', []))}")
        print(f"  Education entries: {len(result.get('education', []))}")
        if result.get("name"):
            print(f"  Name: {result['name']}")
        return 0

    if args.cmd == "catch":
        if getattr(args, "test", False):
            # Use the pure test from catchbox module (re-exported via intelligence or direct)
            from .catchbox import test_catchbox_retrieval
            summary = test_catchbox_retrieval()
            print(json.dumps(summary, indent=2))
            return 0 if summary.get("ok") else 1

        if getattr(args, "view", False):
            if not args.user:
                print("Error: user key is required for `catch --view <user>`")
                return 1
            jb = GomJobbar()
            j = jb.get_journal(args.user) or {}
            catches = j.get("raw_catches", [])
            print(f"Current catchbox state for {args.user}: {len(catches)} raw_catches stored")
            if not catches:
                print("  (no catches yet)")
                return 0
            # Show the most recent ones (newest last)
            for i, c in enumerate(catches[-20:]):  # last 20 for troubleshooting
                ts = c.get("ts", "")[:16]
                subj = (c.get("subject") or "(no subject)")[:60]
                body_preview = ((c.get("body") or "")[:120]).replace("\n", " ")
                has_url = bool(re.search(r"https?://", (c.get("subject","") + " " + (c.get("body") or ""))))
                print(f"  [{i}] {ts} | {subj}")
                print(f"       body: {body_preview}...")
                print(f"       has_url: {has_url}, message_id: {c.get('message_id', '')[:40]}")
            print("\nTip: Full original email is in each catch's 'raw_source' field (stored locally in the journal DB).")
            return 0

        if getattr(args, "poll", False):
            if not args.user:
                print("Error: user key is required for `catch --poll <user>`")
                return 1
            # fresh instance with its own DB (as original)
            jb_poll = GomJobbar()
            summary = jb_poll.catchbox_poll(
                args.user,
                dry_run=getattr(args, "dry_run", False),
                limit=getattr(args, "limit", 20),
                delete=getattr(args, "delete", False),
                force=getattr(args, "force", False),
            )
            print(json.dumps(summary, indent=2))
            return 0 if summary.get("ok") else 1

        print("Catchbox commands:")
        print("  gomjobbar catch --test")
        print("  gomjobbar catch --view <user>          # inspect current stored catches (no network, no delete)")
        print("  gomjobbar catch --poll <user> [--dry-run] [--limit N] [--delete] [--force]")
        print("    (by default messages are left on the server; use --delete only if you really want to remove them)")
        print("    --force: ignore dedup for latest forwards when poll returns 0")
        return 0

    if args.cmd == "discover":
        if getattr(args, "portal", None):
            if getattr(args, "niche", False) or getattr(args, "from_career_ops", False):
                print("FAIL: --portal is a separate source from --niche and --from-career-ops.")
                print("Recovery: run one discover command. Do not combine those flags.")
                return 1
            return _cmd_discover_portal(jb, args)
        niche = getattr(args, "niche", False)
        if niche and getattr(args, "from_career_ops", False):
            print("FAIL: --niche and --from-career-ops are different sources. Pick one.")
            print("Recovery: career-ops pipeline, or the niche catalog. Not both.")
            return 1
        if getattr(args, "fetch", False) or getattr(args, "board", None) or getattr(args, "tier", None):
            if not niche:
                print("FAIL: --tier/--board/--fetch require --niche (T-0024 / #24).")
                return 1
        if niche:
            return _cmd_discover_niche(args)
        if getattr(args, "from_career_ops", False):
            try:
                jobs = load_discovered_jobs_from_career_ops()
                cap = args.limit if getattr(args, "limit", None) is not None else 50
                jobs = jobs[:cap]
                print(f"Found {len(jobs)} pending jobs from career-ops pipeline:")
                for j in jobs:
                    comp = f" | {j['company']}" if j.get("company") else ""
                    tit = f" | {j['title']}" if j.get("title") else ""
                    print(f"  - {j['url']}{comp}{tit}")
                if not jobs:
                    print("  (No pending items found in the 'Offen/Pending' section)")
            except Exception as e:
                print(f"Failed to read from career-ops: {e}")
                return 1
            return 0

        print("Discovery commands:")
        print("  gomjobbar discover --from-career-ops")
        print("  gomjobbar discover --niche [--tier S]")
        print("  gomjobbar discover --niche --fetch --board remotive   # read-only GET, never submits")
        print("  gomjobbar discover --portal linkedin --query 'platform engineer'   # remote-only guest search")
        print("  gomjobbar discover --portal freehire --query 'platform engineer' --to-leads USER")
        return 0


    if args.cmd == "distill":
        jb = GomJobbar()
        report = jb.distill_catches(
            args.user,
            limit=getattr(args, "limit", 50),
            dry_run=not getattr(args, "apply", False),
            apply=getattr(args, "apply", False),
            include_job_leads=getattr(args, "include_job_leads", True),
            reprocess_existing=getattr(args, "reprocess_existing", False),
        )

        print(f"Distill report for {args.user}:")
        for warning in report.get("warnings") or []:
            print(warning)
        print(f"  Catches processed: {report.get('num_catches_processed', 0)}")
        print(f"  Proposed new experiences: {len(report.get('proposed_new_experiences', []))}")
        print(f"  Proposed job leads: {len(report.get('proposed_job_leads', []))}")
        if report.get("recovery"):
            print(report["recovery"])
        if report.get("errors"):
            print("  Errors:", report["errors"][:3])

        for i, exp in enumerate(report.get("proposed_new_experiences", [])[:5], 1):
            print(f"\n  Experience {i}: {exp.get('title')} @ {exp.get('company')}")
            print(f"    Source: {exp.get('source')}")
            ach = exp.get("achievements") or []
            if ach:
                print(f"    Achievements: {ach[0][:80]}...")

        for i, jl in enumerate(report.get("proposed_job_leads", [])[:5], 1):
            title = jl.get("title") or jl.get("job_title") or "(title in forwarded email)"
            url = jl.get("source_url") or jl.get("job_url", "")
            status = jl.get("load_status", "recorded")
            print(f"\n  Job Lead {i}: {title}")
            print(f"    URL: {url}")
            print(f"    Status: {status}")
            if jl.get("fetch_error"):
                print(f"    (fetch note: {jl['fetch_error']})")
            # For LinkedIn forwards, note the subject title was used if available
            if "linkedin" in (jl.get("source_url") or "").lower() or "Remote role" in (jl.get("from_catch_subject") or ""):
                print("    (title prioritized from subject for LinkedIn Fw:)")

        if report.get("applied"):
            print(f"\n  APPLIED: {report.get('new_experiences_added', 0)} new experiences merged into journal.")
        else:
            print("\n  (dry-run: nothing written. Re-run with --apply to merge.)")

        return 1 if report.get("status") == "FAIL" else 0

    if args.cmd == "asks":
        return _cmd_asks(jb, args)

    if args.cmd == "leads":
        return _cmd_leads(jb, args)

    if args.cmd == "job":
        return _cmd_job(jb, args)

    if args.cmd == "capture":
        return _cmd_capture(jb, args)

    if args.cmd == "packs":
        return _cmd_packs(jb, args)
    if args.cmd == "ats-audit":
        job, err = _resolve_job_from_args(args)
        if err is not None:
            return err
        assert job is not None
        from .ats import format_ats_markdown

        if getattr(args, "pdf", None):
            return _cmd_ats_pdf(jb, args, job)

        audit = jb.ats_audit(args.user, job)
        print(json.dumps(audit, indent=2))
        md = format_ats_markdown(audit, title=str(job.get("title") or ""))
        print("\n" + md)
        out_dir = getattr(args, "output", None)
        if out_dir:
            od = Path(out_dir)
            od.mkdir(parents=True, exist_ok=True)
            (od / "ats_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
            (od / "ats_audit.md").write_text(md, encoding="utf-8")
            print(f"Wrote ATS audit to {od}")
        return 0

    if args.cmd == "fills":
        return _cmd_fills(jb, args)

    if args.cmd == "pdf":
        return _cmd_pdf(jb, args)

    if args.cmd == "review":
        return _cmd_review(jb, args)

    if args.cmd == "rank":
        return _cmd_rank(jb, args)

    if args.cmd == "gate":
        return _cmd_gate(jb, args)

    return 0




def _run_review_on_dir(
    jb: GomJobbar,
    user: str,
    directory: Path,
    job: dict,
    *,
    heuristic: bool = False,
) -> str:
    """Write review files. Returns the review status (PASS, REVIEW, or FAIL)."""
    from .review import review_artifacts

    stored = jb.get_journal(user)
    journal = stored if isinstance(stored, dict) else {}
    report = review_artifacts(
        directory,
        job=job,
        journal=journal,
        heuristic=heuristic,
        local_required=not heuristic,
    )
    print(
        json.dumps(
            {
                "status": report.get("status"),
                "backend": report.get("backend"),
                "edits": report.get("edits") or [],
                "skipped": report.get("skipped") or [],
                "suggestions": report.get("suggestions") or [],
                "research_note": report.get("research_note") or "",
                "reason": report.get("reason") or "",
                "warnings": report.get("warnings") or [],
                "submitted": False,
            },
            indent=2,
        )
    )
    for warning in report.get("warnings") or []:
        print(warning)
    if report.get("recovery"):
        print(report["recovery"])
    print("submitted=false. Review notes are in review.md. Nothing was sent.")
    return str(report.get("status") or "FAIL")


def _cmd_rank(jb: GomJobbar, args: argparse.Namespace) -> int:
    from .rank import rank_leads

    report = rank_leads(
        jb,
        args.user,
        limit=args.limit,
        source=getattr(args, "source", "all") or "all",
        remote_only=bool(getattr(args, "remote_only", False)),
        rescore=bool(getattr(args, "rescore", False)),
        write=bool(getattr(args, "write", False)),
        fetch=bool(getattr(args, "fetch", False)),
        cloud=bool(getattr(args, "cloud", False)),
    )
    for warning in report.get("warnings") or []:
        print(f"warning: {warning}")
    if report.get("status") == "FAIL":
        print(json.dumps(report, indent=2))
        return 1
    if not report.get("rows"):
        print(report.get("message") or "No job leads.")
        print(json.dumps(report, indent=2))
        return 0
    print(f"{'score':>6}  {'verdict':<10}  {'backend':<22}  title")
    for row in report["rows"]:
        flags = ""
        if row.get("budget_exhausted"):
            flags += " budget"
        if row.get("skipped"):
            flags += " skipped"
        if row.get("eligibility") == "fail":
            flags += " ineligible"
        elif row.get("eligibility") == "warn":
            flags += " gate-warn"
        print(
            f"{row['score']:>6}  {row['verdict']:<10}  {row['backend']:<22}  "
            f"{row['title']} @ {row['company']}{flags}"
        )
    print(json.dumps(report, indent=2))
    return 0


def _cmd_review(jb: GomJobbar, args: argparse.Namespace) -> int:
    """Review on-disk drafts. Never submits (Decision 0006)."""
    job: dict = {}
    if getattr(args, "job", None) or getattr(args, "job_url", None):
        resolved, err = _resolve_job_from_args(args, jb)
        if err is not None:
            return err
        job = resolved or {}
    status = _run_review_on_dir(
        jb,
        args.user,
        Path(args.artifacts),
        job,
        heuristic=bool(getattr(args, "heuristic", False)),
    )
    if status == "FAIL":
        return 1
    if bool(getattr(args, "strict", False)) and status == "REVIEW":
        print(
            "REVIEW: --strict exits 2 while status is REVIEW. "
            "Recovery: read review.md, then rerun. Omit --strict when a heuristic pass is enough."
        )
        return 2
    return 0


def _cmd_pdf(jb: GomJobbar, args: argparse.Namespace) -> int:
    """Render CV and cover letter PDFs. Never submits (Decision 0006)."""
    import json as _json
    from pathlib import Path as _Path

    from .pdf_render import render_artifacts

    job: dict = {}
    if getattr(args, "job", None) or getattr(args, "job_url", None):
        resolved, err = _resolve_job_from_args(args, jb)
        if err is not None:
            return err
        job = resolved or {}

    artifacts = _Path(args.artifacts)
    report = render_artifacts(
        artifacts,
        job=job,
        cv_pages=getattr(args, "cv_pages", None),
        letter_pages=getattr(args, "letter_pages", None),
    )
    deny_paths = [path for path in (artifacts / "cv.pdf", artifacts / "cover_letter.pdf") if path.is_file()]
    extra_terms = [str(term) for term in (getattr(args, "deny_term", None) or []) if str(term).strip()]
    from .gates import load_eligibility

    configured, _explicit = load_eligibility(jb.get_journal(args.user) or {})
    if configured.get("deny_terms") or extra_terms:
        deny_report, deny_code = _pipeline_gate(
            jb,
            args.user,
            None,
            override=bool(getattr(args, "override", False)),
            pdf_paths=deny_paths,
            extra_deny_terms=extra_terms,
        )
        report["deny_list"] = deny_report
    else:
        deny_code = 0
    (artifacts / "pdf_verify.json").write_text(_json.dumps(report, indent=2) + "\n", encoding="utf-8")
    layer = _pdf_text_layer(jb, args.user, artifacts, job)
    (artifacts / "ats_text_layer.json").write_text(_json.dumps(layer, indent=2) + "\n", encoding="utf-8")
    if layer.get("status") == "FAIL":
        print(layer.get("recovery") or "FAIL: ATS text layer")
    for label in ("cv", "letter"):
        part = report.get(label) or {}
        status = part.get("status")
        pages = part.get("pages")
        print(f"{label}: {status} pages={pages} cuts={len(part.get('cut_bullets') or [])}")
        if part.get("recovery"):
            print(part["recovery"])
    print("submitted=false. Nothing was sent.")
    failed = any((report.get(label) or {}).get("status") == "FAIL" for label in ("cv", "letter"))
    if layer.get("status") == "FAIL":
        failed = True
    if deny_code:
        failed = True
    return 1 if failed else 0


def _pdf_text_layer(jb: GomJobbar, user: str, artifacts: Path, job: dict) -> dict:
    from .ats import audit_pdf_text_layer, contact_from_markdown

    from .pdf_render import choose_markdown

    chosen = choose_markdown(artifacts, "tailored_resume.md", "tailored_resume.revised.md")
    resume = chosen if chosen is not None else artifacts / "tailored_resume.md"
    pdf_path = artifacts / "cv.pdf"
    journal = jb.get_journal(user) or {}
    if not resume.is_file() or not pdf_path.is_file():
        return {
            "status": "FAIL",
            "failed_fields": ["file"],
            "drift": [],
            "recovery": (
                "FAIL: cv.pdf or tailored_resume.md is missing, so the text layer was not checked. "
                "Recovery: add the resume markdown and rerun gomjobbar pdf."
            ),
        }
    markdown = resume.read_text(encoding="utf-8")
    return audit_pdf_text_layer(
        pdf_path,
        job,
        journal,
        expected_contact=contact_from_markdown(markdown, journal),
        markdown=markdown,
    )


def _cmd_ats_pdf(jb: GomJobbar, args: argparse.Namespace, job: dict) -> int:
    from .ats import audit_pdf_text_layer, contact_from_markdown

    pdf_path = Path(args.pdf)
    markdown = ""
    md_path = getattr(args, "markdown", None)
    if md_path:
        markdown = Path(md_path).read_text(encoding="utf-8")
    else:
        sibling = pdf_path.parent / "tailored_resume.md"
        if sibling.is_file():
            markdown = sibling.read_text(encoding="utf-8")
    journal = jb.get_journal(args.user) or {}
    report = audit_pdf_text_layer(
        pdf_path,
        job,
        journal,
        expected_contact=contact_from_markdown(markdown, journal),
        markdown=markdown,
    )
    print(json.dumps(report, indent=2))
    if report.get("recovery"):
        print(report["recovery"])
    return 0 if report.get("status") == "PASS" else 1


def _cmd_discover_portal(jb: GomJobbar, args: argparse.Namespace) -> int:
    """Print portal hits. --to-leads appends new rows and does not load or apply."""
    from .portals import search_portal

    if not getattr(args, "query", None):
        print("FAIL: --portal needs --query.")
        print("Recovery: discover --portal linkedin --query 'platform engineer'")
        return 1
    limit = args.limit if args.limit is not None else 25
    existing = None
    if getattr(args, "to_leads", None):
        journal = jb.get_journal(args.to_leads) or {}
        existing = [lead for lead in (journal.get("job_leads") or []) if isinstance(lead, dict)]
    report = search_portal(
        args.portal,
        args.query,
        location=getattr(args, "location", "") or "",
        limit=limit,
        include_onsite=bool(getattr(args, "include_onsite", False)),
        details=bool(getattr(args, "details", False)),
        delay=float(getattr(args, "delay", 2.0) or 2.0),
        existing=existing,
    )
    print(json.dumps({key: report[key] for key in ("status", "leads", "skipped_existing", "recovery", "submitted")}, indent=2))
    if report.get("recovery"):
        print(report["recovery"])
    if report.get("status") == "FAIL":
        return 1
    if getattr(args, "to_leads", None):
        journal = jb.get_journal(args.to_leads) or {}
        leads = [lead for lead in (journal.get("job_leads") or []) if isinstance(lead, dict)]
        journal["job_leads"] = leads + list(report.get("leads") or [])
        jb.update_journal(args.to_leads, journal)
        print(
            f"Appended {len(report.get('leads') or [])} new lead(s) for {args.to_leads}. "
            "load_status was not set. Nothing was loaded or applied. submitted=false"
        )
    else:
        print("submitted=false. Nothing was saved. Pass --to-leads USER to append new leads.")
    return 0


def _cmd_discover_niche(args: argparse.Namespace) -> int:
    """List the T-0024 seed, or GET one public feed. Never writes an application."""
    try:
        catalog = load_catalog()
        boards = select_boards(catalog, tier=getattr(args, "tier", None), board_id=getattr(args, "board", None))
    except NicheFetchError as exc:
        print(f"FAIL: {exc}")
        print(f"Recovery: {exc.recovery}")
        return 1

    if not getattr(args, "fetch", False):
        print(f"Niche boards ({len(boards)}). Nothing fetched. Nothing submitted.")
        for board in boards:
            tier = board.get("tier") or "unset"
            kind = (board.get("fetch") or {}).get("kind")
            print(f"  - {board['id']} | {board['name']} | tier {tier} | fetch {kind}")
        print("HITL: never auto-submit. Read one public feed with: discover --niche --fetch --board <id>")
        return 0

    if len(boards) != 1:
        print("FAIL: --fetch needs exactly one --board (no multi-board spray, no auto-submit).")
        print("Recovery: discover --niche --tier S   then   discover --niche --fetch --board remotive")
        return 1

    board = boards[0]
    try:
        # 20 matches fetch_board. 50 was a silent widen. Pass --limit to ask for more.
        limit = args.limit if getattr(args, "limit", None) is not None else 20
        result = fetch_board(board, limit=limit)
    except NicheFetchError as exc:
        print(f"FAIL: {exc}")
        print(f"Recovery: {exc.recovery}")
        return 1

    print(
        f"Fetched {len(result['jobs'])} listing(s) from {result['platform_name']} "
        f"(tier {result['tier']}). submitted=false"
    )
    if result.get("attribution"):
        print(f"Attribution: {result['attribution']}")
    for job in result["jobs"]:
        company = f" | {job['company']}" if job.get("company") else ""
        print(
            f"  - source_platform={job['source_platform']} | tier {job['platform_tier']} | "
            f"{job['title']}{company} | {job['url']} | submitted=false"
        )
    print("Nothing was submitted. Paste a URL into tailor or job load if you want a package.")
    return 0



def _cmd_asks(jb: GomJobbar, args: argparse.Namespace) -> int:
    """CLI parity for Fit/Tailor Asks (identify · fill · create · file · list)."""
    op = args.asks_cmd
    if op == "identify":
        job, err = _resolve_job_from_args(args, jb)
        if err is not None:
            print("Next: load a mailbox lead (`gomjobbar job load USER --from-lead N`) or pass --job JSON.")
            return err
        assert job is not None
        result = jb.asks_identify(args.user, job, run_score=True)
        print(json.dumps(result, indent=2, default=str))
        if result.get("ok"):
            for a in result.get("asks") or []:
                if has_near_candidates(a):
                    print(format_near_cli_line(a))
                    print("  → fill with --sticky-id to bind (no auto-fill)")
        return 0 if result.get("ok") else 1
    if op == "fill":
        if not getattr(args, "from_store", False):
            print("FAIL — fill requires --from-store. Next: pass --from-store or use asks create.")
            return 1
        result = jb.asks_fill(args.user, args.ask_id, sticky_id=getattr(args, "sticky_id", None))
        print(json.dumps(result, indent=2, default=str))
        if not result.get("ok") and FAIL_NEAR_FILL_COPY in str(result.get("error") or ""):
            print(FAIL_NEAR_FILL_COPY)
            print(f"Next: {result.get('next') or 'pass --sticky-id or create.'}")
        return 0 if result.get("ok") else 1
    if op == "create":
        tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
        result = jb.asks_create(
            args.user,
            answer_text=args.text,
            category=args.category,
            prompt_text=getattr(args, "prompt", "") or "",
            ask_id=getattr(args, "ask_id", None),
            tags=tags or None,
        )
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("ok") else 1
    if op == "file":
        result = jb.asks_file(args.user, args.ask_id, answer_text=getattr(args, "answer", None))
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("ok") else 1
    if op == "list":
        result = jb.asks_list(args.user, job_id=getattr(args, "job_id", None))
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("ok") else 1
    print("asks commands: identify | fill | create | file | list")
    return 1


def _cmd_leads(jb: GomJobbar, args: argparse.Namespace) -> int:
    """List mailbox job_leads from the journal (Decision 0016)."""
    if args.leads_cmd != "list":
        print("leads commands: list")
        return 1
    journal = jb.get_journal(args.user) or {}
    leads = list_job_leads(journal)
    if not leads:
        print(f"No mailbox leads yet for {args.user}. Land email in Capture (Poll) and Apply.")
        return 0
    last = str(journal.get("last_distill") or "")
    extra = f" · last distill {last[:19]}" if last else ""
    print(f"Mailbox leads for {args.user}: {len(leads)}{extra}")
    for i, lead in enumerate(leads):
        print(f"  {lead_label(lead, index=i)}")
        url = lead.get("source_url") or lead.get("url") or ""
        if url:
            print(f"      {url}")
        if lead.get("fetch_error"):
            print(f"      fetch note: {lead['fetch_error']}")
    print("\nNext: gomjobbar job load USER --from-lead N")
    return 0


_INTAKE_RECOVERY = (
    "Recovery: pass --job JSON with both a title and a description, or pass --html of a saved posting. "
    "Nothing was submitted."
)


def _cmd_gate(jb: GomJobbar, args: argparse.Namespace) -> int:
    """Explicit eligibility review. Exit 1 on a hard failure unless ``--override``. Never submits."""
    from .gates import evaluate_gates, fetch_posting, format_gate_text

    sources = sum(bool(getattr(args, name, None)) for name in ("job", "job_url", "html"))
    pdfs = [str(item) for item in (getattr(args, "pdf", None) or []) if str(item).strip()]
    artifacts = getattr(args, "artifacts", None)
    pack_id = getattr(args, "pack_id", None)
    if sources > 1:
        print("FAIL: pass at most one of --job, --job-url, or --html.")
        print("Recovery: rerun with one posting source. Nothing was submitted.")
        return 1
    if sources == 0 and not pdfs and not artifacts and not pack_id:
        print("FAIL: pass a posting, --pdf, --artifacts, or --pack-id.")
        print("Recovery: gomjobbar gate USER --job '{...}' or --pdf cv.pdf. Nothing was submitted.")
        return 1
    if jb.get_journal(args.user) is None:
        return _missing_journal(args.user)

    job: dict | None = None
    html = ""
    http_status: int | None = None
    fetch_error = ""
    if getattr(args, "job", None):
        try:
            job = _job_from_pasted_json(args.job)
        except (json.JSONDecodeError, ValueError) as exc:
            print(f"FAIL: could not read --job JSON: {exc}")
            print("Recovery: pass a JSON object with title and description. Nothing was submitted.")
            return 1
    elif getattr(args, "html", None):
        path = Path(args.html).expanduser()
        try:
            html = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"FAIL: could not read {path}: {exc}")
            print("Recovery: pass a saved posting file. Nothing was submitted.")
            return 1
        job = parse_job_posting(html, posting_url_from_html(html))
    elif getattr(args, "job_url", None):
        if not http_job_url(args.job_url):
            print("FAIL: refusing a non-http URL.")
            print("Recovery: pass an https posting, --html, or --job JSON. Nothing was submitted.")
            return 1
        fetched = fetch_posting(args.job_url)
        http_status = fetched.get("http_status")
        fetch_error = str(fetched.get("error") or "")
        html = str(fetched.get("html") or "")
        if html and http_status not in {404, 410}:
            job = parse_job_posting(html, args.job_url)
        else:
            job = {"title": "", "description": "", "url": args.job_url, "source_url": args.job_url}

    journal = jb.get_journal(args.user) or {}
    pack: dict | None = None
    if artifacts:
        art = Path(artifacts).expanduser()
        if not art.is_dir():
            print(f"FAIL: artifacts directory {art} does not exist or is not a directory.")
            print(
                "Recovery: pass the directory that holds cv.pdf, cover_letter.pdf, or fill_pack.json. "
                "Nothing was submitted."
            )
            return 1
        for name in ("cv.pdf", "cover_letter.pdf"):
            path = art / name
            if path.is_file() and str(path) not in pdfs:
                pdfs.append(str(path))
        # Without --pack-id the on-disk pack is the age source. Do not fall back to the journal.
        if not pack_id:
            pack_path = art / "fill_pack.json"
            if pack_path.is_symlink() and not pack_path.exists():
                print(f"FAIL: {pack_path} is a dangling symlink, not a regular file.")
                print("Recovery: replace fill_pack.json with a regular file containing a JSON object.")
                print("Nothing was submitted.")
                return 1
            if pack_path.exists() and not pack_path.is_file():
                if pack_path.is_dir():
                    print(f"FAIL: {pack_path} is a directory, not a regular file.")
                else:
                    print(f"FAIL: {pack_path} is not a regular file.")
                print("Recovery: replace fill_pack.json with a regular file containing a JSON object.")
                print("Nothing was submitted.")
                return 1
            if pack_path.is_file():
                try:
                    loaded = json.loads(pack_path.read_text(encoding="utf-8"))
                except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    print(f"FAIL: could not read {pack_path}: {exc}")
                    print("Recovery: replace fill_pack.json with a JSON object. Nothing was submitted.")
                    return 1
                if not isinstance(loaded, dict):
                    print(f"FAIL: {pack_path} is not a JSON object.")
                    print("Recovery: replace fill_pack.json with a JSON object. Nothing was submitted.")
                    return 1
                pack = loaded
    if pack_id:
        pack = _journal_pack(journal, pack_id)
        if pack is None:
            print(f"FAIL: pack {pack_id} was not found.")
            print("Recovery: gomjobbar packs list USER, then pass that --pack-id. Nothing was submitted.")
            return 1

    report = evaluate_gates(
        journal,
        job,
        pdf_paths=pdfs or None,
        pack=pack,
        html=html,
        http_status=http_status,
        fetch_error=fetch_error,
        referred=bool(getattr(args, "referred", False)),
        extra_deny_terms=[str(term) for term in (getattr(args, "deny_term", None) or [])],
    )
    if bool(getattr(args, "override", False)):
        report = dict(report)
        report["overridden"] = True
    if bool(getattr(args, "json", False)):
        print(json.dumps(report, indent=2))
    else:
        print(format_gate_text(report, include_pass=True))
        if report.get("status") != "FAIL":
            print("Nothing was submitted.")
    if report.get("status") == "FAIL" and bool(getattr(args, "override", False)):
        if not bool(getattr(args, "json", False)):
            print(
                "override: --override set. The failure stands and this command continues. "
                "Nothing was submitted."
            )
        return 0
    if report.get("status") == "FAIL":
        return 1
    return 0


def _print_intake_job(job: dict) -> None:
    print(f"title: {job.get('title') or ''}")
    print(f"company: {job.get('company') or ''}")
    print(f"url: {job.get('url') or job.get('source_url') or ''}")
    print(f"description: {str(job.get('description') or '').strip()[:4000]}")


def _intake_sources(args: argparse.Namespace) -> int:
    return sum(
        bool(getattr(args, name, None))
        for name in ("job_url", "html", "job")
    )


def _job_from_pasted_json(raw: str) -> dict:
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("job JSON must be an object")
    url = str(payload.get("url") or payload.get("source_url") or "").strip()
    job = dict(payload)
    job["title"] = str(job.get("title") or "").strip()
    job["description"] = str(job.get("description") or "").strip()
    job["url"] = url
    job["source_url"] = url
    if job.get("company"):
        job["company"] = str(job["company"]).strip()
    return job


def _cmd_job_intake(jb: GomJobbar, args: argparse.Namespace) -> int:
    """Structure one public posting. Optional --track records it. Does not submit."""
    if _intake_sources(args) != 1:
        print("FAIL: pass exactly one of --job-url, --html, or --job.")
        print(_INTAKE_RECOVERY)
        return 1
    user = args.user
    if jb.get_journal(user) is None:
        return _missing_journal(user)

    job: dict | None = None
    page = ""
    if getattr(args, "job_url", None):
        if not http_job_url(args.job_url):
            print("FAIL: refusing a non-http URL.")
            print(_INTAKE_RECOVERY)
            return 1
        try:
            job = load_job_from_url(args.job_url)
        except Exception as exc:
            print(f"FAIL: {exc}")
            print(_INTAKE_RECOVERY)
            return 1
    elif getattr(args, "html", None):
        path = Path(args.html).expanduser()
        try:
            page = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"FAIL: could not read {path}: {exc}")
            print(_INTAKE_RECOVERY)
            return 1
        page_url = posting_url_from_html(page)
        job = parse_job_posting(page, page_url)
    else:
        try:
            job = _job_from_pasted_json(args.job)
        except (json.JSONDecodeError, ValueError) as exc:
            print(f"FAIL: could not read --job JSON: {exc}")
            print(_INTAKE_RECOVERY)
            return 1

    assert job is not None
    page_html = page if getattr(args, "html", None) else ""
    page_url = str(job.get("url") or job.get("source_url") or "").strip()
    if page_url and not http_job_url(page_url):
        print("FAIL: refusing a non-http URL.")
        print(_INTAKE_RECOVERY)
        return 1
    if job_payload_is_thin(job):
        if getattr(args, "job", None) and not getattr(args, "html", None) and not getattr(args, "job_url", None):
            desc_len = len(str(job.get("description") or "").strip())
            print(
                "FAIL: the --job JSON has no usable job title and description "
                f"(description is {desc_len} characters; at least 40 are required)."
            )
        else:
            print(
                "FAIL: that page has no usable job title and description "
                "(the description must be at least 40 characters)."
            )
        print(_INTAKE_RECOVERY)
        return 1

    _print_intake_job(job)
    _gate_report, gate_code = _pipeline_gate(
        jb,
        user,
        job,
        override=bool(getattr(args, "override", False)),
        referred=bool(getattr(args, "referred", False)),
        html=page_html,
    )
    if gate_code:
        return gate_code
    if not getattr(args, "track", False):
        print("Nothing was submitted.")
        return 0

    if not http_job_url(page_url):
        print("FAIL: tracking needs an http:// or https:// posting URL.")
        print(_INTAKE_RECOVERY)
        return 1
    from .applications import track_job

    result = track_job(
        jb.db,
        user,
        url=page_url,
        title=str(job.get("title") or ""),
        description=str(job.get("description") or ""),
        company=str(job.get("company") or ""),
    )
    if not result.get("ok"):
        print(f"FAIL: {result.get('error') or 'Could not track that job.'}")
        print(_INTAKE_RECOVERY)
        return 1
    print("Tracked locally. Nothing was submitted.")
    return 0


def _cmd_job(jb: GomJobbar, args: argparse.Namespace) -> int:
    """Load current-job JSON from a mailbox lead or URL. Never dead-end on thin fetch."""
    if args.job_cmd == "intake":
        return _cmd_job_intake(jb, args)
    if args.job_cmd != "load":
        print("job commands: load | intake")
        return 1
    from_lead = getattr(args, "from_lead", None)
    job_url = getattr(args, "job_url", None)
    if from_lead is None and not job_url:
        print("Error: --from-lead N or --job-url is required")
        return 1
    if from_lead is not None:
        journal = jb.get_journal(args.user) or {}
        leads = list_job_leads(journal)
        if not leads:
            print(f"FAIL Job load — no mailbox leads for {args.user}.")
            print("Next: Land email in Capture (Poll) and Apply, or pass --job-url.")
            return 1
        if from_lead < 0 or from_lead >= len(leads):
            print(f"FAIL Job load — lead index {from_lead} out of range (0..{len(leads) - 1}).")
            print("Next: gomjobbar leads list USER")
            return 1
        result = resolve_job_from_lead(
            leads[from_lead],
            fetch=not bool(getattr(args, "no_fetch", False)),
            journal=journal,
        )
        job = result["job"]
        if result["fetch_failed"] or result["thin"]:
            reason = result["error"] or "thin payload (little title/description)"
            print(f"FAIL Job URL — {reason}")
            print("Next: retry, paste JSON via score/tailor --job, or pick another lead. Using stored lead fields.")
        print(json.dumps(job, indent=2, default=str))
        return 0
    assert job_url
    try:
        saved = saved_job_for_url(jb.get_journal(args.user), job_url)
        if saved:
            print(f"[saved posting] Using stored description: {saved.get('title', 'Unknown title')}")
            print(json.dumps(saved, indent=2, default=str))
            return 0
        job = load_job_from_url(job_url)
        print(f"[job-url-helper] Loaded posting: {job.get('title', 'Unknown title')}")
        print(json.dumps(job, indent=2, default=str))
        return 0
    except Exception as exc:
        print(f"FAIL Job URL — {exc}")
        print("Next: retry or paste job JSON via --job on score/tailor.")
        return 1


def _cmd_fills(jb: GomJobbar, args: argparse.Namespace) -> int:
    from .field_fills import list_fills

    rows = list_fills(jb.get_journal(args.user))
    public = [
        {
            "id": row.get("id"),
            "fingerprint": row.get("fingerprint"),
            "label": row.get("label"),
            "value": row.get("value"),
            "updated_at": row.get("updated_at"),
            "context": row.get("context") or {},
        }
        for row in rows
    ]
    print(json.dumps(public, indent=2))
    return 0


def _cmd_capture(jb: GomJobbar, args: argparse.Namespace) -> int:
    """CLI parity for Capture/Home: land · list · process · apply · serve (Decision 0019/0021)."""
    op = args.capture_cmd
    if op == "serve":
        from .config import CONFIG
        from .land_api import LandContext, serve_land

        user = args.user or str(CONFIG.get("land_user") or "").strip() or "default"
        host = getattr(args, "host", None) or str(CONFIG.get("land_host") or "127.0.0.1")
        port = int(getattr(args, "port", None) or CONFIG.get("land_port") or 8765)
        token = str(CONFIG.get("land_token") or "")
        if not token.strip():
            print("FAIL auth — unpaired. No GOMJOBBAR_LAND_TOKEN.")
            print("Next: set GOMJOBBAR_LAND_TOKEN in .env, then re-run capture serve.")
            return 1
        ctx = LandContext(db=jb.db, user_key=user, token=token)
        serve_land(ctx, host, port)
        return 0
    if op == "land":
        source = getattr(args, "file", None)
        fixture = getattr(args, "email_fixture", None)
        if not source and not fixture:
            print("FAIL — capture land needs --file or --email-fixture.")
            print("Next: gomjobbar capture land USER --file ./note.pdf --source mobile-fixture")
            return 1
        src_flag = str(getattr(args, "source", "") or "").strip()
        from .capture import normalize_source

        if fixture:
            prov_source = normalize_source(src_flag, default="email_fixture") if src_flag else "email-fixture"
            result = jb.capture_land(
                args.user,
                kind="email",
                title=getattr(args, "subject", "") or "fixture email",
                catch={
                    "subject": getattr(args, "subject", "") or "fixture email",
                    "body": fixture,
                    "message_id": f"<fixture-{args.user}>",
                    "from": "fixture@example.com",
                },
                provenance={"source": prov_source},
                dedupe_key=str(getattr(args, "dedupe_key", "") or "") or None,
            )
        else:
            if not source:
                print("FAIL — capture land needs --file or --email-fixture.")
                print("Next: gomjobbar capture land USER --file ./note.pdf")
                return 1
            prov_source = normalize_source(src_flag, default="cli") if src_flag else "cli"
            provenance = {"source": prov_source}
            device = str(getattr(args, "device", "") or "")
            if device:
                provenance["device"] = device
            result = jb.capture_land(
                args.user,
                kind=getattr(args, "kind", None),
                title=getattr(args, "title", "") or "",
                source_path=source,
                filename=Path(source).name,
                provenance=provenance,
                dedupe_key=str(getattr(args, "dedupe_key", "") or "") or None,
            )
        if not result.get("ok"):
            err = str(result.get("error") or FAIL_LAND_FALLBACK)
            print(err)
            print(f"Next: {result.get('next') or 'retry land.'}")
            return 1
        item = result.get("item") or {}
        tag = "REVIEW" if result.get("duplicate") else "PASS"
        print(f"{tag}  {item.get('id')}  {item.get('kind')}  {item.get('status')}")
        if result.get("duplicate"):
            print(str(result.get("caption") or "same dedupe_key — existing id, not a second insert."))
        elif result.get("caption") or src_flag:
            print(str(result.get("caption") or LAND_PASS_CAPTION))
        return 0
    if op == "list":
        result = jb.capture_list(args.user)
        items = result.get("items") or []
        if not items:
            print(f"Inbox empty for {args.user}. Land a file or Poll email.")
            return 0
        counts = result.get("counts") or {}
        print(f"Inbox for {args.user}: {counts.get('total', len(items))} items")
        for item in items:
            print(f"  {format_item_line(item)}")
        return 0
    if op == "process":
        result = jb.capture_process(args.user, args.id)
        item = result.get("item") or {}
        if not result.get("ok"):
            err = str(result.get("error") or FAIL_COMPUTE_COPY)
            print(f"FAIL  {err}")
            print(f"Next: {result.get('next') or 'Setup Retest / retry Process.'}")
            status = item.get("status") or "landed"
            print(f"  status={status} (not stored)")
            return 1
        tier = item.get("compute_tier") or result.get("compute_tier") or ""
        print(f"PASS  {item.get('status')}  compute={tier}  {item.get('id')}")
        if result.get("offline_stub"):
            print("REVIEW — offline / compute-limited extract — not full LM quality.")
        return 0
    if op == "apply":
        ids = [part.strip() for part in str(args.ids or "").split(",") if part.strip()]
        result = jb.capture_apply(args.user, ids, confirm=bool(getattr(args, "confirm", False)))
        if not result.get("ok"):
            print(f"FAIL  {result.get('error')}")
            print(f"Next: {result.get('next') or 'review preview and pass --confirm.'}")
            return 1
        n_exp = result.get("new_experiences_added", 0)
        n_leads = result.get("new_job_leads_added", 0)
        print(f"PASS  experiences+={n_exp}  job_leads+={n_leads}")
        if n_leads:
            print(f"  {result.get('job_leads_total', n_leads)} mailbox leads ready on Jobs.")
        return 0
    print("capture commands: land | list | process | apply | serve")
    return 1


def _cmd_packs(jb: GomJobbar, args: argparse.Namespace) -> int:
    """CLI parity for Handoff fill packs: assemble · list · show · write (Decision 0020)."""
    op = args.packs_cmd
    if op == "assemble":
        job, err = _resolve_job_from_args(args, jb)
        if err is not None:
            print("Next: load a mailbox lead (`gomjobbar job load USER --from-lead N`) or pass --job JSON.")
            return err
        assert job is not None
        result = jb.packs_assemble(
            args.user,
            job,
            platform=getattr(args, "platform", None),
            module_ids=getattr(args, "modules", None),
        )
        print(json.dumps(result, indent=2, default=str))
        if not result.get("ok"):
            print(str(result.get("error") or "FAIL assemble"))
            print(f"Next: {result.get('next') or 'retry assemble.'}")
            return 1
        pack = result.get("pack") or {}
        print(format_pack_line(pack))
        for slot in pack.get("slots") or []:
            print(format_slot_line(slot))
            if str(slot.get("map_status") or "") == "near_pending":
                print("  → near candidates — Pick / packs are not auto-filled")
        print(HITL_NEVER_SUBMIT)
        return 0
    if op == "list":
        result = jb.packs_list(args.user, job_id=getattr(args, "job_id", None))
        packs = result.get("packs") or []
        if not packs:
            print(f"No packs yet for {args.user}. Assemble from store for a job.")
            return 0
        print(f"Packs for {args.user}: {len(packs)}")
        for pack in packs:
            print(f"  {format_pack_line(pack)}")
        return 0
    if op == "show":
        result = jb.packs_show(
            args.user,
            getattr(args, "pack_id", None),
            job_id=getattr(args, "job_id", None),
        )
        print(json.dumps(result, indent=2, default=str))
        if not result.get("ok"):
            print(str(result.get("error") or "No pack"))
            print(f"Next: {result.get('next') or 'assemble first.'}")
            return 1
        pack = result.get("pack") or {}
        print(format_pack_line(pack))
        for slot in pack.get("slots") or []:
            print(format_slot_line(slot))
        print(HITL_NEVER_SUBMIT)
        return 0
    if op == "write":
        job = None
        if getattr(args, "job", None) or getattr(args, "job_url", None):
            job, err = _resolve_job_from_args(args, jb)
            if err is not None:
                return err
        pack = _journal_pack(jb.get_journal(args.user), getattr(args, "pack_id", None))
        if pack is not None:
            _gate_report, gate_code = _pipeline_gate(
                jb,
                args.user,
                job,
                override=bool(getattr(args, "override", False)),
                referred=bool(getattr(args, "referred", False)),
                pack=pack,
            )
            if gate_code:
                return gate_code
        result = jb.packs_write(
            args.user,
            args.output,
            pack_id=getattr(args, "pack_id", None),
            job=job,
            continue_warn=bool(getattr(args, "continue_warn", False)),
        )
        print(json.dumps(result, indent=2, default=str))
        if not result.get("ok"):
            err = str(result.get("error") or FAIL_OPEN_REQUIRED_COPY)
            print(err)
            print(f"Next: {result.get('next') or 'Pick / Create / --continue-warn. Nothing was submitted.'}")
            return 1
        written = result.get("written") or {}
        print("Wrote:")
        for name in (
            "tracker_addition.tsv",
            "report_seed.md",
            "tailored_resume.md",
            "fill_pack.json",
            "fill_pack.md",
        ):
            path = written.get(name)
            if path:
                print(f"  {name}  {path}")
        print(HITL_NEVER_SUBMIT)
        print("Sacred career-ops files were not modified.")
        return 0
    print("packs commands: assemble | list | show | write")
    return 1


FAIL_LAND_FALLBACK = FAIL_HOME_COPY.format(path="<path>")


if __name__ == "__main__":
    raise SystemExit(main_cli(sys.argv[1:]))
