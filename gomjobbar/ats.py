"""Deterministic ATS keyword coverage + gap report (T-0026).

No LLM, no extra deps. Additive to the Gom-Jabbar qualitative score —
never replaces it. Designed for Resume-Matcher-style "what's in the JD
that the journal does / does not cover" with evidence citations.

Matching is lexicon + alias based (precision over recall). Embeddings
are YAGNI until this report is wrong on real applications.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterable

# (canonical, aliases) — longest aliases win. Keep generic English out.
_TERMS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("python", ("python3", "python")),
    ("go", ("golang", "go lang", "go")),
    ("rust", ("rustlang", "rust")),
    ("java", ("java",)),
    ("javascript", ("javascript", "ecmascript", "js")),
    ("typescript", ("typescript", "ts")),
    ("ruby", ("ruby on rails", "ror", "ruby")),
    ("php", ("php",)),
    ("c++", ("c++", "cpp")),
    ("c#", ("c#", "csharp", "c sharp")),
    ("scala", ("scala",)),
    ("kotlin", ("kotlin",)),
    ("bash", ("bash", "shell scripting")),
    ("sql", ("postgresql", "postgres", "mysql", "sql")),
    ("linux", ("gnu/linux", "linux")),
    ("kubernetes", ("kubernetes", "k8s")),
    ("docker", ("docker", "dockerfile")),
    ("podman", ("podman",)),
    ("containerd", ("containerd",)),
    ("helm", ("helm charts", "helm")),
    ("kustomize", ("kustomize",)),
    ("openshift", ("openshift", "okd")),
    ("terraform", ("terraform", "tf")),
    ("ansible", ("ansible",)),
    ("puppet", ("puppet",)),
    ("chef", ("chef",)),
    ("pulumi", ("pulumi",)),
    ("cloudformation", ("cloudformation", "cfn")),
    ("prometheus", ("prometheus",)),
    ("grafana", ("grafana",)),
    ("opentelemetry", ("opentelemetry", "open telemetry", "otel")),
    ("observability", ("observability",)),
    ("monitoring", ("monitoring",)),
    ("datadog", ("datadog",)),
    ("splunk", ("splunk",)),
    ("elasticsearch", ("elasticsearch", "elastic search", "elk")),
    ("kafka", ("apache kafka", "kafka")),
    ("redis", ("redis",)),
    ("mongodb", ("mongodb", "mongo")),
    ("aws", ("amazon web services", "aws")),
    ("gcp", ("google cloud platform", "gcp", "gke")),
    ("azure", ("microsoft azure", "azure", "aks")),
    ("ci/cd", ("continuous integration", "github actions", "gitlab ci", "circleci", "jenkins", "ci/cd", "cicd")),
    ("argo", ("argo cd", "argocd", "argo")),
    ("iam", ("identity and access", "iam")),
    ("oidc", ("openid connect", "oidc")),
    ("sso", ("single sign-on", "single sign on", "sso")),
    ("saml", ("saml2", "saml")),
    ("ldap", ("ldap", "active directory", "entra id", "azure ad")),
    ("sssd", ("sssd",)),
    ("pam", ("pluggable authentication", "pam")),
    ("vault", ("hashicorp vault", "vault")),
    ("zero trust", ("zero-trust", "zero trust")),
    ("ceph", ("ceph", "rados")),
    ("nfs", ("nfs",)),
    ("s3", ("s3", "object storage")),
    ("irods", ("irods",)),
    ("proxmox", ("proxmox", "pve")),
    ("spire", ("spiffe", "spire")),
    ("networking", ("networking",)),
    ("sre", ("site reliability", "sre")),
    ("devops", ("devops",)),
    ("platform engineering", ("platform engineering", "platform engineer")),
    ("security", ("infosec", "cybersecurity", "security")),
    ("git", ("github", "gitlab", "git")),
    ("python testing", ("pytest",)),
    ("fastapi", ("fastapi",)),
    ("django", ("django",)),
    ("react", ("react.js", "reactjs", "react")),
    ("playwright", ("playwright",)),
    ("dspy", ("dspy",)),
)

# Drop entries with empty aliases
_TERMS = tuple((c, a) for c, a in _TERMS if a)

_PREFERRED_MARKERS = re.compile(
    r"(?is)"
    r"(?:^|\n)\s*"
    r"(?:nice to have|preferred(?: qualifications| skills)?|bonus(?: points)?"
    r"|optional(?: skills| qualifications)?|good to have|desired(?: skills)?"
    r"|plus(?:es)?)\s*[:\-]"
)

_STOP_GENERIC = frozenset(
    {
        "engineer",
        "experience",
        "years",
        "strong",
        "required",
        "team",
        "work",
        "role",
        "skills",
        "ability",
        "knowledge",
        "plus",
        "using",
        "including",
    }
)


def _alias_pattern(alias: str) -> re.Pattern[str]:
    esc = re.escape(alias.lower())
    esc = esc.replace(r"\ ", r"[\s\-/]+")
    prefix = r"(?<![a-z0-9])" if alias[0].isalnum() else ""
    suffix = r"(?![a-z0-9])" if alias[-1].isalnum() else ""
    return re.compile(prefix + esc + suffix, re.IGNORECASE)


# Longest alias first so "github actions" beats "git"
_COMPILED: list[tuple[str, str, re.Pattern[str]]] = []
for _canon, _aliases in _TERMS:
    for _alias in sorted(_aliases, key=len, reverse=True):
        _COMPILED.append((_canon, _alias, _alias_pattern(_alias)))
_COMPILED.sort(key=lambda row: len(row[1]), reverse=True)

_ALIAS_TO_CANON: dict[str, str] = {}
for _canon, _aliases in _TERMS:
    _ALIAS_TO_CANON[_canon] = _canon
    for _alias in _aliases:
        _ALIAS_TO_CANON[_alias.lower()] = _canon


def canonicalize(term: str) -> str | None:
    raw = (term or "").strip().lower()
    if not raw or raw in _STOP_GENERIC:
        return None
    if raw in _ALIAS_TO_CANON:
        return _ALIAS_TO_CANON[raw]
    return None


def find_lexicon_terms(text: str) -> dict[str, str]:
    """Map canonical term → first display slice as it appeared in `text`."""
    if not text:
        return {}
    hay = text.lower()
    occupied = [False] * len(hay)
    found: dict[str, str] = {}
    for canon, _alias, pattern in _COMPILED:
        for m in pattern.finditer(hay):
            span = range(m.start(), m.end())
            if any(occupied[i] for i in span):
                continue
            if canon not in found:
                found[canon] = text[m.start() : m.end()]
            for i in span:
                occupied[i] = True
            break  # one hit per alias is enough; other aliases still tried if miss
    return found


def split_required_preferred(text: str) -> tuple[str, str]:
    """Split JD text into required vs preferred sections if markers exist."""
    if not text:
        return "", ""
    m = _PREFERRED_MARKERS.search(text)
    if not m:
        return text, ""
    return text[: m.start()], text[m.start() :]


def _journal_blobs(journal: Dict[str, Any]) -> list[tuple[str, str]]:
    """(source, text) blobs for evidence lookup. Order = citation priority."""
    from .draft_sources import draft_visible

    blobs: list[tuple[str, str]] = []
    for s in journal.get("skills", []) or []:
        name = s.get("name") if isinstance(s, dict) else s
        if name:
            blobs.append(("skill", str(name)))
    for exp in journal.get("experiences", []) or []:
        if not isinstance(exp, dict) or not draft_visible(exp):
            continue
        bits = [
            exp.get("title") or "",
            exp.get("company") or "",
            exp.get("description") or "",
            " ".join(exp.get("achievements") or []),
            " ".join(exp.get("skills") or []),
            exp.get("situation") or "",
            exp.get("action") or "",
            exp.get("outcome") or "",
        ]
        blobs.append(("experience", " | ".join(b for b in bits if b)))
    for proj in journal.get("projects", []) or []:
        if not isinstance(proj, dict) or not draft_visible(proj):
            continue
        bits = [
            proj.get("name") or "",
            proj.get("summary") or "",
            proj.get("scope") or "",
            proj.get("situation") or "",
            proj.get("action") or "",
            proj.get("outcome") or "",
        ]
        blobs.append(("project", " | ".join(str(b) for b in bits if b)))
    for c in journal.get("raw_catches", []) or []:
        if not isinstance(c, dict):
            continue
        blobs.append(("catch", f"{c.get('subject', '')} {c.get('body', '')}"))
    if journal.get("raw_text"):
        blobs.append(("raw_text", str(journal["raw_text"])))
    if journal.get("raw_linkedin"):
        blobs.append(("raw_text", str(journal["raw_linkedin"])[:4000]))
    return blobs


def _evidence_for(canon: str, blobs: Iterable[tuple[str, str]]) -> tuple[str, str]:
    """Return (source, short evidence snippet) for a canonical term."""
    aliases = next((a for c, a in _TERMS if c == canon), (canon,))
    patterns = [_alias_pattern(a) for a in aliases]
    for source, text in blobs:
        if not text:
            continue
        for pat in patterns:
            m = pat.search(text)
            if m:
                start = max(0, m.start() - 40)
                end = min(len(text), m.end() + 40)
                snippet = text[start:end].replace("\n", " ").strip()
                if start > 0:
                    snippet = "…" + snippet
                if end < len(text):
                    snippet = snippet + "…"
                return source, snippet[:180]
    return "", ""


def _job_text(job: Dict[str, Any]) -> str:
    parts = [
        str(job.get("title") or ""),
        str(job.get("description") or ""),
        str(job.get("requirements") or ""),
        str(job.get("qualifications") or ""),
    ]
    return "\n".join(p for p in parts if p)


def audit_job_against_journal(job: Dict[str, Any], journal: Dict[str, Any] | None) -> Dict[str, Any]:
    """Return a serializable ATS gap report.

    ats_score is 0–100 coverage of JD lexicon terms (required weighted 2×
    preferred). Independent of Gom-Jabbar overall_score.
    """
    journal = journal or {}
    full = _job_text(job)
    required_text, preferred_text = split_required_preferred(full)
    req_terms = find_lexicon_terms(required_text)
    pref_terms = find_lexicon_terms(preferred_text)
    # A term in both sections stays required.
    for canon in list(pref_terms):
        if canon in req_terms:
            del pref_terms[canon]

    blobs = _journal_blobs(journal)
    journal_text = "\n".join(t for _, t in blobs)
    journal_terms = find_lexicon_terms(journal_text)

    matched: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []

    def _weight(kind: str) -> int:
        return 2 if kind == "required" else 1

    def _consider(canon: str, display: str, kind: str) -> None:
        if canon in journal_terms:
            source, evidence = _evidence_for(canon, blobs)
            matched.append(
                {
                    "term": canon,
                    "display": display,
                    "weight": kind,
                    "source": source,
                    "evidence": evidence,
                }
            )
        else:
            missing.append(
                {
                    "term": canon,
                    "display": display,
                    "weight": kind,
                    "source": "",
                    "evidence": "",
                }
            )

    for canon, display in sorted(req_terms.items()):
        _consider(canon, display, "required")
    for canon, display in sorted(pref_terms.items()):
        _consider(canon, display, "preferred")

    total_w = sum(_weight(x["weight"]) for x in matched) + sum(_weight(x["weight"]) for x in missing)
    matched_w = sum(_weight(x["weight"]) for x in matched)
    ats_score = int(round(100 * matched_w / total_w)) if total_w else 0

    recs: list[str] = []
    if matched:
        names = ", ".join(sorted({m["display"] for m in matched}))
        recs.append(f"Surface these JD terms verbatim in the tailored resume (honest uses only): {names}.")
    miss_req = [m for m in missing if m["weight"] == "required"]
    miss_pref = [m for m in missing if m["weight"] == "preferred"]
    if miss_req:
        names = ", ".join(m["display"] for m in miss_req)
        recs.append(
            f"Required in JD, not in journal — do not fabricate: {names}. Address in gaps/cover or skip the posting."
        )
    if miss_pref:
        names = ", ".join(m["display"] for m in miss_pref)
        recs.append(f"Preferred only, not in journal: {names}.")
    if total_w and ats_score < 50:
        recs.append(
            "Low ATS coverage. Send only if the qualitative Gom-Jabbar score and evidence still justify it."
        )
    if not req_terms and not pref_terms:
        recs.append("No lexicon terms found in the posting; paste requirements or use --job JSON.")

    return {
        "ats_score": ats_score,
        "method": "keyword_overlap",
        "matched": matched,
        "missing": missing,
        "coverage": {
            "matched": len(matched),
            "job_terms": len(matched) + len(missing),
            "matched_weight": matched_w,
            "total_weight": total_w,
            "ratio": round(matched_w / total_w, 3) if total_w else 0.0,
        },
        "recommendations": recs,
    }


def format_ats_markdown(audit: Dict[str, Any], *, title: str = "") -> str:
    """Human-reviewable ATS gap report (sidecar to tailored_resume.md)."""
    heading = "ATS keyword audit"
    if title:
        heading = f"{heading}: {title}"
    cov = audit.get("coverage") or {}
    lines = [
        f"# {heading}",
        "",
        f"**Coverage:** {audit.get('ats_score', 0)}/100 "
        f"({cov.get('matched', 0)}/{cov.get('job_terms', 0)} terms, "
        f"method={audit.get('method', 'keyword_overlap')})",
        "",
        "Additive to Gom-Jabbar 0–100. Do not fabricate missing terms.",
        "",
        "## Present in journal (use these words)",
    ]
    matched = audit.get("matched") or []
    if matched:
        for m in matched:
            ev = f" — {m['evidence']}" if m.get("evidence") else ""
            src = f" [{m['source']}]" if m.get("source") else ""
            lines.append(f"- **{m.get('display') or m.get('term')}** ({m.get('weight')}){src}{ev}")
    else:
        lines.append("- *(none)*")
    lines += ["", "## Missing from journal (do not invent)"]
    missing = audit.get("missing") or []
    if missing:
        for m in missing:
            lines.append(f"- **{m.get('display') or m.get('term')}** ({m.get('weight')})")
    else:
        lines.append("- *(none)*")
    lines += ["", "## Recommendations"]
    recs = audit.get("recommendations") or []
    if recs:
        lines.extend(f"- {r}" for r in recs)
    else:
        lines.append("- *(none)*")
    return "\n".join(lines).strip() + "\n"


_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"\(?\+?\d(?:[\d \t().\-]{6,14}\d)")
_YEAR_SPAN_RE = re.compile(r"(?:19|20)\d{2}\s*-\s*(?:19|20)\d{2}")
_LINK_RE = re.compile(r"https?://[^\s)>\]]+")
_MD_HEADING = re.compile(r"^#{1,3}\s+(.+?)\s*$")


def _yearish_phone(line: str, match: re.Match[str]) -> bool:
    """True when the candidate is a year span or overlaps one."""
    raw = match.group(0)
    if _YEAR_SPAN_RE.search(raw):
        return True
    for span in _YEAR_SPAN_RE.finditer(line):
        if span.start() < match.end() and match.start() < span.end():
            return True
    groups = re.findall(r"\d+", raw)
    return bool(groups) and all(len(group) == 4 and group[:2] in {"19", "20"} for group in groups)


def _phone_from(text: str) -> str:
    """First phone-shaped span that is not a year range such as 2019 - 2023.

    Year spans are masked before the phone pattern runs, so a phone and a
    year span on the same line do not merge. Newlines are not part of a
    phone. An opening parenthesis is kept. A line that is only a year span
    is not a phone.
    """
    for line in (text or "").splitlines():
        masked = _YEAR_SPAN_RE.sub(" ", line)
        start = 0
        while start < len(masked):
            match = _PHONE_RE.search(masked, start)
            if match is None:
                break
            if _yearish_phone(masked, match):
                start = match.start() + 1
                continue
            return match.group(0).strip()
    return ""


def contact_from_markdown(markdown: str, journal: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Pull name, email, phone, and links out of a resume draft (and journal name)."""
    text = markdown or ""
    journal = journal or {}
    email = _EMAIL_RE.search(text)
    phone = _phone_from(text)
    links = _LINK_RE.findall(text)
    name = str(journal.get("name") or "").strip()
    if not name:
        for line in text.splitlines():
            if line.startswith("# "):
                name = line[2:].split("\u2014")[0].split("|")[0].strip()
                break
    return {
        "name": name,
        "email": email.group(0) if email else "",
        "phone": phone,
        "links": links,
    }


def _intact(text: str, needle: str) -> bool:
    """True when needle appears without a line break inside it."""
    if not needle:
        return True
    if needle in text:
        return True
    flat = re.sub(r"[ \t]+", " ", text)
    return needle in flat


def extract_pdf_text(pdf_path: Path | str) -> tuple[str, str]:
    """Text layer via pypdf, then pdftotext -layout when the layer is thin."""
    path = Path(pdf_path)
    text = ""
    method = ""
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
        method = "pypdf"
    except ImportError:
        text = ""
        method = ""
    except Exception:
        text = ""
        method = "pypdf-error"
    if len((text or "").strip()) < 20:
        tool = shutil.which("pdftotext")
        if tool:
            try:
                proc = subprocess.run(
                    [tool, "-layout", str(path), "-"],
                    capture_output=True,
                    text=True,
                    timeout=20,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                proc = None
            if proc is not None and proc.returncode == 0 and (proc.stdout or "").strip():
                text = proc.stdout
                method = "pdftotext"
    return text or "", method


def _heading_names(markdown: str) -> list[str]:
    names: list[str] = []
    for line in (markdown or "").splitlines():
        match = _MD_HEADING.match(line.strip())
        if match:
            names.append(match.group(1).strip())
    return names


def _headings_in_order(text: str, names: list[str]) -> str:
    """Return the first markdown heading missing or out of order in the PDF text."""
    lower = text.lower()
    pos = 0
    for name in names:
        idx = lower.find(name.lower(), pos)
        if idx < 0:
            return name
        pos = idx + len(name)
    return ""


def audit_pdf_text_layer(
    pdf_path: Path | str,
    job: Dict[str, Any],
    journal: Dict[str, Any] | None,
    *,
    expected_contact: Dict[str, Any],
    markdown: str = "",
) -> Dict[str, Any]:
    """Check the PDF text layer an ATS would actually read.

    Contact fields must parse. Section headings from the markdown must appear
    in that order. Keyword coverage reuses ``audit_job_against_journal`` on
    the extracted text. Terms present in the markdown and missing from the
    text layer are ``drift``. Empty or garbled text is FAIL.
    """
    path = Path(pdf_path)
    contact = expected_contact or {}
    if not path.is_file():
        return {
            "status": "FAIL",
            "failed_fields": ["file"],
            "drift": [],
            "recovery": f"FAIL: PDF not found ({path.name}). Recovery: rerun gomjobbar pdf.",
            "method": "",
        }
    text, method = extract_pdf_text(path)
    if len(text.strip()) < 20 or not re.search(r"[A-Za-z]{3,}", text):
        hint = "uv pip install -e '.[documents,pdf]'"
        if method == "" and shutil.which("pdftotext") is None:
            extra = f" pypdf could not read a text layer and pdftotext is not installed. {hint}."
        else:
            extra = " Re-render with gomjobbar pdf so the file has a real text layer. An image-only PDF cannot be audited."
        return {
            "status": "FAIL",
            "failed_fields": ["text_layer"],
            "drift": [],
            "recovery": f"FAIL: PDF text layer is empty or garbled.{extra} Recovery: re-render the resume.",
            "method": method,
            "pdf_audit": None,
        }

    failed: list[str] = []
    email = str(contact.get("email") or "")
    phone = str(contact.get("phone") or "")
    name = str(contact.get("name") or "")
    links = [str(item) for item in (contact.get("links") or []) if str(item).strip()]

    # Only a contact field the markdown actually states can fail. A faithful
    # render of a draft with no email is not drift.
    if email and (not _intact(text, email) or not _EMAIL_RE.search(text)):
        failed.append("email")
    if phone and not _intact(text, phone):
        failed.append("phone")
    if name:
        first_lines = [line for line in text.splitlines() if line.strip()][:8]
        if not any(name.lower() in line.lower() for line in first_lines):
            failed.append("name")
    for link in links:
        if not _intact(text, link):
            failed.append("links")
            break

    missing_heading = _headings_in_order(text, _heading_names(markdown))
    if missing_heading:
        failed.append("sections")

    source = markdown if markdown.strip() else ""
    md_terms = set(find_lexicon_terms(source))
    pdf_terms = set(find_lexicon_terms(text))
    drift = sorted(md_terms - pdf_terms)
    pdf_audit = audit_job_against_journal(job, {"raw_text": text})
    if source:
        md_audit = audit_job_against_journal(job, {"raw_text": source})
    else:
        md_audit = audit_job_against_journal(job, journal or {})

    if drift or failed:
        bits: list[str] = []
        if failed:
            bits.append("failed fields: " + ", ".join(failed))
        if drift:
            bits.append("drift (in the markdown, missing from the PDF text layer): " + ", ".join(drift))
        if "sections" in failed:
            bits.append(f"missing or out-of-order heading: {missing_heading}")
        recovery = (
            "FAIL: ATS text layer check failed (" + "; ".join(bits) + "). "
            "Recovery: keep the email, phone, name, and links the markdown states, each on one line, "
            "and do not drop a keyword the markdown states. "
            "If a fit pass cut that line, shorten other prose or raise --cv-pages / --letter-pages."
        )
        status = "FAIL"
    else:
        recovery = ""
        status = "PASS"

    return {
        "status": status,
        "failed_fields": failed,
        "drift": drift,
        "recovery": recovery,
        "method": method,
        "missing_heading": missing_heading,
        "pdf_audit": pdf_audit,
        "markdown_audit": md_audit,
        "contact_ok": not any(field in failed for field in ("email", "phone", "name", "links")),
    }


def format_ats_prompt_suffix(audit: Dict[str, Any] | None) -> str:
    """Short block to append to DSPy fit_assessment so tailor stays truthful to gaps."""
    if not audit:
        return ""
    matched = ", ".join((m.get("display") or m.get("term") or "") for m in audit.get("matched") or [])
    missing = ", ".join((m.get("display") or m.get("term") or "") for m in audit.get("missing") or [])
    return (
        f"\n\nATS keyword coverage {audit.get('ats_score', 0)}/100 "
        f"(deterministic overlap; not the Gom-Jabbar score). "
        f"Present in journal — use these words if honest: {matched or '(none)'}. "
        f"Missing from journal — do not invent: {missing or '(none)'}."
    )
