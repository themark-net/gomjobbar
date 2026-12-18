"""ATS text-layer check on a rendered PDF. Imports stay inside each test."""

from __future__ import annotations

import json
from pathlib import Path

JOB = {
    "title": "Staff Platform Engineer",
    "description": "Required: Kubernetes, Python, Linux, and Grafana.",
}
CONTACT = {
    "name": "Ada Lovelace",
    "email": "ada@example.com",
    "phone": "+1 555 0100",
    "links": ["https://example.com/ada"],
}
CV = """# Ada Lovelace
ada@example.com | +1 555 0100 | https://example.com/ada

## Summary
Platform engineer who ships reliable services.

## Experience
### Senior Platform Engineer · Example Corp (2022 – present)
- Ran Kubernetes and Python services on Linux and built Grafana dashboards.

## Education
BSc, Example University

## Skills
Python, Kubernetes, Linux, Grafana
"""


def _render(markdown: str, dest: Path) -> None:
    from gomjobbar.pdf_render import render_markdown

    report = render_markdown(markdown, dest, font_pt=10.5, margin_mm=15)
    assert report["status"] == "PASS", report


def _split_email_pdf(dest: Path) -> None:
    from fpdf import FPDF

    pdf = FPDF(format="A4", unit="mm")
    pdf.add_page()
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    if Path(font).is_file():
        pdf.add_font("Body", "", font)
        pdf.set_font("Body", size=11)
    else:
        pdf.set_font("Helvetica", size=11)
    for line in (
        "Ada Lovelace",
        "ada@examp",
        "le.com",
        "+1 555 0100",
        "https://example.com/ada",
        "## Summary",
        "Platform engineer.",
        "## Experience",
        "- Ran Kubernetes and Python services on Linux and built Grafana dashboards.",
        "## Education",
        "BSc",
        "## Skills",
        "Python, Kubernetes, Linux, Grafana",
    ):
        pdf.multi_cell(180, 6, line)
    dest.write_bytes(bytes(pdf.output()))


def _empty_pdf(dest: Path) -> None:
    from fpdf import FPDF

    pdf = FPDF(format="A4", unit="mm")
    pdf.add_page()
    dest.write_bytes(bytes(pdf.output()))


def test_rendered_cv_text_layer_passes(tmp_path: Path) -> None:
    dest = tmp_path / "cv.pdf"
    _render(CV, dest)
    from gomjobbar.ats import audit_pdf_text_layer

    report = audit_pdf_text_layer(dest, JOB, {}, expected_contact=CONTACT, markdown=CV)
    assert report["status"] == "PASS", report
    assert report["drift"] == []
    assert report["failed_fields"] == []


def test_split_email_fails_naming_the_field(tmp_path: Path) -> None:
    dest = tmp_path / "split.pdf"
    _split_email_pdf(dest)
    from gomjobbar.ats import audit_pdf_text_layer

    report = audit_pdf_text_layer(dest, JOB, {}, expected_contact=CONTACT, markdown=CV)
    assert report["status"] == "FAIL", report
    assert "email" in report["failed_fields"]
    assert "email" in report["recovery"].lower()
    assert "Recovery" in report["recovery"]


def test_term_dropped_from_pdf_is_drift(tmp_path: Path) -> None:
    dropped = CV.replace("Grafana", "metrics").replace("grafana", "metrics")
    dest = tmp_path / "dropped.pdf"
    _render(dropped, dest)
    from gomjobbar.ats import audit_pdf_text_layer

    report = audit_pdf_text_layer(dest, JOB, {}, expected_contact=CONTACT, markdown=CV)
    drift = [str(item).lower() for item in report["drift"]]
    assert "grafana" in drift
    assert report["status"] == "FAIL"
    assert "grafana" in report["recovery"].lower()


def test_empty_pdf_text_layer_fails_with_recovery(tmp_path: Path) -> None:
    dest = tmp_path / "empty.pdf"
    _empty_pdf(dest)
    from gomjobbar.ats import audit_pdf_text_layer

    report = audit_pdf_text_layer(dest, JOB, {}, expected_contact=CONTACT, markdown=CV)
    assert report["status"] == "FAIL"
    assert "text_layer" in report["failed_fields"]
    assert "text layer" in report["recovery"].lower()
    assert "Recovery" in report["recovery"]
    assert report["drift"] == []


def test_image_only_pdf_text_layer_fails(tmp_path: Path) -> None:
    from fpdf import FPDF

    from gomjobbar.ats import audit_pdf_text_layer

    dest = tmp_path / "image.pdf"
    pdf = FPDF(format="A4", unit="mm")
    pdf.add_page()
    pdf.set_fill_color(20, 20, 20)
    pdf.rect(10, 10, 100, 40, style="F")
    dest.write_bytes(bytes(pdf.output()))
    report = audit_pdf_text_layer(dest, JOB, {}, expected_contact=CONTACT, markdown=CV)
    assert report["status"] == "FAIL"
    assert "text_layer" in report["failed_fields"]
    assert "text layer" in report["recovery"].lower()


def test_ats_audit_cli_pdf_and_pdf_command_write_report(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setenv("USE_OLLAMA", "false")
    dest = tmp_path / "cv.pdf"
    _render(CV, dest)
    md = tmp_path / "tailored_resume.md"
    md.write_text(CV, encoding="utf-8")
    from gomjobbar.cli import main_cli

    rc = main_cli(
        [
            "ats-audit",
            "ada",
            "--job",
            json.dumps(JOB),
            "--pdf",
            str(dest),
            "--markdown",
            str(md),
        ]
    )
    assert rc == 0

    artifacts = tmp_path / "art"
    artifacts.mkdir()
    (artifacts / "tailored_resume.md").write_text(CV, encoding="utf-8")
    (artifacts / "cover_letter.md").write_text(
        "Ada Lovelace\nada@example.com\n\nI write Python on Linux.\n",
        encoding="utf-8",
    )
    rc_pdf = main_cli(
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
    # Page fit may be REVIEW for a short CV; the text layer file must still be written.
    assert (artifacts / "ats_text_layer.json").is_file()
    layer = json.loads((artifacts / "ats_text_layer.json").read_text(encoding="utf-8"))
    assert layer["status"] in {"PASS", "REVIEW", "FAIL"}
    assert "failed_fields" in layer
    # A faithful render of this CV has an intact email, so the text layer passes.
    assert layer["status"] == "PASS", layer
    assert rc_pdf == 0


def test_year_span_is_not_a_phone_and_a_later_phone_is_kept() -> None:
    """A date range is not a phone. If a real phone follows it, that phone is kept."""
    from gomjobbar.ats import contact_from_markdown

    only_years = contact_from_markdown("# Ada Lovelace\nPlatform engineer, 2019 - 2023.\n")
    assert only_years["phone"] == ""

    compact = contact_from_markdown("# Ada Lovelace\n2019-2023\n")
    assert compact["phone"] == ""

    years_first = contact_from_markdown(
        "# Ada Lovelace\n## Experience\n### Role (2019 - 2023)\nada@example.com | +1 555 0100\n"
    )
    assert years_first["phone"] == "+1 555 0100"
    assert years_first["email"] == "ada@example.com"

    hyphenated = contact_from_markdown("# Ada Lovelace\n555-010-1234\n")
    assert hyphenated["phone"] == "555-010-1234"
