"""Phase G unified capture inbox (Decision 0019). Offline."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from gomjobbar import ExperienceJournalDB, GomJobbar
from gomjobbar import capture as capture_mod
from gomjobbar.capture import (
    FAIL_COMPUTE_COPY,
    FAIL_HOME_COPY,
    FAIL_STORE_COPY,
    KIND_EMAIL,
    KIND_PDF,
    STATUS_CONSUMED,
    STATUS_LANDED,
    STATUS_STORED,
)
from gomjobbar.cli import main_cli
from gomjobbar.intake import list_job_leads
from gomjobbar.job_control import JobControl
from gomjobbar.ui.loop import CLI_BY_PLACE, NAV_PLACES, journal_home_health


MINIMAL_PDF = (
    b"%PDF-1.1\n"
    b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R"
    b"/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
    b"4 0 obj<</Length 70>>stream\n"
    b"BT /F1 12 Tf 72 720 Td (Senior Go Engineer at Acme Labs) Tj ET\n"
    b"endstream\nendobj\n"
    b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF\n"
)

EMAIL_BODY = (
    "Forwarded role: Senior Go Engineer\n"
    "Apply at https://boards.greenhouse.io/acme/jobs/42\n"
    "Built Ceph cluster notes in the same thread."
)


_REPO_ROOT = Path(__file__).resolve().parents[1]

def _jb(tmp_path: Path | None = None) -> GomJobbar:
    if tmp_path is None:
        return GomJobbar(db=ExperienceJournalDB(":memory:"))
    return GomJobbar(db=ExperienceJournalDB(str(tmp_path / "journal.db")))


def _write_pdf(path: Path) -> Path:
    path.write_bytes(MINIMAL_PDF)
    return path


def test_land_pdf_and_email_share_inbox(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    pdf = _write_pdf(tmp_path / "resume.pdf")
    landed_pdf = jb.capture_land("u", source_path=pdf, filename="resume.pdf")
    assert landed_pdf["ok"] is True
    assert landed_pdf["item"]["kind"] == KIND_PDF
    assert landed_pdf["item"]["status"] == STATUS_LANDED
    landed_email = jb.capture_land(
        "u",
        kind=KIND_EMAIL,
        catch={
            "subject": "Senior Go @ Acme",
            "body": EMAIL_BODY,
            "message_id": "<mid-1>",
        },
    )
    assert landed_email["ok"] is True
    listed = jb.capture_list("u")
    kinds = {item["kind"] for item in listed["items"]}
    assert kinds == {KIND_PDF, KIND_EMAIL}
    assert listed["counts"]["total"] == 2
    assert listed["counts"]["landed"] == 2


def test_process_file_stores_extract(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    md = tmp_path / "note.md"
    md.write_text("Senior Go Engineer at Acme Labs\n\nShipped the Ceph cluster cutover.\n", encoding="utf-8")
    item_id = jb.capture_land("u", source_path=md, filename="note.md")["item"]["id"]
    result = jb.capture_process("u", item_id)
    assert result["ok"] is True
    item = result["item"]
    assert item["status"] == STATUS_STORED
    assert (item.get("text_extract") or "").strip()
    assert item.get("compute_tier") == "offline_stub"
    assert result.get("offline_stub") is True
    pdf = _write_pdf(tmp_path / "resume.pdf")
    pdf_id = jb.capture_land("u", source_path=pdf, filename="resume.pdf")["item"]["id"]
    pdf_res = jb.capture_process("u", pdf_id)
    assert pdf_res["ok"] is True
    pdf_item = pdf_res["item"]
    assert pdf_item["status"] in {STATUS_STORED, "needs_judgment"}
    assert pdf_item.get("compute_tier") == "offline_stub"


def test_process_voice_smoke_or_missing_tool_stays_landed(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    wav = tmp_path / "note.wav"
    wav.write_bytes(b"RIFF....WAVE")
    item_id = jb.capture_land("u", source_path=wav, filename="note.wav", kind="voice")["item"]["id"]
    jb.job_control = JobControl(smoke_mode=True, max_llm_calls=0)
    result = jb.capture_process("u", item_id)
    assert result["ok"] is False
    assert FAIL_COMPUTE_COPY in str(result.get("error") or "")
    item = (jb.capture_list("u")["items"] or [None])[0]
    assert item is not None
    assert item["id"] == item_id
    assert item["status"] == STATUS_LANDED
    assert item.get("compute_tier") == "blocked"


def test_store_write_failure_does_not_consume(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    md = tmp_path / "note.md"
    md.write_text("# Note\n\nShipped the Ceph cluster cutover.\n", encoding="utf-8")
    item_id = jb.capture_land("u", source_path=md, filename="note.md")["item"]["id"]
    processed = jb.capture_process("u", item_id)
    assert processed["ok"] is True
    with patch.object(ExperienceJournalDB, "insert_or_update", side_effect=OSError("disk full")):
        applied = jb.capture_apply("u", [item_id], confirm=True)
    assert applied["ok"] is False
    assert FAIL_STORE_COPY in str(applied.get("error") or "")
    item = jb.capture_list("u")["items"][0]
    assert item["status"] != STATUS_CONSUMED


def test_home_unwritable_refuses_land(tmp_path: Path) -> None:
    missing = tmp_path / "no-such-dir" / "journal.db"
    row = journal_home_health(str(missing))
    assert row.status == "FAIL"
    gate = capture_mod.home_status(str(missing))
    assert gate["ok"] is False

    class _Fake:
        db_path = str(missing)

        def get(self, _user: str):
            return {}

        def insert_or_update(self, *_a, **_k):
            raise AssertionError("must not write when home FAIL")

    res = capture_mod.land(_Fake(), "u", kind="pdf", filename="x.pdf", raw_bytes=MINIMAL_PDF)  # type: ignore[arg-type]
    assert res["ok"] is False
    assert "user-space home" in str(res.get("error") or "").lower()
    assert FAIL_HOME_COPY.split("{")[0] in str(res.get("error") or "")


def test_apply_email_writes_job_leads(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    item_id = jb.capture_land(
        "u",
        kind=KIND_EMAIL,
        catch={
            "subject": "Senior Go @ Acme",
            "body": EMAIL_BODY,
            "message_id": "<mid-lead>",
        },
    )["item"]["id"]
    processed = jb.capture_process("u", item_id)
    assert processed["ok"] is True
    applied = jb.capture_apply("u", [item_id], confirm=True)
    assert applied["ok"] is True
    assert applied.get("new_job_leads_added", 0) >= 1
    journal = jb.get_journal("u") or {}
    leads = list_job_leads(journal)
    assert any("greenhouse.io" in str(lead.get("source_url") or "") for lead in leads)
    item = jb.capture_list("u")["items"][0]
    assert item["status"] == STATUS_CONSUMED


def test_apply_without_confirm_fails() -> None:
    jb = _jb()
    res = jb.capture_apply("u", ["cap_x"], confirm=False)
    assert res["ok"] is False
    assert "confirm" in str(res.get("error") or "").lower()


def test_cli_capture_land_list_process_apply(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    jb = _jb(tmp_path)
    md = tmp_path / "note.md"
    md.write_text("Senior Go Engineer at Acme Labs\n\nShipped the Ceph cluster cutover.\n", encoding="utf-8")
    with patch("gomjobbar.cli.GomJobbar", return_value=jb):
        assert main_cli(["capture", "land", "u", "--file", str(md)]) == 0
        out = capsys.readouterr().out
        assert "PASS" in out
        assert "file" in out
        assert "landed" in out
        pass_line = [ln for ln in out.splitlines() if ln.startswith("PASS")][-1]
        item_id = pass_line.split()[1]
        assert main_cli(["capture", "list", "u"]) == 0
        listed = capsys.readouterr().out
        assert item_id in listed
        assert "file" in listed
        assert main_cli(["capture", "process", "u", "--id", item_id]) == 0
        processed = capsys.readouterr().out
        assert "PASS" in processed
        assert "stored" in processed
        assert main_cli(["capture", "apply", "u", "--ids", item_id]) == 1
        no_confirm = capsys.readouterr().out
        assert "FAIL" in no_confirm
        assert main_cli(["capture", "apply", "u", "--ids", item_id, "--confirm"]) == 0
        applied = capsys.readouterr().out
        assert "PASS" in applied


def test_cli_capture_email_fixture(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    jb = _jb(tmp_path)
    with patch("gomjobbar.cli.GomJobbar", return_value=jb):
        code = main_cli(
            [
                "capture",
                "land",
                "u",
                "--email-fixture",
                EMAIL_BODY,
                "--subject",
                "Senior Go @ Acme",
            ]
        )
    assert code == 0
    out = capsys.readouterr().out
    assert "email" in out
    assert "landed" in out


def test_bridge_raw_catches_lands_email() -> None:
    jb = _jb()
    catch = {
        "subject": "note",
        "body": "configured ansible at lab",
        "message_id": "<bridge-1>",
    }
    bridged = capture_mod.bridge_raw_catches(jb.db, "u", [catch])
    assert bridged["landed"]
    kinds = {item["kind"] for item in jb.capture_list("u")["items"]}
    assert KIND_EMAIL in kinds


def test_capture_ui_one_home_no_peer_tabs() -> None:
    src = (_REPO_ROOT / "gomjobbar/ui/simple.py").read_text(encoding="utf-8")
    assert "Drop a note" in src
    assert "Check mail" in src
    assert 'st.tabs(["Import file", "Catchbox", "Distill"])' not in src
    assert "Use this lead" not in src
    assert "Go to Jobs" not in src
    assert "Nothing in your inbox yet" in capture_mod.EMPTY_INBOX_COPY
    assert "capture land" in CLI_BY_PLACE["catch"]
    assert "capture process" in CLI_BY_PLACE["catch"]
    assert "capture apply" in CLI_BY_PLACE["catch"]
    assert "asks" not in NAV_PLACES


def test_handoff_still_non_submit_on_capture_page() -> None:
    src = (_REPO_ROOT / "gomjobbar/ui/app.py").read_text(encoding="utf-8")
    assert "Never auto-submit" in src or "never auto-submit" in src
    assert 'st.button("Submit' not in src
    handoff = src.split("def page_handoff")[1]
    assert "There is no submit control here" in handoff
