"""Experience document schema and privacy scan.

How this fails:
- An old journal with string skills or no projects is rejected.
- New layer, depth, or evidence fields are dropped on JournalData write-back.
- An unknown layer or a negative year is accepted.
- A blocked level term in the fixture still validates as ok.
- `gomjobbar experience validate` writes a journal or exits 0 on a missing file.

Recovery: keep optional fields additive, reject unknown closed-list values,
and scan text before treating a document as saveable. Nothing is submitted.
"""

from __future__ import annotations

import json
from pathlib import Path

from gomjobbar.cli import main_cli
from gomjobbar.experience_schema import (
    SCHEMA_ID,
    scan_experience_text,
    validate_experience_document,
    validate_experience_file,
)
from gomjobbar.models import JournalData

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "skills/experience-capture/fixtures/example.json"


def test_old_journal_without_new_fields_is_valid() -> None:
    data = {"skills": ["Python", "Linux"], "experiences": []}
    checked = validate_experience_document(data)
    assert checked["ok"] is True
    assert checked["errors"] == []
    names = [row["name"] for row in checked["document"]["skills"]]
    assert names == ["Python", "Linux"]
    assert checked["document"]["projects"] == []
    assert checked["document"]["contexts"] == []


def test_extended_fields_survive_journaldata_round_trip() -> None:
    raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    restored = JournalData.from_dict("alex-example", raw).to_dict()
    nfs = next(skill for skill in restored["skills"] if skill["name"] == "NFS")
    assert nfs["layers"] == ["fs"]
    assert nfs["depths"][0]["depth"] == "used"
    assert nfs["depths"][0]["years"] == 8
    assert nfs["adjacency"] == ["NFS -> enterprise NAS"]
    assert nfs["visibility"] == "journal"
    ceph = next(skill for skill in restored["skills"] if skill["name"] == "Ceph")
    assert ceph["evidence"][0]["kind"] == "pr"
    assert ceph["evidence"][0]["link"] == "https://example.com/lab-storage/pull/12"
    assert restored["projects"][0]["name"] == "Lab storage stack"
    assert restored["contexts"][0]["id"] == "home-lab"


def test_example_fixture_validates_and_passes_privacy_scan() -> None:
    result = validate_experience_file(EXAMPLE)
    assert result["ok"] is True, result
    assert result["errors"] == []
    assert result["scan"]["ok"] is True


def test_unknown_layer_and_negative_years_are_rejected() -> None:
    data = {
        "skills": [
            {
                "name": "NFS",
                "layers": ["filesystem"],
                "depths": [{"depth": "used", "years": -1}],
            }
        ]
    }
    checked = validate_experience_document(data)
    assert checked["ok"] is False
    joined = " ".join(checked["errors"])
    assert "unknown layer" in joined
    assert "non-negative" in joined


def test_unknown_depth_and_visibility_are_rejected() -> None:
    data = {
        "skills": [
            {
                "name": "Slurm",
                "depths": [{"depth": "touched"}],
                "visibility": "secret",
            }
        ]
    }
    checked = validate_experience_document(data)
    assert checked["ok"] is False
    joined = " ".join(checked["errors"])
    assert "unknown depth" in joined
    assert "unknown visibility" in joined


def test_privacy_scan_blocks_level_wording() -> None:
    clean = json.dumps(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert scan_experience_text(clean)["ok"] is True
    blocked = scan_experience_text("The posting asked for prior TS and a current investigation.")
    assert blocked["ok"] is False
    assert blocked["blocked"]


def test_cli_validate_example_exits_zero(capsys) -> None:
    assert main_cli(["experience", "validate", str(EXAMPLE)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["errors"] == []


def test_cli_validate_missing_file_exits_nonzero(tmp_path, capsys) -> None:
    missing = tmp_path / "no-such.json"
    assert main_cli(["experience", "validate", str(missing)]) == 1
    out = capsys.readouterr().out
    assert "file not found" in out
    assert "Recovery:" in out
    assert "Nothing was submitted" in out


def test_schema_id_is_stable() -> None:
    assert SCHEMA_ID == "gomjobbar.experience/v1"
    raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert raw["schema"] == SCHEMA_ID
    assert "Alex Example" in raw["name"]


def test_experience_may_omit_title_when_company_is_present() -> None:
    data = {
        "skills": [],
        "experiences": [
            {
                "title": "",
                "company": "Example Shop",
                "start_date": "2000",
                "end_date": "2002",
                "current": False,
                "description": "First IT role.",
                "achievements": [],
                "skills": ["Linux"],
            }
        ],
    }
    checked = validate_experience_document(data)
    assert checked["ok"] is True, checked
    data["experiences"][0]["company"] = ""
    checked = validate_experience_document(data)
    assert checked["ok"] is False
    assert any("company is required" in err for err in checked["errors"])
