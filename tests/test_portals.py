"""LinkedIn guest and freehire search. Imports of gomjobbar.portals stay inside each test."""

from __future__ import annotations

import json
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "portals"

REMOTE_JOB = {
    "public_slug": "backend-engineer-acme-ab12cd34",
    "url": "https://boards.greenhouse.io/acme/jobs/1",
    "title": "Backend Engineer",
    "company": "Acme",
    "location": "Remote - EU",
    "description": "Build APIs with Go.",
    "work_mode": "remote",
    "posted_at": "2026-07-06T00:00:00Z",
}
ONSITE_JOB = {
    "public_slug": "office-engineer-acme-zz",
    "url": "https://boards.greenhouse.io/acme/jobs/2",
    "title": "Office Engineer",
    "company": "Acme",
    "location": "Berlin, Germany",
    "description": "On site only.",
    "work_mode": "onsite",
    "posted_at": "2026-07-01T00:00:00Z",
}


def _envelope(*jobs: dict) -> str:
    return json.dumps({"data": list(jobs), "meta": {"total": len(jobs)}, "error": None})


def test_linkedin_cards_parse_id_title_company_url() -> None:
    html = json.loads((FIXTURES / "linkedin-search-cards.json").read_text(encoding="utf-8"))
    from gomjobbar.portals import parse_linkedin_cards

    cards = parse_linkedin_cards(html)
    by_id = {card["portal_id"]: card for card in cards}
    card = by_id["4425498329"]
    assert card["title"] == "Artificial Intelligence Engineer"
    assert card["company"] == "Humans.tech"
    assert card["source"] == "linkedin"
    assert "4425498329" in card["url"]
    assert "?" not in card["url"]


def test_freehire_envelope_parses() -> None:
    body = (FIXTURES / "freehire-envelope.json").read_text(encoding="utf-8")
    from gomjobbar.portals import parse_freehire_envelope

    leads = parse_freehire_envelope(body)
    remote = next(lead for lead in leads if lead["portal_id"] == "backend-engineer-acme-ab12cd34")
    assert remote["title"] == "Intern - Fullstack & AI Innovation"
    assert remote["company"] == "Acme"
    assert remote["source"] == "freehire"
    assert remote["url"] == "https://boards.greenhouse.io/acme/jobs/1"
    assert remote["posted_at"] == "2026-07-06"
    assert remote["remote"] is True


def test_remote_filter_drops_onsite() -> None:
    from gomjobbar.portals import search_portal

    def transport(url: str, timeout: float = 15) -> dict[str, object]:
        assert "work_mode=remote" in url
        return {"status": 200, "text": _envelope(REMOTE_JOB, ONSITE_JOB), "headers": {}}

    report = search_portal("freehire", "engineer", transport=transport, sleep=lambda _s: None, clock=lambda: 0.0)
    titles = [lead["title"] for lead in report["leads"]]
    assert report["status"] == "PASS"
    assert "Backend Engineer" in titles
    assert "Office Engineer" not in titles

    def linkedin(url: str, timeout: float = 15) -> dict[str, object]:
        assert "f_WT=2" in url
        html = json.loads((FIXTURES / "linkedin-search-cards.json").read_text(encoding="utf-8"))
        return {"status": 200, "text": html, "headers": {}}

    guest = search_portal("linkedin", "engineer", transport=linkedin, sleep=lambda _s: None, clock=lambda: 0.0)
    assert guest["leads"] == []
    assert guest["status"] == "PASS"


def test_dedupe_against_existing_leads() -> None:
    from gomjobbar.portals import search_portal

    existing = [
        {
            "title": "Backend Engineer",
            "company": "Acme",
            "url": "https://boards.greenhouse.io/acme/jobs/1",
            "source": "freehire",
            "portal_id": "backend-engineer-acme-ab12cd34",
        }
    ]

    def transport(url: str, timeout: float = 15) -> dict[str, object]:
        return {"status": 200, "text": _envelope(REMOTE_JOB, {**REMOTE_JOB, "public_slug": "new-role-acme", "url": "https://boards.greenhouse.io/acme/jobs/9", "title": "New Role"}), "headers": {}}

    report = search_portal(
        "freehire",
        "engineer",
        existing=existing,
        transport=transport,
        sleep=lambda _s: None,
        clock=lambda: 0.0,
    )
    assert [lead["portal_id"] for lead in report["leads"]] == ["new-role-acme"]
    assert report["skipped_existing"] == 1


def test_429_then_200_honors_retry_after() -> None:
    from gomjobbar.portals import search_portal

    calls = {"n": 0}
    slept: list[float] = []
    now = {"t": 0.0}

    def transport(url: str, timeout: float = 15) -> dict[str, object]:
        calls["n"] += 1
        if calls["n"] == 1:
            return {"status": 429, "text": "", "headers": {"Retry-After": "3"}}
        return {"status": 200, "text": _envelope(REMOTE_JOB), "headers": {}}

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        now["t"] += seconds

    report = search_portal(
        "freehire",
        "engineer",
        transport=transport,
        sleep=sleep,
        clock=lambda: now["t"],
        rng=lambda: 0.0,
        delay=2,
    )
    assert report["status"] == "PASS"
    assert calls["n"] == 2
    assert slept and slept[0] >= 3
    assert report["leads"][0]["title"] == "Backend Engineer"


def test_persistent_429_fails_with_recovery() -> None:
    from gomjobbar.portals import search_portal

    def transport(url: str, timeout: float = 15) -> dict[str, object]:
        return {"status": 429, "text": "slow down", "headers": {"Retry-After": "1"}}

    report = search_portal(
        "freehire",
        "engineer",
        transport=transport,
        sleep=lambda _s: None,
        clock=lambda: 0.0,
        rng=lambda: 0.0,
    )
    assert report["status"] == "FAIL"
    assert report["leads"] == []
    assert "Recovery" in report["recovery"]
    assert "429" in report["recovery"]


def test_error_envelope_and_malformed_payload_fail() -> None:
    from gomjobbar.portals import search_portal

    def bad_json(url: str, timeout: float = 15) -> dict[str, object]:
        return {"status": 200, "text": "not-json", "headers": {}}

    malformed = search_portal("freehire", "engineer", transport=bad_json, sleep=lambda _s: None, clock=lambda: 0.0)
    assert malformed["status"] == "FAIL"
    assert malformed["leads"] == []
    assert "Recovery" in malformed["recovery"]

    def error_envelope(url: str, timeout: float = 15) -> dict[str, object]:
        return {
            "status": 200,
            "text": json.dumps({"data": [], "meta": {}, "error": "query rejected"}),
            "headers": {},
        }

    rejected = search_portal(
        "freehire", "engineer", transport=error_envelope, sleep=lambda _s: None, clock=lambda: 0.0
    )
    assert rejected["status"] == "FAIL"
    assert rejected["leads"] == []
    assert "query rejected" in rejected["recovery"]
    assert "Recovery" in rejected["recovery"]


def test_to_leads_writes_only_new_leads(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.cli import main_cli
    from gomjobbar.config import CONFIG
    from gomjobbar.intelligence import GomJobbar

    monkeypatch.setitem(CONFIG, "db_path", str(tmp_path / "journal.db"))
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.setitem(CONFIG, "grok_api_key", None)
    GomJobbar().update_journal(
        "ada",
        {
            "name": "Ada",
            "job_leads": [
                {
                    "title": "Backend Engineer",
                    "company": "Acme",
                    "url": "https://boards.greenhouse.io/acme/jobs/1",
                    "source": "mailbox",
                    "load_status": "saved",
                }
            ],
        },
    )
    body = _envelope(
        REMOTE_JOB,
        {**REMOTE_JOB, "public_slug": "new-role-acme", "url": "https://boards.greenhouse.io/acme/jobs/9", "title": "New Role"},
    )
    seen: list[object] = []

    class _Resp:
        status = 200
        headers: dict[str, str] = {}

        def read(self, _n: int = -1) -> bytes:
            return body.encode()

        def __enter__(self) -> "_Resp":
            return self

        def __exit__(self, *_a: object) -> bool:
            return False

    def urlopen(req: object, timeout: float = 15) -> _Resp:
        seen.append(req)
        method = getattr(req, "get_method", lambda: "")()
        assert method == "GET"
        headers = {key.lower(): value for key, value in req.header_items()}  # type: ignore[attr-defined]
        assert "cookie" not in headers
        assert "authorization" not in headers
        assert "gom-jabbar" in headers.get("user-agent", "").lower()
        return _Resp()

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    code = main_cli(
        [
            "discover",
            "--portal",
            "freehire",
            "--query",
            "engineer",
            "--limit",
            "5",
            "--to-leads",
            "ada",
            "--delay",
            "1",
        ]
    )
    assert code == 0
    assert len(seen) == 1
    journal = GomJobbar().get_journal("ada")
    assert journal is not None
    leads = journal["job_leads"]
    urls = [lead["url"] for lead in leads]
    assert urls == [
        "https://boards.greenhouse.io/acme/jobs/1",
        "https://boards.greenhouse.io/acme/jobs/9",
    ]
    added = leads[1]
    assert "load_status" not in added
    assert added["source"] == "freehire"
    assert leads[0]["load_status"] == "saved"


def _quiet_search(body: str, portal: str = "linkedin") -> dict:
    from gomjobbar.portals import search_portal

    def transport(url: str, timeout: float = 15, headers: dict | None = None) -> dict[str, object]:
        return {"status": 200, "text": body, "headers": {}}

    return search_portal(
        portal,
        "engineer",
        transport=transport,
        sleep=lambda _seconds: None,
        clock=lambda: 0.0,
        rng=lambda: 0.0,
        delay=1,
    )


def test_linkedin_unparsed_body_is_not_a_pass() -> None:
    bodies = (
        "<html><title>Auth Wall</title><p>Join LinkedIn to see this job.</p></html>",
        "",
        "this is not a guest search result !!!",
    )
    for body in bodies:
        report = _quiet_search(body)
        assert report["status"] == "FAIL", report
        assert report["leads"] == []
        assert str(report["recovery"]).startswith("FAIL")
        assert report["submitted"] is False


def test_bad_lead_urls_titles_and_freehire_fields_are_rejected() -> None:
    card = """
    <div data-entity-urn="urn:li:jobPosting:99">
    <a class="base-card__full-link" href="javascript:alert(1)">x</a>
    <h3 class="base-search-card__title"><script>alert(1)</script> Eng &amp; Ops</h3>
    <h4 class="base-search-card__subtitle">Acme</h4>
    <span class="job-search-card__location">Remote</span>
    </div>
    """
    linkedin = _quiet_search(card)
    assert linkedin["status"] == "PASS", linkedin
    assert len(linkedin["leads"]) == 1
    lead = linkedin["leads"][0]
    assert lead["url"].startswith("https://")
    assert "javascript:" not in lead["url"].lower()
    assert "alert" not in lead["title"].lower()
    assert lead["title"] == "Eng & Ops"
    assert linkedin["submitted"] is False

    payload = {
        "data": [
            {
                "title": ["t"],
                "company": {"a": 1},
                "url": "javascript:alert(1)",
                "public_slug": "bad",
                "location": "Remote",
            },
            {
                "title": "",
                "url": "https://freehire.me/jobs/empty",
                "public_slug": "empty",
                "location": "Remote",
            },
            {
                "title": "Engineer",
                "company": {"a": 1},
                "url": "https://freehire.me/jobs/ok",
                "public_slug": "ok",
                "location": "Remote",
                "description": {"a": 1},
                "work_mode": {"a": 1},
            },
        ],
        "meta": {},
        "error": None,
    }
    report = _quiet_search(json.dumps(payload), "freehire")
    assert report["status"] == "PASS", report
    assert report["submitted"] is False
    blob = json.dumps(report["leads"])
    assert "['t']" not in blob
    assert "{'a': 1}" not in blob
    assert "(untitled)" not in blob
    assert [item["title"] for item in report["leads"]] == ["Engineer"]
    kept = report["leads"][0]
    assert kept["company"] == ""
    assert "description" not in kept or kept["description"] == ""


