"""Tracked jobs, skill pins, inbox leaving. No browser."""

from __future__ import annotations

import json

from gomjobbar.applications import list_applications, record_fill_page, track_job
from gomjobbar.capture import inbox_snapshot
from gomjobbar.db import ExperienceJournalDB
from gomjobbar.land_api import LandContext, dispatch
from gomjobbar.skill_match import journal_skill_match, pin_skill


def _post(ctx: LandContext, path: str, payload: dict) -> tuple[int, dict]:
    status, _hdrs, body = dispatch(
        ctx,
        method="POST",
        path=path,
        headers={"Authorization": "Bearer test-token", "Content-Type": "application/json"},
        body=json.dumps(payload).encode(),
    )
    return status, json.loads(body.decode())


def test_pin_collapses_a_longer_name_onto_the_skill() -> None:
    db = ExperienceJournalDB(":memory:")
    created = pin_skill(db, "u", "Kubernetes")
    assert created["created"] is True
    alias = pin_skill(db, "u", "Kubernetes administration")
    assert alias["created"] is False
    assert alias["skill"] == "Kubernetes"
    assert alias["alias"] == "Kubernetes administration"
    skills = (db.get("u") or {}).get("skills") or []
    assert skills[0]["aliases"] == ["Kubernetes administration"]
    match = journal_skill_match(db.get("u"), "Experience with Kubernetes administration required.")
    assert match["matched_count"] == 1
    assert match["pins"][0]["pinned"] == "yes"


def test_known_phrase_is_absorbed_and_not_asked() -> None:
    from gomjobbar.skill_match import absorb_known_phrases

    db = ExperienceJournalDB(":memory:")
    pin_skill(db, "u", "Kubernetes")
    text = "Skills\n- Kubernetes administration\n- Quantum basket weaving"
    added = absorb_known_phrases(db, "u", text)
    assert added == 1
    aliases = (db.get("u") or {})["skills"][0]["aliases"]
    assert aliases == ["Kubernetes administration"]
    asks = [pin["name"] for pin in journal_skill_match(db.get("u"), text)["asks"]]
    assert "Quantum basket weaving" in asks
    assert "Kubernetes administration" not in asks


def test_java_is_not_an_alias_of_javascript() -> None:
    db = ExperienceJournalDB(":memory:")
    pin_skill(db, "u", "JavaScript")
    created = pin_skill(db, "u", "Java")
    assert created["created"] is True
    assert created["skill"] == "Java"


def test_track_and_dismiss_leave_the_inbox() -> None:
    db = ExperienceJournalDB(":memory:")
    url = "https://www.indeed.com/viewjob?jk=abc"
    journal = {"raw_catches": [{"subject": "Role", "body": url}]}
    db.insert_or_update("u", journal)
    assert inbox_snapshot(db.get("u"))["jobs"]
    track_job(db, "u", url=url, title="Staff role")
    assert inbox_snapshot(db.get("u"))["jobs"] == []
    apps = list_applications(db.get("u"))
    assert apps[0]["stage"] == "tracked"
    other = "https://boards.greenhouse.io/acme/jobs/9"
    db.insert_or_update("u", {**(db.get("u") or {}), "job_leads": [{"source_url": other, "title": "Other"}]})
    ctx = LandContext(db=db, user_key="u", token="test-token")
    status, body = _post(ctx, "/jobs/dismiss", {"url": other})
    assert status == 200
    assert body["ok"] is True
    assert all(job["url"] != other for job in inbox_snapshot(db.get("u"))["jobs"])
    peek_status, _hdrs, raw = dispatch(
        ctx, method="GET", path="/peek", headers={"Authorization": "Bearer test-token"}
    )
    assert peek_status == 200
    peek = json.loads(raw.decode())
    assert any(app["url"] == url for app in peek["applications"])
    assert all(app["stage"] != "dismissed" for app in peek["applications"])


def test_fill_pages_are_kept_without_submitting() -> None:
    db = ExperienceJournalDB(":memory:")
    ctx = LandContext(db=db, user_key="u", token="test-token")
    status, body = _post(
        ctx,
        "/jobs/pages",
        {
            "url": "https://example.com/jobs/1/apply",
            "page_url": "https://example.com/jobs/1/apply",
            "title": "Apply",
            "fields": [
                {"label": "Email", "value": "a@example.com"},
                {"label": "Phone", "value": ""},
            ],
        },
    )
    assert status == 200
    assert body["stored"] is True
    app = body["application"]
    assert app["stage"] == "filling"
    assert app["pages"][0]["field_count"] == 1
    again = record_fill_page(
        db,
        "u",
        url="https://example.com/jobs/1/apply",
        page_url="https://example.com/jobs/1/apply/step-2",
        title="Experience",
        fields=[{"label": "School", "value": "WGU"}],
    )
    assert again["application"]["stage"] == "filling"
    assert len(again["application"]["pages"]) == 2
    marked = _post(ctx, "/jobs/stage", {"url": "https://example.com/jobs/1/apply", "stage": "submitted"})[1]
    assert marked["application"]["stage"] == "submitted"
    assert marked["application"]["submitted_at"]
    assert marked["application"]["follow_up_due"]
    assert marked["application"]["followed_up_at"] == ""
    stored = next(row for row in (db.get("u") or {})["applications"] if row.get("stage") == "submitted")
    assert stored.get("follow_up_due") == marked["application"]["follow_up_due"]
