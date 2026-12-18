"""PDF render, page verify, and relevance-weighted cutting.

Imports of gomjobbar.pdf_render stay inside each test so a missing module
is a test failure, not a collection error.
"""

from __future__ import annotations

import json
from pathlib import Path

JOB = {
    "title": "Staff Platform Engineer",
    "description": (
        "Required: Kubernetes, Python, and Linux in production.\n"
        "Preferred:\n"
        "- Grafana"
    ),
    "company": "Example Corp",
}

HIGH = "Ran Kubernetes and Python services on Linux for the platform."
PROTECTED_LAST = "Kept the on-call handoff note for the next shift."
PROTECTED_ONLY = "Sorted the front-desk mail each morning."
# No lexicon terms. Long enough that one bullet wraps across many lines.
_FILLER_SENTENCE = (
    "Hosted the weekly planning circle and wrote the notes for visitors from other groups. "
)


def _with_fillers(n: int, *, letter: bool) -> str:
    fillers = "\n".join(f"- {_FILLER_SENTENCE.strip()}" for _ in range(n))
    if letter:
        return (
            "Ada Lovelace\n"
            "ada@example.com\n"
            "\n"
            "Dear hiring manager,\n"
            "\n"
            f"- {HIGH}\n"
            f"{fillers}\n"
            "- I would welcome a conversation about the role.\n"
        )
    return (
        "# Ada Lovelace\n"
        "ada@example.com | +1 555 0100 | https://example.com/ada\n"
        "\n"
        "## Summary\n"
        "Platform engineer who ships reliable services.\n"
        "\n"
        "## Experience\n"
        "### Senior Platform Engineer · Example Corp (2022 – present)\n"
        f"- {HIGH}\n"
        f"{fillers}\n"
        f"- {PROTECTED_LAST}\n"
        "\n"
        "### Intern · Mail Room (2012 – 2013)\n"
        f"- {PROTECTED_ONLY}\n"
        "\n"
        "## Skills\n"
        "Python, Kubernetes, Linux\n"
    )


def _just_over(tmp_path: Path, *, letter: bool, target_pages: int) -> str:
    """Markdown that exceeds `target_pages` at the tightest allowed layout (9.5pt, 12mm)."""
    from gomjobbar.pdf_render import render_markdown

    lo, hi = 1, 160
    best: int | None = None
    while lo <= hi:
        mid = (lo + hi) // 2
        dest = tmp_path / f"probe-{letter}-{mid}.pdf"
        report = render_markdown(
            _with_fillers(mid, letter=letter),
            dest,
            font_pt=9.5,
            margin_mm=12.0,
        )
        assert report["status"] == "PASS", report
        if report["pages"] > target_pages:
            best = mid
            hi = mid - 1
        else:
            lo = mid + 1
    assert best is not None, (
        "FAIL: 160 filler bullets still fit in the target page count. "
        "Recovery: check A4 geometry in pdf_render; do not invent content to force a page."
    )
    return _with_fillers(best + 2, letter=letter)


def _short_cv() -> str:
    return (
        "# Ada Lovelace\n"
        "ada@example.com | +1 555 0100\n"
        "\n"
        "## Summary\n"
        "Platform engineer.\n"
        "\n"
        "## Experience\n"
        "### Senior Platform Engineer · Example Corp (2022 – present)\n"
        f"- {HIGH}\n"
    )


def _pdf_text(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def test_long_cv_cuts_low_relevance_bullets_down_to_two_pages(tmp_path: Path) -> None:
    from gomjobbar.pdf_render import fit_markdown

    dest = tmp_path / "cv.pdf"
    report = fit_markdown(
        _just_over(tmp_path, letter=False, target_pages=2),
        dest,
        expected_pages=2,
        job=JOB,
        kind="cv",
    )
    assert report["status"] == "PASS", report
    assert report["pages"] == 2
    assert report["iterations"] <= 8
    cuts = report["cut_bullets"]
    assert cuts, "expected at least one low-relevance cut"
    assert all(item["score"] < 10 for item in cuts)
    for item in cuts:
        assert "Kubernetes" not in item["text"]
        assert PROTECTED_LAST not in item["text"]
        assert PROTECTED_ONLY not in item["text"]
        assert HIGH not in item["text"]
    text = _pdf_text(dest)
    assert "Kubernetes" in text
    assert "Python" in text
    assert PROTECTED_LAST.split()[0] in text
    assert "Sorted the front-desk mail" in text
    assert "Ada Lovelace" in text
    assert "ada@example.com" in text


def test_long_letter_is_cut_to_one_page(tmp_path: Path) -> None:
    from gomjobbar.pdf_render import fit_markdown

    dest = tmp_path / "cover_letter.pdf"
    report = fit_markdown(
        _just_over(tmp_path, letter=True, target_pages=1),
        dest,
        expected_pages=1,
        job=JOB,
        kind="letter",
    )
    assert report["status"] == "PASS", report
    assert report["pages"] == 1
    assert report["cut_bullets"]
    text = _pdf_text(dest)
    assert "Kubernetes" in text


def test_short_cv_is_review_without_invented_text(tmp_path: Path) -> None:
    from gomjobbar.pdf_render import fit_markdown

    source = _short_cv()
    dest = tmp_path / "cv.pdf"
    report = fit_markdown(source, dest, expected_pages=2, job=JOB, kind="cv")
    assert report["status"] == "REVIEW", report
    assert report["pages"] < 2
    assert report.get("shortfall") == 2 - report["pages"]
    assert report["cut_bullets"] == []
    text = _pdf_text(dest)
    assert "Kubernetes" in text
    assert "lorem ipsum" not in text.lower()
    assert "INVENTED" not in text
    # No sentence was added. A distinctive source phrase is the whole content check.
    assert "Platform engineer." in text or "Platform engineer" in text


def test_missing_pdf_dependency_fails_with_recovery(monkeypatch, tmp_path: Path) -> None:
    import builtins

    real_import = builtins.__import__

    def _blocked(name, globals=None, locals=None, fromlist=(), level=0):
        root = name.split(".", 1)[0]
        if root in {"fpdf", "pypdf"}:
            raise ImportError(name)
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _blocked)
    from gomjobbar.pdf_render import fit_markdown

    report = fit_markdown(_short_cv(), tmp_path / "cv.pdf", expected_pages=2, job=JOB, kind="cv")
    assert report["status"] == "FAIL"
    recovery = report.get("recovery") or ""
    assert "uv pip install -e '.[documents,pdf]'" in recovery
    assert "FAIL" in recovery or report["status"] == "FAIL"


def test_verify_pages_mismatch_is_fail(tmp_path: Path) -> None:
    from gomjobbar.pdf_render import fit_markdown, verify_pages

    dest = tmp_path / "cv.pdf"
    made = fit_markdown(_short_cv(), dest, expected_pages=2, job=JOB, kind="cv")
    assert made["status"] == "REVIEW"
    checked = verify_pages(dest, 2)
    assert checked["status"] == "FAIL"
    assert checked["pages"] == made["pages"]
    assert "Recovery" in checked["recovery"] or "recovery" in checked
    assert str(2) in checked["recovery"]


def test_cli_writes_pdfs_and_refuses_missing_letter(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")
    from gomjobbar.cli import main_cli

    artifacts = tmp_path / "art"
    artifacts.mkdir()
    (artifacts / "tailored_resume.md").write_text(_short_cv(), encoding="utf-8")
    rc = main_cli(
        [
            "pdf",
            "ada",
            "--artifacts",
            str(artifacts),
            "--job",
            json.dumps(JOB),
            "--cv-pages",
            "2",
            "--letter-pages",
            "1",
        ]
    )
    assert rc == 1
    note = artifacts / "pdf_verify.json"
    assert note.is_file(), "FAIL must be recorded in pdf_verify.json, not swallowed"
    payload = json.loads(note.read_text(encoding="utf-8"))
    blob = json.dumps(payload)
    assert "FAIL" in blob
    assert "cover_letter.md" in blob
    assert "uv pip install" not in blob or "cover_letter.md" in blob

    (artifacts / "cover_letter.md").write_text(
        "Ada Lovelace\nada@example.com\n\nI write Python on Linux.\n",
        encoding="utf-8",
    )
    rc2 = main_cli(
        [
            "pdf",
            "ada",
            "--artifacts",
            str(artifacts),
            "--job",
            json.dumps(JOB),
            "--cv-pages",
            "2",
            "--letter-pages",
            "1",
        ]
    )
    assert rc2 == 0
    assert (artifacts / "cv.pdf").is_file()
    assert (artifacts / "cover_letter.pdf").is_file()
    payload = json.loads((artifacts / "pdf_verify.json").read_text(encoding="utf-8"))
    assert payload["cv"]["status"] == "REVIEW"
    assert payload["letter"]["status"] in {"PASS", "REVIEW"}
    assert payload["submitted"] is False


def _words(markdown: str) -> list[str]:
    words: list[str] = []
    for line in markdown.splitlines():
        cleaned = line.strip().lstrip("#").strip().lstrip("-*").strip()
        for raw in cleaned.split():
            token = raw.strip("|*_`")
            if any(char.isalnum() for char in token):
                words.append(token)
    return words


def _text_run_xs(path: Path) -> list[float]:
    from pypdf import PdfReader

    xs: list[float] = []
    reader = PdfReader(str(path))
    for page in reader.pages:
        box = page.cropbox
        left = float(box[0])
        right = float(box[2])

        def visit(text: str, cm: list[float], tm: list[float], _font: object, _size: float) -> None:
            if not str(text).strip():
                return
            a, _b, c, _d, e, _f = (float(n) for n in cm)
            _ta, _tb, _tc, _td, te, tf = (float(n) for n in tm)
            x = (a * te) + (c * tf) + e
            xs.append(x)
            assert left - 1.0 <= x <= right + 1.0, f"text run at x={x} outside {left}..{right}: {text!r}"

        page.extract_text(visitor_text=visit)
    return xs


def test_markdown_marks_are_not_literal_in_the_pdf(tmp_path: Path) -> None:
    """Headings and bullets keep their words. The hash marks and the markdown dash do not."""
    from pypdf import PdfReader

    from gomjobbar.pdf_render import render_markdown

    source = "# Ada Lovelace\n\n## Experience\n\n- Ran Python on Linux\n"
    dest = tmp_path / "cv.pdf"
    report = render_markdown(source, dest)
    assert report["status"] == "PASS", report
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(dest)).pages)
    assert "Ada Lovelace" in text
    assert "Experience" in text
    assert "Ran Python on Linux" in text
    assert "#" not in text
    assert "- Ran" not in text
    assert "\u2022 Ran" in text or "* Ran" in text


def test_deeper_and_closed_headings_drop_hash_marks(tmp_path: Path) -> None:
    """h4-h6 and a closed heading are headings. A hash inside a word stays."""
    from pypdf import PdfReader

    from gomjobbar.pdf_render import render_markdown

    source = "#### Platform\n\n###### Deeper\n\n## Closed ##\n\n## C# tools\n\nSee issue #12.\n"
    dest = tmp_path / "cv.pdf"
    report = render_markdown(source, dest)
    assert report["status"] == "PASS", report
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(dest)).pages)
    assert "Platform" in text
    assert "Deeper" in text
    assert "Closed" in text
    assert "####" not in text
    assert "######" not in text
    assert "##" not in text
    assert "C#" in text
    assert "#12" in text


def test_sample_cv_text_stays_on_the_page(tmp_path: Path) -> None:
    from gomjobbar.pdf_render import render_markdown

    source = (Path(__file__).resolve().parent / "fixtures" / "sample_cv.md").read_text(encoding="utf-8")
    dest = tmp_path / "cv.pdf"
    report = render_markdown(source, dest)
    assert report["status"] == "PASS", report
    xs = _text_run_xs(dest)
    assert len(xs) >= 4


def test_sample_cv_text_is_recovered_by_pdftotext(tmp_path: Path) -> None:
    """pdftotext crops to the page, so off-page lines vanish (pypdf would still see them)."""
    import shutil
    import subprocess

    import pytest

    from gomjobbar.pdf_render import render_markdown

    if shutil.which("pdftotext") is None:
        pytest.skip("pdftotext (poppler-utils) not installed")
    source = (Path(__file__).resolve().parent / "fixtures" / "sample_cv.md").read_text(encoding="utf-8")
    dest = tmp_path / "cv.pdf"
    report = render_markdown(source, dest)
    assert report["status"] == "PASS", report
    proc = subprocess.run(
        ["pdftotext", "-layout", str(dest), "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    extracted = proc.stdout
    missing = [word for word in _words(source) if word not in extracted]
    assert not missing, missing


def test_pdf_cli_sample_fixture_passes_ats(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("USE_OLLAMA", "false")
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    from gomjobbar.cli import main_cli
    from gomjobbar.config import CONFIG

    monkeypatch.setitem(CONFIG, "db_path", str(tmp_path / "journal.db"))
    source = (Path(__file__).resolve().parent / "fixtures" / "sample_cv.md").read_text(encoding="utf-8")
    artifacts = tmp_path / "art"
    artifacts.mkdir()
    (artifacts / "tailored_resume.md").write_text(source, encoding="utf-8")
    (artifacts / "cover_letter.md").write_text(
        "Ada Lovelace\n\nI write Python on Linux and run Kubernetes.\n",
        encoding="utf-8",
    )
    job = {
        "title": "Staff Platform Engineer",
        "description": "Required: Python, Kubernetes, and Linux.",
    }
    rc = main_cli(
        [
            "pdf",
            "ada",
            "--artifacts",
            str(artifacts),
            "--job",
            json.dumps(job),
            "--cv-pages",
            "2",
            "--letter-pages",
            "1",
        ]
    )
    assert rc == 0
    layer = json.loads((artifacts / "ats_text_layer.json").read_text(encoding="utf-8"))
    assert layer["status"] == "PASS", layer
    assert layer["drift"] == []


def test_fit_does_not_drop_the_only_docker_bullet(tmp_path: Path) -> None:
    from gomjobbar.ats import audit_pdf_text_layer, contact_from_markdown
    from gomjobbar.pdf_render import fit_markdown

    source = _just_over(tmp_path, letter=False, target_pages=2)
    source = source.replace(
        "### Intern · Mail Room (2012 – 2013)\n",
        "### Intern · Mail Room (2012 – 2013)\n- Packaged the service with Docker.\n",
        1,
    )
    dest = tmp_path / "cv.pdf"
    report = fit_markdown(source, dest, expected_pages=2, job=JOB, kind="cv")
    assert report["status"] == "PASS", report
    assert all("docker" not in item["text"].lower() for item in report["cut_bullets"])
    layer = audit_pdf_text_layer(
        dest,
        JOB,
        {},
        expected_contact=contact_from_markdown(source),
        markdown=source,
    )
    assert layer["status"] == "PASS", layer
    assert "docker" not in [str(item).lower() for item in layer["drift"]]
