"""Decision 0023 — field identity, assumed prefill, latest-value update. No browser."""

from __future__ import annotations

import json

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.db import ExperienceJournalDB
from gomjobbar.field_fills import commit_fields, field_identity, list_fills, match_fields
from gomjobbar.land_api import LandContext, dispatch


def test_fills_help_lists_the_verb(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main_cli(["fills", "--help"])
    assert exc.value.code == 0
    assert "list" in capsys.readouterr().out


def _db() -> ExperienceJournalDB:
    return ExperienceJournalDB(":memory:")


def test_autocomplete_email_is_one_identity_across_labels() -> None:
    a = field_identity({"label": "Email address", "autocomplete": "email", "input_type": "email"})
    b = field_identity({"label": "Work email", "autocomplete": "section-job email", "input_type": "text"})
    assert a == b == "ac:email"


def test_exact_match_prefills_and_edit_updates_latest_only() -> None:
    db = _db()
    first = commit_fields(
        db,
        "u",
        [{"label": "Work authorization", "input_type": "text", "value": "Yes", "mode": "typed", "context": {"url": "https://a.example/1"}}],
    )
    assert first["created"] == 1
    identity = field_identity({"label": "Work authorization", "input_type": "text"})
    proposals = match_fields(list_fills(db.get("u")), [{"label": "Work authorization", "input_type": "text"}])
    assert proposals[0]["mode"] == "exact"
    assert proposals[0]["value"] == "Yes"
    assert proposals[0]["fingerprint"] == identity

    second = commit_fields(
        db,
        "u",
        [{
            "label": "Work authorization",
            "input_type": "text",
            "fingerprint": identity,
            "value": "Authorized to work",
            "previous_value": "Yes",
            "mode": "exact",
            "context": {"url": "https://b.example/2", "host": "b.example", "title": "Role"},
        }],
    )
    assert second["updated"] == 1
    assert second["created"] == 0
    rows = list_fills(db.get("u"))
    assert len(rows) == 1
    assert rows[0]["value"] == "Authorized to work"
    assert rows[0]["versions"][0]["value"] == "Yes"
    assert rows[0]["context"]["host"] == "b.example"


def test_assumed_edit_creates_a_new_entry_and_leaves_the_source() -> None:
    db = _db()
    commit_fields(
        db,
        "u",
        [{"label": "Work authorization", "input_type": "text", "value": "Yes", "mode": "typed"}],
    )
    source = list_fills(db.get("u"))[0]
    page = {"label": "Work authorization status", "input_type": "text"}
    proposals = match_fields(list_fills(db.get("u")), [page])
    assert proposals[0]["mode"] == "assumed"
    assert proposals[0]["value"] == "Yes"
    assert proposals[0]["source_id"] == source["id"]
    assert proposals[0]["fingerprint"] != source["fingerprint"]

    unchanged = commit_fields(
        db,
        "u",
        [{**page, "value": "Yes", "previous_value": "Yes", "mode": "assumed", "source_id": source["id"]}],
    )
    assert unchanged["created"] == 0
    assert list_fills(db.get("u"))[0]["value"] == "Yes"

    edited = commit_fields(
        db,
        "u",
        [{
            **page,
            "value": "US citizen",
            "previous_value": "Yes",
            "mode": "assumed",
            "source_id": source["id"],
            "context": {"url": "https://c.example/job"},
        }],
    )
    assert edited["created"] == 1
    rows = {row["fingerprint"]: row for row in list_fills(db.get("u"))}
    assert rows[source["fingerprint"]]["value"] == "Yes"
    created = rows[proposals[0]["fingerprint"]]
    assert created["value"] == "US citizen"
    assert created["id"] != source["id"]


def test_ambiguous_and_weak_labels_are_not_assumed() -> None:
    db = _db()
    commit_fields(
        db,
        "u",
        [
            {"label": "Work authorization status", "input_type": "text", "value": "Yes", "mode": "typed"},
            {"label": "Work authorization details", "input_type": "text", "value": "Details", "mode": "typed"},
        ],
    )
    fills = list_fills(db.get("u"))
    ambiguous = match_fields(fills, [{"label": "Work authorization", "input_type": "text"}])
    assert ambiguous[0]["mode"] == "none"
    distant = match_fields(fills, [{"label": "Why do you want this role", "input_type": "textarea"}])
    assert distant[0]["mode"] == "none"


def test_dropdown_ids_are_not_stored_or_refilled() -> None:
    db = _db()
    result = commit_fields(
        db,
        "u",
        [{
            "label": "Mobile",
            "input_type": "text",
            "value": "5de71570f274477ebecabcf64d65cd31",
            "mode": "typed",
        }],
    )
    assert result["created"] == 0
    words = commit_fields(
        db,
        "u",
        [{"label": "Phone device type", "input_type": "select", "value": "Mobile", "mode": "typed"}],
    )
    assert words["created"] == 1
    db.insert_or_update("u", {
        "field_fills": [{
            "id": "fld_old",
            "fingerprint": field_identity({"label": "Select One", "input_type": "select"}),
            "label": "Select One",
            "value": "f849e708faa910de7f86ee0486b8002c",
        }]
    })
    proposals = match_fields(
        list_fills(db.get("u")),
        [{"label": "Select One", "input_type": "select"}],
    )
    assert proposals[0]["mode"] == "none"
    assert proposals[0]["value"] == ""


def test_password_and_empty_are_not_stored() -> None:
    db = _db()
    result = commit_fields(
        db,
        "u",
        [
            {"label": "Password", "input_type": "password", "value": "hunter2", "mode": "typed"},
            {"label": "Account password", "input_type": "text", "value": "hunter2", "mode": "typed"},
            {"label": "Preferred name", "input_type": "text", "value": "   ", "mode": "typed"},
        ],
    )
    assert result["created"] == 0
    assert list_fills(db.get("u")) == []


def test_dispatch_match_and_commit_require_token() -> None:
    db = _db()
    ctx = LandContext(db=db, user_key="u", token="test-token")
    denied, _, body = dispatch(
        ctx,
        method="POST",
        path="/fills/commit",
        headers={},
        body=json.dumps({"observations": [{"label": "City", "input_type": "text", "value": "Oakland", "mode": "typed"}]}).encode(),
    )
    assert denied == 401
    assert list_fills(db.get("u")) == []

    status, _, raw = dispatch(
        ctx,
        method="POST",
        path="/fills/commit",
        headers={"Authorization": "Bearer test-token"},
        body=json.dumps(
            {"observations": [{"label": "City", "input_type": "text", "value": "Oakland", "mode": "typed"}]}
        ).encode(),
    )
    assert status == 200
    assert json.loads(raw.decode())["created"] == 1
    match_status, _, match_raw = dispatch(
        ctx,
        method="POST",
        path="/fills/match",
        headers={"Authorization": "Bearer test-token"},
        body=json.dumps({"fields": [{"label": "City", "input_type": "text"}]}).encode(),
    )
    assert match_status == 200
    proposal = json.loads(match_raw.decode())["fills"][0]
    assert proposal["mode"] == "exact"
    assert proposal["value"] == "Oakland"
