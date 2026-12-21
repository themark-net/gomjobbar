import json
import os
from datetime import date, datetime, timezone

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.gates import (
    DEFAULT_COMPANY_CAP,
    DEFAULT_COMPANY_WINDOW_DAYS,
    DEFAULT_PACK_FAIL_DAYS,
    DEFAULT_PACK_WARN_DAYS,
    DEFAULT_POSTING_FAIL_DAYS,
    DEFAULT_POSTING_WARN_DAYS,
    evaluate_gates,
    load_eligibility,
)

USER = "fixture-user"
TODAY = date(2026, 6, 15)
HOME = {"home_state": "WA", "home_country": "US", "remote_ok": True}


def _cli(capsys, argv):
    code = main_cli(argv)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def _seed(capsys, journal):
    code, out = _cli(capsys, ["journal", USER, "--set", json.dumps(journal)])
    assert code == 0, out
    return out


def _job(**extra):
    job = {
        "title": "Platform Engineer",
        "company": "Example Org",
        "url": "https://jobs.example.test/role",
        "description": (
            "Example Org is hiring a platform engineer to run the internal "
            "platform. You will own upgrade policy and write the deploy "
            "runbooks."
        ),
    }
    job.update(extra)
    return job


def _unpack_eligibility(result):
    if isinstance(result, tuple) and len(result) == 2:
        config, notes = result
        if isinstance(config, dict) and "setting_notes" in config:
            return config, list(config.get("setting_notes") or [])
        return config, list(notes or [])
    if isinstance(result, dict):
        return result, list(result.get("setting_notes") or [])
    raise AssertionError(f"unexpected load_eligibility result: {result!r}")


def _find_location_check(result):
    if isinstance(result, dict):
        if "checks" in result and isinstance(result["checks"], list):
            for check in result["checks"]:
                if isinstance(check, dict) and check.get("id") == "location":
                    return check
                if isinstance(check, dict) and check.get("name") == "location":
                    return check
        if "location" in result and isinstance(result["location"], dict):
            return result["location"]
        for value in result.values():
            found = _find_location_check(value)
            if found is not None:
                return found
    if isinstance(result, (list, tuple)):
        for item in result:
            found = _find_location_check(item)
            if found is not None:
                return found
    return None


def _location_status(result):
    check = _find_location_check(result)
    assert check is not None, f"no location check in {result!r}"
    for key in ("status", "result", "state"):
        if key in check:
            return str(check[key]).lower()
    if "passed" in check:
        return "pass" if check["passed"] else "fail"
    if "ok" in check:
        return "pass" if check["ok"] else "fail"
    raise AssertionError(f"cannot determine location status from {check!r}")


def _location_detail(result):
    check = _find_location_check(result)
    assert check is not None, f"no location check in {result!r}"
    for key in ("detail", "details", "message", "reason", "note"):
        if check.get(key):
            return str(check[key])
    return json.dumps(check, default=str)


def _evaluate(journal, job):
    return evaluate_gates(journal, job, today=TODAY)


def _assert_location(journal, job, expected):
    result = _evaluate(journal, job)
    status = _location_status(result)
    assert status == expected, f"expected {expected}, got {status}: {result!r}"
    return result


DEFAULTS = {
    "company_cap": DEFAULT_COMPANY_CAP,
    "company_window_days": DEFAULT_COMPANY_WINDOW_DAYS,
    "posting_warn_days": DEFAULT_POSTING_WARN_DAYS,
    "posting_fail_days": DEFAULT_POSTING_FAIL_DAYS,
    "pack_warn_days": DEFAULT_PACK_WARN_DAYS,
    "pack_fail_days": DEFAULT_PACK_FAIL_DAYS,
}


@pytest.mark.parametrize("key", list(DEFAULTS))
@pytest.mark.parametrize("value", [-1, "-3"])
def test_b0003_negative_numeric_settings_use_default(key, value):
    config, notes = _unpack_eligibility(
        load_eligibility({"eligibility": {key: value}})
    )
    assert config[key] == DEFAULTS[key]
    assert any(key in note and "negative" in note for note in notes), notes


@pytest.mark.parametrize("value", [0, "0"])
def test_b0003_zero_company_cap_stays_zero(capsys, value):
    config, notes = _unpack_eligibility(
        load_eligibility({"eligibility": {"company_cap": value}})
    )
    assert config["company_cap"] == 0
    assert not any("company_cap" in note for note in notes), notes


def test_b0003_cli_negative_company_cap_note(capsys):
    _seed(capsys, {"eligibility": {**HOME, "company_cap": -5}})
    code, out = _cli(capsys, ["gate", USER, "--job", json.dumps(_job())])
    assert "note: company_cap=-5 is negative" in out


@pytest.mark.parametrize(
    "location",
    [
        {"city": "Austin", "state": "TX"},
        {"state": "CA"},
        {"address": {"addressLocality": "Austin", "addressRegion": "TX"}},
        [{"city": "Austin", "state": "TX"}],
        ["Austin", "TX"],
    ],
)
def test_b0004_structured_locations_fail(location):
    _assert_location({"eligibility": HOME}, _job(location=location), "fail")


def test_b0004_structured_location_home_state_passes():
    _assert_location(
        {"eligibility": HOME}, _job(location={"state": "WA"}), "pass"
    )


def test_b0004_structured_location_remote_foreign_country_fails():
    _assert_location(
        {"eligibility": HOME},
        _job(location={"country": "Canada", "remote": True}),
        "fail",
    )


@pytest.mark.parametrize("location", [{"foo": 1}, {}])
def test_b0004_unrecognized_structured_location_fails(location):
    result = _assert_location(
        {"eligibility": HOME}, _job(location=location), "fail"
    )
    assert "structured location" in _location_detail(result)


def test_b0004_cli_structured_location_fails(capsys):
    _seed(capsys, {"eligibility": HOME})
    code, out = _cli(
        capsys,
        ["gate", USER, "--job", json.dumps(_job(location={"state": "CA"}))],
    )
    assert code == 1
    assert "location: FAIL" in out


@pytest.mark.parametrize(
    "location",
    [
        "Remote - Canada",
        "Remote (EMEA)",
        "Remote, United Kingdom",
        "Remote - EU",
        "Remote - UK",
        "Remote - Europe",
        "Remote - APAC",
        "Remote - LATAM",
        "Remote - Germany",
        "Remote - Australia",
        "Remote - India",
        {"country": "Canada", "remote": True},
        "Canada",
        "Toronto, Canada",
    ],
)
def test_b0005_foreign_locations_fail(location):
    _assert_location({"eligibility": HOME}, _job(location=location), "fail")


@pytest.mark.parametrize(
    "location",
    [
        "Remote",
        "Remote (US)",
        "US Remote",
        "Remote - US",
        "Remote - WA",
        "Remote - US or Canada",
    ],
)
def test_b0005_us_remote_locations_pass(location):
    _assert_location({"eligibility": HOME}, _job(location=location), "pass")


def test_b0005_no_eligibility_remote_canada_warns():
    _assert_location({}, _job(location="Remote - Canada"), "warn")


def test_b0005_no_eligibility_plain_remote_skips():
    _assert_location({}, _job(location="Remote"), "skip")


def test_b0005_cli_remote_canada_fails(capsys):
    _seed(capsys, {"eligibility": HOME})
    code, out = _cli(
        capsys,
        [
            "gate",
            USER,
            "--job",
            json.dumps(_job(location="Remote - Canada")),
        ],
    )
    assert code == 1
    assert "location: FAIL" in out


def test_b0005_cli_remote_us_passes(capsys):
    _seed(capsys, {"eligibility": HOME})
    code, out = _cli(
        capsys,
        ["gate", USER, "--job", json.dumps(_job(location="Remote (US)"))],
    )
    assert code == 0


def _seed_pipeline(capsys):
    _seed(
        capsys,
        {
            "experiences": [
                {
                    "title": "Platform Engineer",
                    "company": "Example Org",
                    "description": "Shipped the internal platform.",
                }
            ],
            "eligibility": HOME,
            "fill_packs": [
                {"id": "pack1", "created_at": "2026-06-10", "slots": []}
            ],
        },
    )


def _ineligible_job():
    return _job(location="US, CA, Remote")


def _get_journal(capsys):
    code, out = _cli(capsys, ["journal", USER, "--get"])
    assert code == 0, out
    return json.loads(out)


@pytest.fixture(autouse=True)
def _no_ollama(monkeypatch):
    monkeypatch.setenv("USE_OLLAMA", "false")


def test_b0006_intake_override(capsys):
    _seed_pipeline(capsys)
    job_json = json.dumps(_ineligible_job())
    code, out = _cli(
        capsys, ["job", "intake", USER, "--job", job_json, "--track"]
    )
    assert code == 1
    assert "location: FAIL" in out
    journal = _get_journal(capsys)
    assert not journal.get("applications"), journal

    code, out = _cli(
        capsys,
        ["job", "intake", USER, "--job", job_json, "--track", "--override"],
    )
    assert code == 0
    assert "override: --override set" in out


def test_b0006_tailor_override(capsys, tmp_path):
    _seed_pipeline(capsys)
    job_json = json.dumps(_ineligible_job())
    output = tmp_path / "t"
    code, out = _cli(
        capsys,
        [
            "tailor",
            USER,
            "--job",
            job_json,
            "--output",
            str(output),
            "--skip-preflight",
        ],
    )
    assert code == 1
    assert "location: FAIL" in out
    assert not output.exists()

    code, out = _cli(
        capsys,
        [
            "tailor",
            USER,
            "--job",
            job_json,
            "--output",
            str(output),
            "--skip-preflight",
            "--override",
        ],
    )
    assert code == 0
    assert "override: --override set" in out
    assert (output / "tailored_resume.md").exists()


def test_b0006_prepare_override(capsys, tmp_path):
    _seed_pipeline(capsys)
    job_json = json.dumps(_ineligible_job())
    artifacts = tmp_path / "p"
    code, out = _cli(
        capsys,
        ["prepare", USER, "--job", job_json, "--artifacts-dir", str(artifacts)],
    )
    assert code == 1
    assert "location: FAIL" in out

    code, out = _cli(
        capsys,
        [
            "prepare",
            USER,
            "--job",
            job_json,
            "--artifacts-dir",
            str(artifacts),
            "--override",
        ],
    )
    assert code == 0
    assert "override: --override set" in out


def test_b0006_packs_write_override(capsys, tmp_path):
    _seed_pipeline(capsys)
    job_json = json.dumps(_ineligible_job())
    output = tmp_path / "w"
    code, out = _cli(
        capsys,
        ["packs", "write", USER, "--output", str(output), "--job", job_json],
    )
    assert code == 1
    assert "location: FAIL" in out
    assert not (output / "fill_pack.json").exists()

    code, out = _cli(
        capsys,
        [
            "packs",
            "write",
            USER,
            "--output",
            str(output),
            "--job",
            job_json,
            "--override",
        ],
    )
    assert code == 0
    assert "override: --override set" in out
    assert (output / "fill_pack.json").exists()


def test_b0008_gate_artifacts_directory_fails(capsys, tmp_path):
    _seed(capsys, {"eligibility": HOME})
    artifacts = tmp_path / "artifacts"
    (artifacts / "fill_pack.json").mkdir(parents=True)
    code, out = _cli(
        capsys,
        ["gate", USER, "--job", json.dumps(_job()), "--artifacts", str(artifacts)],
    )
    assert code == 1
    assert "FAIL:" in out
    assert "not a regular file" in out


def test_b0008_gate_artifacts_dangling_symlink_fails(capsys, tmp_path):
    _seed(capsys, {"eligibility": HOME})
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    os.symlink(artifacts / "missing.json", artifacts / "fill_pack.json")
    code, out = _cli(
        capsys,
        ["gate", USER, "--job", json.dumps(_job()), "--artifacts", str(artifacts)],
    )
    assert code == 1
    assert "dangling symlink" in out


def test_b0008_gate_artifacts_absent_passes(capsys, tmp_path):
    _seed(capsys, {"eligibility": HOME})
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    code, out = _cli(
        capsys,
        ["gate", USER, "--job", json.dumps(_job()), "--artifacts", str(artifacts)],
    )
    assert code == 0, out


def test_b0008_gate_artifacts_symlink_to_fresh_file_passes(capsys, tmp_path):
    _seed(capsys, {"eligibility": HOME})
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    target = tmp_path / "real_fill_pack.json"
    target.write_text(
        json.dumps({"id": "pack1", "created_at": datetime.now(timezone.utc).date().isoformat(), "slots": []})
    )
    os.symlink(target, artifacts / "fill_pack.json")
    code, out = _cli(
        capsys,
        ["gate", USER, "--job", json.dumps(_job()), "--artifacts", str(artifacts)],
    )
    assert code == 0, out


def _assert_truncated_note(value):
    _, notes = _unpack_eligibility(
        load_eligibility({"eligibility": {"company_cap": value}})
    )
    assert notes, "expected a setting note"
    note = next((n for n in notes if "company_cap=" in n), None)
    assert note is not None, notes
    echoed = note.split("company_cap=", 1)[1].rsplit(" is ", 1)[0]
    assert len(echoed) <= 103, echoed
    assert echoed.endswith("..."), echoed


def test_b0008_truncation_non_numeric_company_cap():
    _assert_truncated_note("x" * 200)


def test_b0008_truncation_negative_string_company_cap():
    _assert_truncated_note("-" + "9" * 200)


@pytest.mark.parametrize("location", [
    "Remote (US or Canada)",
    "Remote - Canada or US",
    "Remote - Canada or USA",
    "Remote - Canada/US",
    "Remote (Canada, US)",
    "Remote - Canada & US",
    "Remote, Canada and United States",
    "Remote - UK or US",
    "Remote - India or USA",
    "Remote - EMEA or US",
    "Remote (US, Canada, UK)",
    "Remote - North America (US and Canada)",
    "Remote - Canada, United States",
])
def test_b0005_multi_country_remote_naming_us_passes(location):
    _assert_location({"eligibility": HOME}, _job(location=location), "pass")


def test_b0005_cli_multi_country_remote_passes(capsys):
    _seed(capsys, {"eligibility": HOME})
    exit_code, _output = _cli(capsys, ["gate", USER, "--job", json.dumps(_job(location="Remote - Canada or US"))])
    assert exit_code == 0


@pytest.mark.parametrize("location", [
    "Remote - Canada",
    "Remote (EMEA)",
    "Remote, United Kingdom",
    "Remote - UK",
    "Remote - India",
])
def test_b0005_pure_foreign_remote_still_fails(location):
    _assert_location({"eligibility": HOME}, _job(location=location), "fail")


@pytest.mark.parametrize("location", [
    "Hybrid - Toronto, Canada",
    "Onsite - Vancouver, Canada",
    "Onsite - Canada",
    "Hybrid - UK",
])
def test_b0005_foreign_hybrid_and_onsite_fail(location):
    _assert_location({"eligibility": HOME}, _job(location=location), "fail")


def test_b0005_us_hybrid_still_passes():
    _assert_location({"eligibility": HOME}, _job(location="Hybrid - Seattle, WA"), "pass")


def test_b0005_foreign_onsite_without_preference_warns():
    _assert_location({}, _job(location="Onsite - Canada"), "warn")


def test_b0005_cli_foreign_hybrid_fails(capsys):
    _seed(capsys, {"eligibility": HOME})
    exit_code, output = _cli(capsys, ["gate", USER, "--job", json.dumps(_job(location="Hybrid - Toronto, Canada"))])
    assert exit_code == 1
    assert "location: FAIL" in output
