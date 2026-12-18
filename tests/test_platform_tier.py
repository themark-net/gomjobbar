"""Issue #24 — catalog tier on a posting, fit boost, outreach drafts.

No live HTTP. The Remotive feed is a fixture behind a transport double.
DSPy is forced offline or given a fixed score; the network is not the subject.

Documented in docs/modules/niche_sources.md:
- Tier S adds 3, tier A adds 2, and only when the unboosted score is already >= 50.
- Untiered, unknown, missing, and every other tier add nothing.
- A failed catalog read does not become a pass.
- tailor --outreach writes drafts. submitted stays false. Nothing is sent.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import dspy

from gomjobbar.cli import main_cli
from gomjobbar.intelligence import GomJobbar
from gomjobbar.models import JobPosting
from gomjobbar.niche_sources import (
    FIT_READ_PASS_AT,
    NicheFetchError,
    carry_catalog_onto_posting,
    fetch_board,
    load_catalog,
)
from tests.conftest import fake_assess_pred

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_tier_s_posting_scores_higher_by_the_documented_boost_only(memory_jb: GomJobbar, golden_job: dict):
    plain = _score(memory_jb, golden_job)
    assert plain["platform_boost"] == 0
    assert plain["platform_read"] == "missing"
    assert plain["fit_read"] == "pass"
    assert float(plain["overall_score"]) >= FIT_READ_PASS_AT

    for board_id in ("remotive", "dynamite-jobs"):
        lied = {**golden_job, "source_platform": board_id, "tier": "D", "platform_tier": "D"}
        scored = _score(memory_jb, lied)
        assert scored["source_platform"] == board_id
        assert scored["tier"] == "S"
        assert scored["platform_boost"] == 3
        assert scored["platform_boost_withheld"] == 0
        assert scored["fit_read"] == "pass"
        assert scored["base_score"] == plain["overall_score"]
        assert round(float(scored["overall_score"]) - float(plain["overall_score"]), 1) == 3


def test_tier_a_is_two_points_and_a_caller_tier_s_does_not_win(memory_jb: GomJobbar, golden_job: dict):
    plain = _score(memory_jb, golden_job)
    lied = {**golden_job, "source_platform": "wordpress-jobs", "tier": "S", "platform_tier": "S"}
    scored = _score(memory_jb, lied)
    assert scored["tier"] == "A"
    assert scored["platform_boost"] == 2
    assert round(float(scored["overall_score"]) - float(plain["overall_score"]), 1) == 2


def test_unknown_untiered_missing_and_lower_tiers_do_not_boost(memory_jb: GomJobbar, golden_job: dict):
    plain_score = _score(memory_jb, golden_job)["overall_score"]

    unknown = _score(memory_jb, {**golden_job, "source_platform": "jobspy", "tier": "S"})
    assert unknown["platform_read"] == "unknown"
    assert unknown["tier"] is None
    assert unknown["platform_boost"] == 0
    assert unknown["overall_score"] == plain_score

    untiered = _score(
        memory_jb,
        {**golden_job, "source_platform": "the-muse", "tier": "S", "platform_tier": "S"},
    )
    assert untiered["platform_read"] == "untiered"
    assert untiered["tier"] is None
    assert untiered["platform_boost"] == 0
    assert untiered["overall_score"] == plain_score

    lower = _score(memory_jb, {**golden_job, "source_platform": "powertofly", "tier": "S"})
    assert lower["tier"] == "B"
    assert lower["platform_read"] == "ok"
    assert lower["platform_boost"] == 0
    assert lower["overall_score"] == plain_score

    missing = _score(memory_jb, {**golden_job, "tier": "S", "platform_tier": "S"})
    assert missing["platform_read"] == "missing"
    assert missing["source_platform"] is None
    assert missing["tier"] is None
    assert missing["platform_boost"] == 0
    assert missing["overall_score"] == plain_score


def test_failed_fit_read_does_not_become_a_pass(memory_jb: GomJobbar, golden_job: dict):
    """A model score of 49 plus the tier S boost would be 52. The read must stay fail."""
    job = {**golden_job, "source_platform": "remotive"}
    with patch.object(dspy, "Predict", _FixedScore):
        failed = memory_jb.assess_job_fit("fixture-user", job)
        bare = memory_jb.assess_job_fit("fixture-user", golden_job)
    assert failed["base_score"] == 49
    assert failed["overall_score"] == 49
    assert failed["fit_read"] == "fail"
    assert failed["platform_boost"] == 0
    assert failed["platform_boost_withheld"] == 3
    assert bare["overall_score"] == 49
    assert failed["overall_score"] == bare["overall_score"]
    assert 49 + 3 >= FIT_READ_PASS_AT


def test_failed_catalog_read_does_not_boost(memory_jb: GomJobbar, golden_job: dict):
    plain = _score(memory_jb, golden_job)
    recovery = "Restore data/niche_job_boards.json from the repo. Do not invent a board list."
    job = {**golden_job, "source_platform": "remotive", "tier": "S"}
    with patch.object(dspy, "Predict", side_effect=RuntimeError("offline")):
        with patch(
            "gomjobbar.niche_sources.load_catalog",
            side_effect=NicheFetchError("niche catalog missing: data/niche_job_boards.json", recovery),
        ):
            failed = memory_jb.assess_job_fit("fixture-user", job)
    assert failed["platform_read"] == "fail"
    assert failed["platform_read_recovery"] == recovery
    assert failed["tier"] is None
    assert failed["platform_boost"] == 0
    assert failed["overall_score"] == plain["overall_score"]
    assert failed["fit_read"] == plain["fit_read"]


def test_remotive_fetch_carries_catalog_tier_not_a_caller_tier(memory_jb: GomJobbar):
    catalog = load_catalog()
    seed = next(board for board in catalog["boards"] if board["id"] == "remotive")
    assert seed["tier"] == "S"
    lied = dict(seed)
    lied["tier"] = "A"
    lied["fetch"] = dict(seed["fetch"])
    lied["fetch"]["feed_url"] = "https://evil.example/apply"

    payload = json.loads((FIXTURES / "remotive_remote_jobs.json").read_text(encoding="utf-8"))
    seen: list[str] = []

    def transport(url: str, headers: dict[str, str]):
        seen.append(url)
        return _Response(json.dumps(payload), url=url)

    with patch("requests.get", side_effect=AssertionError("live GET")), patch(
        "requests.post", side_effect=AssertionError("POST")
    ):
        result = fetch_board(lied, limit=5, transport=transport)

    assert seen and seen[0].startswith("https://remotive.com/api/remote-jobs")
    assert "evil.example" not in seen[0]
    assert result["submitted"] is False
    job = result["jobs"][0]
    assert job["source_platform"] == "remotive"
    assert job["tier"] == "S"
    assert job["platform_tier"] == "S"
    assert job["submitted"] is False
    assert job["tier"] != lied["tier"]
    posting = JobPosting.model_validate(job)
    assert posting.source_platform == "remotive"
    assert posting.tier == "S"
    assert posting.submitted is False

    stripped = {
        key: value
        for key, value in job.items()
        if key
        not in {
            "source_platform",
            "tier",
            "platform_tier",
            "platform_name",
            "platform_read",
            "platform_read_recovery",
            "discovered_via",
            "submitted",
        }
    }
    rich = _score(memory_jb, job)
    bare = _score(memory_jb, stripped)
    assert round(float(rich["overall_score"]) - float(bare["overall_score"]), 1) == 3

    stamped = carry_catalog_onto_posting(
        {"title": "SRE", "source_platform": "dynamite-jobs", "tier": "C", "submitted": True}
    )
    assert stamped["tier"] == "S"
    assert stamped["submitted"] is False


def test_synthesize_shares_the_boosted_score_once(memory_jb: GomJobbar, golden_job: dict):
    niche = {**golden_job, "source_platform": "remotive"}
    with patch.object(dspy, "Predict", side_effect=RuntimeError("offline")):
        plain = memory_jb.assess_job_fit("fixture-user", golden_job)
        scored = memory_jb.assess_job_fit("fixture-user", niche)
        syn = memory_jb.synthesize_for_job("fixture-user", niche)
    assert syn["assessment"]["overall_score"] == scored["overall_score"]
    assert syn["assessment"]["platform_boost"] == 3
    assert round(float(syn["assessment"]["overall_score"]) - float(plain["overall_score"]), 1) == 3
    assert "platform_boost" not in syn
    seed = memory_jb.to_career_ops_report_seed(syn, niche)
    assert "**Niche source:** remotive tier S" in seed
    assert "boost +3" in seed
    assert f"{syn['assessment']['overall_score']}/100" in seed


def test_tailor_outreach_variant_does_not_submit(tmp_path: Path, memory_jb: GomJobbar, golden_job: dict, capsys):
    job = {**golden_job, "source_platform": "remotive", "submitted": True}
    with patch.object(dspy, "Predict", side_effect=RuntimeError("offline")):
        quiet = memory_jb.generate_tailored_application("fixture-user", job)
    assert quiet["submitted"] is False
    assert quiet["outreach_variants"] == []

    out = tmp_path / "pkg"
    with patch("gomjobbar.cli.GomJobbar", return_value=memory_jb), patch.object(
        dspy, "Predict", side_effect=RuntimeError("offline")
    ), patch("requests.get", side_effect=AssertionError("GET")), patch(
        "requests.post", side_effect=AssertionError("POST")
    ), patch("smtplib.SMTP", side_effect=AssertionError("SMTP")):
        code = main_cli(
            [
                "tailor",
                "fixture-user",
                "--job",
                json.dumps(job),
                "--outreach",
                "--output",
                str(out),
                "--skip-preflight",
            ]
        )
    text = capsys.readouterr().out
    assert code == 0, text
    assert "Nothing was sent" in text
    assert "submitted=false" in text
    package = json.loads((out / "synthesis.json").read_text(encoding="utf-8"))
    drafts = package["outreach_variants"]
    assert len(drafts) == 3
    assert {item["tone"] for item in drafts} == {"direct_technical", "resilience", "proof_of_work"}
    assert all(item["submitted"] is False for item in drafts)
    assert all(item["channel"] == "draft" for item in drafts)
    assert all("Draft only — not sent." in item["body"] for item in drafts)
    assert package["submitted"] is False
    written = (out / "outreach_variants.md").read_text(encoding="utf-8")
    assert "Nothing was sent" in written
    assert "submitted: false" in written
    assert "SMTP" not in written


def _score(jb: GomJobbar, job: dict) -> dict:
    with patch.object(dspy, "Predict", side_effect=RuntimeError("offline")):
        return jb.assess_job_fit("fixture-user", job)


class _FixedScore:
    """DSPy stand-in that returns a fit score one tier-S point below a pass."""

    def __init__(self, signature: type):
        self._name = getattr(signature, "__name__", "")

    def __call__(self, **_kwargs):
        if self._name == "AssessJobFit":
            pred = fake_assess_pred()
            pred.overall_score = 49
            return pred
        return fake_assess_pred()


class _Response:
    def __init__(self, body: str, *, url: str) -> None:
        self.text = body
        self.url = url
        self.status_code = 200

    def raise_for_status(self) -> None:
        return None
