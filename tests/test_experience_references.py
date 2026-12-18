"""Structured references on experience documents.

How this fails:
- A reference with a bad URL, a missing title, or an unknown type validates as ok.
- A reference on a skill, project, or experience is dropped on JournalData write-back.
- A document without references stops validating.
- The privacy scan no longer runs over reference text.

Recovery: keep references optional and additive, check the raw lists before
pydantic parses them, and reject unknown types, keys, and non-http URLs.
Nothing is submitted.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from gomjobbar.cli import main_cli
from gomjobbar.experience_schema import REFERENCE_TYPES, validate_experience_document, validate_experience_file
from gomjobbar.models import JournalData

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "skills/experience-capture/fixtures/example.json"

PR = {
    "type": "pr",
    "title": "example/tools#12: add a retry",
    "url": "https://example.com/example/tools/pull/12",
    "handle": "@alex-example",
    "version": "1.2.0",
    "summary": "Added a retry to the example tool.",
    "date": "2026-10-01",
}


def _doc() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_reference_types_are_the_closed_list() -> None:
    assert REFERENCE_TYPES == {"pr", "repo", "readme", "release", "doc", "url"}


def test_document_without_references_still_valid_and_round_trips() -> None:
    raw = _doc()
    assert "references" not in raw
    assert validate_experience_document(raw)["ok"] is True
    restored = JournalData.from_dict("alex-example", raw).to_dict()
    assert restored["references"] == []


@pytest.mark.parametrize("place", ["top", "skill", "project", "experience"])
def test_valid_references_pass_and_survive_round_trip(place: str) -> None:
    raw = _doc()
    if place == "top":
        raw["references"] = [copy.deepcopy(PR)]
    elif place == "skill":
        raw["skills"][2]["references"] = [copy.deepcopy(PR)]
    elif place == "project":
        raw["projects"][0]["references"] = [copy.deepcopy(PR)]
    else:
        raw["experiences"][0]["references"] = [copy.deepcopy(PR)]
    checked = validate_experience_document(raw)
    assert checked["ok"] is True, checked
    restored = JournalData.from_dict("alex-example", raw).to_dict()
    if place == "top":
        got = restored["references"]
    elif place == "skill":
        got = restored["skills"][2]["references"]
    elif place == "project":
        got = restored["projects"][0]["references"]
    else:
        got = restored["experiences"][0]["references"]
    assert got == [PR]


def _errors(raw: dict) -> str:
    checked = validate_experience_document(raw)
    assert checked["ok"] is False, checked
    return " ".join(checked["errors"])


@pytest.mark.parametrize(
    "url",
    ["", "example.com/pull/12", "ftp://example.com/x", "https://", "javascript:alert(1)", "https://exa mple.com/x"],
)
def test_bad_url_is_rejected(url: str) -> None:
    raw = _doc()
    raw["references"] = [{**PR, "url": url}]
    assert "url must be an http or https URL" in _errors(raw)


def test_missing_url_is_rejected() -> None:
    raw = _doc()
    ref = {k: v for k, v in PR.items() if k != "url"}
    raw["references"] = [ref]
    assert "url must be an http or https URL" in _errors(raw)


@pytest.mark.parametrize("title", [None, "", "   "])
def test_missing_title_is_rejected(title) -> None:
    raw = _doc()
    ref = dict(PR)
    if title is None:
        ref.pop("title")
    else:
        ref["title"] = title
    raw["references"] = [ref]
    assert "title is required" in _errors(raw)


@pytest.mark.parametrize("rtype", ["", "pull-request", "PR", "commit", None])
def test_invalid_type_is_rejected(rtype) -> None:
    raw = _doc()
    ref = dict(PR)
    if rtype is None:
        ref.pop("type")
    else:
        ref["type"] = rtype
    raw["references"] = [ref]
    assert "type must be one of" in _errors(raw)


def test_unknown_key_and_non_string_field_are_rejected() -> None:
    raw = _doc()
    raw["references"] = [{**PR, "autor": "@alex-example"}]
    assert "unknown keys autor" in _errors(raw)
    raw["references"] = [{**PR, "version": 12}]
    assert "version: must be a string" in _errors(raw)


def test_bad_handle_is_rejected_and_plain_handle_is_allowed() -> None:
    raw = _doc()
    raw["references"] = [{**PR, "handle": "not a handle"}]
    assert "handle must be" in _errors(raw)
    raw["references"] = [{**PR, "handle": "alex-example"}]
    assert validate_experience_document(raw)["ok"] is True


def test_references_must_be_a_list_of_objects() -> None:
    raw = _doc()
    raw["skills"][0]["references"] = {"type": "pr"}
    assert "must be a list" in _errors(raw)
    raw = _doc()
    raw["projects"][0]["references"] = ["https://example.com"]
    assert "must be an object" in _errors(raw)


def test_privacy_scan_still_covers_reference_text(tmp_path: Path) -> None:
    raw = _doc()
    raw["references"] = [{**PR, "summary": "The posting asked for prior TS and a current investigation."}]
    path = tmp_path / "refs.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    result = validate_experience_file(path)
    assert result["ok"] is False
    assert any("privacy scan blocked" in err for err in result["errors"])


def test_cli_validate_rejects_bad_reference(tmp_path: Path, capsys) -> None:
    raw = _doc()
    raw["references"] = [{**PR, "url": "not-a-url"}]
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    assert main_cli(["experience", "validate", str(path)]) == 1
    assert "url must be an http or https URL" in capsys.readouterr().out
