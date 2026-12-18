"""S5 intake from a public posting page. CLI against a temp journal.

Sociable: real parser, real command, real application row. Fixtures are
synthetic. No network. Nothing is submitted.

How this fails:
- a Greenhouse, Lever, Ashby, or Workday posting prints no title, a thin
  description, or a company that is not in the file
- --html opens a socket, or --track writes no row for that URL
- an authwall, empty page, javascript: URL, script-only body, or untitled
  title exits 0 or still tracks
- a missing journal or unreadable file exits 0 or prints no recovery hint

Recovery: fix the parser or the command, then run it again. Paste --job JSON
or pass --html of a saved posting when a page is not a posting.
"""

from __future__ import annotations

import json
import socket
from pathlib import Path

import pytest

from gomjobbar.cli import main_cli

USER = "fixture-user"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "s5"
DUTY = "You will"

POSTINGS = [
    (
        "greenhouse_posting.html",
        "Platform Engineer",
        "Northwind Labs",
        "https://boards.greenhouse.io/northwindlabs/jobs/400001",
        "own upgrade policy",
    ),
    (
        "greenhouse_html_only.html",
        "Platform Engineer",
        "Northwind Labs",
        "https://boards.greenhouse.io/northwindlabs/jobs/400002",
        "own upgrade policy",
    ),
    (
        "lever_posting.html",
        "Staff Backend Engineer",
        "Harbor Tools",
        "https://jobs.lever.co/harbortools/11111111-2222-4333-8444-555555555555",
        "ingest service",
    ),
    (
        "lever_html_only.html",
        "Staff Backend Engineer",
        "Harbor Tools",
        "https://jobs.lever.co/harbortools/11111111-2222-4333-8444-555555555556",
        "ingest service",
    ),
    (
        "ashby_posting.html",
        "Data Platform Engineer",
        "Pine Relay",
        "https://jobs.ashbyhq.com/pinerelay/aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
        "warehouse loads",
    ),
    (
        "ashby_html_only.html",
        "Data Platform Engineer",
        "Pine Relay",
        "https://jobs.ashbyhq.com/pinerelay/aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeef",
        "warehouse loads",
    ),
    (
        "workday_posting.html",
        "Site Reliability Engineer",
        "Quarry Systems",
        "https://quarry.wd5.myworkdayjobs.com/en-US/Quarry/job/Remote/Site-Reliability-Engineer_JR100",
        "paging path",
    ),
]

REFUSALS = ["authwall.html", "empty.html", "script_only.html", "untitled.html"]

PASTED = {
    "title": "Platform Engineer",
    "company": "Northwind Labs",
    "url": "https://jobs.example.test/pasted",
    "description": (
        "Northwind Labs is hiring a Platform Engineer to run the internal platform. "
        "You will own upgrade policy and write the deploy runbooks for the on-call week."
    ),
}


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Intake tests use --html or --job. A socket means a live fetch."""

    def blocked(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("intake test opened a network connection")

    monkeypatch.setattr(socket, "create_connection", blocked)
    import requests

    monkeypatch.setattr(requests, "get", blocked)
    monkeypatch.setattr(requests.sessions.Session, "request", blocked)


def _cli(capsys: pytest.CaptureFixture[str], argv: list[str]) -> tuple[int, str]:
    code = main_cli(argv)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def _seed(capsys: pytest.CaptureFixture[str]) -> None:
    body = {"experiences": [{"title": "Platform Engineer", "company": "Harbor Labs"}]}
    code, out = _cli(capsys, ["journal", USER, "--set", json.dumps(body)])
    assert code == 0, out


def _journal(capsys: pytest.CaptureFixture[str]) -> dict:
    code, out = _cli(capsys, ["journal", USER, "--get"])
    assert code == 0, out
    return json.loads(out)


def _description_line(out: str) -> str:
    return out.split("description: ", 1)[1].split("\n", 1)[0]


@pytest.mark.parametrize(("name", "title", "company", "url", "phrase"), POSTINGS)
def test_saved_posting_prints_a_real_job(
    capsys: pytest.CaptureFixture[str], name: str, title: str, company: str, url: str, phrase: str
) -> None:
    _seed(capsys)
    code, out = _cli(capsys, ["job", "intake", USER, "--html", str(FIXTURES / name)])
    assert code == 0, out
    assert f"title: {title}" in out
    assert f"company: {company}" in out
    assert f"url: {url}" in out
    description = _description_line(out)
    assert len(description) >= 40
    assert phrase in description
    assert DUTY in description
    assert "Nothing was submitted." in out
    assert not _journal(capsys).get("applications")


def test_html_without_an_employer_does_not_invent_one(capsys: pytest.CaptureFixture[str]) -> None:
    _seed(capsys)
    code, out = _cli(
        capsys, ["job", "intake", USER, "--html", str(FIXTURES / "greenhouse_no_company.html")]
    )
    assert code == 0, out
    assert "title: Platform Engineer" in out
    assert "company: \n" in out or out.strip().endswith("company:")
    assert "Northwind" not in out
    assert "Harbor" not in out
    assert len(_description_line(out)) >= 40


def test_track_records_the_posting_and_does_not_submit(capsys: pytest.CaptureFixture[str]) -> None:
    _seed(capsys)
    path = str(FIXTURES / "greenhouse_posting.html")
    url = "https://boards.greenhouse.io/northwindlabs/jobs/400001"
    code, out = _cli(capsys, ["job", "intake", USER, "--html", path, "--track"])
    assert code == 0, out
    assert "title: Platform Engineer" in out
    assert "Tracked locally. Nothing was submitted." in out

    code, out = _cli(capsys, ["applications", "list", USER])
    assert code == 0, out
    assert "title: Platform Engineer" in out
    assert "stage: tracked" in out
    assert f"url: {url}" in out
    assert "submitted_at:" not in out

    stored = _journal(capsys)
    row = stored["applications"][0]
    assert row["url"] == url
    assert row["stage"] == "tracked"
    assert "upgrade policy" in row["description"]
    assert row.get("submitted_at", "") == ""


@pytest.mark.parametrize("name", REFUSALS)
def test_garbage_pages_do_not_track(capsys: pytest.CaptureFixture[str], name: str) -> None:
    _seed(capsys)
    code, out = _cli(
        capsys, ["job", "intake", USER, "--html", str(FIXTURES / name), "--track"]
    )
    assert code != 0
    assert "Recovery:" in out
    assert "--html" in out or "--job" in out
    assert "Nothing was submitted." in out
    assert not _journal(capsys).get("applications")


def test_javascript_url_exits_without_a_fetch(capsys: pytest.CaptureFixture[str]) -> None:
    _seed(capsys)
    code, out = _cli(capsys, ["job", "intake", USER, "--job-url", "javascript:alert(1)", "--track"])
    assert code != 0
    assert "Recovery:" in out
    assert "--html" in out
    assert not _journal(capsys).get("applications")

    code, out = _cli(capsys, ["job", "intake", USER, "--job-url", "data:text/html,hi"])
    assert code != 0
    assert "Recovery:" in out


def test_missing_journal_and_unreadable_input_exit_with_a_recovery_hint(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, out = _cli(capsys, ["job", "intake", USER, "--job", json.dumps(PASTED)])
    assert code != 0
    assert "Recovery:" in out
    assert "Nothing was submitted." in out

    _seed(capsys)
    code, out = _cli(capsys, ["job", "intake", USER, "--html", str(FIXTURES / "no-such-posting.html")])
    assert code != 0
    assert "Recovery:" in out
    code, out = _cli(capsys, ["job", "intake", USER, "--job", "{not json"])
    assert code != 0
    assert "Recovery:" in out
    code, out = _cli(capsys, ["job", "intake", USER])
    assert code != 0
    assert "exactly one" in out
    assert "Recovery:" in out
    code, out = _cli(
        capsys,
        [
            "job",
            "intake",
            USER,
            "--html",
            str(FIXTURES / "greenhouse_posting.html"),
            "--job",
            json.dumps(PASTED),
            "--track",
        ],
    )
    assert code != 0
    assert "Recovery:" in out
    assert not _journal(capsys).get("applications")


def test_pasted_job_tracks_only_when_asked(capsys: pytest.CaptureFixture[str]) -> None:
    _seed(capsys)
    code, out = _cli(capsys, ["job", "intake", USER, "--job", json.dumps(PASTED)])
    assert code == 0, out
    assert "title: Platform Engineer" in out
    assert "company: Northwind Labs" in out
    assert "url: https://jobs.example.test/pasted" in out
    assert len(_description_line(out)) >= 40
    assert "Nothing was submitted." in out
    assert not _journal(capsys).get("applications")

    thin = {"title": "Platform Engineer", "description": "too short", "url": "https://jobs.example.test/thin"}
    code, out = _cli(capsys, ["job", "intake", USER, "--job", json.dumps(thin), "--track"])
    assert code != 0
    assert "Recovery:" in out
    assert not _journal(capsys).get("applications")

    code, out = _cli(capsys, ["job", "intake", USER, "--job", json.dumps(PASTED), "--track"])
    assert code == 0, out
    assert _journal(capsys)["applications"][0]["url"] == PASTED["url"]
    assert _journal(capsys)["applications"][0]["stage"] == "tracked"


def test_non_utf8_html_fails_without_a_traceback(
    capsys: pytest.CaptureFixture[str], tmp_path
) -> None:
    """Binary HTML is a clean failure. It must not dump a traceback."""
    _seed(capsys)
    path = tmp_path / "page.html"
    path.write_bytes(b"<html><title>\xff\xfe</title><p>not utf-8</p></html>")
    code, out = _cli(capsys, ["job", "intake", USER, "--html", str(path)])
    assert code == 1
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert "Traceback" not in out
    assert not _journal(capsys).get("applications")


def test_short_posting_is_still_thin(capsys: pytest.CaptureFixture[str]) -> None:
    """A description under 40 characters is not a posting. A 5-character floor would accept it."""
    _seed(capsys)
    description = "Own the deploy path."
    assert 5 < len(description) < 40
    job = {
        "title": "Platform Engineer",
        "company": "Northwind Labs",
        "description": description,
        "url": "https://jobs.example.test/short",
    }
    code, out = _cli(capsys, ["job", "intake", USER, "--job", json.dumps(job), "--track"])
    assert code == 1
    assert "FAIL:" in out
    assert "Recovery:" in out
    assert not _journal(capsys).get("applications")


def test_authwall_with_a_real_title_is_refused(capsys: pytest.CaptureFixture[str], tmp_path) -> None:
    """Login text with a real title is still not a posting.

    The body is longer than 40 characters, so a length floor alone would accept it.
    """
    from gomjobbar.intake import description_is_authwall, parse_job_posting

    _seed(capsys)
    page = tmp_path / "wall.html"
    page.write_text(
        "<html><head><title>Platform Engineer</title></head><body>"
        "<h1>Platform Engineer</h1>"
        "<p>Please sign in. Forgot password? Create an account. "
        "Authentication required before this board will show the role.</p>"
        "</body></html>",
        encoding="utf-8",
    )
    parsed = parse_job_posting(page.read_text(encoding="utf-8"))
    body = str(parsed.get("description") or "")
    assert parsed.get("title") == "Platform Engineer"
    assert len(body) > 40
    assert description_is_authwall(body)
    code, out = _cli(capsys, ["job", "intake", USER, "--html", str(page)])
    assert code == 1
    assert "no usable job title and description" in out
    assert "Authentication required" not in out
    assert "Recovery:" in out
    assert not _journal(capsys).get("applications")


def test_json_ld_graph_is_a_posting(capsys: pytest.CaptureFixture[str], tmp_path) -> None:
    """A JobPosting inside @graph is the posting, not an empty page."""
    _seed(capsys)
    page = tmp_path / "graph.html"
    page.write_text(
        "<html><head>"
        '<script type="application/ld+json">'
        '{"@graph":[{"@type":"JobPosting","title":"Platform Engineer",'
        '"description":"You will own the deploy path and write the on-call runbooks for the platform team.",'
        '"hiringOrganization":{"@type":"Organization","name":"Northwind Labs"}}]}'
        "</script></head><body></body></html>",
        encoding="utf-8",
    )
    code, out = _cli(capsys, ["job", "intake", USER, "--html", str(page)])
    assert code == 0, out
    assert "title: Platform Engineer" in out
    assert "company: Northwind Labs" in out
    assert "on-call runbooks" in out


def test_company_equal_to_title_is_cleared(capsys: pytest.CaptureFixture[str], tmp_path) -> None:
    """When the parsed company is the title, the company field is left blank."""
    _seed(capsys)
    page = tmp_path / "same.html"
    page.write_text(
        "<html><head>"
        '<script type="application/ld+json">'
        '{"@type":"JobPosting","title":"Platform Engineer",'
        '"description":"You will own the deploy path and write the on-call runbooks for the platform team.",'
        '"hiringOrganization":"Platform Engineer"}'
        "</script></head><body></body></html>",
        encoding="utf-8",
    )
    code, out = _cli(capsys, ["job", "intake", USER, "--html", str(page)])
    assert code == 0, out
    assert "title: Platform Engineer" in out
    company = next(line for line in out.splitlines() if line.startswith("company:"))
    assert company.removeprefix("company:").strip() == ""


@pytest.mark.parametrize("url", ["ftp://host/x", "file://host/x", "http:foo"])
def test_non_http_job_urls_are_refused(capsys: pytest.CaptureFixture[str], url: str) -> None:
    """ftp, file, and a scheme without a host are refused before any fetch."""
    from gomjobbar.intake import http_job_url

    assert http_job_url(url) is False
    _seed(capsys)
    code, out = _cli(capsys, ["job", "intake", USER, "--job-url", url])
    assert code == 1
    assert "refusing a non-http URL" in out
    assert "Recovery:" in out
    assert not _journal(capsys).get("applications")
