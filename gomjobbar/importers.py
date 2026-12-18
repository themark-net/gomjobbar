"""Resume / Profile importers.

Broad format support with graceful optional deps and heuristic + raw-text strategy.
See Decision 0009.

Supports: LinkedIn JSON exports (multiple layouts), PDF (pypdf), DOCX (python-docx),
plain text/Markdown, and rich parsing for career-ops cv.md + profile.yml.
Always preserves substantial raw_text / raw_source.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict

from .config import logger
from .models import Skill


def _safe_import(module_name: str):
    """Graceful optional import. Returns the module or None."""
    try:
        return __import__(module_name, fromlist=[""])
    except ImportError:
        return None


def load_journal_from(
    source: str | Path | Dict[str, Any],
    format_hint: str | None = None,
) -> Dict[str, Any]:
    """
    Load structured experience data from a file, directory, or raw input.

    Returns a dict ready for ExperienceJournalDB.insert_or_update() or
    JournalData.from_dict().

    Auto-detects format from extension when format_hint is None or "auto".
    """
    # Programmatic / raw usage
    if isinstance(source, dict):
        return source
    if isinstance(source, str) and format_hint in (None, "auto", "text", "raw"):
        # Treat bare string as raw resume text
        if "\n" in source or len(source) > 200:
            return _parse_text_resume(source)

    path = Path(source).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"Import source not found: {source}")

    fmt = (format_hint or _detect_format(path) or "text").lower()

    if fmt in ("linkedin", "json"):
        return _parse_linkedin_export(path)
    if fmt == "pdf":
        return _parse_pdf_resume(path)
    if fmt in ("text", "txt", "md", "markdown"):
        text = path.read_text(encoding="utf-8", errors="replace")
        return _parse_text_resume(text, source_path=str(path))
    if fmt == "docx":
        return _parse_docx_resume(path)
    if fmt in ("career-ops", "career-ops-cv", "cv"):
        return _parse_career_ops_sources(path)
    if fmt in ("career-ops-profile", "profile", "yml", "yaml"):
        return _parse_career_ops_profile(path)

    # Last resort
    text = path.read_text(encoding="utf-8", errors="replace")
    return _parse_text_resume(text, source_path=str(path))


def _detect_format(path: Path) -> str | None:
    name = path.name.lower()
    ext = path.suffix.lower()

    if ext == ".json":
        return "linkedin"
    if ext == ".pdf":
        return "pdf"
    if ext in {".txt", ".md", ".markdown"}:
        return "text"
    if ext == ".docx":
        return "docx"
    if "cv" in name and ext in {".md", ".txt"}:
        return "career-ops-cv"
    if "profile" in name and ext in {".yml", ".yaml"}:
        return "career-ops-profile"

    if path.is_dir():
        # Common LinkedIn export layout
        for cand in ("Profile.json", "profile.json", "data/Profile/Profile.json"):
            if (path / cand).exists():
                return "linkedin"
        if (path / "cv.md").exists() or (path / "profile.yml").exists():
            return "career-ops-cv"

    return None


def _parse_linkedin_export(path: Path) -> Dict[str, Any]:
    """Parse official LinkedIn 'Download your data' JSON exports (very common shapes)."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as e:
        logger.error("Failed to parse LinkedIn JSON", error=str(e), path=str(path))
        return {"raw_text": path.read_text(errors="replace")[:10000]}

    # Normalize several observed export layouts
    profile = {}
    experiences = []
    education = []
    skills = []

    # Layout 1: root has "profile", "experience", "education", "skills"
    if isinstance(raw, dict):
        if "profile" in raw:
            p = raw.get("profile", {})
            profile = {
                "name": " ".join(filter(None, [p.get("firstName"), p.get("lastName")])),
                "headline": p.get("headline"),
                "location": p.get("location"),
                "summary": p.get("summary") or p.get("about"),
            }
        if "experience" in raw or "positions" in raw:
            for exp in raw.get("experience") or raw.get("positions") or []:
                experiences.append(_normalize_linkedin_experience(exp))
        if "education" in raw:
            for edu in raw.get("education") or []:
                education.append(_normalize_linkedin_education(edu))
        if "skills" in raw:
            for sk in raw.get("skills") or []:
                if isinstance(sk, dict):
                    skills.append(Skill(name=sk.get("name", str(sk))))
                else:
                    skills.append(Skill(name=str(sk)))

    # Layout 2: the whole thing is a list or has "data" wrapper
    if not experiences and isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict) and item.get("company"):
                experiences.append(_normalize_linkedin_experience(item))

    # Layout 3: nested under "data" or "Profile"
    if isinstance(raw, dict):
        nested = raw.get("data")
        if isinstance(nested, dict):
            for k in ("experience", "positions", "education", "skills", "profile"):
                if k in nested:
                    raw[k] = nested[k]

    result: Dict[str, Any] = profile or {}
    if experiences:
        result["experiences"] = experiences
    if education:
        result["education"] = education
    if skills:
        result["skills"] = skills
    result["raw_linkedin"] = raw if isinstance(raw, dict) else {"raw": str(raw)[:2000]}
    result.setdefault("name", "LinkedIn Import")

    return result


def _normalize_linkedin_experience(exp: Dict[str, Any]) -> Dict[str, Any]:
    title = exp.get("title") or exp.get("position") or exp.get("role") or "Unknown Title"
    company = exp.get("company") or exp.get("companyName") or "Unknown Company"
    location = exp.get("location") or exp.get("geoLocation")
    desc = exp.get("description") or exp.get("summary") or ""

    # Date handling
    start = exp.get("startDate") or exp.get("start") or exp.get("dateRange", "").split("-")[0].strip()
    end = exp.get("endDate") or exp.get("end") or exp.get("dateRange", "").split("-")[-1].strip()
    current = bool(exp.get("current")) or "present" in str(end).lower()

    achievements = []
    for line in desc.split("\n"):
        line = line.strip()
        if line.startswith(("-", "•", "*")):
            achievements.append(line.lstrip("-•* ").strip())

    return {
        "title": title,
        "company": company,
        "location": location,
        "start_date": start or "Unknown",
        "end_date": None if current else (end or None),
        "current": current,
        "description": desc,
        "achievements": achievements,
        "skills": exp.get("skills", []),
    }


def _normalize_linkedin_education(edu: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "institution": edu.get("institution") or edu.get("schoolName") or "Unknown",
        "degree": edu.get("degree") or edu.get("degreeName") or "",
        "field": edu.get("fieldOfStudy") or edu.get("field") or "",
        "start_date": edu.get("startDate") or edu.get("startYear"),
        "end_date": edu.get("endDate") or edu.get("endYear"),
    }


def _parse_text_resume(text: str, source_path: str | None = None) -> Dict[str, Any]:
    """Heuristic parser for plain-text and Markdown resumes."""
    lines = [line.rstrip() for line in text.splitlines()]
    result: Dict[str, Any] = {"raw_text": text}

    # Very simple name detection (first non-empty line / markdown H1 often is the name)
    for line in lines[:8]:
        if not line.strip():
            continue
        candidate = line.strip().lstrip("#").strip()
        if candidate.startswith((">", "-", "*")):
            continue
        if len(candidate.split()) <= 6 and not candidate.lower().startswith(
            ("email", "phone", "location", "linkedin", "portfolio")
        ):
            result["name"] = candidate
            break

    # Section splitter
    sections = _split_sections(lines)

    if "experience" in sections or "work experience" in sections:
        exps = _parse_experience_section(sections.get("experience") or sections.get("work experience", []))
        if exps:
            result["experiences"] = exps

    if "education" in sections:
        result["education"] = _parse_education_section(sections["education"])

    if "skills" in sections:
        result["skills"] = _parse_skills_section(sections["skills"])

    if "summary" in sections or "about" in sections or "professional summary" in sections:
        result["summary"] = "\n".join(sections.get("summary") or sections.get("about") or [])

    return result


def _split_sections(lines: list[str]) -> Dict[str, list[str]]:
    """Split resume text into rough sections based on common headings."""
    headings = {
        "summary": ["summary", "about", "professional summary", "profile"],
        "experience": ["experience", "work experience", "professional experience", "employment", "work history"],
        "education": ["education", "academic background", "qualifications"],
        "skills": [
            "skills",
            "technical skills",
            "competencies",
            "core competencies",
            "expertise",
        ],
        # Capture but do not promote into experiences (career-ops "### Projects")
        "projects": ["projects", "selected projects", "personal projects"],
        "certifications": ["certifications", "certificates", "licenses"],
    }

    sections: Dict[str, list[str]] = {}
    current = "header"

    for line in lines:
        # Normalize markdown headings: "### Work Experience" → "work experience"
        stripped = line.strip().lower().rstrip(":")
        stripped = stripped.lstrip("#").strip()
        stripped = stripped.strip("*").strip()
        matched = None
        for key, variants in headings.items():
            if stripped in variants or any(stripped.startswith(v) for v in variants):
                matched = key
                break
        if matched:
            current = matched
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return sections


def _strip_md_emphasis(text: str) -> str:
    """Remove light markdown emphasis and heading markers from a single line."""
    s = text.strip()
    s = re.sub(r"^#+\s*", "", s)
    # **bold** or *italic* wrapping the whole token
    s = re.sub(r"^\*\*(.+)\*\*$", r"\1", s)
    s = re.sub(r"^\*(.+)\*$", r"\1", s)
    s = re.sub(r"^__(.+)__$", r"\1", s)
    s = re.sub(r"^_(.+)_$", r"\1", s)
    return s.strip().strip("*").strip()


def _parse_company_meta_line(line: str) -> Dict[str, Any]:
    """Parse '*Company* | Location | Mon YYYY - Present' style meta lines."""
    s = line.strip()
    out: Dict[str, Any] = {
        "company": "",
        "location": None,
        "start_date": "",
        "end_date": None,
        "current": False,
    }
    if not s or s.startswith("---"):
        return out

    rest = s
    company_m = re.match(r"^\*([^*]+)\*\s*(.*)$", s)
    if company_m:
        out["company"] = company_m.group(1).strip()
        rest = company_m.group(2).strip()
    else:
        # plain "Company | Location | dates"
        rest = s

    parts = [p.strip() for p in rest.split("|") if p.strip()]
    if not out["company"] and parts:
        # first segment is company if it doesn't look like only a date
        if not re.search(r"\b(19|20)\d{2}\b", parts[0]) and "present" not in parts[0].lower():
            out["company"] = _strip_md_emphasis(parts[0])
            parts = parts[1:]

    date_part = ""
    for p in parts:
        if re.search(r"\b(19|20)\d{2}\b", p) or "present" in p.lower():
            date_part = p
        elif not out["location"]:
            out["location"] = _strip_md_emphasis(p)

    if date_part:
        dm = re.split(r"\s*[-–—]\s*", date_part, maxsplit=1)
        out["start_date"] = dm[0].strip()
        if len(dm) > 1:
            end_raw = dm[1].strip()
            if end_raw.lower() in ("present", "current", "now"):
                out["current"] = True
                out["end_date"] = None
            else:
                out["end_date"] = end_raw
    return out


def _parse_experience_section(lines: list[str]) -> list[Dict[str, Any]]:
    """Parse experience blocks.

    Supports:
    - career-ops / markdown: **Title** then *Company* | Location | dates, then - bullets
    - plain: "Title at Company" / "Title - Company" / pipe-separated lines
    """
    exps: list[Dict[str, Any]] = []
    current: Dict[str, Any] | None = None
    i = 0
    n = len(lines)

    def _flush() -> None:
        nonlocal current
        if current:
            if not current.get("company"):
                current["company"] = "Unknown"
            if not current.get("title"):
                current["title"] = "Unknown"
            exps.append(current)
            current = None

    while i < n:
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("---"):
            i += 1
            continue

        # Bullet / achievement under current role
        if re.match(r"^[-•]\s+", stripped) or (
            stripped.startswith("* ") and not stripped.startswith("**")
        ):
            if current is not None:
                bullet = re.sub(r"^[-•*]\s+", "", stripped).strip()
                if bullet:
                    current.setdefault("achievements", []).append(bullet)
                    desc = current.get("description") or ""
                    current["description"] = (desc + " " + bullet).strip() if desc else bullet
            i += 1
            continue

        # Markdown bold title: **AI Solutions Lead**
        title_m = re.match(r"^\*\*(.+?)\*\*\s*$", stripped)
        if title_m:
            _flush()
            current = {
                "title": title_m.group(1).strip(),
                "company": "",
                "location": None,
                "start_date": "",
                "end_date": None,
                "current": False,
                "description": "",
                "achievements": [],
                "skills": [],
            }
            # Optional following company/meta line
            if i + 1 < n:
                nxt = lines[i + 1].strip()
                meta = _parse_company_meta_line(nxt)
                if meta.get("company") or meta.get("start_date") or nxt.startswith("*"):
                    current.update({k: v for k, v in meta.items() if v is not None and v != ""})
                    # preserve explicit None end_date when current
                    if meta.get("current"):
                        current["end_date"] = None
                        current["current"] = True
                    i += 2
                    continue
            i += 1
            continue

        # Plain "Title at Company" or "Title - Company" or contains |
        if " at " in stripped or re.search(r"\s[-–—]\s", stripped) or "|" in stripped:
            # Prefer not to treat pure company meta as a new exp when we just opened one
            if current and not current.get("company") and (
                stripped.startswith("*") or _parse_company_meta_line(stripped).get("company")
            ):
                meta = _parse_company_meta_line(stripped)
                current.update({k: v for k, v in meta.items() if v is not None and v != ""})
                if meta.get("current"):
                    current["end_date"] = None
                    current["current"] = True
                i += 1
                continue

            _flush()
            # "Title at Company"
            if " at " in stripped.lower():
                parts = re.split(r"\s+at\s+", stripped, maxsplit=1, flags=re.IGNORECASE)
                title = _strip_md_emphasis(parts[0])
                company = _strip_md_emphasis(parts[1]) if len(parts) > 1 else "Unknown"
            else:
                parts = [p.strip() for p in re.split(r"\s*[-–—|]\s*", stripped) if p.strip()]
                title = _strip_md_emphasis(parts[0]) if parts else "Unknown"
                company = _strip_md_emphasis(parts[1]) if len(parts) > 1 else "Unknown"
            current = {
                "title": title,
                "company": company,
                "location": None,
                "start_date": "",
                "end_date": None,
                "current": False,
                "description": "",
                "achievements": [],
                "skills": [],
            }
            i += 1
            continue

        # Continuation prose under current role
        if current is not None:
            current["description"] = (current.get("description", "") + " " + stripped).strip()
        i += 1

    _flush()
    return exps


def _parse_education_section(lines: list[str]) -> list[Dict[str, Any]]:
    """Parse education: **Degree** / *School* | Location | years, or plain lines."""
    edus: list[Dict[str, Any]] = []
    current: Dict[str, Any] | None = None

    def _flush() -> None:
        nonlocal current
        if current and (current.get("institution") or current.get("degree")):
            edus.append(current)
        current = None

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("---"):
            continue

        deg_m = re.match(r"^\*\*(.+?)\*\*\s*$", stripped)
        if deg_m:
            _flush()
            current = {
                "degree": deg_m.group(1).strip(),
                "institution": "",
                "field": None,
                "start_date": None,
                "end_date": None,
            }
            continue

        inst_m = re.match(r"^\*([^*]+)\*\s*(.*)$", stripped)
        if inst_m and current is not None:
            current["institution"] = inst_m.group(1).strip()
            rest = inst_m.group(2).strip().lstrip("|").strip()
            parts = [p.strip() for p in rest.split("|") if p.strip()]
            for p in parts:
                if re.search(r"\b(19|20)\d{2}\b", p):
                    dm = re.split(r"\s*[-–—]\s*", p, maxsplit=1)
                    current["start_date"] = dm[0].strip()
                    if len(dm) > 1:
                        current["end_date"] = dm[1].strip()
            continue

        if current is None:
            edus.append({"institution": _strip_md_emphasis(stripped), "degree": ""})
        else:
            # free text under degree block
            if not current.get("institution"):
                current["institution"] = _strip_md_emphasis(stripped)

    _flush()
    return edus[:8]


def _parse_skills_section(lines: list[str]) -> list[Dict[str, Any]]:
    """Parse skills; strip markdown bullets and empty tokens."""
    skills: list[Dict[str, Any]] = []
    seen: set[str] = set()
    for line in lines:
        line = line.strip()
        if not line or line.startswith("---"):
            continue
        line = re.sub(r"^[-•*]\s+", "", line)
        for token in re.split(r"[,;•]", line):
            t = _strip_md_emphasis(token)
            t = t.lstrip("-•* ").strip()
            if not t or len(t) < 2:
                continue
            key = t.lower()
            if key in seen:
                continue
            seen.add(key)
            skills.append({"name": t})
    return skills


def _parse_pdf_resume(path: Path) -> Dict[str, Any]:
    pypdf = _safe_import("pypdf")
    if pypdf is None:
        raise RuntimeError(
            "PDF support requires the 'documents' extra. "
            "Run: pip install -e '.[documents]' or uv pip install pypdf"
        )

    try:
        reader = pypdf.PdfReader(str(path))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as e:
        logger.error("PDF text extraction failed", path=str(path), error=str(e))
        text = ""

    result = _parse_text_resume(text, source_path=str(path))
    result["raw_text"] = text[:20000]  # keep substantial raw content
    return result


def _parse_docx_resume(path: Path) -> Dict[str, Any]:
    docx = _safe_import("docx")
    if docx is None:
        raise RuntimeError(
            "DOCX support requires the 'documents' extra. "
            "Run: pip install -e '.[documents]'"
        )
    try:
        document = docx.Document(str(path))
        text = "\n".join(p.text for p in document.paragraphs)
    except Exception as e:
        logger.error("DOCX extraction failed", error=str(e))
        text = ""
    return _parse_text_resume(text, source_path=str(path))


def _parse_career_ops_sources(path: Path) -> Dict[str, Any]:
    """Special parser for career-ops cv.md (and optionally profile.yml next to it)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    result = _parse_text_resume(text, source_path=str(path))  # re-uses the markdown-aware parser

    # Try to find a sibling profile.yml for richer data
    profile_path = path.parent / "config" / "profile.yml"
    if not profile_path.exists():
        profile_path = path.parent / "profile.yml"
    if profile_path.exists():
        yml = _safe_import("yaml")
        if yml:
            try:
                prof = yml.safe_load(profile_path.read_text())
                cand = prof.get("candidate", {})
                result.setdefault("name", cand.get("full_name"))
                result.setdefault("email", cand.get("email"))
            except Exception:
                pass
    return result


def _parse_career_ops_profile(path: Path) -> Dict[str, Any]:
    yml = _safe_import("yaml")
    if yml is None:
        raise RuntimeError("YAML support for profile.yml requires pyyaml (part of [documents] extra).")
    data = yml.safe_load(path.read_text(encoding="utf-8"))
    cand = data.get("candidate", {}) if isinstance(data, dict) else {}
    return {
        "name": cand.get("full_name"),
        "email": cand.get("email"),
        "raw_text": str(data)[:8000],
    }
