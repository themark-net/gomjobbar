"""Render tailored markdown to PDF and verify the page count.

The page-count check follows the idea in Mads Lorentzen's
``tools/verify_pdf.py`` (ai-job-search, MIT, commit 0f6480d). Rendering is
pure Python (fpdf2). No LaTeX, pandoc, or Chrome. Nothing here submits an
application (Decision 0006).
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger("gomjobbar.pdf_render")

DEP_RECOVERY = "FAIL: fpdf2 or pypdf is not installed. Recovery: uv pip install -e '.[documents,pdf]'"

FONT_DEFAULT = 10.5
FONT_TIGHT = 9.5
FONT_LOOSE = 12.0
MARGIN_DEFAULT = 15.0
MARGIN_TIGHT = 12.0
MARGIN_LOOSE = 20.0
MAX_ITERS = 8

_BULLET = re.compile(r"^\s*[-*]\s+\S")
_H2 = re.compile(r"^##\s+")
_H3 = re.compile(r"^###\s+")
_HEADING = re.compile(r"^(#{1,6})\s+(\S.*?)\s*$")
_CLOSING_HASHES = re.compile(r"\s+#+\s*$")
_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
)


def expected_pages(kind: str, override: int | None = None) -> int:
    """CLI flag wins, then env, then CV=2 / letter=1."""
    if override is not None:
        return int(override)
    if kind == "letter":
        raw = os.environ.get("GOMJOBBAR_LETTER_PAGES")
        fallback = 1
    else:
        raw = os.environ.get("GOMJOBBAR_CV_PAGES")
        fallback = 2
    if raw and str(raw).strip().isdigit():
        return int(str(raw).strip())
    return fallback


def _fail(recovery: str, **extra: Any) -> dict[str, Any]:
    report: dict[str, Any] = {
        "status": "FAIL",
        "pages": None,
        "expected_pages": extra.pop("expected_pages", None),
        "iterations": extra.pop("iterations", 0),
        "cut_bullets": [],
        "shortfall": 0,
        "recovery": recovery,
        "warnings": [],
    }
    report.update(extra)
    return report


def _font_path() -> str | None:
    for candidate in _FONT_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    return None


def _page_count(path: Path) -> int:
    from pypdf import PdfReader

    return len(PdfReader(str(path)).pages)


def verify_pages(pdf: Path | str, expected: int) -> dict[str, Any]:
    """Page count via pypdf. Mismatch is FAIL (exit-1 semantics for the CLI)."""
    try:
        from pypdf import PdfReader  # noqa: F401
    except ImportError:
        return _fail(DEP_RECOVERY, expected_pages=expected)
    path = Path(pdf)
    if not path.is_file():
        return _fail(
            f"FAIL: PDF not found ({path.name}). Recovery: rerun gomjobbar pdf after the markdown exists.",
            expected_pages=expected,
        )
    try:
        pages = _page_count(path)
    except Exception as exc:
        return _fail(
            f"FAIL: could not read the PDF ({exc}). Recovery: re-render with gomjobbar pdf.",
            expected_pages=expected,
        )
    if pages != expected:
        return _fail(
            (
                f"FAIL: PDF has {pages} page(s), expected {expected}. "
                "Recovery: rerun gomjobbar pdf so the fit loop can cut or loosen, "
                "or pass --cv-pages / --letter-pages."
            ),
            pages=pages,
            expected_pages=expected,
        )
    return {
        "status": "PASS",
        "pages": pages,
        "expected_pages": expected,
        "iterations": 0,
        "cut_bullets": [],
        "shortfall": 0,
        "recovery": "",
        "warnings": [],
    }


def _display_line(line: str) -> tuple[str, str]:
    """Turn one markdown line into a kind and the text a person should see.

    Headings drop their hash marks. Bullets drop the leading ``- `` or ``* ``.
    The fit loop still sees the original markdown.
    """
    raw = line.rstrip()
    if not raw.strip():
        return "blank", " "
    match = _HEADING.match(raw)
    if match:
        # Drop the opening marks and a closed-ATX tail. A hash inside a word stays.
        title = _CLOSING_HASHES.sub("", match.group(2)).strip() or " "
        return f"h{len(match.group(1))}", title
    if _BULLET.match(raw):
        body = re.sub(r"^\s*[-*]\s+", "", raw).strip()
        return "bullet", body or " "
    return "body", raw


def render_markdown(
    markdown: str,
    dest: Path | str,
    *,
    font_pt: float = FONT_DEFAULT,
    margin_mm: float = MARGIN_DEFAULT,
) -> dict[str, Any]:
    """Render markdown to ``dest``. Missing fpdf2/pypdf is FAIL with a recovery hint."""
    dest = Path(dest)
    try:
        from fpdf import FPDF
    except ImportError:
        return _fail(DEP_RECOVERY)
    try:
        from pypdf import PdfReader  # noqa: F401
    except ImportError:
        return _fail(DEP_RECOVERY)

    warnings: list[str] = []
    text = markdown or ""
    font_file = _font_path()
    pdf = FPDF(format="A4", unit="mm")
    pdf.set_auto_page_break(auto=True, margin=margin_mm)
    pdf.set_margins(margin_mm, margin_mm, margin_mm)
    if font_file:
        pdf.add_font("Body", "", font_file)
        pdf.set_font("Body", size=font_pt)
    else:
        pdf.set_font("Helvetica", size=font_pt)
        folded = text.encode("latin-1", "replace").decode("latin-1")
        if folded != text:
            warnings.append("Unicode TTF not found; folded text to Latin-1")
            logger.warning("pdf font missing; folded text to Latin-1")
        text = folded
    pdf.add_page()
    width = 210.0 - (2.0 * margin_mm)
    line_h = max(4.5, font_pt * 0.5)
    font_name = "Body" if font_file else "Helvetica"
    bullet_mark = "\u2022 " if font_file else "* "
    for line in text.splitlines():
        kind, visible = _display_line(line)
        size = font_pt
        if kind == "h1":
            size = font_pt + 4
        elif kind == "h2":
            size = font_pt + 2
        elif kind == "h3":
            size = font_pt + 1
        if kind == "bullet":
            visible = bullet_mark + visible
        pdf.set_font(font_name, size=size)
        # fpdf2 defaults new_x to RIGHT, which parks the next line off the page.
        pdf.multi_cell(width, line_h, visible or " ", new_x="LMARGIN", new_y="NEXT")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(bytes(pdf.output()))
    try:
        pages = _page_count(dest)
    except ImportError:
        return _fail(DEP_RECOVERY, warnings=warnings)
    except Exception as exc:
        return _fail(
            f"FAIL: rendered PDF is unreadable ({exc}). Recovery: re-render with gomjobbar pdf.",
            warnings=warnings,
        )
    return {
        "status": "PASS",
        "pages": pages,
        "expected_pages": None,
        "iterations": 1,
        "cut_bullets": [],
        "shortfall": 0,
        "recovery": "",
        "warnings": warnings,
    }


def _job_text(job: dict[str, Any] | None) -> str:
    job = job or {}
    parts = [
        str(job.get("title") or ""),
        str(job.get("description") or ""),
        str(job.get("requirements") or ""),
    ]
    return "\n".join(p for p in parts if p)


def _bullet_score(text: str, job: dict[str, Any] | None, role_index: int) -> float:
    from .ats import find_lexicon_terms, split_required_preferred

    full = _job_text(job)
    required, preferred = split_required_preferred(full)
    req = set(find_lexicon_terms(required))
    pref = set(find_lexicon_terms(preferred)) - req
    score = 0.0
    for canon in find_lexicon_terms(text):
        if canon in req:
            score += 20.0  # required weight 2, scaled above recency
        elif canon in pref:
            score += 10.0  # preferred weight 1
    score += float(max(0, 4 - role_index))
    return score


def _role_index(lines: list[str], idx: int) -> int:
    role = 0
    seen = False
    for line in lines[: idx + 1]:
        if _H3.match(line):
            if seen:
                role += 1
            seen = True
    return role


def _protected_bullets(lines: list[str]) -> set[int]:
    """Last bullet of each role. Role headers and the contact block are not bullets."""
    protected: set[int] = set()
    bucket: list[int] = []

    def flush() -> None:
        if bucket:
            protected.add(bucket[-1])

    for i, line in enumerate(lines):
        if _H2.match(line) or _H3.match(line):
            flush()
            bucket = []
            continue
        if _BULLET.match(line):
            bucket.append(i)
    flush()
    return protected


def _keyword_bullets(lines: list[str], job: dict[str, Any] | None) -> set[int]:
    """Bullets whose removal would drop a required term or the only copy of a lexicon term.

    The ATS text-layer check diffs the original markdown against the PDF. Cutting
    the only copy of a term makes that check fail after the page fit reports PASS.
    """
    from .ats import find_lexicon_terms, split_required_preferred

    required_text, _preferred = split_required_preferred(_job_text(job))
    required = set(find_lexicon_terms(required_text))
    terms_by_line: list[set[str]] = []
    counts: dict[str, int] = {}
    for line in lines:
        terms = set(find_lexicon_terms(line))
        terms_by_line.append(terms)
        for term in terms:
            counts[term] = counts.get(term, 0) + 1
    protected: set[int] = set()
    for index, terms in enumerate(terms_by_line):
        if not _BULLET.match(lines[index]) or not terms:
            continue
        if terms & required or any(counts[term] == 1 for term in terms):
            protected.add(index)
    return protected


def _lowest_bullet(lines: list[str], job: dict[str, Any] | None) -> tuple[int, float] | None:
    protected = _protected_bullets(lines) | _keyword_bullets(lines, job)
    first_h2 = next((i for i, line in enumerate(lines) if _H2.match(line)), None)
    best: tuple[int, float] | None = None
    for i, line in enumerate(lines):
        if first_h2 is not None and i < first_h2:
            continue  # contact block on a resume (lines before the first section)
        if i in protected or not _BULLET.match(line):
            continue
        score = _bullet_score(line, job, _role_index(lines, i))
        if best is None or (score, -i) < (best[1], -best[0]):
            best = (i, score)
    return best


def fit_markdown(
    markdown: str,
    dest: Path | str,
    *,
    expected_pages: int,
    job: dict[str, Any] | None = None,
    kind: str = "cv",
) -> dict[str, Any]:
    """Fit ``markdown`` to ``expected_pages``.

    Too long: tighten layout once (9.5pt, 12mm), then drop the lowest-relevance
    bullet and re-render. Too short: loosen layout once. Never pad or invent
    text. Never cut a role header, the contact block, the last bullet of a role,
    a bullet that holds a required job term, or the only copy of a lexicon term.
    """
    dest = Path(dest)
    font = FONT_DEFAULT
    margin = MARGIN_DEFAULT
    tightened = False
    loosened = False
    lines = (markdown or "").splitlines()
    cuts: list[dict[str, Any]] = []
    warnings: list[str] = []
    pages: int | None = None

    for iteration in range(1, MAX_ITERS + 1):
        rendered = render_markdown("\n".join(lines) + ("\n" if lines else ""), dest, font_pt=font, margin_mm=margin)
        warnings.extend(rendered.get("warnings") or [])
        if rendered["status"] != "PASS":
            rendered["iterations"] = iteration
            rendered["cut_bullets"] = cuts
            rendered["kind"] = kind
            return rendered
        pages = int(rendered["pages"])
        if pages == expected_pages:
            return {
                "status": "PASS",
                "pages": pages,
                "expected_pages": expected_pages,
                "iterations": iteration,
                "cut_bullets": cuts,
                "shortfall": 0,
                "recovery": "",
                "warnings": warnings,
                "kind": kind,
            }
        if pages > expected_pages:
            if not tightened:
                font = FONT_TIGHT
                margin = MARGIN_TIGHT
                tightened = True
                continue
            choice = _lowest_bullet(lines, job)
            if choice is None:
                return _fail(
                    (
                        "FAIL: still over the page count and no bullet can be cut "
                        "(role headers, the contact block, and the last bullet of each role stay). "
                        "Recovery: shorten the prose yourself or raise --cv-pages / --letter-pages."
                    ),
                    pages=pages,
                    expected_pages=expected_pages,
                    iterations=iteration,
                    cut_bullets=cuts,
                    warnings=warnings,
                    kind=kind,
                )
            idx, score = choice
            cuts.append({"text": lines[idx].strip(), "score": score})
            del lines[idx]
            continue
        if not loosened:
            font = FONT_LOOSE
            margin = MARGIN_LOOSE
            loosened = True
            continue
        shortfall = expected_pages - pages
        return {
            "status": "REVIEW",
            "pages": pages,
            "expected_pages": expected_pages,
            "iterations": iteration,
            "cut_bullets": cuts,
            "shortfall": shortfall,
            "recovery": (
                f"REVIEW: PDF is {pages} page(s), {shortfall} short of {expected_pages}. "
                "Recovery: add real experience. The fit loop does not pad or invent lines."
            ),
            "warnings": warnings,
            "kind": kind,
        }

    shortfall = max(0, expected_pages - (pages or 0))
    status = "REVIEW" if pages is not None and pages < expected_pages else "FAIL"
    recovery = (
        f"REVIEW: still {shortfall} page(s) short after {MAX_ITERS} iterations. "
        "Recovery: add real content. Nothing was invented."
        if status == "REVIEW"
        else (
            f"FAIL: still over {expected_pages} page(s) after {MAX_ITERS} iterations. "
            "Recovery: delete low-value bullets yourself or raise --cv-pages / --letter-pages."
        )
    )
    return {
        "status": status,
        "pages": pages,
        "expected_pages": expected_pages,
        "iterations": MAX_ITERS,
        "cut_bullets": cuts,
        "shortfall": shortfall,
        "recovery": recovery,
        "warnings": warnings,
        "kind": kind,
    }


def _revision_verified(directory: Path, original_name: str) -> bool:
    path = directory / "review.json"
    if not path.is_file():
        return False
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(payload, dict):
        return False
    revision = payload.get("revision")
    if not isinstance(revision, dict):
        return False
    files = revision.get("files")
    if not isinstance(files, dict):
        return False
    record = files.get(original_name)
    if not isinstance(record, dict):
        return False
    return bool(record.get("applied")) and bool(record.get("verified"))


def choose_markdown(directory: Path, original_name: str, revised_name: str) -> Path | None:
    """Revised markdown only when review.json says that file was applied and verified."""
    return _pick(directory, (revised_name, original_name))


def _pick(directory: Path, names: tuple[str, ...]) -> Path | None:
    if len(names) == 2 and names[0].endswith(".revised.md"):
        revised = directory / names[0]
        original = directory / names[1]
        if revised.is_file():
            if _revision_verified(directory, names[1]):
                return revised
            logger.warning(
                "ignoring %s; review.json has no verified revision for %s",
                names[0],
                names[1],
            )
        return original if original.is_file() else None
    for name in names:
        path = directory / name
        if path.is_file():
            return path
    return None


def render_artifacts(
    directory: Path | str,
    *,
    job: dict[str, Any] | None = None,
    cv_pages: int | None = None,
    letter_pages: int | None = None,
) -> dict[str, Any]:
    """Write cv.pdf, cover_letter.pdf, and a report dict. Does not submit."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    cv_expected = expected_pages("cv", cv_pages)
    letter_expected = expected_pages("letter", letter_pages)
    resume = _pick(directory, ("tailored_resume.revised.md", "tailored_resume.md"))
    letter = _pick(directory, ("cover_letter.revised.md", "cover_letter.md"))
    report: dict[str, Any] = {"cv": None, "letter": None, "submitted": False}

    if resume is None:
        report["cv"] = _fail(
            "FAIL: tailored_resume.md is missing. Recovery: run gomjobbar tailor --output this directory first.",
            expected_pages=cv_expected,
            kind="cv",
        )
    else:
        report["cv"] = fit_markdown(
            resume.read_text(encoding="utf-8"),
            directory / "cv.pdf",
            expected_pages=cv_expected,
            job=job,
            kind="cv",
        )
        report["cv"]["source"] = resume.name

    if letter is None:
        report["letter"] = _fail(
            (
                "FAIL: cover_letter.md is missing from the artifacts directory. "
                "Recovery: write cover_letter.md (or cover_letter.revised.md) next to tailored_resume.md. "
                "Nothing was submitted."
            ),
            expected_pages=letter_expected,
            kind="letter",
        )
    else:
        report["letter"] = fit_markdown(
            letter.read_text(encoding="utf-8"),
            directory / "cover_letter.pdf",
            expected_pages=letter_expected,
            job=job,
            kind="letter",
        )
        report["letter"]["source"] = letter.name
    return report
