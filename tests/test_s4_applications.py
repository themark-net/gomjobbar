"""S4 application list and 5-day follow-up. CLI against a temp journal.

Sociable: real journal database, real commands. No network and no sleep.

How this fails:
- track writes a row the list command does not show, or drops the rest of the journal.
- submitted_at is stored but follow_up_due is not five local calendar days later.
- follow-up lists a row the day before the due date, or hides it on and after that date.
- followed-up removes the row from the application list or changes the stage.
- a dismissed or not-yet-submitted row shows up as due.
- a missing journal, a bad URL, an unknown stage, or an untracked job exits 0
  or prints no recovery hint.

Recovery: fix the journal row or the command, then run it again.
Nothing is submitted and nothing is sent.
"""

from __future__ import annotations

import json
import os
import socket
import time
from collections.abc import Iterator
from datetime import datetime, timezone

import pytest

from gomjobbar.cli import main_cli

USER = "fixture-user"
OPEN_URL = "https://jobs.example.test/open"
DUE_URL = "https://jobs.example.test/due"
DISMISSED_URL = "https://jobs.example.test/dismissed"
SUBMITTED = datetime(2026, 1, 30, 15, 0, tzinfo=timezone.utc)
DAY_BEFORE = datetime(2026, 2, 3, 23, 59, tzinfo=timezone.utc)
DUE_DAY = datetime(2026, 2, 4, 8, 0, tzinfo=timezone.utc)
DAY_AFTER = datetime(2026, 2, 5, 8, 0, tzinfo=timezone.utc)
DUE_DATE = "2026-02-04"


@pytest.fixture(autouse=True)
def _pacific_display() -> Iterator[None]:
    """Render follow-up stamps in a fixed zone, then put the process zone back."""
    previous = os.environ.get("TZ")
    os.environ["TZ"] = "America/Los_Angeles"
    time.tzset()
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = previous
        time.tzset()


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """A follow-up command that opens a socket is submitting or fetching."""

    def blocked(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("application command opened a network connection")

    monkeypatch.setattr(socket, "create_connection", blocked)


def _freeze(monkeypatch: pytest.MonkeyPatch, moment: datetime) -> None:
    monkeypatch.setattr("gomjobbar.applications.utc_now", lambda: moment)


def _cli(capsys: pytest.CaptureFixture[str], argv: list[str]) -> tuple[int, str]:
    code = main_cli(argv)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def _seed(capsys: pytest.CaptureFixture[str], payload: dict | None = None) -> None:
    body = payload if payload is not None else {
        "experiences": [{"title": "Platform Engineer", "company": "Harbor Labs"}]
    }
    code, out = _cli(capsys, ["journal", USER, "--set", json.dumps(body)])
    assert code == 0, out


def _journal(capsys: pytest.CaptureFixture[str]) -> dict:
    code, out = _cli(capsys, ["journal", USER, "--get"])
    assert code == 0, out
    return json.loads(out)


def _track(capsys: pytest.CaptureFixture[str], url: str, title: str) -> tuple[int, str]:
    return _cli(capsys, ["applications", "track", USER, "--url", url, "--title", title])


def test_applications_list_shows_a_tracked_job(capsys: pytest.CaptureFixture[str]) -> None:
    _seed(capsys)
    code, out = _track(capsys, OPEN_URL, "Staff Platform Engineer")
    assert code == 0, out
    assert "Nothing was submitted." in out

    code, out = _cli(capsys, ["applications", "list", USER])
    assert code == 0, out
    assert "title: Staff Platform Engineer" in out
    assert "stage: tracked" in out
    assert f"url: {OPEN_URL}" in out
    assert "submitted_at:" not in out
    assert "follow_up_due:" not in out
    assert "followed_up_at:" not in out

    stored = _journal(capsys)
    assert stored["experiences"][0]["title"] == "Platform Engineer"
    assert stored["applications"][0]["url"] == OPEN_URL
    assert stored["applications"][0]["stage"] == "tracked"


def test_submitted_row_is_due_on_day_five_and_clears_after_followed_up(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed(capsys)
    _freeze(monkeypatch, SUBMITTED)
    code, out = _track(capsys, DUE_URL, "Staff Platform Engineer")
    assert code == 0, out
    code, out = _cli(capsys, ["applications", "stage", USER, "--url", DUE_URL, "--stage", "submitted"])
    assert code == 0, out
    assert "Recorded locally as submitted. Nothing was submitted." in out
    assert "stage: submitted" in out
    assert f"follow_up_due: {DUE_DATE} PST" in out
    assert "submitted_at: 2026-01-30 07:00 PST" in out

    stored = _journal(capsys)
    row = stored["applications"][0]
    assert row["submitted_at"].startswith("2026-01-30")
    assert row["follow_up_due"] == DUE_DATE
    assert row.get("followed_up_at", "") == ""

    _freeze(monkeypatch, DAY_BEFORE)
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    assert "No follow-ups due." in out
    assert DUE_URL not in out

    _freeze(monkeypatch, DUE_DAY)
    code, out = _cli(capsys, ["applications", "follow-up", USER, "--due"])
    assert code == 0, out
    assert f"url: {DUE_URL}" in out
    assert f"follow_up_due: {DUE_DATE} PST" in out
    assert "stage: submitted" in out
    assert "Nothing was sent." in out

    _freeze(monkeypatch, DAY_AFTER)
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    assert f"url: {DUE_URL}" in out

    code, out = _cli(capsys, ["applications", "followed-up", USER, "--url", DUE_URL])
    assert code == 0, out
    assert "stage: submitted" in out
    assert "followed_up_at: 2026-02-05 00:00 PST" in out
    assert "Nothing was sent." in out

    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    assert "No follow-ups due." in out
    assert DUE_URL not in out

    code, out = _cli(capsys, ["applications", "list", USER])
    assert code == 0, out
    assert f"url: {DUE_URL}" in out
    assert "stage: submitted" in out
    assert "followed_up_at: 2026-02-05 00:00 PST" in out
    stored = _journal(capsys)
    assert stored["applications"][0]["stage"] == "submitted"
    assert stored["applications"][0]["followed_up_at"].startswith("2026-02-05")


def test_dismissed_and_unsubmitted_rows_are_not_due(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed(capsys)
    _freeze(monkeypatch, SUBMITTED)
    assert _track(capsys, OPEN_URL, "Open role")[0] == 0
    assert _track(capsys, DUE_URL, "Due role")[0] == 0
    assert _track(capsys, DISMISSED_URL, "Dismissed role")[0] == 0
    assert _cli(capsys, ["applications", "stage", USER, "--url", DUE_URL, "--stage", "submitted"])[0] == 0
    assert _cli(capsys, ["applications", "stage", USER, "--url", DISMISSED_URL, "--stage", "submitted"])[0] == 0
    code, out = _cli(capsys, ["applications", "stage", USER, "--url", DISMISSED_URL, "--stage", "dismissed"])
    assert code == 0, out
    assert "Nothing was submitted." in out

    _freeze(monkeypatch, DAY_AFTER)
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    assert f"url: {DUE_URL}" in out
    assert OPEN_URL not in out
    assert DISMISSED_URL not in out

    code, out = _cli(capsys, ["applications", "list", USER])
    assert code == 0, out
    assert f"url: {DUE_URL}" in out
    assert f"url: {OPEN_URL}" in out
    assert "stage: tracked" in out
    assert DISMISSED_URL not in out


def test_list_keeps_a_stored_due_date_and_fills_a_missing_one_locally(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed(
        capsys,
        {
            "applications": [
                {
                    "id": "app_offset",
                    "url": "https://jobs.example.test/offset",
                    "title": "Offset role",
                    "stage": "submitted",
                    "submitted_at": "2026-01-30T20:00:00-08:00",
                    "updated_at": "2026-01-31T04:00:00+00:00",
                },
                {
                    "id": "app_stable",
                    "url": "https://jobs.example.test/stable",
                    "title": "Stable role",
                    "stage": "submitted",
                    "submitted_at": "2026-01-30T15:00:00+00:00",
                    "follow_up_due": "2026-03-01",
                    "updated_at": "2026-01-30T15:00:00+00:00",
                },
                {
                    "id": "app_plain",
                    "url": "https://jobs.example.test/plain",
                    "title": "Plain role",
                    "stage": "tracked",
                    "submitted_at": "",
                    "follow_up_due": "2026-02-01",
                    "updated_at": "2026-01-01T00:00:00+00:00",
                },
            ]
        },
    )
    code, out = _cli(capsys, ["applications", "list", USER])
    assert code == 0, out
    assert "url: https://jobs.example.test/offset" in out
    assert "follow_up_due: 2026-02-04 PST" in out
    assert "url: https://jobs.example.test/stable" in out
    assert "follow_up_due: 2026-03-01 PST" in out
    assert "url: https://jobs.example.test/plain" in out
    assert "follow_up_due: 2026-02-01 PST" in out

    stored = _journal(capsys)
    offset = next(row for row in stored["applications"] if row["id"] == "app_offset")
    assert "follow_up_due" not in offset

    _freeze(monkeypatch, DAY_AFTER)
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    assert "url: https://jobs.example.test/offset" in out
    assert "https://jobs.example.test/stable" not in out
    assert "https://jobs.example.test/plain" not in out


def test_missing_journal_and_bad_stage_exit_with_a_recovery_hint(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, out = _cli(capsys, ["applications", "list", USER])
    assert code != 0
    assert "Recovery:" in out
    assert "Nothing was submitted." in out

    code, out = _cli(capsys, ["applications", "track", USER, "--url", OPEN_URL, "--title", "Staff role"])
    assert code != 0
    assert "Recovery:" in out
    code, out = _cli(capsys, ["journal", USER, "--get"])
    assert "No journal found." in out

    code, out = _cli(capsys, ["applications", "stage", USER, "--url", OPEN_URL, "--stage", "submitted"])
    assert code != 0
    assert "Recovery:" in out
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code != 0
    assert "Recovery:" in out
    code, out = _cli(capsys, ["applications", "followed-up", USER, "--url", OPEN_URL])
    assert code != 0
    assert "Recovery:" in out

    _seed(capsys)
    code, out = _cli(capsys, ["applications", "follow-up", USER, "--due"])
    assert code == 0, out
    assert "No follow-ups due." in out

    code, out = _cli(capsys, ["applications", "stage", USER, "--url", OPEN_URL, "--stage", "submitted"])
    assert code != 0
    assert "Recovery:" in out
    assert "track" in out
    assert _journal(capsys).get("applications") in (None, [])

    code, out = _cli(capsys, ["applications", "track", USER, "--url", "not-a-url", "--title", "Nope"])
    assert code != 0
    assert "Recovery:" in out
    assert "http" in out

    code, out = _cli(capsys, ["applications", "stage", USER, "--url", "not-a-url", "--stage", "ready"])
    assert code != 0
    assert "Recovery:" in out

    code, out = _cli(
        capsys,
        ["applications", "stage", USER, "--url", OPEN_URL, "--stage", "applied"],
    )
    assert code != 0
    assert "Recovery:" in out
    assert "submitted" in out
    assert _journal(capsys).get("applications") in (None, [])

    assert _track(capsys, OPEN_URL, "Open role")[0] == 0
    code, out = _cli(capsys, ["applications", "followed-up", USER, "--url", OPEN_URL])
    assert code != 0
    assert "Recovery:" in out
    assert "does not submit" in out
    stored = _journal(capsys)
    assert stored["applications"][0]["stage"] == "tracked"
    assert stored["applications"][0].get("followed_up_at", "") == ""

    code, out = _cli(capsys, ["applications", "followed-up", USER, "--url", "https://jobs.example.test/missing"])
    assert code != 0
    assert "Recovery:" in out


def test_follow_up_stamps_use_utc_when_that_is_the_local_zone(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same UTC instant renders as UTC when that is the local zone. Storage stays UTC."""
    os.environ["TZ"] = "UTC"
    time.tzset()
    _seed(capsys)
    _freeze(monkeypatch, SUBMITTED)
    assert _track(capsys, DUE_URL, "Staff Platform Engineer")[0] == 0
    code, out = _cli(capsys, ["applications", "stage", USER, "--url", DUE_URL, "--stage", "submitted"])
    assert code == 0, out
    assert "submitted_at: 2026-01-30 15:00 UTC" in out
    assert f"follow_up_due: {DUE_DATE} UTC" in out
    stored = _journal(capsys)["applications"][0]
    assert stored["submitted_at"].startswith("2026-01-30T15:00:00")
    assert stored["follow_up_due"] == DUE_DATE


def test_unparseable_submitted_at_is_reported_on_list_and_follow_up(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A bad submitted_at is an error. It is not treated as never due.

    How this fails: list or follow-up exits 0 and prints no recovery.
    Recovery: store YYYY-MM-DD or an ISO timestamp, then run the command again.
    """
    _seed(
        capsys,
        {
            "applications": [
                {
                    "id": "app_bad",
                    "url": "https://jobs.example.test/bad",
                    "title": "Bad stamp",
                    "stage": "submitted",
                    "submitted_at": "not-a-date",
                    "updated_at": "2026-01-30T15:00:00+00:00",
                }
            ]
        },
    )
    code, out = _cli(capsys, ["applications", "list", USER])
    assert code == 1
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert out.count("title: Bad stamp") == 1
    assert out.count("not-a-date") == 1
    assert "No applications." not in out

    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 1
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert out.count("title: Bad stamp") == 1
    assert out.count("not-a-date") == 1
    assert "No follow-ups due." not in out


def test_marking_submitted_again_starts_a_new_follow_up_cycle(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new submission clears followed_up_at so the row can be due again."""
    _seed(capsys)
    _freeze(monkeypatch, SUBMITTED)
    assert _track(capsys, DUE_URL, "Staff Platform Engineer")[0] == 0
    assert _cli(capsys, ["applications", "stage", USER, "--url", DUE_URL, "--stage", "submitted"])[0] == 0
    _freeze(monkeypatch, DAY_AFTER)
    assert _cli(capsys, ["applications", "followed-up", USER, "--url", DUE_URL])[0] == 0
    assert _journal(capsys)["applications"][0]["followed_up_at"].startswith("2026-02-05")

    _freeze(monkeypatch, SUBMITTED)
    code, out = _cli(capsys, ["applications", "stage", USER, "--url", DUE_URL, "--stage", "submitted"])
    assert code == 0, out
    assert "followed_up_at:" not in out
    stored = _journal(capsys)["applications"][0]
    assert stored["followed_up_at"] == ""
    assert stored["stage"] == "submitted"

    _freeze(monkeypatch, DUE_DAY)
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    assert f"url: {DUE_URL}" in out


MORNING_PST = datetime(2026, 1, 30, 17, 0, tzinfo=timezone.utc)
AFTERNOON_PST = datetime(2026, 1, 31, 1, 30, tzinfo=timezone.utc)
STILL_PREVIOUS_EVENING = datetime(2026, 2, 4, 7, 59, tzinfo=timezone.utc)
LOCAL_DUE_MIDNIGHT = datetime(2026, 2, 4, 8, 0, tzinfo=timezone.utc)


def test_pacific_morning_and_afternoon_share_one_local_due_date(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """09:00 PST and 17:30 PST on the same local day are due on the same local date.

    How this fails: the due date uses the UTC calendar day, so the afternoon
    row lands on the next day. Recovery: convert the timestamp to local before
    adding five days. Storage of submitted_at stays UTC.
    """
    _seed(capsys)
    morning_url = "https://jobs.example.test/morning"
    afternoon_url = "https://jobs.example.test/afternoon"

    _freeze(monkeypatch, MORNING_PST)
    assert _track(capsys, morning_url, "Morning role")[0] == 0
    code, out = _cli(capsys, ["applications", "stage", USER, "--url", morning_url, "--stage", "submitted"])
    assert code == 0, out
    assert "submitted_at: 2026-01-30 09:00 PST" in out
    assert "follow_up_due: 2026-02-04 PST" in out

    _freeze(monkeypatch, AFTERNOON_PST)
    assert _track(capsys, afternoon_url, "Afternoon role")[0] == 0
    code, out = _cli(capsys, ["applications", "stage", USER, "--url", afternoon_url, "--stage", "submitted"])
    assert code == 0, out
    assert "submitted_at: 2026-01-30 17:30 PST" in out
    assert "follow_up_due: 2026-02-04 PST" in out

    stored = _journal(capsys)["applications"]
    by_url = {row["url"]: row for row in stored}
    assert by_url[morning_url]["follow_up_due"] == "2026-02-04"
    assert by_url[afternoon_url]["follow_up_due"] == "2026-02-04"
    assert by_url[afternoon_url]["submitted_at"].startswith("2026-01-31T01:30:00")


def test_follow_up_becomes_due_at_local_midnight_not_utc_midnight(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """23:59 PST is still the day before. 00:00 PST is the due local day."""
    _seed(capsys)
    _freeze(monkeypatch, SUBMITTED)
    assert _track(capsys, DUE_URL, "Staff Platform Engineer")[0] == 0
    assert _cli(capsys, ["applications", "stage", USER, "--url", DUE_URL, "--stage", "submitted"])[0] == 0

    _freeze(monkeypatch, STILL_PREVIOUS_EVENING)
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    assert "No follow-ups due." in out
    assert DUE_URL not in out

    _freeze(monkeypatch, LOCAL_DUE_MIDNIGHT)
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    assert f"url: {DUE_URL}" in out
    assert "follow_up_due: 2026-02-04 PST" in out
