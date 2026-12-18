"""CLI packs assemble · list · show · write parity (Phase H). Offline."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from gomjobbar.cli import main_cli


def test_packs_help_verbs(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        main_cli(["packs", "--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "assemble" in out
    assert "list" in out
    assert "show" in out
    assert "write" in out


def test_packs_assemble_job_json(capsys) -> None:
    job = {"title": "SRE", "url": "https://boards.greenhouse.io/acme/jobs/1"}
    fake = {
        "ok": True,
        "pack": {
            "id": "pack_1",
            "status": "draft",
            "platform": "greenhouse",
            "job_id": "SRE",
            "slots": [
                {
                    "slot_key": "work_auth.visa_status",
                    "map_status": "reuse",
                    "source": "sticky",
                    "value_text": "yes",
                }
            ],
        },
    }
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.packs_assemble.return_value = fake
        code = main_cli(["packs", "assemble", "u1", "--job", json.dumps(job), "--platform", "greenhouse"])
    assert code == 0
    inst.packs_assemble.assert_called_once()
    out = capsys.readouterr().out
    assert "pack_1" in out
    assert "does not submit" in out.lower() or "You copy" in out


def test_packs_list_empty(capsys) -> None:
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.packs_list.return_value = {"ok": True, "packs": []}
        code = main_cli(["packs", "list", "u1"])
    assert code == 0
    assert "No packs yet" in capsys.readouterr().out


def test_packs_show(capsys) -> None:
    fake = {
        "ok": True,
        "pack": {
            "id": "pack_1",
            "status": "draft",
            "platform": "generic",
            "job_id": "j",
            "slots": [],
        },
        "review": {"required_filled": 0, "required_total": 0},
    }
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.packs_show.return_value = fake
        code = main_cli(["packs", "show", "u1", "--pack-id", "pack_1"])
    assert code == 0
    inst.packs_show.assert_called_once()
    assert "pack_1" in capsys.readouterr().out


def test_packs_write_parity(capsys, tmp_path) -> None:
    dest = tmp_path / "out"
    fake = {
        "ok": True,
        "pack": {"id": "pack_1", "status": "written"},
        "written": {
            "tracker_addition.tsv": str(dest / "tracker_addition.tsv"),
            "report_seed.md": str(dest / "report_seed.md"),
            "tailored_resume.md": str(dest / "tailored_resume.md"),
            "fill_pack.json": str(dest / "fill_pack.json"),
            "fill_pack.md": str(dest / "fill_pack.md"),
        },
    }
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.packs_write.return_value = fake
        code = main_cli(["packs", "write", "u1", "--output", str(dest), "--pack-id", "pack_1"])
    assert code == 0
    inst.packs_write.assert_called_once()
    out = capsys.readouterr().out
    assert "fill_pack.json" in out
    assert "tracker_addition.tsv" in out
    assert "tailored_resume.md" in out
    assert "Nothing was submitted" not in out or "does not submit" in out.lower() or "You copy" in out


def test_packs_write_open_required_fails(capsys, tmp_path) -> None:
    fake = {
        "ok": False,
        "error": "REVIEW — required slots are still open.",
        "next": "Pick sticky / Create once / or pass --continue-warn.",
    }
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.packs_write.return_value = fake
        code = main_cli(["packs", "write", "u1", "--output", str(tmp_path / "out")])
    assert code == 1
    out = capsys.readouterr().out
    assert "required" in out.lower()
    assert "continue-warn" in out.lower() or "Nothing was submitted" in out
