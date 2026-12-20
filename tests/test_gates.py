"""Deterministic eligibility gates. Synthetic fixtures only. Nothing is submitted.

How this fails:
- a state-restricted remote posting is treated as US-wide, or a US-wide remote
  posting is rejected for a configured US home state
- a past "accepted at least until" date or a pack older than the fail threshold
  exits 0, or a future date is rejected
- a rendered PDF that contains a deny-listed term exits 0, or a clean PDF fails
- a guarded title with none of the required skills, or a third application to
  the same company inside the window, exits 0
- ``gate`` / ``job intake --track`` / ``tailor`` / ``prepare`` / ``packs write`` /
  ``pdf`` exit 0 on a hard failure, or ``--override`` still exits 1
- ``--artifacts`` of a missing directory, or a stale ``fill_pack.json`` beside a
  newer journal pack, exits 0
- a missing PDF next to a clean PDF exits 0
- a warn title guard's detail is replaced when a later rule passes
- a malformed company cap becomes 0 and a third application exits 0

Recovery: fix the parser or the command, then run the test again. Pass
``--override`` only when a person means to continue. Nothing is submitted.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.gates import (
    DEFAULT_COMPANY_CAP,
    DEFAULT_COMPANY_WINDOW_DAYS,
    DEFAULT_PACK_FAIL_DAYS,
    DEFAULT_PACK_WARN_DAYS,
    DEFAULT_POSTING_FAIL_DAYS,
    DEFAULT_POSTING_WARN_DAYS,
    _check_pdf_deny,
    evaluate_gates,
    format_gate_text,
    load_eligibility,
    parse_location_text,
)

USER = "fixture-user"
TODAY = date(2026, 6, 15)
HOME = {"home_state": "WA", "home_country": "US", "remote_ok": True}


def _job(**extra: Any) -> dict[str, Any]:
    payload = {
        "title": "Platform Engineer",
        "company": "Example Org",
        "url": "https://jobs.example.test/role",
        "description": (
            "Example Org is hiring a platform engineer to run the internal platform. "
            "You will own upgrade policy and write the deploy runbooks for the on-call week."
        ),
    }
    payload.update(extra)
    return payload


def _status(report: dict, check_id: str) -> str:
    for check in report["checks"]:
        if check["id"] == check_id:
            return str(check["status"])
    raise AssertionError(f"missing check {check_id}")


def _detail(report: dict, check_id: str) -> str:
    for check in report["checks"]:
        if check["id"] == check_id:
            return str(check["detail"])
    raise AssertionError(f"missing check {check_id}")


def _cli(capsys: pytest.CaptureFixture[str], argv: list[str]) -> tuple[int, str]:
    code = main_cli(argv)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def _seed(capsys: pytest.CaptureFixture[str], journal: dict) -> None:
    code, out = _cli(capsys, ["journal", USER, "--set", json.dumps(journal)])
    assert code == 0, out


@pytest.mark.parametrize(
    ("text", "mode", "states"),
    [
        ("US, CA, Remote", "remote-state", ["CA"]),
        ("Remote: TX, DC, NY, TN, CO", "remote-state", ["TX", "DC", "NY", "TN", "CO"]),
        ("TX, DC, NY, TN, CO Remote", "remote-state", ["TX", "DC", "NY", "TN", "CO"]),
        ("US, Remote", "remote-us", []),
        ("Remote - US", "remote-us", []),
        ("Remote (Anywhere in US)", "remote-us", []),
        ("Austin, TX", "onsite", ["TX"]),
        ("Hybrid - Seattle, WA", "hybrid", ["WA"]),
        ("remote, or onsite", "remote-unspecified", []),
        ("Washington, DC", "onsite", ["DC"]),
    ],
)
def test_location_phrases_keep_nationwide_remote_distinct_from_state_lists(
    text: str, mode: str, states: list[str]
) -> None:
    parsed = parse_location_text(text)
    assert parsed["mode"] == mode
    assert parsed["states"] == states


def test_state_restricted_remote_fails_and_us_wide_remote_passes() -> None:
    journal = {"eligibility": HOME}
    restricted = evaluate_gates(
        journal,
        _job(location="US, CA, Remote", description=_job()["description"] + " Location: US, CA, Remote."),
        today=TODAY,
    )
    assert restricted["status"] == "FAIL"
    assert _status(restricted, "location") == "fail"
    assert "CA" in _detail(restricted, "location")
    assert "US, CA, Remote" in _detail(restricted, "location")
    assert restricted["submitted"] is False

    nationwide = evaluate_gates(journal, _job(location="Remote - US"), today=TODAY)
    assert _status(nationwide, "location") == "pass"
    assert nationwide["status"] == "PASS"

    anywhere = evaluate_gates(
        journal,
        _job(description=_job()["description"] + " Work site: Remote (Anywhere in US)."),
        today=TODAY,
    )
    assert _status(anywhere, "location") == "pass"

    listed = evaluate_gates(
        journal,
        _job(description=_job()["description"] + " Remote: TX, DC, NY, TN, CO."),
        today=TODAY,
    )
    assert _status(listed, "location") == "fail"
    assert "WA" in _detail(listed, "location")

    home_in_list = evaluate_gates(
        {"eligibility": {"home_state": "CO", "home_country": "US"}},
        _job(location="TX, DC, NY, TN, CO Remote"),
        today=TODAY,
    )
    assert _status(home_in_list, "location") == "pass"

    onsite = evaluate_gates(journal, _job(location="Austin, TX"), today=TODAY)
    assert _status(onsite, "location") == "fail"
    assert "onsite" in _detail(onsite, "location").lower()

    hybrid_home = evaluate_gates(journal, _job(location="Hybrid - Seattle, WA"), today=TODAY)
    assert _status(hybrid_home, "location") == "pass"

    unconfigured = evaluate_gates({}, _job(location="US, CA, Remote"), today=TODAY)
    assert _status(unconfigured, "location") == "warn"
    assert unconfigured["status"] == "WARN"


def test_past_deadline_fails_and_future_deadline_passes() -> None:
    past = evaluate_gates(
        {"eligibility": HOME},
        _job(description=_job()["description"] + " Applications accepted at least until March 1, 2020."),
        today=TODAY,
    )
    assert _status(past, "deadline") == "fail"
    assert "2020-03-01" in _detail(past, "deadline")
    assert past["status"] == "FAIL"

    future = evaluate_gates(
        {"eligibility": HOME},
        _job(description=_job()["description"] + " Closing date: December 1, 2026."),
        today=TODAY,
    )
    assert _status(future, "deadline") == "pass"

    apply_by = evaluate_gates(
        {"eligibility": HOME},
        _job(description=_job()["description"] + " Apply by 01/02/2026."),
        today=TODAY,
    )
    assert _status(apply_by, "deadline") == "fail"


def test_stale_posting_and_pack_fail_and_a_fresh_pack_passes() -> None:
    stale_post = evaluate_gates(
        {"eligibility": HOME},
        _job(posted_at="2026-01-01"),
        today=TODAY,
    )
    assert _status(stale_post, "posting_age") == "fail"

    fresh_post = evaluate_gates(
        {"eligibility": HOME},
        _job(posted_at="2026-06-10"),
        today=TODAY,
    )
    assert _status(fresh_post, "posting_age") == "pass"

    warned_post = evaluate_gates(
        {"eligibility": HOME},
        _job(posted_at=(TODAY - timedelta(days=30)).isoformat()),
        today=TODAY,
    )
    assert _status(warned_post, "posting_age") == "warn"
    assert warned_post["status"] == "WARN"

    old_pack = {
        "id": "pack_old",
        "created_at": (TODAY - timedelta(days=15)).isoformat(),
    }
    stale = evaluate_gates({"eligibility": HOME}, pack=old_pack, today=TODAY)
    assert _status(stale, "pack_age") == "fail"
    assert "15 days" in _detail(stale, "pack_age")

    young = evaluate_gates(
        {"eligibility": HOME},
        pack={"id": "pack_new", "provenance": {"assembled_at": (TODAY - timedelta(days=2)).isoformat()}},
        today=TODAY,
    )
    assert _status(young, "pack_age") == "pass"

    warned = evaluate_gates(
        {"eligibility": {**HOME, "pack_warn_days": 7, "pack_fail_days": 20}},
        pack={"id": "pack_mid", "created_at": (TODAY - timedelta(days=10)).isoformat()},
        today=TODAY,
    )
    assert _status(warned, "pack_age") == "warn"
    assert warned["status"] == "WARN"


def test_closed_page_and_http_404_fail_cleanly() -> None:
    closed = evaluate_gates(
        {"eligibility": HOME},
        _job(description=_job()["description"] + " This position has been filled."),
        today=TODAY,
    )
    assert _status(closed, "posting_open") == "fail"
    assert "filled" in _detail(closed, "posting_open")

    missing = evaluate_gates(
        {"eligibility": HOME},
        {"title": "", "description": "", "url": "https://jobs.example.test/gone"},
        http_status=404,
        today=TODAY,
    )
    assert missing["status"] == "FAIL"
    assert _status(missing, "posting_open") == "fail"
    assert "404" in _detail(missing, "posting_open")
    assert "Traceback" not in _detail(missing, "posting_open")


def test_rendered_pdf_deny_list_catches_the_term_and_a_clean_file_passes(tmp_path: Path) -> None:
    from gomjobbar.pdf_render import render_markdown

    dirty = tmp_path / "cv.pdf"
    clean = tmp_path / "clean.pdf"
    made = render_markdown(
        "# Ada Lovelace\n\n## Skills\nCOBOL batch jobs and a little Python.\n",
        dirty,
    )
    assert made["status"] == "PASS", made
    other = render_markdown(
        "# Ada Lovelace\n\n## Skills\nPython services on Linux. Google Cloud hosts the reaction service.\n",
        clean,
    )
    assert other["status"] == "PASS", other

    caught = evaluate_gates({}, pdf_paths=[dirty], extra_deny_terms=["cobol"])
    assert caught["status"] == "FAIL"
    assert _status(caught, "pdf_deny") == "fail"
    match = next(check for check in caught["checks"] if check["id"] == "pdf_deny")["matches"][0]
    assert match["term"] == "cobol"
    assert match["page"] == 1
    assert "COBOL" in match["matched"]
    assert "cv.pdf" == match["file"]
    assert "COBOL" in match["context"]

    safe = evaluate_gates({}, pdf_paths=[clean], extra_deny_terms=["cobol", "Go", "react"])
    assert _status(safe, "pdf_deny") == "pass"

    unread = evaluate_gates({}, pdf_paths=[tmp_path / "missing.pdf"], extra_deny_terms=["cobol"])
    assert _status(unread, "pdf_deny") == "fail"


def test_title_guard_and_company_cap() -> None:
    guards = {
        "title_guards": [
            {"pattern": "Software Engineer", "require_any": ["Python", "Go"], "severity": "block"},
        ]
    }
    java = _job(
        title="Software Engineer",
        description=(
            "Example Org wants a Software Engineer who will write Java services for the "
            "billing path and support the on-call rotation for a full quarter."
        ),
    )
    blocked = evaluate_gates({"eligibility": guards}, java, today=TODAY)
    assert _status(blocked, "title_track") == "fail"
    assert "Python" in _detail(blocked, "title_track")

    python_role = _job(
        title="Senior Software Engineer",
        description=java["description"] + " Python is required.",
    )
    allowed = evaluate_gates({"eligibility": guards}, python_role, today=TODAY)
    assert _status(allowed, "title_track") == "pass"

    warned = evaluate_gates(
        {"eligibility": {"title_guards": [{**guards["title_guards"][0], "severity": "warn"}]}},
        java,
        today=TODAY,
    )
    assert _status(warned, "title_track") == "warn"

    referred = evaluate_gates({"eligibility": guards}, java, today=TODAY, referred=True)
    assert _status(referred, "title_track") == "pass"

    recent = (TODAY - timedelta(days=3)).isoformat()
    apps = [
        {
            "url": f"https://jobs.example.test/{index}",
            "company": "Example Org, Inc.",
            "stage": "submitted",
            "created_at": recent,
        }
        for index in (1, 2)
    ]
    capped = evaluate_gates({"applications": apps}, _job(), today=TODAY)
    assert _status(capped, "company_cap") == "fail"
    assert "cap 2" in _detail(capped, "company_cap")

    invited = evaluate_gates({"applications": apps}, _job(referred=True), today=TODAY)
    assert _status(invited, "company_cap") == "pass"

    stale_apps = [{**apps[0], "created_at": (TODAY - timedelta(days=40)).isoformat(), "url": "https://jobs.example.test/old"}]
    stale_apps.append({**apps[1], "created_at": (TODAY - timedelta(days=50)).isoformat()})
    aged_out = evaluate_gates({"applications": stale_apps}, _job(), today=TODAY)
    assert _status(aged_out, "company_cap") == "pass"

    dismissed = [{**row, "stage": "dismissed"} for row in apps]
    cleared = evaluate_gates({"applications": dismissed}, _job(), today=TODAY)
    assert _status(cleared, "company_cap") == "pass"


def test_jsonld_location_and_deadline_reach_the_gate() -> None:
    from gomjobbar.intake import parse_job_posting

    html = """
    <script type="application/ld+json">
    {"@type":"JobPosting","title":"Platform Engineer",
     "description":"You will own the platform and write the runbooks for the on-call week across the estate.",
     "hiringOrganization":{"name":"Example Org"},
     "jobLocationType":"TELECOMMUTE",
     "applicantLocationRequirements":{"@type":"State","name":"California"},
     "validThrough":"2020-03-01","datePosted":"2020-01-01",
     "url":"https://jobs.example.test/jsonld"}
    </script>
    """
    job = parse_job_posting(html, "https://jobs.example.test/jsonld")
    report = evaluate_gates({"eligibility": HOME}, job, today=TODAY)
    assert _status(report, "location") == "fail"
    assert "CA" in _detail(report, "location")
    assert _status(report, "deadline") == "fail"
    assert "2020-03-01" in _detail(report, "deadline")


def test_cli_gate_exit_codes_override_and_intake_does_not_track(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(capsys, {"experiences": [{"title": "Engineer", "company": "Example Org"}], "eligibility": HOME})
    job = _job(location="US, CA, Remote")
    code, out = _cli(capsys, ["gate", USER, "--job", json.dumps(job), "--json"])
    assert code == 1
    payload = json.loads(out)
    assert payload["status"] == "FAIL"
    assert payload["submitted"] is False
    assert payload["hard_fail"] is True

    code, out = _cli(capsys, ["gate", USER, "--job", json.dumps(job), "--json", "--override"])
    assert code == 0, out
    payload = json.loads(out)
    assert payload["status"] == "FAIL"
    assert payload["overridden"] is True

    code, out = _cli(capsys, ["job", "intake", USER, "--job", json.dumps(job), "--track"])
    assert code == 1
    assert "location: FAIL" in out
    assert "Nothing was submitted." in out
    listed, listing = _cli(capsys, ["journal", USER, "--get"])
    assert listed == 0
    assert not json.loads(listing).get("applications")

    wide = _job(location="US, Remote")
    code, out = _cli(capsys, ["job", "intake", USER, "--job", json.dumps(wide), "--track"])
    assert code == 0, out
    stored = json.loads(_cli(capsys, ["journal", USER, "--get"])[1])
    assert stored["applications"][0]["company"] == "Example Org"
    assert stored["applications"][0]["stage"] == "tracked"


def test_cli_tailor_stops_before_drafts_and_rank_marks_ineligible(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.setitem(CONFIG, "grok_api_key", None)
    journal = {
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Example Org",
                "description": "Shipped the internal platform.",
            }
        ],
        "eligibility": HOME,
        "job_leads": [
            {
                "id": "lead-ca",
                "title": "Platform Engineer",
                "company": "Example Org",
                "location": "US, CA, Remote",
                "url": "https://jobs.example.test/ca",
                "description": _job()["description"],
                "source": "mailbox",
            }
        ],
    }
    _seed(capsys, journal)
    out_dir = tmp_path / "drafts"
    code, out = _cli(
        capsys,
        ["tailor", USER, "--job", json.dumps(_job(location="US, CA, Remote")), "--output", str(out_dir), "--skip-preflight"],
    )
    assert code == 1
    assert "location: FAIL" in out
    assert "Fit:" not in out
    assert not out_dir.exists()

    code, out = _cli(capsys, ["rank", USER, "--source", "mailbox"])
    assert code == 0, out
    assert "ineligible" in out
    payload = json.loads(out[out.find("{") :])
    assert payload["rows"][0]["eligibility"] == "fail"
    assert payload["submitted"] is False


def test_cli_pdf_deny_list_and_pack_age_and_live_404(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from gomjobbar.pdf_render import render_markdown

    _seed(capsys, {"eligibility": {**HOME, "deny_terms": ["cobol"]}})
    pdf = tmp_path / "cv.pdf"
    made = render_markdown("# Ada Lovelace\n\nUsed COBOL in a batch window.\n", pdf)
    assert made["status"] == "PASS", made
    code, out = _cli(capsys, ["gate", USER, "--pdf", str(pdf)])
    assert code == 1
    assert "pdf_deny: FAIL" in out
    assert "cobol" in out.lower()
    assert "Nothing was submitted." in out

    clean = tmp_path / "clean.pdf"
    made = render_markdown("# Ada Lovelace\n\nPython services on Linux.\n", clean)
    assert made["status"] == "PASS", made
    code, out = _cli(capsys, ["gate", USER, "--pdf", str(clean), "--json"])
    assert code == 0, out
    assert json.loads(out)["status"] == "PASS"

    from datetime import datetime, timezone

    real_today = datetime.now(timezone.utc).date()
    aged = (real_today - timedelta(days=15)).isoformat()
    _seed(
        capsys,
        {
            "eligibility": HOME,
            "fill_packs": [{"id": "pack_old", "created_at": aged, "slots": []}],
        },
    )
    dest = tmp_path / "out"
    code, out = _cli(capsys, ["packs", "write", USER, "--output", str(dest), "--pack-id", "pack_old"])
    assert code == 1
    assert "pack_age: FAIL" in out
    assert not (dest / "fill_pack.json").exists()

    class Gone:
        status_code = 404
        text = "not found"

    import requests

    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: Gone())
    code, out = _cli(capsys, ["gate", USER, "--job-url", "https://jobs.example.test/missing", "--json"])
    assert code == 1
    payload = json.loads(out)
    assert payload["status"] == "FAIL"
    assert any(check["id"] == "posting_open" and check["status"] == "fail" for check in payload["checks"])
    assert "Traceback" not in out


def _utc_today() -> date:
    """Same clock ``gate`` uses when the caller does not inject ``today``."""
    return datetime.now(timezone.utc).date()


def _freeze_gates_clock(monkeypatch: pytest.MonkeyPatch, day: date = TODAY) -> None:
    """Pin ``gate`` to ``day``. CLI tests must not read the wall clock."""
    frozen = datetime(day.year, day.month, day.day, 12, 0, tzinfo=timezone.utc)

    class _FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):  # type: ignore[override]
            return frozen

    monkeypatch.setattr("gomjobbar.gates.datetime", _FrozenDateTime)


def _pack(day: date, pack_id: str) -> dict[str, Any]:
    return {"id": pack_id, "created_at": day.isoformat(), "slots": []}


def _application(url: str, company: str) -> dict[str, Any]:
    return {
        "url": url,
        "company": company,
        "stage": "submitted",
        "created_at": (TODAY - timedelta(days=3)).isoformat(),
    }


def test_cli_deadline_and_posting_age_block_and_clear_inputs_pass(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(capsys, {"eligibility": HOME})
    today = _utc_today()
    closed = _job(location="US, Remote", deadline="2020-03-01")
    code, out = _cli(capsys, ["gate", USER, "--job", json.dumps(closed)])
    assert code == 1
    assert "deadline: FAIL" in out
    assert "2020-03-01" in out
    assert "Nothing was submitted." in out

    open_role = _job(
        location="US, Remote",
        deadline=(today + timedelta(days=40)).isoformat(),
        posted_at=(today - timedelta(days=2)).isoformat(),
    )
    code, out = _cli(capsys, ["gate", USER, "--job", json.dumps(open_role)])
    assert code == 0, out
    assert "deadline: PASS" in out
    assert "posting_age: PASS" in out

    stale = _job(
        location="US, Remote",
        deadline=(today + timedelta(days=40)).isoformat(),
        posted_at=(today - timedelta(days=60)).isoformat(),
    )
    code, out = _cli(capsys, ["gate", USER, "--job", json.dumps(stale)])
    assert code == 1
    assert "posting_age: FAIL" in out
    assert "Nothing was submitted." in out


def test_cli_title_guard_blocks_gate_and_referred_skips_it(
    capsys: pytest.CaptureFixture[str],
) -> None:
    guards = {
        "title_guards": [
            {"pattern": "Software Engineer", "require_any": ["Python", "Go"], "severity": "block"},
        ]
    }
    _seed(capsys, {"eligibility": guards})
    java = _job(
        title="Software Engineer",
        location="Remote",
        description=(
            "Example Org wants a Software Engineer who will write Java services for the "
            "billing path and support the on-call rotation for a full quarter."
        ),
    )
    code, out = _cli(capsys, ["gate", USER, "--job", json.dumps(java)])
    assert code == 1
    assert "title_track: FAIL" in out
    assert "Python" in out
    assert "Nothing was submitted." in out

    python_role = _job(
        title="Senior Software Engineer",
        location="Remote",
        description=java["description"] + " Python is required.",
    )
    code, out = _cli(capsys, ["gate", USER, "--job", json.dumps(python_role)])
    assert code == 0, out
    assert "title_track: PASS" in out

    code, out = _cli(capsys, ["gate", USER, "--job", json.dumps(java), "--referred"])
    assert code == 0, out
    assert "title_track: PASS" in out
    assert "Title guard was not applied" in out


def test_cli_company_cap_blocks_intake_track_and_a_clear_company_is_tracked(
    capsys: pytest.CaptureFixture[str],
) -> None:
    today = _utc_today()
    recent = (today - timedelta(days=3)).isoformat()
    prior = [
        {
            "url": f"https://jobs.example.test/prior-{index}",
            "company": "Example Org",
            "title": "Platform Engineer",
            "stage": "submitted",
            "created_at": recent,
        }
        for index in (1, 2)
    ]
    _seed(capsys, {"eligibility": HOME, "applications": prior})
    third = _job(location="US, Remote", url="https://jobs.example.test/third")
    code, out = _cli(capsys, ["job", "intake", USER, "--job", json.dumps(third), "--track"])
    assert code == 1
    assert "company_cap: FAIL" in out
    assert "cap 2" in out
    assert "Nothing was submitted." in out
    stored = json.loads(_cli(capsys, ["journal", USER, "--get"])[1])
    assert len(stored["applications"]) == 2
    assert "https://jobs.example.test/third" not in json.dumps(stored)

    code, out = _cli(
        capsys,
        ["job", "intake", USER, "--job", json.dumps(third), "--track", "--referred"],
    )
    assert code == 0, out
    stored = json.loads(_cli(capsys, ["journal", USER, "--get"])[1])
    assert any(row.get("url") == "https://jobs.example.test/third" for row in stored["applications"])

    other = _job(
        company="Other Example",
        location="US, Remote",
        url="https://jobs.example.test/other",
    )
    _seed(capsys, {"eligibility": HOME, "applications": prior[:1]})
    code, out = _cli(capsys, ["job", "intake", USER, "--job", json.dumps(other), "--track"])
    assert code == 0, out
    stored = json.loads(_cli(capsys, ["journal", USER, "--get"])[1])
    assert any(row.get("company") == "Other Example" for row in stored["applications"])


def test_cli_prepare_stops_before_drafts_on_location(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.setitem(CONFIG, "grok_api_key", None)
    _seed(capsys, {"eligibility": HOME})
    out_dir = tmp_path / "prepared"
    code, out = _cli(
        capsys,
        [
            "prepare",
            USER,
            "--job",
            json.dumps(_job(location="US, CA, Remote")),
            "--artifacts-dir",
            str(out_dir),
        ],
    )
    assert code == 1
    assert "location: FAIL" in out
    assert "Fit:" not in out
    assert "Nothing was submitted." in out
    assert not any(out_dir.rglob("tailored_resume.md"))


def test_cli_pdf_command_deny_list_blocks_and_a_clean_render_passes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    _seed(capsys, {"eligibility": {**HOME, "deny_terms": ["cobol"]}})
    job = {
        "title": "Staff Platform Engineer",
        "company": "Example Org",
        "description": "Required: Kubernetes, Python, and Linux in production.",
    }
    dirty = tmp_path / "dirty"
    dirty.mkdir()
    (dirty / "tailored_resume.md").write_text(
        "# Ada Lovelace\n"
        "ada@example.com\n"
        "\n"
        "## Summary\n"
        "Platform engineer.\n"
        "\n"
        "## Experience\n"
        "### Senior Platform Engineer · Example Org (2022 – present)\n"
        "- Ran Kubernetes and Python services on Linux for the platform.\n"
        "- Used COBOL in a batch window.\n",
        encoding="utf-8",
    )
    (dirty / "cover_letter.md").write_text(
        "Ada Lovelace\nada@example.com\n\nI write Python on Linux.\n",
        encoding="utf-8",
    )
    code, out = _cli(
        capsys,
        [
            "pdf",
            USER,
            "--artifacts",
            str(dirty),
            "--job",
            json.dumps(job),
            "--cv-pages",
            "2",
            "--letter-pages",
            "1",
        ],
    )
    assert code == 1
    assert "pdf_deny: FAIL" in out
    assert "cobol" in out.lower()
    assert "Nothing was submitted." in out

    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "tailored_resume.md").write_text(
        "# Ada Lovelace\n"
        "ada@example.com\n"
        "\n"
        "## Summary\n"
        "Platform engineer.\n"
        "\n"
        "## Experience\n"
        "### Senior Platform Engineer · Example Org (2022 – present)\n"
        "- Ran Kubernetes and Python services on Linux for the platform.\n",
        encoding="utf-8",
    )
    (clean / "cover_letter.md").write_text(
        "Ada Lovelace\nada@example.com\n\nI write Python on Linux.\n",
        encoding="utf-8",
    )
    code, out = _cli(
        capsys,
        [
            "pdf",
            USER,
            "--artifacts",
            str(clean),
            "--job",
            json.dumps(job),
            "--cv-pages",
            "2",
            "--letter-pages",
            "1",
        ],
    )
    assert code == 0, out
    assert "pdf_deny: FAIL" not in out
    assert (clean / "cv.pdf").is_file()


def test_artifacts_fill_pack_ages_without_using_a_newer_journal_pack(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _freeze_gates_clock(monkeypatch)
    _seed(capsys, {"eligibility": HOME, "fill_packs": [_pack(TODAY, "pack_fresh")]})
    art = tmp_path / "artifacts"
    art.mkdir()
    stale = _pack(TODAY - timedelta(days=20), "pack_stale")
    (art / "fill_pack.json").write_text(json.dumps(stale), encoding="utf-8")
    code, out = _cli(capsys, ["gate", USER, "--artifacts", str(art), "--json"])
    assert code == 1
    payload = json.loads(out)
    assert payload["status"] == "FAIL"
    assert _status(payload, "pack_age") == "fail"
    assert _detail(payload, "pack_age")
    age = next(check for check in payload["checks"] if check["id"] == "pack_age")
    assert age["parsed"]["age_days"] == 20
    assert "Nothing was submitted." in payload["recovery"] or payload["submitted"] is False


def test_missing_artifacts_directory_fails_closed(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _freeze_gates_clock(monkeypatch)
    _seed(capsys, {"eligibility": HOME, "fill_packs": [_pack(TODAY, "pack_fresh")]})
    missing = tmp_path / "does_not_exist"
    code, out = _cli(capsys, ["gate", USER, "--artifacts", str(missing)])
    assert code == 1
    assert f"FAIL: artifacts directory {missing} does not exist or is not a directory." in out
    assert "Recovery:" in out
    assert "Nothing was submitted." in out

    not_dir = tmp_path / "not-a-directory"
    not_dir.write_text("x", encoding="utf-8")
    code, out = _cli(capsys, ["gate", USER, "--artifacts", str(not_dir)])
    assert code == 1
    assert str(not_dir) in out
    assert "Recovery:" in out
    assert "Nothing was submitted." in out


def test_corrupt_artifacts_fill_pack_fails_closed(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _freeze_gates_clock(monkeypatch)
    _seed(capsys, {"eligibility": HOME, "fill_packs": [_pack(TODAY, "pack_fresh")]})
    art = tmp_path / "artifacts"
    art.mkdir()
    pack_path = art / "fill_pack.json"
    pack_path.write_text("{", encoding="utf-8")
    code, out = _cli(capsys, ["gate", USER, "--artifacts", str(art)])
    assert code == 1
    assert "FAIL:" in out
    assert str(pack_path) in out
    assert "Recovery:" in out
    assert "Nothing was submitted." in out

    pack_path.write_text("[]", encoding="utf-8")
    code, out = _cli(capsys, ["gate", USER, "--artifacts", str(art)])
    assert code == 1
    assert "not a JSON object" in out
    assert "Nothing was submitted." in out

    pack_path.write_bytes(b"\xff")
    code, out = _cli(capsys, ["gate", USER, "--artifacts", str(art)])
    assert code == 1
    assert "FAIL:" in out
    assert str(pack_path) in out
    assert "Nothing was submitted." in out


def test_fresh_artifacts_fill_pack_passes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _freeze_gates_clock(monkeypatch)
    _seed(capsys, {"eligibility": HOME, "fill_packs": [_pack(TODAY - timedelta(days=20), "pack_stale")]})
    art = tmp_path / "artifacts"
    art.mkdir()
    (art / "fill_pack.json").write_text(json.dumps(_pack(TODAY - timedelta(days=1), "pack_fresh")), encoding="utf-8")
    code, out = _cli(capsys, ["gate", USER, "--artifacts", str(art), "--json"])
    assert code == 0, out
    payload = json.loads(out)
    assert payload["status"] == "PASS"
    age = next(check for check in payload["checks"] if check["id"] == "pack_age")
    assert age["status"] == "pass"
    assert age["parsed"]["age_days"] == 1


def test_artifacts_without_fill_pack_does_not_use_the_journal_pack(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _freeze_gates_clock(monkeypatch)
    _seed(capsys, {"eligibility": HOME, "fill_packs": [_pack(TODAY - timedelta(days=20), "pack_stale")]})
    art = tmp_path / "artifacts"
    art.mkdir()
    code, out = _cli(capsys, ["gate", USER, "--artifacts", str(art), "--json"])
    assert code == 0, out
    payload = json.loads(out)
    assert payload["status"] == "PASS"
    assert all(check["id"] != "pack_age" for check in payload["checks"])


def test_pack_id_still_uses_the_journal_pack(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _freeze_gates_clock(monkeypatch)
    _seed(capsys, {"eligibility": HOME, "fill_packs": [_pack(TODAY - timedelta(days=20), "pack_old")]})
    art = tmp_path / "artifacts"
    art.mkdir()
    (art / "fill_pack.json").write_text(json.dumps(_pack(TODAY, "pack_new")), encoding="utf-8")
    code, out = _cli(capsys, ["gate", USER, "--artifacts", str(art), "--pack-id", "pack_old", "--json"])
    assert code == 1
    payload = json.loads(out)
    age = next(check for check in payload["checks"] if check["id"] == "pack_age")
    assert age["status"] == "fail"
    assert age["parsed"]["age_days"] == 20


def test_missing_pdf_fails_when_another_pdf_exists(tmp_path: Path) -> None:
    from gomjobbar.pdf_render import render_markdown

    clean = tmp_path / "clean.pdf"
    made = render_markdown("# Ada Lovelace\n\nPython services on Linux.\n", clean)
    assert made["status"] == "PASS", made
    missing = tmp_path / "missing.pdf"
    report = evaluate_gates({}, pdf_paths=[clean, missing], extra_deny_terms=["cobol"])
    assert report["status"] == "FAIL"
    assert _status(report, "pdf_deny") == "fail"
    assert "missing.pdf" in _detail(report, "pdf_deny")

    skipped = evaluate_gates({}, pdf_paths=[clean, missing])
    assert _status(skipped, "pdf_deny") == "skip"

    absent = _check_pdf_deny([], ["cobol"])
    assert absent["status"] == "fail"
    assert "no PDF was found" in absent["detail"]


def test_cli_missing_pdf_fails_when_another_pdf_exists(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    from gomjobbar.pdf_render import render_markdown

    _seed(capsys, {"eligibility": {**HOME, "deny_terms": ["cobol"]}})
    clean = tmp_path / "clean.pdf"
    made = render_markdown("# Ada Lovelace\n\nPython services on Linux.\n", clean)
    assert made["status"] == "PASS", made
    missing = tmp_path / "missing.pdf"
    code, out = _cli(capsys, ["gate", USER, "--pdf", str(clean), "--pdf", str(missing)])
    assert code == 1
    assert "pdf_deny: FAIL" in out
    assert "missing.pdf" in out
    assert "Nothing was submitted." in out


def test_title_warn_detail_is_not_replaced_by_a_later_pass() -> None:
    journal = {
        "eligibility": {
            "title_guards": [
                {"pattern": "Engineer", "require_any": ["COBOL"], "severity": "warn"},
                {"pattern": "Platform", "require_any": ["Python"], "severity": "block"},
            ]
        }
    }
    job = _job(
        title="Platform Engineer",
        description=_job()["description"] + " Python is required for the platform role.",
    )
    report = evaluate_gates(journal, job, today=TODAY)
    assert report["status"] == "WARN"
    assert _status(report, "title_track") == "warn"
    detail = _detail(report, "title_track")
    assert "Engineer" in detail
    assert "COBOL" in detail
    assert "posting names" not in detail

    failing = {
        "eligibility": {
            "title_guards": [
                {"pattern": "Engineer", "require_any": ["COBOL"], "severity": "warn"},
                {"pattern": "Platform", "require_any": ["Rust"], "severity": "block"},
            ]
        }
    }
    blocked = evaluate_gates(failing, job, today=TODAY)
    assert _status(blocked, "title_track") == "fail"
    assert "Rust" in _detail(blocked, "title_track")
    assert "COBOL" not in _detail(blocked, "title_track")


def test_deadline_today_passes_and_yesterday_fails() -> None:
    same_day = evaluate_gates({"eligibility": HOME}, _job(deadline=TODAY.isoformat()), today=TODAY)
    assert _status(same_day, "deadline") == "pass"
    yesterday = TODAY - timedelta(days=1)
    past = evaluate_gates({"eligibility": HOME}, _job(deadline=yesterday.isoformat()), today=TODAY)
    assert _status(past, "deadline") == "fail"
    assert yesterday.isoformat() in _detail(past, "deadline")


def test_posting_age_equal_to_fail_days_does_not_fail() -> None:
    """Fail only when age is greater than fail_days.

    Equality does not fail. The documented defaults are warn 21 and fail 45,
    so an age of 45 is past the warning and is a warn, not a fail.
    """
    assert DEFAULT_POSTING_FAIL_DAYS > DEFAULT_POSTING_WARN_DAYS
    on_limit = evaluate_gates(
        {"eligibility": HOME},
        _job(posted_at=(TODAY - timedelta(days=DEFAULT_POSTING_FAIL_DAYS)).isoformat()),
        today=TODAY,
    )
    assert _status(on_limit, "posting_age") == "warn"
    assert on_limit["status"] == "WARN"
    over = evaluate_gates(
        {"eligibility": HOME},
        _job(posted_at=(TODAY - timedelta(days=DEFAULT_POSTING_FAIL_DAYS + 1)).isoformat()),
        today=TODAY,
    )
    assert _status(over, "posting_age") == "fail"


def test_company_suffix_variants_share_the_cap() -> None:
    apps = [
        _application("https://jobs.example.test/inc", "Example Org, Inc."),
        _application("https://jobs.example.test/llc", "Example Org LLC"),
    ]
    capped = evaluate_gates({"applications": apps}, _job(company="Example Org Corp"), today=TODAY)
    assert _status(capped, "company_cap") == "fail"
    assert "cap 2" in _detail(capped, "company_cap")

    one = evaluate_gates(
        {"applications": apps[:1]},
        _job(company="Example Org LLC"),
        today=TODAY,
    )
    assert _status(one, "company_cap") == "pass"
    match = next(check for check in one["checks"] if check["id"] == "company_cap")
    assert match["parsed"]["count"] == 1


def test_malformed_journal_numeric_settings_keep_the_default_cap() -> None:
    apps = [
        _application("https://jobs.example.test/one", "Example Org"),
        _application("https://jobs.example.test/two", "Example Org"),
    ]
    journal = {
        "applications": apps,
        "eligibility": {
            "company_cap": "two",
            "company_window_days": "2x",
            "posting_warn_days": [21],
            "posting_fail_days": "45d",
            "pack_warn_days": True,
            "pack_fail_days": {"days": 14},
        },
    }
    cfg, explicit = load_eligibility(journal)
    assert cfg["company_cap"] == DEFAULT_COMPANY_CAP
    assert cfg["company_window_days"] == DEFAULT_COMPANY_WINDOW_DAYS
    assert cfg["posting_warn_days"] == DEFAULT_POSTING_WARN_DAYS
    assert cfg["posting_fail_days"] == DEFAULT_POSTING_FAIL_DAYS
    assert cfg["pack_warn_days"] == DEFAULT_PACK_WARN_DAYS
    assert cfg["pack_fail_days"] == DEFAULT_PACK_FAIL_DAYS
    assert "company_cap" in explicit
    notes = cfg["setting_notes"]
    assert any("company_cap" in note and "two" in note for note in notes)
    assert any("company_window_days" in note and "2x" in note for note in notes)

    report = evaluate_gates(journal, _job(), today=TODAY)
    assert report["status"] == "FAIL"
    assert _status(report, "company_cap") == "fail"
    assert "cap 2" in _detail(report, "company_cap")
    assert any("company_cap" in note and "two" in note for note in report["setting_notes"])
    text = format_gate_text(report, include_pass=True)
    assert "note: company_cap='two'" in text

    disabled_cfg, _explicit = load_eligibility({"eligibility": {"company_cap": 0}})
    assert disabled_cfg["company_cap"] == 0
    assert disabled_cfg["setting_notes"] == []
    disabled = evaluate_gates({"applications": apps, "eligibility": {"company_cap": 0}}, _job(), today=TODAY)
    assert _status(disabled, "company_cap") == "skip"
    assert "setting_notes" not in disabled

    zero_text, _explicit = load_eligibility({"eligibility": {"company_cap": "0"}})
    assert zero_text["company_cap"] == 0
    assert zero_text["setting_notes"] == []

    widened = evaluate_gates({"applications": apps, "eligibility": {"company_cap": "3"}}, _job(), today=TODAY)
    assert _status(widened, "company_cap") == "pass"
    assert "cap 3" in _detail(widened, "company_cap")
    assert "setting_notes" not in widened

    one_peer = evaluate_gates(
        {"applications": apps[:1], "eligibility": {"company_cap": True}},
        _job(),
        today=TODAY,
    )
    assert _status(one_peer, "company_cap") == "pass"
    assert "cap 2" in _detail(one_peer, "company_cap")
    assert any("company_cap" in note and "True" in note for note in one_peer["setting_notes"])


def test_malformed_env_company_cap_keeps_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    apps = [
        _application("https://jobs.example.test/one", "Example Org"),
        _application("https://jobs.example.test/two", "Example Org"),
    ]
    monkeypatch.setenv("GOMJOBBAR_COMPANY_CAP", "abc")
    cfg, explicit = load_eligibility({})
    assert cfg["company_cap"] == DEFAULT_COMPANY_CAP
    assert "company_cap" in explicit
    assert any("company_cap" in note and "abc" in note for note in cfg["setting_notes"])
    report = evaluate_gates({"applications": apps}, _job(), today=TODAY)
    assert report["status"] == "FAIL"
    assert _status(report, "company_cap") == "fail"
    assert "cap 2" in _detail(report, "company_cap")
    assert any("company_cap" in note and "abc" in note for note in report["setting_notes"])
