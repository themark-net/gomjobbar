"""Job intake tests — mocked HTTP / temp pipeline files (T-0012)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from gomjobbar.intake import load_discovered_jobs_from_career_ops, load_job_from_url

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_load_job_from_url_json_ld():
    html = """
    <html><head><title>Ignore</title>
    <script type="application/ld+json">
    {
      "@type": "JobPosting",
      "title": "Platform Engineer",
      "description": "Build Kubernetes platforms and CI/CD.",
      "qualifications": "Python and Linux required."
    }
    </script>
    </head><body></body></html>
    """
    mock_resp = MagicMock()
    mock_resp.text = html
    mock_resp.raise_for_status = MagicMock()
    with patch("requests.get", return_value=mock_resp) as get:
        job = load_job_from_url("https://example.com/jobs/1")
    get.assert_called_once()
    assert job["title"] == "Platform Engineer"
    assert "Kubernetes" in job["description"]
    assert "Python" in job["requirements"]
    assert job["source_url"] == "https://example.com/jobs/1"
    assert job["raw_text"]


def test_load_job_from_url_fetch_failure():
    with patch("requests.get", side_effect=RuntimeError("network down")):
        with pytest.raises(RuntimeError, match="Failed to fetch"):
            load_job_from_url("https://example.com/jobs/x")


def test_discover_jobs_from_pipeline_fixture(tmp_path: Path):
    # layout: tmp/data/pipeline.md
    data = tmp_path / "data"
    data.mkdir()
    (data / "pipeline.md").write_text(
        (FIXTURES / "pipeline.md").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    jobs = load_discovered_jobs_from_career_ops(str(tmp_path))
    assert len(jobs) >= 2
    urls = [j["url"] for j in jobs]
    assert any("greenhouse" in u for u in urls)
    assert any(j.get("company") for j in jobs)
    assert all(j.get("source") == "career-ops-pipeline" for j in jobs)


def test_discover_empty_when_no_pipeline(tmp_path: Path):
    jobs = load_discovered_jobs_from_career_ops(str(tmp_path))
    assert jobs == []
