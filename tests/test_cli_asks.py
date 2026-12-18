"""CLI asks identify · fill · create · file · list parity (Phase C). Offline."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from gomjobbar.cli import main_cli


def test_asks_help_verbs(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        main_cli(["asks", "--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "identify" in out
    assert "fill" in out
    assert "create" in out
    assert "file" in out
    assert "list" in out


def test_asks_identify_job_json(capsys) -> None:
    job = {"title": "SRE", "description": "k8s"}
    fake = {"ok": True, "asks": [{"id": "ask_1", "prompt_text": "Can you cite Go?"}], "added": 1}
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.asks_identify.return_value = fake
        code = main_cli(["asks", "identify", "u1", "--job", json.dumps(job)])
    assert code == 0
    inst.asks_identify.assert_called_once()
    out = capsys.readouterr().out
    assert "ask_1" in out
    assert inst.asks_identify.call_args.kwargs.get("run_score") is True


def test_asks_fill_requires_from_store(capsys) -> None:
    code = main_cli(["asks", "fill", "u1", "--ask-id", "ask_1"])
    assert code == 1
    assert "--from-store" in capsys.readouterr().out


def test_asks_fill_from_store(capsys) -> None:
    fake = {"ok": True, "ask": {"id": "ask_1", "draft_text": "from sticky", "status": "drafted"}}
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.asks_fill.return_value = fake
        code = main_cli(["asks", "fill", "u1", "--from-store", "--ask-id", "ask_1"])
    assert code == 0
    inst.asks_fill.assert_called_once()
    assert "from sticky" in capsys.readouterr().out


def test_asks_fill_sticky_id(capsys) -> None:
    fake = {
        "ok": True,
        "ask": {
            "id": "ask_1",
            "draft_text": "picked",
            "status": "drafted",
            "map_status": "reuse",
            "mapped_fact_refs": ["sticky:sty_9"],
        },
    }
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.asks_fill.return_value = fake
        code = main_cli(
            [
                "asks",
                "fill",
                "u1",
                "--from-store",
                "--ask-id",
                "ask_1",
                "--sticky-id",
                "sty_9",
            ]
        )
    assert code == 0
    assert inst.asks_fill.call_args.kwargs.get("sticky_id") == "sty_9"
    assert "sty_9" in capsys.readouterr().out


def test_asks_create(capsys) -> None:
    fake = {"ok": True, "sticky": {"id": "sty_1"}, "created_category": True, "category": {"name": "why-us"}}
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.asks_create.return_value = fake
        code = main_cli(
            ["asks", "create", "u1", "--category", "why-us", "--text", "Because platform.", "--prompt", "Why us?"]
        )
    assert code == 0
    kwargs = inst.asks_create.call_args.kwargs
    assert kwargs["category"] == "why-us"
    assert kwargs["answer_text"] == "Because platform."
    assert "sty_1" in capsys.readouterr().out


def test_asks_file(capsys) -> None:
    fake = {"ok": True, "ask": {"id": "ask_1", "status": "filed"}}
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.asks_file.return_value = fake
        code = main_cli(["asks", "file", "u1", "--ask-id", "ask_1"])
    assert code == 0
    inst.asks_file.assert_called_once()
    assert "filed" in capsys.readouterr().out


def test_asks_file_fail_nonzero(capsys) -> None:
    fake = {"ok": False, "error": "No sticky yet", "next": "Create once"}
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.asks_file.return_value = fake
        code = main_cli(["asks", "file", "u1", "--ask-id", "ask_missing"])
    assert code == 1
    assert "Create once" in capsys.readouterr().out


def test_asks_list(capsys) -> None:
    fake = {
        "ok": True,
        "asks": [],
        "sticky_answers": [{"id": "sty_1", "answer_text": "kept"}],
        "sticky_categories": [{"name": "why-us"}],
        "counts": {"stickies": 1, "categories": 1, "asks": 0},
    }
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.asks_list.return_value = fake
        code = main_cli(["asks", "list", "u1"])
    assert code == 0
    out = capsys.readouterr().out
    assert "sty_1" in out
    assert "why-us" in out


def test_asks_identify_prints_near_candidates(capsys) -> None:
    job = {"title": "SRE", "description": "Work authorization required"}
    fake = {
        "ok": True,
        "asks": [
            {
                "id": "ask_visa",
                "prompt_text": "Work authorization / visa?",
                "map_status": "miss",
                "map_candidates": [{"id": "sty_auth", "preview": "authorized remotely", "score": 0.67}],
                "draft_text": "",
            }
        ],
        "added": 1,
    }
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.asks_identify.return_value = fake
        code = main_cli(["asks", "identify", "u1", "--job", json.dumps(job)])
    assert code == 0
    out = capsys.readouterr().out
    assert "ask_visa" in out
    assert "sty_auth" in out
    assert "near:" in out
    assert "--sticky-id" in out
    assert "no auto-fill" in out


def test_asks_fill_near_only_without_sticky_id_fails(capsys) -> None:
    fake = {
        "ok": False,
        "error": "FAIL — near candidates only; pass --sticky-id or Pick / Create.",
        "next": "pass --sticky-id / Pick / Create. Do not auto-fill from Jaccard.",
        "ask": {"id": "ask_visa", "map_status": "miss", "draft_text": ""},
    }
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.asks_fill.return_value = fake
        code = main_cli(["asks", "fill", "u1", "--from-store", "--ask-id", "ask_visa"])
    assert code == 1
    inst.asks_fill.assert_called_once()
    assert inst.asks_fill.call_args.kwargs.get("sticky_id") in (None, "")
    out = capsys.readouterr().out
    assert "near candidates only" in out
    assert "--sticky-id" in out


def test_asks_identify_operate_or_fail(capsys) -> None:
    with patch("gomjobbar.cli.GomJobbar") as MockJB:
        inst = MockJB.return_value
        inst.asks_identify.return_value = {"ok": False, "error": "journal write failed", "next": "retry"}
        code = main_cli(["asks", "identify", "u1", "--job", '{"title":"SRE","description":"x"}'])
    assert code == 1
    assert "journal write failed" in capsys.readouterr().out
