"""Fresh-user end-to-end walk of the documented CLI workflow.

Runs the real CLI in a subprocess from an empty temporary directory with a
synthetic user (alex) and synthetic postings. No mocks.

How this fails:
- a new user cannot create, validate, or load a starter experience document.
- setting eligibility rules drops applications or other journal keys.
- a posting cannot be gated, tracked, marked submitted, or given an outcome.
- a rejected outcome still shows up in follow-up.
- first-run errors do not say what to do next.
- import silently mangles an experience document.

Recovery: fix the onboarding commands in gomjobbar/cli.py or
gomjobbar/experience_setup.py, then run again. Nothing is submitted.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

USER = "alex"
URL = "https://jobs.example.org/1"
POSTING = {
    "title": "Platform Engineer",
    "company": "Example Org",
    "location": "US, Remote",
    "url": URL,
    "description": "Run Linux hosts, automate with Ansible, and support a small storage cluster.",
}


class Fresh:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("JOURNAL_DB_PATH", "GOMJOBBAR_DATA_DIR", "GOMJOBBAR_LOG_LEVEL")
        }
        self.env["GOMJOBBAR_DATA_DIR"] = str(root / "data")
        self.env["XDG_DATA_HOME"] = str(root / "xdg")
        self.env["HOME"] = str(root / "home")

    def run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "gomjobbar", *args],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def journal(self) -> dict:
        proc = self.run("journal", USER, "--get")
        assert proc.returncode == 0, proc.stdout + proc.stderr
        return json.loads(proc.stdout)


@pytest.fixture()
def fresh(tmp_path: Path) -> Fresh:
    work = tmp_path / "fresh"
    work.mkdir()
    (tmp_path / "home").mkdir()
    return Fresh(work)


def ok(proc: subprocess.CompletedProcess[str]) -> str:
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout


def test_help_lists_onboarding_commands(fresh: Fresh) -> None:
    out = ok(fresh.run("--help"))
    assert "experience" in out
    exp = ok(fresh.run("experience", "--help"))
    for name in ("init", "validate", "load", "eligibility"):
        assert name in exp
    assert "outcome" in ok(fresh.run("applications", "--help"))


def test_before_setup_errors_say_what_to_do_next(fresh: Fresh) -> None:
    proc = fresh.run("gate", USER, "--job", json.dumps(POSTING))
    assert proc.returncode == 1
    assert f"no journal for {USER}" in proc.stdout
    assert f"experience init {USER}" in proc.stdout
    assert f"experience load {USER}" in proc.stdout

    proc = fresh.run("applications", "list", USER)
    assert proc.returncode == 1
    assert "experience init" in proc.stdout

    proc = fresh.run("experience", "validate", "experience/missing.json")
    assert proc.returncode == 1
    assert "file not found" in proc.stdout
    assert "experience init" in proc.stdout


def test_default_output_has_no_log_noise(fresh: Fresh) -> None:
    proc = fresh.run("experience", "init", USER)
    ok(proc)
    assert "config loaded" not in proc.stderr
    assert "[debug" not in proc.stderr


def test_fresh_user_full_loop(fresh: Fresh) -> None:
    # 1. starter document
    out = ok(fresh.run("experience", "init", USER, "--name", "Alex Example"))
    starter = fresh.root / "experience" / f"{USER}.json"
    assert starter.is_file()
    assert "experience validate" in out and "experience load" in out
    doc = json.loads(starter.read_text())
    assert doc["schema"] == "gomjobbar.experience/v1"
    assert doc["user_key"] == USER

    # init never overwrites silently
    again = fresh.run("experience", "init", USER)
    assert again.returncode == 1
    assert "already exists" in again.stdout

    # fill in synthetic experience
    doc["skills"] = [{"name": "Linux", "category": "technical", "proficiency": "advanced"}]
    doc["experiences"] = [
        {
            "title": "Platform Engineer",
            "company": "Example Labs",
            "description": "Ran the internal Linux platform.",
            "start_date": "2021-01",
            "skills": ["Linux"],
        }
    ]
    starter.write_text(json.dumps(doc, indent=2))
    assert json.loads(ok(fresh.run("experience", "validate", str(starter))))["ok"] is True

    # 2. load into journal
    ok(fresh.run("experience", "load", USER, str(starter)))
    journal = fresh.journal()
    assert isinstance(journal["skills"][0], dict)
    assert journal["skills"][0]["name"] == "Linux"
    assert journal["experiences"][0]["company"] == "Example Labs"

    # 3. eligibility rules merge, they do not replace the journal
    ok(
        fresh.run(
            "experience",
            "eligibility",
            USER,
            "--home-state",
            "wa",
            "--home-country",
            "us",
            "--remote-ok",
            "true",
        )
    )
    journal = fresh.journal()
    assert journal["eligibility"]["home_state"] == "WA"
    assert journal["eligibility"]["remote_ok"] is True
    assert journal["experiences"][0]["company"] == "Example Labs"

    # 4. gate and track
    gate = fresh.run("gate", USER, "--job", json.dumps(POSTING))
    assert gate.returncode == 0, gate.stdout + gate.stderr
    assert "gate: PASS" in gate.stdout
    intake = ok(fresh.run("job", "intake", USER, "--job", json.dumps(POSTING), "--track"))
    assert "Tracked locally" in intake
    assert URL in ok(fresh.run("applications", "list", USER))

    # journal --merge keeps applications
    ok(fresh.run("journal", USER, "--merge", '{"name": "Alex E"}'))
    assert URL in ok(fresh.run("applications", "list", USER))

    # reload the document keeps applications and eligibility
    ok(fresh.run("experience", "load", USER, str(starter)))
    journal = fresh.journal()
    assert journal["eligibility"]["home_state"] == "WA"
    assert URL in ok(fresh.run("applications", "list", USER))

    # 5. tailor a draft offline
    draft_dir = fresh.root / "out"
    tailored = fresh.run(
        "tailor",
        USER,
        "--job",
        json.dumps(POSTING),
        "--output",
        str(draft_dir),
    )
    assert tailored.returncode == 0, tailored.stdout + tailored.stderr
    assert (draft_dir / "tailored_resume.md").is_file()
    assert "Nothing was submitted." in tailored.stdout

    # 6. submitted, then outcome
    ok(fresh.run("applications", "stage", USER, "--url", URL, "--stage", "submitted"))
    bad_stage = fresh.run("applications", "stage", USER, "--url", URL, "--stage", "rejected")
    assert bad_stage.returncode == 1
    assert "applications outcome" in bad_stage.stdout

    outcome = ok(fresh.run("applications", "outcome", USER, "--url", URL, "--status", "Rejected"))
    assert "outcome: rejected" in outcome
    listed = ok(fresh.run("applications", "list", USER))
    assert "stage: submitted" in listed
    assert "outcome: rejected" in listed
    row = fresh.journal()["applications"][0]
    assert row["stage"] == "submitted"
    assert row["outcome"]["status"] == "rejected"

    # a closed row is not due even when its follow-up date is in the past
    journal = fresh.journal()
    journal["applications"][0]["follow_up_due"] = "2020-01-01"
    ok(fresh.run("journal", USER, "--merge", json.dumps({"applications": journal["applications"]})))
    assert "No follow-ups due." in ok(fresh.run("applications", "follow-up", USER))

    # reopening the outcome makes it due again
    ok(fresh.run("applications", "outcome", USER, "--url", URL, "--status", "interview"))
    due = ok(fresh.run("applications", "follow-up", USER))
    assert URL in due


def test_outcome_rejects_bad_input(fresh: Fresh) -> None:
    ok(fresh.run("experience", "init", USER))
    ok(fresh.run("experience", "load", USER, f"experience/{USER}.json"))
    missing = fresh.run("applications", "outcome", USER, "--url", URL, "--status", "rejected")
    assert missing.returncode == 1
    assert "applications track" in missing.stdout
    ok(fresh.run("applications", "track", USER, "--url", URL, "--title", "Platform Engineer"))
    bad = fresh.run("applications", "outcome", USER, "--url", URL, "--status", "maybe")
    assert bad.returncode == 1
    assert "rejected" in bad.stdout
    assert "outcome" not in fresh.journal()["applications"][0]


def test_import_refuses_experience_document(fresh: Fresh) -> None:
    ok(fresh.run("experience", "init", USER))
    proc = fresh.run("import", "bob", "--file", f"experience/{USER}.json")
    assert proc.returncode == 1
    assert "experience load bob" in proc.stdout
    assert "No journal found." in fresh.run("journal", "bob", "--get").stdout


def test_bad_journal_json_is_not_blamed_on_the_database(fresh: Fresh) -> None:
    proc = fresh.run("journal", USER, "--set", "not json")
    assert proc.returncode == 1
    assert "could not be read" in proc.stdout
    assert "corrupt database" not in proc.stdout


def test_journal_set_from_file(fresh: Fresh) -> None:
    ok(fresh.run("experience", "init", USER))
    ok(fresh.run("journal", USER, "--set", f"@experience/{USER}.json"))
    assert fresh.journal()["user_key"] == USER


def test_intake_without_description_recovery_is_accurate(fresh: Fresh) -> None:
    ok(fresh.run("experience", "init", USER))
    ok(fresh.run("experience", "load", USER, f"experience/{USER}.json"))
    proc = fresh.run("job", "intake", USER, "--job", json.dumps({"title": "Platform Engineer"}))
    assert proc.returncode == 1
    assert "both a title and a description" in proc.stdout


def test_load_invalid_document_writes_nothing(fresh: Fresh) -> None:
    bad = fresh.root / "bad.json"
    bad.write_text(json.dumps({"schema": "gomjobbar.experience/v99", "skills": []}))
    proc = fresh.run("experience", "load", USER, str(bad))
    assert proc.returncode == 1
    assert "did not pass validation" in proc.stdout
    assert "No journal found." in fresh.run("journal", USER, "--get").stdout


REPO = Path(__file__).resolve().parents[1]


def _readme_walkthrough_commands() -> list[tuple[str, str]]:
    """Commands from the README "Command line from zero" block, tagged by step."""
    text = (REPO / "README.md").read_text(encoding="utf-8")
    section = text.split("### Command line from zero", 1)[1]
    blocks = [part.split("```", 1)[0] for part in section.split("```bash")[1:]]
    block = next(b for b in blocks if "# 1." in b)
    commands: list[tuple[str, str]] = []
    step = ""
    for line in block.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            head = stripped.lstrip("#").strip()
            if head[:2] in {f"{n}." for n in range(1, 8)}:
                step = head[:1]
            continue
        if stripped.startswith("uv run gomjobbar "):
            commands.append((step, stripped[len("uv run gomjobbar ") :]))
    return commands


def test_readme_walkthrough_runs_verbatim(fresh: Fresh) -> None:
    import shlex

    commands = _readme_walkthrough_commands()
    steps = {step for step, _ in commands}
    assert steps == {str(n) for n in range(1, 8)}, commands
    assert any("job intake" in cmd for _, cmd in commands)
    for step, cmd in commands:
        proc = fresh.run(*shlex.split(cmd))
        assert proc.returncode == 0, f"README step {step} failed: {cmd}\n{proc.stdout}{proc.stderr}"
    listed = ok(fresh.run("applications", "list", USER))
    assert URL in listed
    assert "outcome: rejected" in listed


def test_intake_thin_job_error_states_minimum(fresh: Fresh) -> None:
    ok(fresh.run("experience", "init", USER))
    ok(fresh.run("experience", "load", USER, f"experience/{USER}.json"))
    proc = fresh.run(
        "job",
        "intake",
        USER,
        "--job",
        json.dumps({"title": "Platform Engineer", "description": "Run Linux hosts."}),
    )
    assert proc.returncode == 1
    assert "at least 40" in proc.stdout


def _seed(fresh: Fresh) -> None:
    ok(fresh.run("experience", "init", USER))
    ok(fresh.run("experience", "load", USER, f"experience/{USER}.json"))


def test_at_file_errors_are_clear(fresh: Fresh) -> None:
    for arg in ("@missing.json", "@"):
        for flag in ("--set", "--merge"):
            proc = fresh.run("journal", USER, flag, arg)
            assert proc.returncode == 1, proc.stdout + proc.stderr
            assert "FAIL:" in proc.stdout
            assert "corrupt database" not in proc.stdout
            assert "Traceback" not in proc.stderr
    missing = fresh.run("journal", USER, "--set", "@missing.json")
    assert "file not found: missing.json\nRecovery:" in missing.stdout
    assert "\\n" not in missing.stdout
    (fresh.root / "adir").mkdir()
    proc = fresh.run("journal", USER, "--merge", "@adir")
    assert proc.returncode == 1
    assert "could not read" in proc.stdout
    assert "corrupt database" not in proc.stdout


def test_non_utf8_files_fail_cleanly(fresh: Fresh) -> None:
    bad = fresh.root / "latin1.json"
    bad.write_bytes(b'{"schema": "gomjobbar.experience/v1", "name": "caf\xe9"}')
    for args in (
        ("experience", "validate", str(bad)),
        ("experience", "load", USER, str(bad)),
        ("journal", USER, "--set", f"@{bad}"),
        ("journal", USER, "--merge", f"@{bad}"),
    ):
        proc = fresh.run(*args)
        assert proc.returncode == 1, (args, proc.stdout, proc.stderr)
        assert "FAIL" in proc.stdout or "not UTF-8" in proc.stdout, (args, proc.stdout)
        assert "Traceback" not in proc.stderr, (args, proc.stderr)
        assert "UnicodeDecodeError" not in proc.stderr, (args, proc.stderr)


def test_import_refuses_bom_experience_document(fresh: Fresh) -> None:
    doc = fresh.root / "bom.json"
    doc.write_bytes(b"\xef\xbb\xbf" + json.dumps({"schema": "gomjobbar.experience/v1"}).encode())
    proc = fresh.run("import", "bob", "--file", str(doc))
    assert proc.returncode == 1
    assert "experience load bob" in proc.stdout


def test_import_still_accepts_resume_json(fresh: Fresh) -> None:
    export = fresh.root / "linkedin.json"
    export.write_text(
        json.dumps(
            {
                "name": "Alex Example",
                "skills": ["Linux", "Ansible"],
                "experiences": [
                    {
                        "title": "Platform Engineer",
                        "company": "Example Labs",
                        "start_date": "2021-01",
                        "description": "Ran the internal Linux platform.",
                    }
                ],
            }
        )
    )
    proc = fresh.run("import", "carol", "--file", str(export))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Imported into journal for carol." in proc.stdout
    resume = fresh.root / "resume.md"
    resume.write_text("# Alex Example\n\n## Skills\n\nLinux, Ansible\n\n## Experience\n\nPlatform Engineer, Example Labs\n")
    proc = fresh.run("import", "dave", "--file", str(resume))
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_eligibility_merges_across_calls_and_refuses_negative_cap(fresh: Fresh) -> None:
    _seed(fresh)
    ok(fresh.run("experience", "eligibility", USER, "--home-state", "WA"))
    ok(fresh.run("experience", "eligibility", USER, "--remote-ok", "true"))
    rules = fresh.journal()["eligibility"]
    assert rules["home_state"] == "WA"
    assert rules["remote_ok"] is True
    ok(fresh.run("experience", "eligibility", USER, "--company-cap", "3"))
    assert fresh.journal()["eligibility"]["company_cap"] == 3
    proc = fresh.run("experience", "eligibility", USER, "--company-cap", "-1")
    assert proc.returncode == 1
    assert "negative" in proc.stdout
    assert fresh.journal()["eligibility"]["company_cap"] == 3


def test_journal_set_rejects_non_object(fresh: Fresh) -> None:
    _seed(fresh)
    before = fresh.journal()
    for raw in ("[]", '"str"', "3"):
        proc = fresh.run("journal", USER, "--set", raw)
        assert proc.returncode == 1, (raw, proc.stdout)
        assert "JSON object" in proc.stdout
    assert fresh.journal() == before


def test_init_guards_directory_and_path_like_user(fresh: Fresh) -> None:
    (fresh.root / "experience" / "diruser.json").mkdir(parents=True)
    proc = fresh.run("experience", "init", "diruser", "--force")
    assert proc.returncode == 1
    assert "is a directory." in proc.stdout
    assert "corrupt database" not in proc.stdout
    proc = fresh.run("experience", "init", "../escape")
    assert proc.returncode == 1
    assert "file name" in proc.stdout
    assert not (fresh.root.parent / "escape.json").exists()


def test_load_warns_when_user_key_differs(fresh: Fresh) -> None:
    ok(fresh.run("experience", "init", "bob"))
    proc = fresh.run("experience", "load", USER, "experience/bob.json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Warning:" in proc.stdout
    assert "user_key 'bob'" in proc.stdout
    assert f"differs from '{USER}'" in proc.stdout
    assert f"Loaded experience/bob.json into the journal for {USER}." in proc.stdout
    assert fresh.run("journal", USER, "--get").returncode == 0


def test_load_does_not_warn_when_user_key_matches(fresh: Fresh) -> None:
    ok(fresh.run("experience", "init", USER))
    proc = fresh.run("experience", "load", USER, f"experience/{USER}.json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Warning:" not in proc.stdout


def test_load_keeps_stored_raw_catches_when_document_has_none(fresh: Fresh) -> None:
    _seed(fresh)
    catches = [
        {"message_id": "<one@example.org>", "subject": "Weekly notes", "body": "Fixed a storage mount."},
        {"message_id": "<two@example.org>", "subject": "Deploy notes", "body": "Rolled out a new host."},
    ]
    ok(
        fresh.run(
            "journal",
            USER,
            "--merge",
            json.dumps({"raw_catches": catches, "raw_catches_count": 2, "raw_linkedin": "Profile text"}),
        )
    )
    doc_path = fresh.root / f"experience/{USER}.json"
    doc = json.loads(doc_path.read_text(encoding="utf-8"))
    doc["raw_catches"] = []
    doc["raw_linkedin"] = {}
    doc_path.write_text(json.dumps(doc), encoding="utf-8")
    ok(fresh.run("experience", "load", USER, f"experience/{USER}.json"))
    journal = fresh.journal()
    assert journal["raw_catches"] == catches
    assert journal["raw_catches_count"] == len(catches)
    assert journal["raw_linkedin"] == "Profile text"


def test_load_replaces_raw_catches_when_document_has_some(fresh: Fresh) -> None:
    _seed(fresh)
    ok(fresh.run("journal", USER, "--merge", json.dumps({"raw_catches": [{"message_id": "<old@example.org>"}]})))
    doc_path = fresh.root / f"experience/{USER}.json"
    doc = json.loads(doc_path.read_text(encoding="utf-8"))
    doc["raw_catches"] = [{"message_id": "<new@example.org>"}, {"message_id": "<newer@example.org>"}]
    doc_path.write_text(json.dumps(doc), encoding="utf-8")
    ok(fresh.run("experience", "load", USER, f"experience/{USER}.json"))
    journal = fresh.journal()
    assert [c["message_id"] for c in journal["raw_catches"]] == ["<new@example.org>", "<newer@example.org>"]
    assert journal["raw_catches_count"] == 2


def test_merged_journal_keeps_raw_sources_when_document_is_empty() -> None:
    from gomjobbar.experience_setup import merged_journal

    stored = {"raw_catches": [{"message_id": "<one@example.org>"}], "raw_catches_count": 1, "raw_linkedin": "Profile text"}
    merged = merged_journal(stored, {"schema": "gomjobbar.experience/v1", "raw_catches": [], "raw_linkedin": ""})
    assert merged["raw_catches"] == stored["raw_catches"]
    assert merged["raw_catches_count"] == 1
    assert merged["raw_linkedin"] == "Profile text"
    # A stale count is corrected even when the document leaves raw_catches out.
    stale = merged_journal({"raw_catches": [], "raw_catches_count": 3}, {"schema": "gomjobbar.experience/v1"})
    assert stale["raw_catches_count"] == 0
