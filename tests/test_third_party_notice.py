"""Contract: MIT notice, attributed upstream copies, no banned term in the diff.

Imports stay inside helpers that do not load product modules. A missing notice
is an assertion failure (rc 1), not a collection error.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
NOTICE = ROOT / "THIRD_PARTY_NOTICES.md"
COPIES = ROOT / "docs" / "third_party" / "ai-job-search"
UPSTREAM = "https://github.com/MadsLorentzen/ai-job-search"
COMMIT = "0f6480d"
ATTRIBUTION = "copied for later use; not wired into Gom Jobbar"
COPYRIGHT = "Copyright (c) 2026 Mads Lorentzen"
_GUARD: Any = None
_FRAGMENT_SOURCE = (ROOT / "gomjobbar" / "term_scan.py").resolve()


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# PDFs and images are not text. A planted PDF checks pdftotext separately.
_BINARY_SUFFIXES = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".zip",
    ".gz",
    ".db",
    ".pyc",
    ".ico",
    ".woff",
    ".woff2",
}


def _in_ci() -> bool:
    if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        return True
    return os.environ.get("CI", "").lower() in {"1", "true", "yes"}


# A NUL in the first bytes must not hide these. Unknown suffixes still use the NUL check.
_TEXT_SUFFIXES = {
    ".bash",
    ".cfg",
    ".css",
    ".csv",
    ".html",
    ".ini",
    ".js",
    ".json",
    ".jsx",
    ".markdown",
    ".md",
    ".py",
    ".pyi",
    ".rst",
    ".sh",
    ".sql",
    ".svg",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}


def _is_text_file(path: Path) -> bool:
    suffix = path.suffix.lower()
    if suffix in _BINARY_SUFFIXES:
        return False
    if suffix in _TEXT_SUFFIXES:
        return True
    try:
        chunk = path.read_bytes()[:4096]
    except OSError:
        return False
    return b"\0" not in chunk


def paths_to_scan() -> list[Path] | None:
    """Every tracked text file. None when git cannot list the checkout.

    Does not use origin/main. A missing upstream ref is not a skip.
    """
    try:
        proc = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
    except (OSError, FileNotFoundError):
        return None
    if proc.returncode != 0:
        return None
    paths: list[Path] = []
    seen: set[Path] = set()
    for raw in proc.stdout.split(b"\0"):
        if not raw:
            continue
        rel = raw.decode("utf-8", "surrogateescape")
        path = (ROOT / rel).resolve()
        if path in seen or not path.is_file() or not _is_text_file(path):
            continue
        seen.add(path)
        paths.append(path)
    return paths


def _guard() -> Any:
    """Load the shared scanner without importing the package (and its LLM stack)."""
    global _GUARD
    if _GUARD is not None:
        return _GUARD
    import importlib.util

    path = _FRAGMENT_SOURCE
    spec = importlib.util.spec_from_file_location("_gj_term_scan", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(
            "FAIL: gomjobbar/term_scan.py is missing. "
            "Recovery: restore the shared banned-term scanner."
        )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _GUARD = module
    return module


def _banned() -> str:
    return str(getattr(_guard(), "BANNED"))


def text_has_banned_term(text: str, *, joins: bool = True) -> bool:
    return bool(_guard().text_has_banned_term(text, joins=joins))


def text_has_literal_banned_term(text: str, *, joins: bool = True) -> bool:
    """Repo guard. Draft scans use the broader text_has_banned_term."""
    return bool(_guard().text_has_literal_banned_term(text, joins=joins))


def banned_hits(paths: list[Path]) -> list[str]:
    hits: list[str] = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # gomjobbar/term_scan.py is the one sanctioned place that joins the
        # fragments in code, so it gets only the literal and letter-separated check.
        joins = path.resolve() != _FRAGMENT_SOURCE
        if text_has_literal_banned_term(text, joins=joins):
            hits.append(_hit_label(path))
    return hits


def _hit_label(path: Path) -> str:
    """Repo-relative path. A sample under tmp/ or outside the repo is just the file name."""
    try:
        rel = path.resolve().relative_to(ROOT)
    except ValueError:
        return path.name
    if rel.parts and rel.parts[0] == "tmp":
        return path.name
    return rel.as_posix()


def banned_failure(hits: list[str]) -> str:
    listed = ", ".join(hits)
    return (
        f"FAIL: banned term in {listed}. "
        "Recovery: replace that word with 'a certification' and do not commit the original phrasing."
    )


def test_notice_carries_mit_copyright_and_upstream_url() -> None:
    assert NOTICE.is_file(), (
        "FAIL: THIRD_PARTY_NOTICES.md is missing. "
        "Recovery: add the MIT notice with the upstream URL, commit 0f6480d, and the copyright line."
    )
    text = _read(NOTICE)
    assert "Permission is hereby granted" in text, (
        "FAIL: MIT permission text missing from THIRD_PARTY_NOTICES.md. "
        "Recovery: paste the upstream LICENSE body in full."
    )
    assert COPYRIGHT in text, (
        f"FAIL: copyright line missing. Recovery: include {COPYRIGHT!r} from the upstream LICENSE."
    )
    assert UPSTREAM in text, (
        "FAIL: upstream URL missing. Recovery: cite https://github.com/MadsLorentzen/ai-job-search."
    )
    assert COMMIT in text


def test_copied_docs_carry_attribution_header() -> None:
    assert COPIES.is_dir(), (
        "FAIL: docs/third_party/ai-job-search/ is missing. "
        "Recovery: copy the interview docs with an attribution header. Do not wire them into the product."
    )
    files = sorted(p for p in COPIES.rglob("*") if p.is_file())
    assert files, (
        "FAIL: third-party directory is empty. "
        "Recovery: copy 07-interview-prep.md, interview.md, and the STAR protocol text."
    )
    missing: list[str] = []
    for path in files:
        text = _read(path)
        head = "\n".join(text.splitlines()[:25])
        if UPSTREAM not in head or COMMIT not in head or "MIT" not in head or ATTRIBUTION not in head:
            missing.append(str(path.relative_to(ROOT)))
    assert not missing, (
        "FAIL: attribution header missing on "
        + ", ".join(missing)
        + ". Recovery: start each file with source URL, commit 0f6480d, MIT, and "
        + repr(ATTRIBUTION)
        + "."
    )


def test_banned_scan_fails_with_recovery_hint(tmp_path: Path) -> None:
    sample = tmp_path / "note.md"
    sample.write_text(f"The role asked for a {_banned()}.\n", encoding="utf-8")
    hits = banned_hits([sample])
    assert hits == ["note.md"]
    report = banned_failure(hits)
    assert report.startswith("FAIL:")
    assert "Recovery:" in report
    assert "certification" in report


def test_letter_separated_form_is_a_hit(tmp_path: Path) -> None:
    sample = tmp_path / "note.md"
    sample.write_text("spelled " + "-".join(_banned()) + "\n", encoding="utf-8")
    assert banned_hits([sample]) == ["note.md"]


def test_reversed_form_is_a_hit(tmp_path: Path) -> None:
    sample = tmp_path / "note.md"
    sample.write_text(_banned()[::-1] + "\n", encoding="utf-8")
    assert banned_hits([sample]) == ["note.md"]


def test_letter_separated_reversed_form_is_a_hit(tmp_path: Path) -> None:
    sample = tmp_path / "note.md"
    sample.write_text("-".join(_banned()[::-1]) + "\n", encoding="utf-8")
    assert banned_hits([sample]) == ["note.md"]


def test_fragments_joined_with_quotes_and_plus_are_a_hit(tmp_path: Path) -> None:
    sample = tmp_path / "note.md"
    head, tail = _banned()[:5], _banned()[5:]
    sample.write_text(f'build it as `"{head}" + "{tail}"`\n', encoding="utf-8")
    assert banned_hits([sample]) == ["note.md"]


def test_reversed_fragments_and_list_joins_are_a_hit(tmp_path: Path) -> None:
    rev = _banned()[::-1]
    reversed_join = tmp_path / "a.md"
    reversed_join.write_text(f"w = '{rev[:4]}'  +  '{rev[4:]}'\n", encoding="utf-8")
    list_join = tmp_path / "b.md"
    list_join.write_text(f'"".join(["{_banned()[:2]}", "{_banned()[2:5]}", "{_banned()[5:]}"])\n', encoding="utf-8")
    multiline = tmp_path / "c.md"
    multiline.write_text(f'x = ("{_banned()[:5]}"\n     "{_banned()[5:]}")\n', encoding="utf-8")
    assert banned_hits([reversed_join, list_join, multiline]) == ["a.md", "b.md", "c.md"]


def test_unrelated_words_are_not_a_hit(tmp_path: Path) -> None:
    sample = tmp_path / "note.md"
    sample.write_text(f"Make it {_banned()[:5]}. The {_banned()[5:]}stral line stays.\n", encoding="utf-8")
    assert banned_hits([sample]) == []


def test_changed_files_omit_banned_term() -> None:
    """Scan every tracked text file. CI fails when git cannot list them."""
    paths = paths_to_scan()
    if paths is None:
        import pytest

        reason = (
            "FAIL: banned-term scan could not list tracked files. "
            "Recovery: run from the git checkout with git on PATH. Do not skip this in CI."
        )
        if _in_ci():
            pytest.fail(reason)
        pytest.skip(reason)
    assert paths, "FAIL: tracked text list was empty. Recovery: run git ls-files from the repo root."
    hits = banned_hits(paths)
    assert not hits, banned_failure(hits)


def test_nul_byte_does_not_hide_a_markdown_file(tmp_path: Path) -> None:
    """A tracked text file with a NUL still has to be scanned.

    The gate that skips binaries must not drop a markdown file, or the term
    can sit after one NUL and never be named. The failure names the file only.
    """
    sample = tmp_path / "note.md"
    sample.write_bytes(b"\0asked for a " + _banned().encode("utf-8") + b"\n")
    assert _is_text_file(sample), (
        "FAIL: a markdown file with a NUL was treated as binary. "
        "Recovery: scan text suffixes even when a NUL is present."
    )
    assert banned_hits([sample]) == ["note.md"]
    decoy = tmp_path / "note.pdf"
    decoy.write_bytes(b"\0" + _banned().encode("utf-8"))
    assert not _is_text_file(decoy)


def test_banned_scan_includes_unchanged_tracked_readme() -> None:
    """The guard covers tracked text that this branch did not touch."""
    paths = paths_to_scan()
    assert paths is not None, "git ls-files must answer inside this checkout"
    rels = {path.relative_to(ROOT).as_posix() for path in paths}
    assert "README.md" in rels


def test_ci_without_git_fails_instead_of_skipping(monkeypatch) -> None:
    """CI must not report a green skip when the scan cannot list files."""
    monkeypatch.setenv("CI", "true")

    def _boom(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", _boom)
    try:
        test_changed_files_omit_banned_term()
    except BaseException as exc:
        if type(exc).__name__ == "Skipped":
            raise AssertionError("CI skipped the banned-term scan") from exc
        message = str(exc)
        assert "FAIL:" in message
        assert "Recovery" in message
        return
    raise AssertionError("scan returned instead of failing")


def _pdftotext(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["pdftotext", "-layout", str(path), "-"],
        capture_output=True,
        text=True,
        check=False,
    )


def test_pdftotext_scan_sees_a_banned_term_planted_in_a_pdf(tmp_path: Path) -> None:
    """A PDF whose text layer contains the term must not scan as clean."""
    import shutil

    import pytest

    if shutil.which("pdftotext") is None:
        if _in_ci():
            pytest.fail("FAIL: pdftotext missing. Recovery: install poppler-utils.")
        pytest.skip("pdftotext missing")
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.multi_cell(0, 8, "The role asked for a " + _banned() + ".")
    dest = tmp_path / "marked.pdf"
    dest.write_bytes(bytes(pdf.output()))
    proc = _pdftotext(dest)
    assert proc.returncode == 0
    seen = text_has_banned_term(proc.stdout or "")
    assert seen, (
        "FAIL: a planted term was not recovered from the PDF text layer. "
        "Recovery: check pdftotext and the guard. The term is not printed here."
    )
    assert not text_has_banned_term("The role asked for a certification.")


def test_git_unavailable_skips_instead_of_crashing(monkeypatch) -> None:
    """Outside CI a missing git still skips. It must not crash the run."""
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)

    def _boom(*_a, **_k):
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", _boom)
    assert paths_to_scan() is None
    try:
        test_changed_files_omit_banned_term()
    except BaseException as exc:
        assert type(exc).__name__ == "Skipped"
        return
    raise AssertionError("local missing git should skip")
