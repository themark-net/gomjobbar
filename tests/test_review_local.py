"""Reviewer and rank stay on the machine unless rank --cloud is set.

Imports stay inside each test. No cloud LM. The generate-route test starts a
child CLI against an in-process server on 127.0.0.1. Nothing else uses HTTP.
"""

from __future__ import annotations

import json
from pathlib import Path

CV = "# Ada Lovelace\nada@example.com\n\n## Experience\n- Ran Python services on Linux at Example Corp.\n"
LETTER = "Ada Lovelace\nada@example.com\n\nI want the staff role at Example Corp.\n"
JOURNAL = {
    "name": "Ada Lovelace",
    "experiences": [{"title": "Engineer", "company": "Example Corp", "description": "Python services on Linux."}],
}
JOB = {"title": "Engineer", "company": "Example Corp", "description": "Python on Linux."}


def _offline(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "db_path", str(tmp_path / "journal.db"))
    monkeypatch.setitem(CONFIG, "use_ollama", False)
    monkeypatch.setitem(CONFIG, "grok_api_key", None)


def _drafts(tmp_path: Path) -> Path:
    art = tmp_path / "art"
    art.mkdir()
    (art / "tailored_resume.md").write_text(CV, encoding="utf-8")
    (art / "cover_letter.md").write_text(LETTER, encoding="utf-8")
    return art


def _record_lm(monkeypatch) -> list[str]:
    import dspy

    built: list[str] = []

    def factory(*args: object, **kwargs: object) -> object:
        model = kwargs.get("model", args[0] if args else "")
        built.append(str(model))

        class _LM:
            def __init__(self) -> None:
                self.model = str(model)

            def complete(self, _prompt: str) -> str:
                return json.dumps({"edits": [], "suggestions": ["ok"]})

        return _LM()

    monkeypatch.setattr(dspy, "LM", factory)
    return built


class _FakeOllama:
    def __init__(self, model: str) -> None:
        self.model = f"ollama/{model}"


class _Pred:
    def __init__(self, score: int) -> None:
        self.overall_score = score
        self.skills_match = score
        self.experience_match = score
        self.qualification_match = score
        self.reasoning = "Matched the journal role."
        self.recommendations = ["Keep the draft."]
        self.missing_skills: list[str] = []
        self.strength_areas = ["Python"]


def _predict_requiring_context(seen: list[object], *, score: int = 80):
    """Stand-in for dspy.Predict. Raises when the worker thread has no LM."""

    def factory(_signature: object) -> object:
        class _Call:
            def __call__(self, **_kwargs: object) -> _Pred:
                import dspy

                lm = dspy.settings.lm
                if lm is None:
                    raise RuntimeError("No LM is loaded")
                seen.append(lm)
                return _Pred(score)

        return _Call()

    return factory


def _no_cloud(models: list[str]) -> None:
    assert models, "expected the reviewer to consider a model"
    assert not any(model.startswith("xai/") for model in models)
    assert not any(model.endswith(":cloud") for model in models)


def test_building_a_local_lm_sets_the_cost_map(monkeypatch) -> None:
    monkeypatch.delenv("LITELLM_LOCAL_MODEL_COST_MAP", raising=False)
    import os

    import dspy

    seen: list[str | None] = []

    def factory(*_args: object, **kwargs: object) -> object:
        seen.append(os.environ.get("LITELLM_LOCAL_MODEL_COST_MAP"))

        class _LM:
            model = str(kwargs.get("model") or "")

        return _LM()

    monkeypatch.setattr(dspy, "LM", factory)
    from gomjobbar.review import ollama_lm

    ollama_lm("qwen2.5:14b")
    assert seen == ["True"]
    assert os.environ.get("LITELLM_LOCAL_MODEL_COST_MAP") == "True"


def test_reviewer_never_constructs_a_cloud_lm(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    monkeypatch.setenv("GROK_API_KEY", "test-not-a-key")
    monkeypatch.setenv("XAI_API_KEY", "test-not-a-key")
    monkeypatch.setenv("DEFAULT_MODEL", "xai/grok-4")
    monkeypatch.setenv("USE_OLLAMA", "true")
    monkeypatch.setenv("REVIEWER_OLLAMA_MODEL", "demo:cloud")
    from gomjobbar import review

    monkeypatch.setattr(review, "_ollama_up", lambda: True)
    monkeypatch.setattr(review, "ollama_model_names", lambda: ["demo:cloud", "qwen2.5:14b"], raising=False)
    built = _record_lm(monkeypatch)
    review.review_texts(cv=CV, letter=LETTER, journal=JOURNAL, job=JOB, allow_live=True)
    _no_cloud(built)
    built.clear()
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("REVIEWER_OLLAMA_MODEL", raising=False)
    review.review_texts(cv=CV, letter=LETTER, journal=JOURNAL, job=JOB, allow_live=True)
    assert not any(model.startswith("xai/") or model.endswith(":cloud") for model in built)


def test_cli_review_uses_ollama_when_the_probe_is_up(tmp_path: Path, monkeypatch, capsys) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar import review
    from gomjobbar.cli import main_cli

    class Fake:
        model = "ollama/qwen2.5:14b"

        def complete(self, _prompt: str) -> str:
            return json.dumps({"edits": [], "suggestions": ["Grounding looks consistent."]})

    monkeypatch.setattr(review, "build_local_reviewer_lm", lambda: Fake(), raising=False)
    art = _drafts(tmp_path)
    code = main_cli(["review", "ada", "--artifacts", str(art), "--job", json.dumps(JOB)])
    assert code == 0
    capsys.readouterr()
    saved = json.loads((art / "review.json").read_text(encoding="utf-8"))
    assert str(saved["backend"]).startswith("ollama")
    assert not str(saved["backend"]).endswith(":cloud")


def test_cli_review_probe_down_is_heuristic_review(tmp_path: Path, monkeypatch, capsys) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar import review
    from gomjobbar.cli import main_cli

    monkeypatch.setattr(review, "ollama_model_names", lambda: None, raising=False)
    monkeypatch.setattr(review, "build_local_reviewer_lm", lambda: None, raising=False)
    art = _drafts(tmp_path)
    code = main_cli(["review", "ada", "--artifacts", str(art), "--job", json.dumps(JOB)])
    out = capsys.readouterr().out
    assert code == 0
    saved = json.loads((art / "review.json").read_text(encoding="utf-8"))
    assert saved["backend"] == "heuristic"
    assert saved["status"] == "REVIEW"
    assert "Ollama" in out or "Ollama" in json.dumps(saved)


def test_review_strict_exits_nonzero_on_review_and_fail_stays_one(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """REVIEW exits 0 unless --strict. --strict exits 2 and still writes the notes.

    A missing draft stays exit 1, so a strict run can tell a gap from a missing file.
    """
    _offline(monkeypatch, tmp_path)
    from gomjobbar import review
    from gomjobbar.cli import main_cli

    monkeypatch.setattr(review, "ollama_model_names", lambda: None, raising=False)
    monkeypatch.setattr(review, "build_local_reviewer_lm", lambda: None, raising=False)
    art = _drafts(tmp_path)
    job = json.dumps(JOB)
    plain = main_cli(["review", "ada", "--artifacts", str(art), "--job", job])
    assert plain == 0
    saved = json.loads((art / "review.json").read_text(encoding="utf-8"))
    assert saved["status"] == "REVIEW"
    capsys.readouterr()

    strict = main_cli(["review", "ada", "--artifacts", str(art), "--job", job, "--strict"])
    out = capsys.readouterr().out
    assert strict == 2
    saved = json.loads((art / "review.json").read_text(encoding="utf-8"))
    assert saved["status"] == "REVIEW"
    assert saved["submitted"] is False
    assert "Recovery" in out
    assert "--strict" in out

    missing = tmp_path / "missing"
    missing.mkdir()
    (missing / "tailored_resume.md").write_text(CV, encoding="utf-8")
    failed = main_cli(["review", "ada", "--artifacts", str(missing), "--job", job, "--strict"])
    fail_out = capsys.readouterr().out
    assert failed == 1
    assert "cover_letter.md" in fail_out


def test_rank_without_cloud_never_selects_grok(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    monkeypatch.setenv("GROK_API_KEY", "test-not-a-key")
    monkeypatch.setenv("XAI_API_KEY", "test-not-a-key")
    from gomjobbar.config import CONFIG
    from gomjobbar.intelligence import GomJobbar

    monkeypatch.setitem(CONFIG, "grok_api_key", "test-not-a-key")
    built = _record_lm(monkeypatch)
    GomJobbar().update_journal(
        "ada",
        {
            **JOURNAL,
            "skills": ["Python"],
            "job_leads": [
                {
                    "id": "job-1",
                    "title": "Engineer",
                    "company": "Example Corp",
                    "description": "Python services on Linux for a remote team that runs CI daily.",
                    "source": "mailbox",
                    "url": "https://example.com/jobs/1",
                }
            ],
        },
    )
    from gomjobbar.rank import rank_leads

    from gomjobbar import review

    seen: list[object] = []
    monkeypatch.setattr(review, "local_ollama_model", lambda: "qwen2.5:14b")
    monkeypatch.setattr(review, "ollama_lm", lambda model: _FakeOllama(model))
    monkeypatch.setattr("dspy.Predict", _predict_requiring_context(seen, score=81))
    report = rank_leads(GomJobbar(), "ada")
    assert report["status"] == "PASS"
    assert report["rows"]
    assert seen, "rank did not call the local LM"
    assert all(row["backend"] == "ollama:qwen2.5:14b" for row in report["rows"])
    assert all(row["backend"] != "grok" for row in report["rows"])
    assert not any(model.startswith("xai/") or model.endswith(":cloud") for model in built)


def test_ollama_fallback_refunds_the_llm_budget(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar import review
    from gomjobbar.intelligence import GomJobbar
    from gomjobbar.rank import rank_leads

    monkeypatch.setattr(review, "local_ollama_model", lambda: "qwen2.5:14b")
    monkeypatch.setattr(review, "ollama_lm", lambda model: _FakeOllama(model))

    def factory(_signature: object) -> object:
        class _Call:
            def __call__(self, **_kwargs: object) -> object:
                raise RuntimeError("No LM is loaded")

        return _Call()

    monkeypatch.setattr("dspy.Predict", factory)
    jb = GomJobbar()
    jb.update_journal(
        "ada",
        {
            **JOURNAL,
            "skills": ["Python"],
            "job_leads": [
                {
                    "id": "job-1",
                    "title": "Engineer",
                    "company": "Example Corp",
                    "description": "Python services on Linux for a remote team that runs CI daily.",
                    "source": "mailbox",
                    "url": "https://example.com/jobs/1",
                }
            ],
        },
    )
    report = rank_leads(jb, "ada")
    assert report["rows"][0]["backend"] == "heuristic"
    assert jb.job_control.calls_used == 0


def test_review_without_a_local_model_does_not_build_a_cloud_lm(tmp_path: Path, monkeypatch) -> None:
    _offline(monkeypatch, tmp_path)
    monkeypatch.setenv("GROK_API_KEY", "test-not-a-key")
    monkeypatch.setenv("XAI_API_KEY", "test-not-a-key")
    from gomjobbar import review
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "grok_api_key", "test-not-a-key")
    monkeypatch.setattr(review, "ollama_model_names", lambda: [])
    built = _record_lm(monkeypatch)
    report = review.review_texts(cv=CV, letter=LETTER, journal=JOURNAL, job=JOB, allow_live=True)
    assert report["backend"] == "heuristic"
    assert report["status"] == "REVIEW"
    assert report["submitted"] is False
    assert not any(model.startswith("xai/") or model.endswith(":cloud") for model in built)


def test_reviewer_exception_is_review_not_pass() -> None:
    from gomjobbar.review import review_texts

    class Boom:
        model = "ollama/qwen2.5:14b"

        def complete(self, _prompt: str) -> str:
            raise RuntimeError("model down")

    report = review_texts(cv=CV, letter=LETTER, journal=JOURNAL, job=JOB, lm=Boom())
    assert report["status"] == "REVIEW"
    assert report["backend"] == "heuristic"
    assert report["submitted"] is False


def test_cli_rank_without_cloud_prints_the_ollama_backend(tmp_path: Path, monkeypatch, capsys) -> None:
    _offline(monkeypatch, tmp_path)
    from gomjobbar import review
    from gomjobbar.cli import main_cli
    from gomjobbar.intelligence import GomJobbar

    monkeypatch.setattr(review, "local_ollama_model", lambda: "qwen2.5:14b")
    monkeypatch.setattr(review, "ollama_lm", lambda model: _FakeOllama(model))
    monkeypatch.setattr("dspy.Predict", _predict_requiring_context([], score=77))
    GomJobbar().update_journal(
        "ada",
        {
            **JOURNAL,
            "skills": ["Python"],
            "job_leads": [
                {
                    "id": "job-1",
                    "title": "Engineer",
                    "company": "Example Corp",
                    "description": "Python services on Linux for a remote team that runs CI daily.",
                    "source": "mailbox",
                    "url": "https://example.com/jobs/1",
                }
            ],
        },
    )
    code = main_cli(["rank", "ada"])
    out = capsys.readouterr().out
    assert code == 0
    assert "ollama:qwen2.5:14b" in out


def test_cli_review_keeps_a_reply_from_the_local_generate_route(tmp_path: Path) -> None:
    """A real ``gomjobbar review`` process posts to ``/api/generate`` and keeps that reply.

    The in-process suite stubs ``ollama_model_names``, so this starts the CLI in a
    child process. The fake server answers only the native generate route. A host
    joined with ``/v1`` posts somewhere else, the reply is dropped, and the notes
    stay heuristic.
    """
    import json
    import os
    import subprocess
    import sys
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    marker = "LOCAL_REPLY_ONLY"

    class Handler(BaseHTTPRequestHandler):
        paths: list[str] = []

        def _send(self, payload: dict, status: int = 200) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _path(self) -> str:
            length = int(self.headers.get("Content-Length") or 0)
            if length:
                self.rfile.read(length)
            return self.path.split("?", 1)[0]

        def do_GET(self) -> None:  # noqa: N802
            path = self._path()
            self.paths.append(f"GET {path}")
            if path == "/api/tags":
                self._send({"models": [{"name": "qwen2.5:14b"}]})
                return
            self._send({})

        def do_POST(self) -> None:  # noqa: N802
            path = self._path()
            self.paths.append(f"POST {path}")
            if path == "/api/generate":
                self._send(
                    {
                        "model": "qwen2.5:14b",
                        "response": json.dumps({"edits": [], "suggestions": [marker]}),
                        "done": True,
                    }
                )
                return
            self._send({"done": True, "response": ""})

        def log_message(self, _fmt: str, *_args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = int(server.server_address[1])
    assert port != 11434
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    root = Path(__file__).resolve().parents[1]
    # A host copied from an OpenAI client ends in /v1. Tags and generate must
    # still use the native root. DSPy's default engine posts /chat/completions,
    # which drops this reply.
    hosts = (
        f"http://127.0.0.1:{port}",
        f"http://127.0.0.1:{port}/v1",
        f"http://127.0.0.1:{port}/v1/",
    )
    art = tmp_path / "art"
    art.mkdir(exist_ok=True)
    try:
        for host in hosts:
            Handler.paths = []
            (art / "tailored_resume.md").write_text(CV, encoding="utf-8")
            (art / "cover_letter.md").write_text(LETTER, encoding="utf-8")
            for name in (
                "review.json",
                "review.md",
                "tailored_resume.revised.md",
                "cover_letter.revised.md",
            ):
                (art / name).unlink(missing_ok=True)
            env = os.environ.copy()
            env["OLLAMA_HOST"] = host
            env["USE_OLLAMA"] = "true"
            env["REVIEWER_OLLAMA_MODEL"] = "qwen2.5:14b"
            env["JOURNAL_DB_PATH"] = str(tmp_path / "probe-journal.db")
            env["GROK_API_KEY"] = ""
            env["XAI_API_KEY"] = ""
            env["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
            env["NO_PROXY"] = "127.0.0.1,localhost"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "gomjobbar",
                    "review",
                    "ada",
                    "--artifacts",
                    str(art),
                    "--job",
                    json.dumps(JOB),
                ],
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            )
            saved = json.loads((art / "review.json").read_text(encoding="utf-8"))
            suggestions = [str(item) for item in (saved.get("suggestions") or [])]
            assert proc.returncode == 0, (host, Handler.paths, proc.stderr[-400:])
            assert "GET /api/tags" in Handler.paths, (host, Handler.paths)
            assert "POST /api/generate" in Handler.paths, (host, Handler.paths)
            assert not any("/v1/" in item for item in Handler.paths), (host, Handler.paths)
            assert not any("/chat/completions" in item for item in Handler.paths), (host, Handler.paths)
            assert marker in suggestions, host
            assert str(saved["backend"]).startswith("ollama"), (host, saved["backend"])
            assert saved["submitted"] is False
            assert "submitted=false" in proc.stdout
    finally:
        server.shutdown()
        thread.join(timeout=3)
