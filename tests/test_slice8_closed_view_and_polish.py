import json
import os
import subprocess
import sys
import pytest

USER = "fixture-user"


class Cli:
    def __init__(self, root):
        self.root = root
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("JOURNAL_DB_PATH", "GOMJOBBAR_DATA_DIR", "GOMJOBBAR_LOG_LEVEL")
        }
        self.env["GOMJOBBAR_DATA_DIR"] = str(root / "default-data")
        self.env["XDG_DATA_HOME"] = str(root / "xdg")
        self.env["HOME"] = str(root / "home")

    def run(self, *args, db=None):
        env = dict(self.env)
        if db is not None:
            env["JOURNAL_DB_PATH"] = str(db)
        return subprocess.run(
            [sys.executable, "-m", "gomjobbar", *args],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )


@pytest.fixture()
def cli(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (tmp_path / "home").mkdir()
    return Cli(work)


def out_of(proc):
    return proc.stdout + proc.stderr


def ok(proc):
    assert proc.returncode == 0, out_of(proc)
    return proc.stdout


def block(text, needle):
    for chunk in text.split("\n\n"):
        if needle in chunk:
            return chunk
    raise AssertionError(needle)


def row(name, **extra):
    base = {
        "id": f"app_{name}",
        "url": f"https://jobs.example.test/{name}",
        "title": f"Example role {name}",
        "stage": "submitted",
        "submitted_at": "2026-01-30T15:00:00+00:00",
        "follow_up_due": "2026-02-04",
        "followed_up_at": "",
        "updated_at": "2026-01-30T15:00:00+00:00",
    }
    base.update(extra)
    return base


def seed(cli, rows, db=None, **journal):
    ok(cli.run("journal", USER, "--set", json.dumps({"applications": rows, **journal}), db=db))


def journal_of(cli, db=None, user=USER):
    return json.loads(ok(cli.run("journal", user, "--get", db=db)))


# ---------------------------------------------------------------------------
# 1. B-0012 closed view
# ---------------------------------------------------------------------------


def _closed_rows():
    return [
        row("active"),
        row("outrejected", outcome={"status": "rejected"}),
        row("outwithdrawn", outcome={"status": "withdrawn"}),
        row("stagerejected", stage="rejected"),
        row("stagewithdrawn", stage="withdrawn"),
        row("dismissed", stage="dismissed"),
        row("noresponse", outcome={"status": "no_response"}),
    ]


def _seed_closed(cli):
    seed(cli, _closed_rows())


def test_closed_view_default_is_open(cli):
    _seed_closed(cli)
    text = ok(cli.run("applications", "list", USER))
    for name in ("active", "outrejected", "outwithdrawn", "noresponse"):
        assert f"app_{name}" in text
    for name in ("stagerejected", "stagewithdrawn", "dismissed"):
        assert f"app_{name}" not in text


def test_closed_view_closed_only(cli):
    _seed_closed(cli)
    text = ok(cli.run("applications", "list", USER, "--closed"))
    for name in ("outrejected", "outwithdrawn", "stagerejected", "stagewithdrawn"):
        chunk = block(text, f"app_{name}")
        assert "stage:" in chunk
        assert "follow_up_due" not in chunk
    for name in ("outrejected", "outwithdrawn"):
        assert "outcome:" in block(text, f"app_{name}")
    for name in ("active", "noresponse", "dismissed"):
        assert f"app_{name}" not in text


def test_closed_view_all(cli):
    _seed_closed(cli)
    text = ok(cli.run("applications", "list", USER, "--all"))
    for name in ("active", "outrejected", "outwithdrawn", "noresponse", "stagerejected", "stagewithdrawn"):
        assert f"app_{name}" in text
    assert "app_dismissed" not in text


def test_closed_and_all_conflict(cli):
    _seed_closed(cli)
    before = journal_of(cli)
    proc = cli.run("applications", "list", USER, "--closed", "--all")
    assert proc.returncode != 0, out_of(proc)
    assert "--closed and --all" in out_of(proc)
    assert "Recovery:" in out_of(proc)
    assert journal_of(cli) == before


def test_closed_no_closed_rows(cli):
    seed(cli, [row("active"), row("noresponse", outcome={"status": "no_response"})])
    proc = cli.run("applications", "list", USER, "--closed")
    assert proc.returncode == 0, out_of(proc)
    assert "No closed applications." in proc.stdout


def _ids(result):
    if isinstance(result, dict):
        return [r["id"] for r in result.get("applications", result.get("rows", []))]
    return [r["id"] for r in result]


def test_list_applications_unit_views():
    from gomjobbar.applications import list_applications

    journal = {"applications": _closed_rows()}
    assert set(_ids(list_applications(journal, view="open"))) == {
        "app_active",
        "app_outrejected",
        "app_outwithdrawn",
        "app_noresponse",
    }
    assert set(_ids(list_applications(journal, view="closed"))) == {
        "app_outrejected",
        "app_outwithdrawn",
        "app_stagerejected",
        "app_stagewithdrawn",
    }
    assert set(_ids(list_applications(journal, view="all"))) == {
        "app_active",
        "app_outrejected",
        "app_outwithdrawn",
        "app_noresponse",
        "app_stagerejected",
        "app_stagewithdrawn",
    }
    assert list_applications(journal) == list_applications(journal, view="open")


def test_list_applications_unit_unknown_view():
    from gomjobbar.applications import list_applications

    with pytest.raises(ValueError):
        list_applications({"applications": []}, view="bogus")


def test_list_applications_unit_case_and_space_insensitive_outcome():
    from gomjobbar.applications import list_applications

    journal = {
        "applications": [
            row("upper", outcome={"status": " REJECTED "}),
            row("mixed", outcome={"status": "Withdrawn"}),
            row("plain"),
        ]
    }
    assert set(_ids(list_applications(journal, view="closed"))) == {"app_upper", "app_mixed"}
    # Outcome-closed submitted rows stay in the default list (without follow_up_due).
    assert set(_ids(list_applications(journal, view="open"))) == {"app_upper", "app_mixed", "app_plain"}


# ---------------------------------------------------------------------------
# 2. Duplicate --db
# ---------------------------------------------------------------------------


def test_duplicate_db_different_paths_global_and_subcommand(cli):
    a = cli.root / "a.db"
    b = cli.root / "b.db"
    proc = cli.run("--db", str(a), "applications", "list", USER, "--db", str(b))
    assert proc.returncode != 0, out_of(proc)
    assert "different paths" in out_of(proc)
    assert "Recovery:" in out_of(proc)
    assert not a.exists() and not b.exists()


@pytest.mark.parametrize(
    "args",
    [
        lambda a: ("--db", str(a), "applications", "list", USER, "--db", str(a)),
        lambda a: ("applications", "--db", str(a), "list", USER, "--db", str(a)),
    ],
)
def test_duplicate_db_same_path_succeeds(cli, args):
    a = cli.root / "same.db"
    seed(cli, [row("active")], db=a)
    proc = cli.run(*args(a))
    assert proc.returncode == 0, out_of(proc)
    assert "/active" in proc.stdout
    assert "different paths" not in out_of(proc)


def test_duplicate_db_different_paths_stage(cli):
    a = cli.root / "a.db"
    b = cli.root / "b.db"
    proc = cli.run("applications", "--db", str(a), "stage", USER, "--id", "app_x", "--stage", "ready", "--db", str(b))
    assert proc.returncode != 0, out_of(proc)
    assert "different paths" in out_of(proc)
    assert "Recovery:" in out_of(proc)


# ---------------------------------------------------------------------------
# 3. --db in missing directory
# ---------------------------------------------------------------------------

_JOB = json.dumps({"title": "x", "description": "y"})


def test_gate_db_missing_directory(cli):
    missing = cli.root / "missing" / "dir" / "j.db"
    proc = cli.run("gate", USER, "--job", _JOB, "--db", str(missing))
    assert proc.returncode != 0, out_of(proc)
    assert "does not exist" in proc.stdout
    assert "Recovery:" in out_of(proc)
    assert "Traceback" not in proc.stderr
    assert not missing.parent.exists()
    assert not missing.exists()


def test_applications_list_db_missing_directory(cli):
    missing = cli.root / "missing" / "dir" / "j.db"
    proc = cli.run("applications", "list", USER, "--db", str(missing))
    assert proc.returncode != 0, out_of(proc)
    assert "does not exist" in out_of(proc)
    assert "Recovery:" in out_of(proc)
    assert "Traceback" not in proc.stderr
    assert not missing.parent.exists()
    assert not missing.exists()


def test_db_parent_exists_file_missing_works(cli):
    db = cli.root / "newdir" / "j.db"
    db.parent.mkdir()
    proc = cli.run("applications", "list", USER, "--db", str(db))
    # No journal for USER yet, so the list reports that, but the db file is created.
    assert "no journal" in out_of(proc), out_of(proc)
    assert "does not exist" not in out_of(proc)
    assert db.is_file()


# ---------------------------------------------------------------------------
# 4. Cross-user --id isolation
# ---------------------------------------------------------------------------


def _seed_user(cli, user, rows):
    ok(cli.run("journal", user, "--set", json.dumps({"applications": rows})))


def test_stage_other_users_id_fails_and_leaves_alice_unchanged(cli):
    _seed_user(cli, "alice", [row("alice_only", id="app_alice_only")])
    _seed_user(cli, "bob", [row("bob_only")])
    before = journal_of(cli, user="alice")
    proc = cli.run("applications", "stage", "bob", "--id", "app_alice_only", "--stage", "ready")
    assert proc.returncode != 0, out_of(proc)
    assert journal_of(cli, user="alice") == before


def test_outcome_other_users_id_fails_and_leaves_alice_unchanged(cli):
    _seed_user(cli, "alice", [row("alice_only", id="app_alice_only")])
    _seed_user(cli, "bob", [row("bob_only")])
    before = journal_of(cli, user="alice")
    proc = cli.run("applications", "outcome", "bob", "--id", "app_alice_only", "--status", "rejected")
    assert proc.returncode != 0, out_of(proc)
    assert journal_of(cli, user="alice") == before


def test_shared_id_updates_only_target_user(cli):
    _seed_user(cli, "alice", [row("shared", id="app_shared", title="Alice role")])
    _seed_user(cli, "bob", [row("shared", id="app_shared", title="Bob role")])
    ok(cli.run("applications", "stage", "bob", "--id", "app_shared", "--stage", "ready"))
    alice = journal_of(cli, user="alice")["applications"]
    bob = journal_of(cli, user="bob")["applications"]
    assert alice[0]["stage"] == "submitted"
    assert alice[0]["title"] == "Alice role"
    assert bob[0]["stage"] == "ready"
    assert bob[0]["title"] == "Bob role"


# ---------------------------------------------------------------------------
# 5. user_key mismatch warning
# ---------------------------------------------------------------------------


def test_experience_load_user_key_mismatch_warning(cli):
    ok(cli.run("experience", "init", "other-user"))
    assert (cli.root / "experience" / "other-user.json").exists()
    proc = cli.run("experience", "load", USER, "experience/other-user.json")
    assert proc.returncode == 0, out_of(proc)
    lines = out_of(proc).splitlines()
    warning_idx = next(i for i, line in enumerate(lines) if "Warning:" in line)
    loaded_idx = next(i for i, line in enumerate(lines) if line.startswith("Loaded "))
    assert warning_idx < loaded_idx
    assert "Loading into the journal" in lines[warning_idx]
    assert "was loaded" not in lines[warning_idx]


def test_experience_load_mismatch_warning_not_claiming_success_on_write_failure(cli):
    if os.geteuid() == 0:
        pytest.skip("root can write read-only files")
    ok(cli.run("experience", "init", "other-user"))
    ok(cli.run("experience", "init", USER))
    # Create the db via a load.
    ok(cli.run("experience", "load", USER, f"experience/{USER}.json"))
    # Make every data file (and its directory) read-only.
    targets = [p for p in cli.root.rglob("*") if p.is_file() and p.suffix in (".db", ".json", ".sqlite", ".sqlite3")]
    dirs = {p.parent for p in targets}
    for p in targets:
        os.chmod(p, 0o444)
    for d in dirs:
        os.chmod(d, 0o555)
    try:
        proc = cli.run("experience", "load", USER, "experience/other-user.json")
        # The write must fail, otherwise this test proves nothing about ordering.
        assert proc.returncode != 0, out_of(proc)
        lines = out_of(proc).splitlines()
        warning_idx = next(i for i, line in enumerate(lines) if "Warning:" in line)
        fail_idx = next(i for i, line in enumerate(lines) if line.startswith("FAIL:"))
        assert warning_idx < fail_idx, out_of(proc)
        assert "Loading into the journal" in lines[warning_idx]
        assert "was loaded" not in out_of(proc)
        assert not any(line.startswith("Loaded ") for line in lines)
    finally:
        for d in dirs:
            os.chmod(d, 0o755)
        for p in targets:
            os.chmod(p, 0o644)


# ---------------------------------------------------------------------------
# 6. fill_pack.json type checks
# ---------------------------------------------------------------------------


def _gate_with_artifacts(cli, artifacts):
    return cli.run("gate", USER, "--job", _JOB, "--artifacts", str(artifacts))


def test_fill_pack_fifo(cli):
    ok(cli.run("journal", USER, "--set", "{}"))
    artifacts = cli.root / "artifacts"
    artifacts.mkdir()
    os.mkfifo(artifacts / "fill_pack.json")
    proc = _gate_with_artifacts(cli, artifacts)
    assert proc.returncode == 1, out_of(proc)
    output = out_of(proc)
    assert "is not a regular file." in output
    assert "not a regular file, not a regular file" not in output
    assert output.count("not a regular file") == 1
    assert "is a directory" not in output


def test_fill_pack_directory(cli):
    ok(cli.run("journal", USER, "--set", "{}"))
    artifacts = cli.root / "artifacts"
    artifacts.mkdir()
    (artifacts / "fill_pack.json").mkdir()
    proc = _gate_with_artifacts(cli, artifacts)
    assert proc.returncode == 1, out_of(proc)
    assert "is a directory" in out_of(proc)


def test_fill_pack_dangling_symlink(cli):
    ok(cli.run("journal", USER, "--set", "{}"))
    artifacts = cli.root / "artifacts"
    artifacts.mkdir()
    os.symlink(artifacts / "no-such-target", artifacts / "fill_pack.json")
    proc = _gate_with_artifacts(cli, artifacts)
    assert proc.returncode == 1, out_of(proc)
    assert "dangling symlink" in out_of(proc)


# ---------------------------------------------------------------------------
# 7. gates fallback: home-country location check
# ---------------------------------------------------------------------------


def _set_home_country_us(cli):
    # Prefer the dedicated command; fall back to journal eligibility data.
    proc = cli.run("experience", "eligibility", USER, "--home-country", "US")
    if proc.returncode != 0:
        seed(cli, [], eligibility={"home_country": "US"})


@pytest.mark.parametrize("location", ["Hybrid - Toronto, Canada", "Onsite - Vancouver, Canada"])
def test_gate_canada_location_fails_for_us_home(cli, location):
    _set_home_country_us(cli)
    job = json.dumps({"title": "x", "description": "y", "location": location})
    proc = cli.run("gate", USER, "--job", job)
    assert proc.returncode != 0, out_of(proc)
    assert "location" in out_of(proc).lower()


def test_gate_seattle_location_passes_for_us_home(cli):
    _set_home_country_us(cli)
    job = json.dumps({"title": "x", "description": "y", "location": "Hybrid - Seattle, WA"})
    proc = cli.run("gate", USER, "--job", job)
    assert proc.returncode == 0, out_of(proc)


# ---------------------------------------------------------------------------
# 8. Follow-up polish (B-0016, B-0018, B-0019)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("outcome_status", ["rejected", "withdrawn"])
def test_closed_view_excludes_dismissed_rows_with_closed_outcome(cli, outcome_status):
    """B-0016: dismissed rows are never listed, even when outcome is rejected/withdrawn."""
    seed(
        cli,
        [
            {
                "id": "app_dismissed_closed",
                "title": "Dismissed With Closed Outcome",
                "stage": "dismissed",
                "url": "https://example.com/jobs/dismissed-closed",
                "outcome": {"status": outcome_status},
            },
            {
                "id": "app_real_closed",
                "title": "Real Closed Role",
                "stage": "submitted",
                "url": "https://example.com/jobs/real-closed",
                "outcome": {"status": outcome_status},
            },
        ],
    )
    for extra in ([], ["--closed"], ["--all"]):
        proc = cli.run("applications", "list", USER, *extra)
        assert proc.returncode == 0, out_of(proc)
        output = out_of(proc)
        assert "Dismissed With Closed Outcome" not in output, f"flag={extra}: {output}"
        assert "app_dismissed_closed" not in output, f"flag={extra}: {output}"
        assert "Real Closed Role" in output, f"flag={extra}: {output}"


def test_duplicate_db_different_paths_both_before_subcommand(cli):
    """B-0018: two different --db flags both before the subcommand must fail closed."""
    db_a = cli.root / "a.db"
    db_b = cli.root / "b.db"
    proc = cli.run("--db", str(db_a), "--db", str(db_b), "applications", "list", USER)
    assert proc.returncode != 0, out_of(proc)
    assert "different paths" in out_of(proc)
    assert not db_a.exists()
    assert not db_b.exists()


def test_duplicate_db_different_paths_both_after_subcommand(cli):
    """B-0018: two different --db flags both after the subcommand must fail closed."""
    db_a = cli.root / "a.db"
    db_b = cli.root / "b.db"
    proc = cli.run("applications", "list", USER, "--db", str(db_a), "--db", str(db_b))
    assert proc.returncode != 0, out_of(proc)
    assert "different paths" in out_of(proc)
    assert not db_a.exists()
    assert not db_b.exists()


def test_duplicate_db_equivalent_relative_paths_allowed(cli):
    """B-0019: --db a.db and --db ./a.db resolve to the same file and are accepted."""
    db_file = cli.root / "same.db"
    ok(cli.run("--db", str(db_file), "journal", USER, "--set", "{}"))
    proc = cli.run("--db", "same.db", "applications", "list", USER, "--db", "./same.db")
    assert proc.returncode == 0, out_of(proc)
