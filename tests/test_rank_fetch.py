"""rank --fetch uses the polite client. No live HTTP.

Imports stay inside each test.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

GUEST = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting"


def _offline(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "db_path", str(tmp_path / "journal.db"))
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.setitem(CONFIG, "grok_api_key", None)


def _clock():
    state = {"t": 50.0}

    def now() -> float:
        return state["t"]

    def pause(seconds: float) -> None:
        state["t"] += float(seconds)

    return state, now, pause


def _lead(lead_id: str, job_id: str) -> dict[str, str]:
    return {
        "id": lead_id,
        "title": f"Engineer {lead_id}",
        "company": "Acme",
        "description": "thin",
        "source": "linkedin",
        "url": f"https://www.linkedin.com/jobs/view/{job_id}",
    }


class _Body:
    def __init__(self, text: str) -> None:
        self._raw = text.encode()
        self.status = 200
        self.headers: dict[str, str] = {}

    def read(self, _n: int = -1) -> bytes:
        return self._raw

    def __enter__(self) -> "_Body":
        return self

    def __exit__(self, *_args: object) -> bool:
        return False


def test_rank_fetch_linkedin_uses_guest_endpoint_and_spaces(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.portals import UA
    from gomjobbar.rank import rank_leads

    state, now, pause = _clock()
    monkeypatch.setattr(time, "sleep", pause)
    monkeypatch.setattr(time, "monotonic", now)
    urls: list[str] = []
    agents: list[str] = []
    stamps: list[float] = []

    def requests_get(url: str, headers: dict | None = None, timeout: float = 15, **_kwargs: object) -> object:
        urls.append(url)
        stamps.append(state["t"])
        agent = ""
        for key, value in (headers or {}).items():
            if str(key).lower() == "user-agent":
                agent = str(value)
        agents.append(agent)

        class _Response:
            text = "<html><div class='description__text'>A long enough guest description for ranking.</div></html>"
            status_code = 200

            def raise_for_status(self) -> None:
                return None

        return _Response()

    def urlopen(req: object, timeout: float = 15) -> _Body:
        url = str(getattr(req, "full_url", req))
        urls.append(url)
        stamps.append(state["t"])
        agent = ""
        header_items = getattr(req, "header_items", None)
        rows = header_items() if callable(header_items) else []
        if isinstance(rows, list):
            for pair in rows:
                if not isinstance(pair, tuple) or len(pair) != 2:
                    continue
                key, value = str(pair[0]), str(pair[1])
                if key.lower() == "user-agent":
                    agent = value
        agents.append(agent)
        return _Body(
            "<html><div class='description__text'>A long enough guest description for ranking this lead.</div></html>"
        )

    monkeypatch.setattr("requests.get", requests_get)
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    GomJobbar().update_journal(
        "ada",
        {
            "name": "Ada",
            "skills": ["Python"],
            "experiences": [{"title": "Engineer", "company": "Acme", "description": "Python services"}],
            "job_leads": [_lead("a", "111"), _lead("b", "222")],
        },
    )
    report = rank_leads(GomJobbar(), "ada", fetch=True)
    assert report["status"] == "PASS"
    assert len(report["rows"]) == 2
    assert urls, "fetch made no requests"
    assert urls == [f"{GUEST}/111", f"{GUEST}/222"]
    assert all("/jobs/view" not in url for url in urls)
    assert agents
    assert all(agent == UA for agent in agents)
    assert all("Mozilla" not in agent for agent in agents)
    gaps = [stamps[i] - stamps[i - 1] for i in range(1, len(stamps))]
    assert gaps and all(gap >= 1.0 for gap in gaps)


def test_rank_fetch_failure_warns_and_still_ranks(tmp_path: Path, monkeypatch, capsys) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.cli import main_cli
    from gomjobbar.intelligence import GomJobbar

    def requests_get(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError("offline")

    def urlopen(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError("offline")

    monkeypatch.setattr("requests.get", requests_get)
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    GomJobbar().update_journal(
        "ada",
        {
            "name": "Ada",
            "skills": ["Python"],
            "experiences": [{"title": "Engineer", "company": "Acme", "description": "Python services"}],
            "job_leads": [_lead("a", "111")],
        },
    )
    code = main_cli(["rank", "ada", "--fetch"])
    out = capsys.readouterr().out
    assert code == 0
    assert "warning:" in out
    assert "Recovery" in out
    payload = json.loads(out[out.index("{") :])
    assert payload["status"] == "PASS"
    assert len(payload["rows"]) == 1
    assert payload["rows"][0]["title"] == "Engineer a"
    assert isinstance(payload["rows"][0]["score"], (int, float))


def test_rank_fetch_skips_hosts_outside_the_allow_list(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.rank import rank_leads

    urls: list[str] = []

    def transport(url: str, timeout: float = 15, headers: dict | None = None) -> dict[str, object]:
        urls.append(url)
        return {"status": 200, "text": "A long enough description from the freehire API for this lead.", "headers": {}}

    GomJobbar().update_journal(
        "ada",
        {
            "name": "Ada",
            "skills": ["Python"],
            "experiences": [{"title": "Engineer", "company": "Acme", "description": "Python services"}],
            "job_leads": [
                {
                    "id": "gh",
                    "title": "Greenhouse role",
                    "company": "Acme",
                    "description": "thin",
                    "source": "web",
                    "url": "https://boards.greenhouse.io/acme/jobs/123",
                },
                {
                    "id": "co",
                    "title": "Careers role",
                    "company": "Acme",
                    "description": "thin",
                    "source": "web",
                    "url": "https://careers.acme.example/jobs/9",
                },
                {
                    "id": "fh",
                    "title": "Freehire role",
                    "company": "Acme",
                    "description": "thin",
                    "source": "freehire",
                    "url": "https://freehire.me/api/v1/agent/jobs/99",
                },
            ],
        },
    )
    report = rank_leads(GomJobbar(), "ada", fetch=True, transport=transport)
    assert report["status"] == "PASS"
    assert urls == ["https://freehire.me/api/v1/agent/jobs/99"]
    blob = " ".join(report["warnings"])
    assert "boards.greenhouse.io" not in urls
    assert "Nothing was requested" in blob
    assert report["submitted"] is False


def test_short_successful_fetch_is_not_repeated_and_a_cleared_mark_fetches_again(
    tmp_path: Path, monkeypatch
) -> None:
    """A stored short detail is not fetched again. Clearing the mark retries the GET.

    A page with no description block is not marked, so the next run still fetches.
    """
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.rank import rank_leads

    urls: list[str] = []

    def transport(url: str, timeout: float = 15, headers: dict | None = None) -> dict[str, object]:
        urls.append(url)
        if len(urls) == 1:
            return {"status": 200, "text": "<html>no description block</html>", "headers": {}}
        return {
            "status": 200,
            "text": '<div class="description__text">Kept short on purpose.</div>',
            "headers": {},
        }

    journal = {
        "name": "Ada",
        "skills": ["Python"],
        "experiences": [{"title": "Engineer", "company": "Acme", "description": "Python services"}],
        "job_leads": [_lead("a", "111")],
    }
    jb = GomJobbar()
    jb.update_journal("ada", journal)
    first = rank_leads(jb, "ada", fetch=True, transport=transport)
    second = rank_leads(jb, "ada", fetch=True, transport=transport)
    assert first["status"] == "PASS"
    assert second["status"] == "PASS"
    assert urls == [f"{GUEST}/111", f"{GUEST}/111"]
    saved = jb.get_journal("ada") or {}
    assert "job_rank" not in saved
    lead = saved["job_leads"][0]
    assert lead["description"] == "Kept short on purpose."
    assert lead["detail_fetched_url"] == "https://www.linkedin.com/jobs/view/111"
    assert len(lead["description"]) < 40

    third = rank_leads(jb, "ada", fetch=True, transport=transport)
    assert third["status"] == "PASS"
    assert urls == [f"{GUEST}/111", f"{GUEST}/111"]

    lead["detail_fetched_url"] = ""
    jb.update_journal("ada", saved)
    fourth = rank_leads(jb, "ada", fetch=True, transport=transport)
    assert fourth["status"] == "PASS"
    assert urls == [f"{GUEST}/111", f"{GUEST}/111", f"{GUEST}/111"]


def test_freehire_error_envelope_is_not_cached(tmp_path: Path, monkeypatch) -> None:
    """An HTTP 200 error envelope is not a loaded detail. The next run fetches again.

    A plain text body is still stored. Clearing nothing is required when the
    body was an error: the mark stays unset, so recovery is just to rank again.
    """
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.rank import rank_leads

    url = "https://freehire.me/api/v1/agent/jobs/99"
    urls: list[str] = []

    def transport(requested: str, timeout: float = 15, headers: dict | None = None) -> dict[str, object]:
        urls.append(requested)
        return {"status": 200, "text": '{"error":"unavailable"}', "headers": {}}

    jb = GomJobbar()
    jb.update_journal(
        "ada",
        {
            "name": "Ada",
            "skills": ["Python"],
            "experiences": [{"title": "Engineer", "company": "Acme", "description": "Python services"}],
            "job_leads": [
                {
                    "id": "a",
                    "title": "Engineer a",
                    "company": "Acme",
                    "description": "thin",
                    "source": "freehire",
                    "url": url,
                }
            ],
        },
    )
    first = rank_leads(jb, "ada", fetch=True, transport=transport)
    second = rank_leads(jb, "ada", fetch=True, transport=transport)
    assert first["status"] == "PASS"
    assert second["status"] == "PASS"
    assert urls == [url, url]
    saved = jb.get_journal("ada") or {}
    lead = saved["job_leads"][0]
    assert lead["description"] == "thin"
    assert not lead.get("detail_fetched_url")
    assert "job_rank" not in saved


def test_failed_rank_fetch_is_attempted_again(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.rank import rank_leads

    urls: list[str] = []

    def transport(url: str, timeout: float = 15, headers: dict | None = None) -> dict[str, object]:
        urls.append(url)
        raise OSError("offline")

    journal = {
        "name": "Ada",
        "skills": ["Python"],
        "experiences": [{"title": "Engineer", "company": "Acme", "description": "Python services"}],
        "job_leads": [_lead("a", "111")],
    }
    jb = GomJobbar()
    jb.update_journal("ada", journal)
    first = rank_leads(jb, "ada", fetch=True, transport=transport)
    second = rank_leads(jb, "ada", fetch=True, transport=transport)
    assert first["status"] == "PASS"
    assert second["status"] == "PASS"
    assert urls == [f"{GUEST}/111", f"{GUEST}/111"]
    assert any("fetch failed" in warning for warning in first["warnings"])


def test_failed_rank_fetch_still_spaces_the_next_get(tmp_path: Path, monkeypatch) -> None:
    """R-B2: after a failed detail GET, the next rank --fetch GET waits the full gap."""
    _offline(monkeypatch, tmp_path)
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.rank import rank_leads

    calls: list[tuple[str, float]] = []

    def transport(url: str, timeout: float = 15, headers: dict | None = None) -> dict[str, object]:
        calls.append((url, time.monotonic()))
        if url.endswith("/111"):
            raise OSError("offline")
        return {"status": 200, "text": "<div class=\"show-more-less-html__markup\">Python on Linux, long enough text.</div>", "headers": {}}

    jb = GomJobbar()
    jb.update_journal(
        "ada",
        {
            "name": "Ada",
            "skills": ["Python"],
            "experiences": [{"title": "Engineer", "company": "Acme", "description": "Python services"}],
            "job_leads": [_lead("a", "111"), _lead("b", "222")],
        },
    )
    result = rank_leads(jb, "ada", fetch=True, transport=transport)
    assert result["status"] == "PASS"
    assert sorted(url for url, _ in calls) == [f"{GUEST}/111", f"{GUEST}/222"]
    gaps = [later - earlier for (_, earlier), (_, later) in zip(calls, calls[1:])]
    assert gaps and min(gaps) >= 0.99, gaps
