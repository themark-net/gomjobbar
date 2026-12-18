"""Phase I mobile-first capture (Decision 0021). Offline; no physical phone."""

from __future__ import annotations

import base64
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import pytest

from gomjobbar import ExperienceJournalDB, GomJobbar
from gomjobbar import capture as capture_mod
from gomjobbar.capture import (
    FAIL_AUTH_COPY,
    FAIL_HOME_COPY,
    FAIL_STORE_COPY,
    KIND_FILE,
    KIND_PDF,
    KIND_PHOTO,
    KIND_VOICE,
    LAND_PASS_CAPTION,
    QUEUED_COPY,
    STATUS_LANDED,
    STATUS_STORED,
)
from gomjobbar.cli import main_cli
from gomjobbar.intake import list_job_leads
from gomjobbar.land_api import (
    FORBIDDEN_PHONE_NAV,
    MOBILE_DIR,
    PHONE_PRIMARY_NAV,
    LandContext,
    check_auth,
    dispatch,
    make_handler,
    probe_land,
)
from gomjobbar.ui.loop import CLI_BY_PLACE, NAV_PLACES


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
MINIMAL_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)

_REPO_ROOT = Path(__file__).resolve().parents[1]

VOICE_BYTES = b"RIFF....WAVE"
EMAIL_BODY = (
    "Forwarded role: Senior Go Engineer\n"
    "Apply at https://boards.greenhouse.io/acme/jobs/42\n"
)


def _jb(tmp_path: Path | None = None) -> GomJobbar:
    if tmp_path is None:
        return GomJobbar(db=ExperienceJournalDB(":memory:"))
    return GomJobbar(db=ExperienceJournalDB(str(tmp_path / "journal.db")))


def _ctx(jb: GomJobbar, token: str = "test-token", user: str = "u") -> LandContext:
    return LandContext(db=jb.db, user_key=user, token=token)


def _payload(kind: str, filename: str, data: bytes, *, dedupe: str = "", source: str = "mobile_fixture") -> dict:
    return {
        "kind": kind,
        "filename": filename,
        "title": filename,
        "source": source,
        "device": "pytest",
        "dedupe_key": dedupe,
        "bytes_b64": base64.b64encode(data).decode("ascii"),
    }


def _post(ctx: LandContext, payload: dict, *, token: str | None = "test-token") -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    status, _hdrs, body = dispatch(
        ctx,
        method="POST",
        path="/land",
        headers=headers,
        body=json.dumps(payload).encode("utf-8"),
    )
    return status, json.loads(body.decode("utf-8"))


def test_fixture_land_voice_photo_pdf_share_inbox(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    ctx = _ctx(jb)
    kinds = []
    ids = []
    for kind, name, blob in (
        (KIND_VOICE, "note.wav", VOICE_BYTES),
        (KIND_PHOTO, "doc.png", MINIMAL_PNG),
        (KIND_PDF, "resume.pdf", MINIMAL_PDF),
    ):
        status, body = _post(ctx, _payload(kind, name, blob, dedupe=f"phone-{kind}"))
        assert status == 200
        assert body.get("ok") is True
        assert body.get("landed") is True
        item = body["item"]
        assert item["kind"] == kind
        assert item["status"] == STATUS_LANDED
        assert capture_mod.is_mobile_source(item["provenance"]["source"])
        assert LAND_PASS_CAPTION in str(body.get("caption") or "")
        kinds.append(item["kind"])
        ids.append(item["id"])
    listed = jb.capture_list("u")
    listed_ids = {item["id"] for item in listed["items"]}
    assert set(ids) <= listed_ids
    assert set(kinds) <= {item["kind"] for item in listed["items"]}
    assert listed["counts"]["landed"] >= 3
    assert any(capture_mod.provenance_label(item) == "mobile" for item in listed["items"])


def test_inbox_lists_mail_job_links_and_hides_feed(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    jb.update_journal(
        "u",
        {
            "raw_catches": [
                {
                    "subject": "Staff role",
                    "body": (
                        "https://www.linkedin.com/comm/jobs/view/4330692166/ "
                        "https://www.linkedin.com/comm/feed/ "
                        "https://www.indeed.com/viewjob?jk=abc"
                    ),
                }
            ],
            "capture_items": [
                {"id": "cap_pdf", "kind": "pdf", "title": "notes.pdf", "snippet": "12 bytes", "status": "landed"}
            ],
        },
    )
    ctx = _ctx(jb)
    status, _hdrs, body = dispatch(ctx, method="GET", path="/peek", headers={"Authorization": "Bearer test-token"})
    assert status == 200
    peek = json.loads(body.decode())
    titles = [item["title"] for item in peek["items"]]
    assert titles == ["notes.pdf"]
    assert "kind" not in peek["items"][0]
    urls = [job["url"] for job in peek["jobs"]]
    assert any("jobs/view/4330692166" in url for url in urls)
    assert any("indeed.com/viewjob" in url for url in urls)
    assert all("comm/feed" not in url for url in urls)
    assert peek.get("extension_dir")


def test_skill_match_uses_journal_skills_not_a_resume() -> None:
    from gomjobbar.skill_match import journal_skill_match

    journal = {
        "skills": [
            {"name": "Kubernetes", "category": "technical", "proficiency": "advanced"},
            {"name": "Go", "category": "technical", "proficiency": "beginner"},
        ],
        "experiences": [{"title": "SRE", "skills": ["Terraform"]}],
    }
    posting = "We run Kubernetes and Terraform across clusters. Python is required."
    result = journal_skill_match(journal, posting)
    names = [item["name"] for item in result["matched"]]
    assert names == ["Kubernetes", "Terraform"]
    assert result["matched"][0]["proficiency"] == "advanced"
    assert "Go" in result["quiet"]
    assert result["journal_count"] == 3
    empty = journal_skill_match(journal, "")
    assert empty["matched_count"] == 0
    assert empty["journal_count"] == 3


def test_extension_saves_job_description_from_the_open_page(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    ctx = _ctx(jb)
    description = "About the role\n" + ("Own the platform and mentor engineers. " * 12)
    status, body = _post_path(
        ctx,
        "/fills/match",
        {
            "fields": [],
            "page": {
                "url": "https://motorolasolutions.wd5.myworkdayjobs.com/job/1",
                "title": "Staff Engineer",
                "description": description,
            },
        },
    )
    assert status == 200
    assert body["posting"]["saved"] is True
    assert body["posting"]["chars"] >= 180
    leads = (jb.get_journal("u") or {}).get("job_leads") or []
    assert leads[0]["description"].startswith("About the role")
    short = _post_path(
        ctx,
        "/fills/match",
        {"fields": [], "page": {"url": "https://example.com/apply", "description": "too short"}},
    )[1]
    assert short["posting"]["saved"] is False


def test_pasted_job_url_is_openable(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    ctx = _ctx(jb)
    status, body = _post_path(ctx, "/jobs/url", {"url": "https://boards.greenhouse.io/acme/jobs/9"})
    assert status == 200
    assert body["ok"] is True
    peek_status, _hdrs, raw = dispatch(
        ctx, method="GET", path="/peek", headers={"Authorization": "Bearer test-token"}
    )
    assert peek_status == 200
    urls = [job["url"] for job in json.loads(raw.decode())["jobs"]]
    assert "https://boards.greenhouse.io/acme/jobs/9" in urls


def _post_path(ctx: LandContext, path: str, payload: dict, *, token: str | None = "test-token") -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    status, _hdrs, body = dispatch(
        ctx,
        method="POST",
        path=path,
        headers=headers,
        body=json.dumps(payload).encode("utf-8"),
    )
    return status, json.loads(body.decode("utf-8"))


def test_list_api_sees_same_ids_as_land_response(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    ctx = _ctx(jb)
    _, body = _post(ctx, _payload(KIND_FILE, "note.md", b"# note\nlanded from phone\n"))
    item_id = body["item"]["id"]
    listed = jb.capture_list("u")
    assert item_id in {item["id"] for item in listed["items"]}
    peek_status, peek_hdrs, peek_body = dispatch(
        ctx,
        method="GET",
        path="/peek",
        headers={"Authorization": "Bearer test-token"},
    )
    assert peek_status == 200
    peek = json.loads(peek_body.decode("utf-8"))
    assert item_id in {item["id"] for item in peek["items"]}


def test_auth_missing_refuses_land_no_item(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    ctx = _ctx(jb)
    status, body = _post(ctx, _payload(KIND_VOICE, "note.wav", VOICE_BYTES), token=None)
    assert status == 401
    assert body.get("ok") is False
    assert body.get("landed") is False
    assert FAIL_AUTH_COPY in str(body.get("error") or "")
    assert jb.capture_list("u")["counts"]["total"] == 0
    auth = check_auth("secret", "")
    assert auth["ok"] is False
    assert auth.get("landed") is False


def test_home_unwritable_not_marked_landed(tmp_path: Path) -> None:
    missing = tmp_path / "no-such-dir" / "journal.db"

    class _Fake:
        db_path = str(missing)

        def get(self, _user: str):
            return {}

        def insert_or_update(self, *_a, **_k):
            raise AssertionError("must not write when home FAIL")

    ctx = LandContext(db=_Fake(), user_key="u", token="test-token")  # type: ignore[arg-type]
    status, body = _post(ctx, _payload(KIND_PDF, "x.pdf", MINIMAL_PDF))
    assert body.get("ok") is False
    assert body.get("landed") is False
    assert "user-space home" in str(body.get("error") or "").lower()
    assert FAIL_HOME_COPY.split("{")[0] in str(body.get("error") or "")
    assert status == 503


def test_store_write_fail_not_landed(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    ctx = _ctx(jb)
    with patch.object(ExperienceJournalDB, "insert_or_update", side_effect=OSError("disk full")):
        status, body = _post(ctx, _payload(KIND_FILE, "note.md", b"hello store fail\n"))
    assert body.get("ok") is False
    assert body.get("landed") is False
    assert FAIL_STORE_COPY in str(body.get("error") or "")
    assert jb.capture_list("u")["counts"]["total"] == 0
    assert status == 503


def test_dedupe_key_retry_no_double_insert(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    ctx = _ctx(jb)
    first = _post(ctx, _payload(KIND_VOICE, "a.wav", VOICE_BYTES, dedupe="phone-retry-1"))[1]
    second = _post(ctx, _payload(KIND_VOICE, "a.wav", VOICE_BYTES, dedupe="phone-retry-1"))[1]
    assert first["item"]["id"] == second["item"]["id"]
    assert second.get("duplicate") is True
    assert jb.capture_list("u")["counts"]["total"] == 1


def test_process_mobile_landed_file_stores(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    md = tmp_path / "note.md"
    md.write_text("Senior Go Engineer at Acme Labs\n\nShipped the Ceph cluster cutover.\n", encoding="utf-8")
    landed = jb.capture_land(
        "u",
        source_path=md,
        filename="note.md",
        provenance={"source": "mobile_fixture"},
        dedupe_key="phone-process-1",
    )
    assert landed["ok"]
    result = jb.capture_process("u", landed["item"]["id"])
    assert result["ok"] is True
    assert result["item"]["status"] == STATUS_STORED
    assert result.get("offline_stub") is True


def test_apply_mobile_file_writes_job_leads(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    md = tmp_path / "lead.md"
    md.write_text(EMAIL_BODY, encoding="utf-8")
    item_id = jb.capture_land(
        "u",
        source_path=md,
        filename="lead.md",
        provenance={"source": "mobile_pwa"},
    )["item"]["id"]
    assert jb.capture_process("u", item_id)["ok"]
    applied = jb.capture_apply("u", [item_id], confirm=True)
    assert applied["ok"] is True
    assert applied.get("new_job_leads_added", 0) >= 1
    leads = list_job_leads(jb.get_journal("u") or {})
    assert any("greenhouse.io" in str(lead.get("source_url") or "") for lead in leads)


def test_packs_assemble_write_still_pass(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    jb.update_journal(
        "u",
        {
            "name": "Alex Example",
            "email": "alex@example.com",
            "experiences": [{"title": "SRE", "company": "Acme", "description": "On-call."}],
        },
    )
    res = jb.packs_assemble("u", {"id": "j-i", "title": "SRE"}, module_ids=["core_contact"])
    assert res["ok"] is True
    out = tmp_path / "pack-out"
    written = jb.packs_write("u", out, job={"id": "j-i", "title": "SRE"}, continue_warn=True)
    assert written["ok"] is True
    assert (out / "fill_pack.json").is_file()


def test_asks_near_pick_and_miss_ctas_still_present() -> None:
    panel = (_REPO_ROOT / "gomjobbar/ui/asks_panel.py").read_text(encoding="utf-8")
    home = (_REPO_ROOT / "gomjobbar/ui/simple.py").read_text(encoding="utf-8")
    assert "Near stickies" in panel or "near" in panel.lower()
    assert "Pick" in panel
    assert "Go to Jobs" not in home
    assert "Admin" in home


def test_phone_surface_has_no_second_nav() -> None:
    html = (MOBILE_DIR / "index.html").read_text(encoding="utf-8")
    assert PHONE_PRIMARY_NAV == ()
    for place in FORBIDDEN_PHONE_NAV:
        assert f'data-nav="{place}"' not in html
        assert f'href="#{place}"' not in html
        assert f"Open {place.title()}" not in html
    assert "Open Jobs" not in html
    assert "Open Fit" not in html
    assert "Fill pack" not in html
    assert "Submit application" not in html
    assert LAND_PASS_CAPTION in html
    assert QUEUED_COPY in html
    assert "Process → Apply → Jobs" in html
    assert "no Jobs / Fit / Tailor / Handoff / Packs / Asks primary nav" in html
    src = (_REPO_ROOT / "gomjobbar/ui/app.py").read_text(encoding="utf-8")
    assert 'title="Mobile"' not in src
    assert "mobile" not in NAV_PLACES
    assert NAV_PLACES == ("today", "setup", "journal", "catch", "jobs", "fit", "tailor", "handoff")
    catch = src.split("def page_catch")[1].split("def page_jobs")[0]
    assert "Poll email" in catch
    assert "Land in inbox" in catch
    assert "or land from your phone" in capture_mod.EMPTY_INBOX_COPY
    assert "mobile-fixture" in CLI_BY_PLACE["catch"]
    assert "capture serve" in CLI_BY_PLACE["catch"]


def test_cli_mobile_fixture_land_list_process_apply(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    jb = _jb(tmp_path)
    md = tmp_path / "note.md"
    md.write_text("Senior Go Engineer at Acme Labs\n\nShipped the Ceph cluster cutover.\n", encoding="utf-8")
    with patch("gomjobbar.cli.GomJobbar", return_value=jb):
        assert (
            main_cli(
                [
                    "capture",
                    "land",
                    "u",
                    "--file",
                    str(md),
                    "--source",
                    "mobile-fixture",
                    "--dedupe-key",
                    "cli-phone-1",
                ]
            )
            == 0
        )
        out = capsys.readouterr().out
        assert "PASS" in out
        assert "landed" in out
        assert "Process → Apply → Jobs" in out
        item_id = [ln for ln in out.splitlines() if ln.startswith("PASS")][-1].split()[1]
        assert main_cli(["capture", "list", "u"]) == 0
        listed = capsys.readouterr().out
        assert item_id in listed
        assert "mobile" in listed
        assert main_cli(["capture", "process", "u", "--id", item_id]) == 0
        processed = capsys.readouterr().out
        assert "PASS" in processed
        assert "stored" in processed
        assert main_cli(["capture", "apply", "u", "--ids", item_id, "--confirm"]) == 0
        applied = capsys.readouterr().out
        assert "PASS" in applied
        assert (
            main_cli(
                [
                    "capture",
                    "land",
                    "u",
                    "--file",
                    str(md),
                    "--source",
                    "mobile-fixture",
                    "--dedupe-key",
                    "cli-phone-1",
                ]
            )
            == 0
        )
        retry = capsys.readouterr().out
        assert "REVIEW" in retry
        assert jb.capture_list("u")["counts"]["total"] == 1


def test_http_fixture_post_round_trip(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    ctx = _ctx(jb)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(ctx))
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = httpd.server_address[:2]
        url = f"http://{host}:{port}/land"
        payload = _payload(KIND_PHOTO, "doc.png", MINIMAL_PNG, dedupe="http-photo-1", source="mobile_pwa")
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": "Bearer test-token", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        assert body.get("ok") is True
        assert body["item"]["kind"] == KIND_PHOTO
        assert body["item"]["id"] in {item["id"] for item in jb.capture_list("u")["items"]}
        bad = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as excinfo:
            urllib.request.urlopen(bad, timeout=5)
        assert excinfo.value.code == 401
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_probe_land_is_deduped(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    first = probe_land(jb.db, "u")
    second = probe_land(jb.db, "u")
    assert first["ok"] and second["ok"]
    assert first["item"]["id"] == second["item"]["id"]
    assert second.get("duplicate") is True


def test_queued_copy_never_claims_landed() -> None:
    assert "not landed" in QUEUED_COPY.lower()
    assert "Landed in inbox" not in QUEUED_COPY
    html = (MOBILE_DIR / "index.html").read_text(encoding="utf-8")
    assert "enqueueOnFail" in html
    assert QUEUED_COPY in html
