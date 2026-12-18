"""T-0024 / #24 — seed catalog + non-UI fetch. HITL, never auto-submit.

These go through the CLI and the real ``data/niche_job_boards.json``.
HTTP is the only double (awkward network boundary). A bug that drops a
strategy-tier board, treats a bad Remotive payload as success, scrapes a
board with no feed, or POSTs will fail.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from gomjobbar.cli import main_cli
from gomjobbar.niche_sources import load_catalog

FIXTURES = Path(__file__).resolve().parent / "fixtures"

# Strategy tier table, independent of the JSON file. Untiered names are in the
# transcribed list but not in that table — the seed must not invent a tier.
TIER_S = {
    "remotive",
    "dynamite-jobs",
    "remotehub",
    "remote-hunt",
    "goremote",
    "remotejobr",
    "techjobs",
}
TIER_A = {"wordpress-jobs", "laravel-jobs", "rubynow-jobs", "jobs-in-pods", "awesome-jobs"}
TIER_B = {"powertofly", "remote-woman", "idealist", "virtual-assistant-jobs", "outsourcely"}
TIER_C = {
    "outsourcing-jobs-ph",
    "remotebaba",
    "jobmote",
    "jobscribe",
    "outsourcing-insight",
    "remoters",
    "cloudstaff",
    "crossover",
}
TIER_D = {"cloudpeeps", "simply-communicate"}
UNTIERED = {"remote-work-hub", "remote-jobs-club", "the-muse"}


def test_seed_matches_strategy_tiers_and_refuses_submit():
    catalog = load_catalog()
    boards = {b["id"]: b for b in catalog["boards"]}
    assert set(boards) == TIER_S | TIER_A | TIER_B | TIER_C | TIER_D | UNTIERED
    assert {i for i, b in boards.items() if b["tier"] == "S"} == TIER_S
    assert {i for i, b in boards.items() if b["tier"] == "A"} == TIER_A
    assert {i for i, b in boards.items() if b["tier"] == "B"} == TIER_B
    assert {i for i, b in boards.items() if b["tier"] == "C"} == TIER_C
    assert {i for i, b in boards.items() if b["tier"] == "D"} == TIER_D
    assert {i for i, b in boards.items() if b["tier"] is None} == UNTIERED
    assert "jobspy" not in boards
    assert catalog["auto_submit"] is False and catalog["hitl"] is True
    remotive = boards["remotive"]["fetch"]
    assert remotive["kind"] == "remotive_json"
    assert remotive["method"] == "GET"
    assert remotive["feed_url"] == "https://remotive.com/api/remote-jobs"
    assert boards["dynamite-jobs"]["fetch"]["kind"] == "none"
    assert all(b["auto_submit"] is False for b in boards.values())
    assert all(b["fetch"]["method"] == "GET" for b in boards.values())


def test_cli_lists_tier_s_offline_without_http(capsys):
    def _no_http(*_a, **_k):
        raise AssertionError("catalog list must not touch the network")

    with patch("requests.get", side_effect=_no_http), patch("requests.post", side_effect=_no_http):
        code = main_cli(["discover", "--niche", "--tier", "S"])
    out = capsys.readouterr().out
    assert code == 0
    for board_id in TIER_S:
        assert board_id in out
    assert "wordpress-jobs" not in out
    assert "Nothing fetched" in out
    assert "Nothing submitted" in out
    assert "jobspy" not in out.lower()


def test_cli_fetch_remotive_parses_feed_and_does_not_post(capsys):
    payload = json.loads((FIXTURES / "remotive_remote_jobs.json").read_text(encoding="utf-8"))
    response = _response(json.dumps(payload), url="https://remotive.com/api/remote-jobs?limit=5")
    with patch("requests.get", return_value=response) as get, patch(
        "requests.post", side_effect=AssertionError("POST would be auto-submit")
    ):
        code = main_cli(["discover", "--niche", "--fetch", "--board", "remotive", "--limit", "5"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "Platform Engineer" in out
    assert "Site Reliability Engineer" in out
    assert "https://remotive.com/remote-jobs/devops/platform-engineer-101" in out
    assert "source_platform=remotive" in out
    assert "submitted=false" in out
    assert "Remotive" in out
    get.assert_called_once()
    called_url = get.call_args.args[0] if get.call_args.args else get.call_args.kwargs.get("url")
    # requests.get(url, headers=...) — positional url
    if called_url is None:
        called_url = get.call_args.args[0]
    assert str(called_url).startswith("https://remotive.com/api/remote-jobs")
    assert "limit=5" in str(called_url)


def test_cli_fetch_omitted_limit_requests_twenty_and_explicit_limit_still_wins(capsys):
    """A bare niche fetch asks for 20 listings. --limit 50 is the wider page."""
    payload = json.loads((FIXTURES / "remotive_remote_jobs.json").read_text(encoding="utf-8"))
    response = _response(json.dumps(payload), url="https://remotive.com/api/remote-jobs?limit=20")

    def _url(get) -> str:
        called = get.call_args.args[0] if get.call_args.args else get.call_args.kwargs.get("url")
        return str(called)

    with patch("requests.get", return_value=response) as get, patch(
        "requests.post", side_effect=AssertionError("POST would be auto-submit")
    ):
        code = main_cli(["discover", "--niche", "--fetch", "--board", "remotive"])
    out = capsys.readouterr().out
    assert code == 0, out
    bare = _url(get)
    assert "limit=20" in bare
    assert "limit=50" not in bare

    with patch("requests.get", return_value=response) as wider, patch(
        "requests.post", side_effect=AssertionError("POST would be auto-submit")
    ):
        code = main_cli(["discover", "--niche", "--fetch", "--board", "remotive", "--limit", "50"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "limit=50" in _url(wider)


def test_cli_fetch_bad_payload_fails_instead_of_empty_success(capsys):
    response = _response('{"0-legal-notice": "no jobs key"}', url="https://remotive.com/api/remote-jobs?limit=20")
    with patch("requests.get", return_value=response):
        code = main_cli(["discover", "--niche", "--fetch", "--board", "remotive"])
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert code == 1
    assert "operate-or-FAIL" in text
    assert "Fetched" not in text
    assert "Platform Engineer" not in text


def test_cli_fetch_count_mismatch_fails(capsys):
    body = {
        "job-count": 2,
        "jobs": [
            {
                "url": "https://remotive.com/remote-jobs/devops/only-one",
                "title": "Only One",
                "company_name": "Acme",
            }
        ],
    }
    response = _response(json.dumps(body), url="https://remotive.com/api/remote-jobs?limit=20")
    with patch("requests.get", return_value=response):
        code = main_cli(["discover", "--niche", "--fetch", "--board", "remotive"])
    text = capsys.readouterr().out
    assert code == 1
    assert "operate-or-FAIL" in text
    assert "Only One" not in text


def test_cli_fetch_without_feed_does_not_scrape(capsys):
    def _no_http(*_a, **_k):
        raise AssertionError("no-feed board must not be requested")

    with patch("requests.get", side_effect=_no_http), patch("requests.post", side_effect=_no_http):
        code = main_cli(["discover", "--niche", "--fetch", "--board", "dynamite-jobs"])
    text = capsys.readouterr().out
    assert code == 1
    assert "no public read-only feed" in text
    assert "scraper" in text.lower() or "Playwright" in text


def test_cli_fetch_requires_one_board_so_it_cannot_spray(capsys):
    def _no_http(*_a, **_k):
        raise AssertionError("multi-board fetch must not send requests")

    with patch("requests.get", side_effect=_no_http):
        code = main_cli(["discover", "--niche", "--fetch", "--tier", "S"])
    text = capsys.readouterr().out
    assert code == 1
    assert "--board" in text


def test_cli_unknown_board_is_not_jobspy(capsys):
    code = main_cli(["discover", "--niche", "--board", "jobspy"])
    text = capsys.readouterr().out
    assert code == 1
    assert "unknown niche board" in text


def _response(body: str, *, url: str):
    class _Resp:
        def __init__(self) -> None:
            self.text = body
            self.url = url
            self.status_code = 200

        def raise_for_status(self) -> None:
            return None

    return _Resp()


def test_catalog_missing_file_fails(tmp_path: Path, capsys):
    missing = tmp_path / "nope.json"
    with patch("gomjobbar.niche_sources.catalog_path", return_value=missing):
        code = main_cli(["discover", "--niche"])
    text = capsys.readouterr().out
    assert code == 1
    assert "catalog missing" in text
    assert "Nothing fetched" not in text
