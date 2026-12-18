"""Default review and tailor --review make no company-site requests.

Decision 0025 does not authorise a company-site fetch. Imports stay inside
each test. No live HTTP.
"""

from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

JOB = {
    "title": "Staff Platform Engineer",
    "company": "Example Corp",
    "domain": "example.com",
    "description": "Required: Kubernetes on Linux.",
    "url": "https://jobs.example.com/1",
}
CV = "# Ada Lovelace\nada@example.com\n\n## Experience\n- Ran Python services on Linux.\n"
LETTER = "Ada Lovelace\nada@example.com\n\nI want the staff role.\n"
NOTE = "research: not run (Decision 0025)"
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _drafts(tmp_path: Path) -> Path:
    art = tmp_path / "art"
    art.mkdir()
    (art / "tailored_resume.md").write_text(CV, encoding="utf-8")
    (art / "cover_letter.md").write_text(LETTER, encoding="utf-8")
    return art


def _offline(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "db_path", str(tmp_path / "journal.db"))
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.setitem(CONFIG, "grok_api_key", None)


def _guard(monkeypatch) -> list[str]:
    """Record every URL and socket host. Refuse the connection. Do not leave the box."""
    seen: list[str] = []

    def urlopen(req: object, *args: object, **kwargs: object) -> object:
        url = str(getattr(req, "full_url", req))
        seen.append(url)
        raise OSError("blocked in test")

    def create_connection(address: object, *args: object, **kwargs: object) -> object:
        host = address[0] if isinstance(address, tuple) else str(address)
        seen.append(f"socket:{host}")
        raise OSError("blocked in test")

    def connect(self: socket.socket, address: object, *args: object, **kwargs: object) -> None:
        # requests/urllib3 build their own socket and call connect(), bypassing
        # socket.create_connection, so the guard must sit on the socket itself.
        host = address[0] if isinstance(address, tuple) else str(address)
        seen.append(f"socket:{host}")
        raise OSError("blocked in test")

    def connect_ex(self: socket.socket, address: object, *args: object, **kwargs: object) -> int:
        connect(self, address)
        return 1

    real_getaddrinfo = socket.getaddrinfo

    def getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        # No real DNS for a company host either: record it and refuse.
        name = host.decode() if isinstance(host, bytes) else str(host)
        if name not in _LOOPBACK:
            seen.append(f"socket:{name}")
            raise socket.gaierror("blocked in test")
        return real_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    return seen


def _assert_no_company(seen: list[str]) -> None:
    for item in seen:
        if item.startswith("socket:"):
            host = item.split(":", 1)[1]
        else:
            host = urlsplit(item).hostname or ""
        assert host in _LOOPBACK, f"company request: {item}"


def test_default_review_makes_zero_requests(tmp_path: Path, monkeypatch, capsys) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.cli import main_cli
    from gomjobbar.review import review_artifacts

    seen = _guard(monkeypatch)
    art = _drafts(tmp_path)
    report = review_artifacts(art, job=JOB, journal={})
    assert seen == []
    assert report["research_note"] == NOTE
    assert report["submitted"] is False

    code = main_cli(["review", "ada", "--artifacts", str(art), "--job", json.dumps(JOB), "--heuristic"])
    assert code == 0
    _assert_no_company(seen)
    saved = json.loads((art / "review.json").read_text(encoding="utf-8"))
    assert saved["research_note"] == NOTE
    printed = capsys.readouterr().out
    assert NOTE in printed


@pytest.mark.parametrize("mode", [[], ["--heuristic"]], ids=["default", "heuristic"])
def test_tailor_review_makes_zero_company_requests(tmp_path: Path, monkeypatch, mode: list[str]) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar.cli import main_cli
    from gomjobbar.intelligence import GomJobbar

    journal = {
        "name": "Ada Lovelace",
        "experiences": [
            {
                "title": "Platform Engineer",
                "company": "Example Corp",
                "description": "Ran Python services on Linux.",
            }
        ],
    }
    GomJobbar().update_journal("ada", journal)
    seen = _guard(monkeypatch)
    out = tmp_path / "out"
    code = main_cli(
        [
            "tailor",
            "ada",
            "--job",
            json.dumps(JOB),
            "--output",
            str(out),
            "--review",
            *mode,
            "--skip-preflight",
        ]
    )
    assert code == 0
    _assert_no_company(seen)
    assert (out / "review.json").is_file()
    saved = json.loads((out / "review.json").read_text(encoding="utf-8"))
    assert saved["research_note"] == NOTE
    assert saved["submitted"] is False
