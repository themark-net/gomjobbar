"""Follow-up skips rejected and withdrawn applications. CLI and unit level.

Sociable: real journal database, real commands, synthetic rows only.

How this fails:
- a submitted row whose outcome is rejected or withdrawn shows up as due.
- a row whose stage is rejected or withdrawn shows up as due.
- an active submitted row past the follow-up window stops showing up as due.
- a row with another outcome (no_response) or a malformed outcome is hidden.
- a closed row with an unreadable submitted_at blocks the follow-up list.

Recovery: fix the follow-up filter in gomjobbar/applications.py, then run again.
Nothing is submitted and nothing is sent.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

import pytest

from gomjobbar.applications import is_closed, is_follow_up_due, list_due_follow_ups
from gomjobbar.cli import main_cli

USER = "fixture-user"
DAY_AFTER = datetime(2026, 2, 5, 8, 0, tzinfo=timezone.utc)


def _row(name: str, **extra: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": f"app_{name}",
        "url": f"https://jobs.example.test/{name}",
        "title": f"Example role {name}",
        "stage": "submitted",
        "submitted_at": "2026-01-30T15:00:00+00:00",
        "follow_up_due": "2026-02-04",
        "followed_up_at": "",
        "updated_at": "2026-01-30T15:00:00+00:00",
    }
    row.update(extra)
    return row


def _url(name: str) -> str:
    return f"url: https://jobs.example.test/{name}"


MIXED = [
    _row("active"),
    _row("rejected", outcome={"status": "rejected", "date": "2026-02-02"}),
    _row("withdrawn", outcome={"status": "withdrawn", "date": "2026-02-01"}),
    _row("rejectedcase", outcome={"status": " Rejected "}),
    _row("rejectedtext", outcome="withdrawn"),
    _row("stagerejected", stage="rejected"),
    _row("stagewithdrawn", stage="withdrawn"),
    _row("noresponse", outcome={"status": "no_response"}),
    _row("badoutcome", outcome={"status": 3}),
    _row("listoutcome", outcome=["rejected"]),
]
CLOSED = {
    "rejected",
    "withdrawn",
    "rejectedcase",
    "rejectedtext",
    "stagerejected",
    "stagewithdrawn",
}
STILL_DUE = {"active", "noresponse", "badoutcome", "listoutcome"}


@pytest.fixture(autouse=True)
def _pacific_display() -> Iterator[None]:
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
def _after_due_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("gomjobbar.applications.utc_now", lambda: DAY_AFTER)


def _cli(capsys: pytest.CaptureFixture[str], argv: list[str]) -> tuple[int, str]:
    code = main_cli(argv)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def _seed(capsys: pytest.CaptureFixture[str], rows: list[dict[str, Any]]) -> None:
    code, out = _cli(capsys, ["journal", USER, "--set", json.dumps({"applications": rows})])
    assert code == 0, out


def _names(rows: list[dict[str, Any]]) -> set[str]:
    return {str(row["id"]).removeprefix("app_") for row in rows}


def test_unit_closed_rows_are_not_due_and_active_rows_are() -> None:
    journal = {"applications": MIXED}
    assert _names(list_due_follow_ups(journal)) == STILL_DUE
    for row in MIXED:
        name = str(row["id"]).removeprefix("app_")
        assert is_closed(row) is (name in CLOSED), name
        assert is_follow_up_due(row) is (name in STILL_DUE), name


def test_unit_closed_row_is_not_due_before_or_after_follow_up_recorded() -> None:
    assert not is_follow_up_due(_row("r", outcome={"status": "rejected"}))
    assert not is_follow_up_due(
        _row("w", outcome={"status": "withdrawn"}, followed_up_at="2026-02-05T00:00:00+00:00")
    )
    assert is_follow_up_due(_row("a"))
    assert not is_closed(_row("none"))
    assert not is_closed(_row("empty", outcome={}))
    assert not is_closed(_row("null", outcome=None))


def test_cli_follow_up_lists_active_rows_and_skips_rejected_and_withdrawn(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(capsys, MIXED)
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    for name in STILL_DUE:
        assert _url(name) in out, name
    for name in CLOSED:
        assert _url(name) not in out, name

    code, out = _cli(capsys, ["applications", "follow-up", USER, "--due"])
    assert code == 0, out
    assert _url("active") in out
    assert _url("rejected") not in out
    assert _url("withdrawn") not in out


def test_cli_follow_up_says_none_due_when_every_due_row_is_closed(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(capsys, [row for row in MIXED if str(row["id"]).removeprefix("app_") in CLOSED])
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    assert "No follow-ups due." in out


def test_cli_closed_row_with_bad_submitted_at_does_not_block_follow_up(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(
        capsys,
        [
            _row("active"),
            _row("rejected", submitted_at="not a date", outcome={"status": "rejected"}),
        ],
    )
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 0, out
    assert _url("active") in out
    assert _url("rejected") not in out


def test_cli_follow_up_still_fails_on_active_row_with_bad_submitted_at(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed(capsys, [_row("active", submitted_at="not a date")])
    code, out = _cli(capsys, ["applications", "follow-up", USER])
    assert code == 1, out
