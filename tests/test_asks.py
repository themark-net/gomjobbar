"""Phase C asks/store — durable journal stickies (Decision 0015). Offline."""

from __future__ import annotations

from pathlib import Path

import pytest

from gomjobbar import ExperienceJournalDB, GomJobbar, JournalData
from gomjobbar import asks as asks_mod
from gomjobbar.asks import (
    CTA_APPROVE,
    CTA_CONTINUE_WARN,
    CTA_CREATE,
    CTA_PICK,
    EMPTY_NO_JOB_COPY,
    FAIL_NEAR_FILL_COPY,
    NEAR_PENDING_COPY,
    fit_approve_primary,
    fit_gate,
    fingerprint,
    has_near_candidates,
    is_near_candidate,
    map_ask,
    miss_primary_cta,
    sticky_id_from_refs,
)
from gomjobbar.ui.loop import NAV_PLACES, refuse_sacred_write, write_consumables


_REPO_ROOT = Path(__file__).resolve().parents[1]

def _jb(tmp_path: Path | None = None) -> GomJobbar:
    if tmp_path is None:
        return GomJobbar(db=ExperienceJournalDB(":memory:"))
    return GomJobbar(db=ExperienceJournalDB(str(tmp_path / "journal.db")))


def _seed(jb: GomJobbar, user: str = "u") -> None:
    jb.update_journal(
        user,
        {
            "name": "Alex",
            "skills": [{"name": "Python"}, {"name": "Kubernetes"}],
            "experiences": [
                {
                    "title": "SRE",
                    "company": "Acme",
                    "description": "On-call for platform.",
                    "achievements": ["Led P1 incident bridge for 14h; RCA owned."],
                }
            ],
        },
    )


def test_identify_from_score_gaps() -> None:
    jb = _jb()
    _seed(jb)
    job = {"id": "job-1", "title": "Staff SRE", "description": "Kubernetes, Python, on-call."}
    score = {"missing_skills": ["public cloud cert"], "job_id": "job-1"}
    res = jb.asks_identify("u", job, score=score)
    assert res["ok"] is True
    prompts = [a["prompt_text"] for a in res["asks"]]
    assert any("public cloud cert" in p for p in prompts)


def test_reuse_map_exact_fingerprint() -> None:
    jb = _jb()
    _seed(jb)
    created = jb.asks_create(
        "u",
        answer_text="AWS SAP-C02, expires 2027.",
        category="cloud-cert",
        prompt_text="Can you cite public cloud cert?",
    )
    assert created["ok"] is True
    assert created["created_category"] is True
    job = {"id": "job-2", "title": "SRE", "description": "Need public cloud cert."}
    ident = jb.asks_identify("u", job, score={"missing_skills": ["public cloud cert"]})
    assert ident["ok"]
    cloud = next(a for a in ident["asks"] if "cloud cert" in a["prompt_text"])
    assert cloud["map_status"] == "reuse"
    filled = jb.asks_fill("u", cloud["id"])
    assert filled["ok"] is True
    assert "AWS SAP-C02" in filled["ask"]["draft_text"]


def test_reuse_conflict_needs_judgment() -> None:
    jb = _jb()
    _seed(jb)
    jb.asks_create("u", answer_text="Story A — scaled to 50 clusters.", category="scale", prompt_text="scale story")
    jb.asks_create("u", answer_text="Story B — scaled the edge fleet.", category="scale", prompt_text="scale story")
    journal = jb.get_journal("u") or {}
    ask = {
        "id": "ask_x",
        "prompt_text": "scale story",
        "prompt_fingerprint": fingerprint("scale story"),
        "status": "open",
        "draft_text": "",
        "mapped_fact_refs": [],
    }
    _a, stickies, _c = asks_mod.load_lists(journal)
    mapped = map_ask(ask, stickies, journal)
    assert mapped["map_status"] == "conflict"
    gate = fit_gate([mapped], identified=True)
    assert gate.can_approve_clean is False
    assert gate.needs_judgment >= 1


def test_create_once_grows_schema_and_files() -> None:
    jb = _jb()
    _seed(jb)
    job = {"id": "job-3", "title": "SRE", "description": "why this company matters for our mission"}
    ident = jb.asks_identify("u", job, score={})
    why = next((a for a in ident["asks"] if "Why this company" in a["prompt_text"]), None)
    assert why is not None
    assert why["map_status"] == "miss"
    created = jb.asks_create(
        "u",
        answer_text="Your reliability bar matches my SRE work.",
        category="why-us",
        ask_id=why["id"],
        tags=["mission"],
    )
    assert created["ok"]
    assert created["ask"]["status"] == "filed"
    listed = jb.asks_list("u")
    names = [c["name"] for c in listed["sticky_categories"]]
    assert "why-us" in names
    assert listed["counts"]["stickies"] >= 1


def test_durable_file_survives_reload(tmp_path: Path) -> None:
    jb1 = _jb(tmp_path)
    _seed(jb1)
    jb1.asks_create(
        "u",
        answer_text="Led on-call rotations for 3 years.",
        category="on-call",
        prompt_text="Incident leadership example",
    )
    jb2 = GomJobbar(db=ExperienceJournalDB(str(tmp_path / "journal.db")))
    listed = jb2.asks_list("u")
    assert listed["ok"]
    assert listed["counts"]["stickies"] == 1
    assert "Led on-call" in listed["sticky_answers"][0]["answer_text"]
    assert listed["sticky_answers"][0]["id"]


def test_file_is_not_only_qa_answers(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    _seed(jb)
    created = jb.asks_create(
        "u",
        answer_text="I want this role because of the platform scope.",
        category="why-us",
        prompt_text="Why this company?",
    )
    journal = jb.get_journal("u") or {}
    assert journal.get("sticky_answers")
    assert "qa_answers" not in journal
    assert created["sticky"]["id"] == journal["sticky_answers"][0]["id"]


def test_file_without_sticky_fails_closed() -> None:
    jb = _jb()
    _seed(jb)
    job = {"id": "job-4", "title": "SRE", "description": "x"}
    ident = jb.asks_identify("u", job, score={"missing_skills": ["Go"]})
    ask = ident["asks"][0]
    # draft from fact/miss but no sticky yet
    res = jb.asks_file("u", ask["id"], answer_text="I have some Go.")
    assert res["ok"] is False
    assert "Create once" in (res.get("next") or "") or "category" in (res.get("next") or "").lower()
    listed = jb.asks_list("u")
    assert listed["counts"]["stickies"] == 0


def test_fit_gate_open_asks_block_clean_approve() -> None:
    open_ask = {"status": "open", "map_status": "miss"}
    g = fit_gate([open_ask], identified=True)
    assert g.can_approve_clean is False
    assert g.open_asks == 1
    faced = [{"status": "drafted"}, {"status": "dismissed"}, {"status": "filed"}]
    g2 = fit_gate(faced, identified=True)
    assert g2.can_approve_clean is True
    g3 = fit_gate([], identified=False)
    assert g3.can_approve_clean is False
    assert "not identified" in g3.warn_reason.lower()


def test_fill_from_store_cli_shape() -> None:
    jb = _jb()
    _seed(jb)
    jb.asks_create("u", answer_text="Yes — CKA.", category="certs", prompt_text="Can you cite Kubernetes?")
    ident = jb.asks_identify(
        "u",
        {"id": "j", "title": "SRE", "description": "k8s"},
        score={"missing_skills": ["Kubernetes"]},
    )
    ask = next(a for a in ident["asks"] if a["map_status"] == "reuse")
    filled = jb.asks_fill("u", ask["id"])
    assert filled["ok"]
    filed = jb.asks_file("u", ask["id"])
    assert filed["ok"]
    assert filed["ask"]["status"] == "filed"


def test_no_sacred_mutation_on_file(tmp_path: Path) -> None:
    cop = tmp_path / "career-ops"
    cop.mkdir()
    cv = cop / "cv.md"
    cv.write_text("# sacred cv\n", encoding="utf-8")
    jb = _jb(tmp_path)
    _seed(jb)
    jb.asks_create("u", answer_text="sticky", category="visa", prompt_text="Work authorization / visa?")
    assert cv.read_text(encoding="utf-8") == "# sacred cv\n"
    err = refuse_sacred_write(cop / "cv.md", cop)
    assert err is not None
    with pytest.raises(PermissionError):
        write_consumables(
            {"targeted_resume_md": "x", "career_ops_report_seed": "y", "tracker_addition": {}},
            cop / "reports",
            career_ops_path=cop,
        )
    assert cv.read_text(encoding="utf-8") == "# sacred cv\n"


def test_handoff_still_local_consumables_not_submit(tmp_path: Path) -> None:
    dest = tmp_path / "artifacts" / "job"
    written = write_consumables(
        {
            "targeted_resume_md": "# r",
            "career_ops_report_seed": "# s",
            "tracker_addition": {"role": "SRE", "company": "Acme"},
        },
        dest,
        career_ops_path=tmp_path / "career-ops",
    )
    assert "tracker_addition.tsv" in written
    src = (_REPO_ROOT / "gomjobbar/ui/app.py").read_text(encoding="utf-8")
    assert 'st.button("Submit' not in src
    assert "never auto-submit" in src.lower()
    assert "There is no submit control here" in src


def test_no_new_sidebar_nav_place() -> None:
    assert "asks" not in NAV_PLACES
    assert NAV_PLACES == ("today", "setup", "journal", "catch", "jobs", "fit", "tailor", "handoff")
    src = (_REPO_ROOT / "gomjobbar/ui/app.py").read_text(encoding="utf-8")
    assert 'title="Asks"' not in src
    assert "render_fit_asks" in src
    assert "render_tailor_asks" in src


def test_journaldata_ignores_store_keys() -> None:
    data = {
        "skills": ["Python"],
        "experiences": [],
        "sticky_answers": [{"id": "sty_1", "prompt_fingerprint": "x", "answer_text": "y"}],
    }
    jd = JournalData.from_dict("u", data)
    assert jd.skills[0].name == "Python"


def test_dismiss_unlocks_fit_gate() -> None:
    jb = _jb()
    _seed(jb)
    ident = jb.asks_identify(
        "u",
        {"id": "j5", "title": "SRE", "description": "d"},
        score={"missing_skills": ["Go"]},
    )
    ask_id = ident["asks"][0]["id"]
    assert fit_gate(ident["asks"], identified=True).can_approve_clean is False
    jb.asks_dismiss("u", ask_id)
    listed = jb.asks_list("u", job_id="j5")
    assert fit_gate(listed["asks"], identified=True).can_approve_clean is True


def test_fact_draft_from_skill() -> None:
    jb = _jb()
    _seed(jb)
    ident = jb.asks_identify(
        "u",
        {"id": "j6", "title": "SRE", "description": "python"},
        score={"missing_skills": ["Python"]},
    )
    ask = next(a for a in ident["asks"] if "Python" in a["prompt_text"])
    assert ask["map_status"] == "fact"
    assert "Skill" in ask.get("map_note", "")


def test_miss_primary_cta_one_primary() -> None:
    assert miss_primary_cta(0) == CTA_CREATE
    assert miss_primary_cta(1) == CTA_PICK
    assert miss_primary_cta(4) == CTA_PICK
    clean = fit_gate([{"status": "filed"}], identified=True)
    assert fit_approve_primary(clean) == CTA_APPROVE
    open_miss = fit_gate([{"status": "open", "map_status": "miss"}], identified=True)
    assert fit_approve_primary(open_miss) == CTA_CONTINUE_WARN


def test_pick_binds_sticky_id_not_fuzzy() -> None:
    jb = _jb()
    _seed(jb)
    created = jb.asks_create(
        "u",
        answer_text="Production Go at Acme — services and on-call.",
        category="languages",
        prompt_text="Go experience (unrelated wording)",
    )
    assert created["ok"]
    sty_id = created["sticky"]["id"]
    ident = jb.asks_identify(
        "u",
        {"id": "job-pick", "title": "SRE", "description": "need rust experts"},
        score={"missing_skills": ["ObscureCertXYZ"]},
    )
    miss = next(a for a in ident["asks"] if a["map_status"] == "miss")
    filled = jb.asks_fill("u", miss["id"], sticky_id=sty_id)
    assert filled["ok"] is True
    ask = filled["ask"]
    assert ask["status"] == "drafted"
    assert ask["map_status"] == "reuse"
    assert ask["mapped_fact_refs"] == [f"sticky:{sty_id}"]
    assert "Production Go" in ask["draft_text"]
    assert sticky_id_from_refs(ask["mapped_fact_refs"]) == sty_id


def test_create_once_files_and_links_by_sticky_id() -> None:
    jb = _jb()
    _seed(jb)
    ident = jb.asks_identify(
        "u",
        {"id": "job-co", "title": "SRE", "description": "x"},
        score={"missing_skills": ["Terraform"]},
    )
    miss = next(a for a in ident["asks"] if "Terraform" in a["prompt_text"])
    created = jb.asks_create(
        "u",
        answer_text="Wrote Terraform for the platform VPC.",
        category="iac",
        ask_id=miss["id"],
        tags=["terraform"],
    )
    assert created["ok"]
    assert created["ask"]["status"] == "filed"
    assert created["ask"]["map_status"] == "reuse"
    sid = created["sticky"]["id"]
    assert created["ask"]["mapped_fact_refs"] == [f"sticky:{sid}"]
    listed = jb.asks_list("u")
    assert any(c["name"] == "iac" for c in listed["sticky_categories"])


def test_reidentify_preserves_filed_sticky_id() -> None:
    jb = _jb()
    _seed(jb)
    ident = jb.asks_identify(
        "u",
        {"id": "job-re", "title": "SRE", "description": "x"},
        score={"missing_skills": ["public cloud cert"]},
    )
    miss = next(a for a in ident["asks"] if "cloud cert" in a["prompt_text"])
    created = jb.asks_create(
        "u",
        answer_text="AWS SAP-C02, expires 2027.",
        category="cloud-cert",
        ask_id=miss["id"],
    )
    assert created["ok"]
    sid = created["sticky"]["id"]
    refs_before = list(created["ask"]["mapped_fact_refs"])
    again = jb.asks_identify(
        "u",
        {"id": "job-re", "title": "SRE", "description": "x"},
        score={"missing_skills": ["public cloud cert"]},
    )
    row = next(a for a in again["asks"] if a["id"] == miss["id"])
    assert row["status"] == "filed"
    assert row["map_status"] == "reuse"
    assert row["mapped_fact_refs"] == refs_before == [f"sticky:{sid}"]
    assert "MISS" not in str(row.get("map_note") or "")


def test_reidentify_preserves_drafted_sticky_id() -> None:
    jb = _jb()
    _seed(jb)
    created = jb.asks_create(
        "u",
        answer_text="Led P1 bridge for 14h.",
        category="incidents",
        prompt_text="Incident leadership (sticky wording)",
    )
    sty_id = created["sticky"]["id"]
    ident = jb.asks_identify(
        "u",
        {"id": "job-dr", "title": "SRE", "description": "need rust"},
        score={"missing_skills": ["ObscureCertXYZ"]},
    )
    miss = next(a for a in ident["asks"] if a["map_status"] == "miss")
    filled = jb.asks_fill("u", miss["id"], sticky_id=sty_id)
    assert filled["ask"]["status"] == "drafted"
    again = jb.asks_identify(
        "u",
        {"id": "job-dr", "title": "SRE", "description": "need rust"},
        score={"missing_skills": ["ObscureCertXYZ"]},
    )
    row = next(a for a in again["asks"] if a["id"] == miss["id"])
    assert row["status"] == "drafted"
    assert row["map_status"] == "reuse"
    assert row["mapped_fact_refs"] == [f"sticky:{sty_id}"]
    assert "MISS" not in str(row.get("map_note") or "")


def test_open_ask_without_sticky_maps_miss() -> None:
    jb = _jb()
    _seed(jb)
    ident = jb.asks_identify(
        "u",
        {"id": "job-open", "title": "SRE", "description": "x"},
        score={"missing_skills": ["Zig"]},
    )
    row = next(a for a in ident["asks"] if "Zig" in a["prompt_text"])
    assert row["status"] == "open"
    assert row["map_status"] == "miss"
    assert row["mapped_fact_refs"] == []


def test_asks_panel_miss_and_empty_copy() -> None:
    panel = (_REPO_ROOT / "gomjobbar/ui/asks_panel.py").read_text(encoding="utf-8")
    assert 'st.button("Pick sticky", type="primary"' in panel
    assert 'st.button("Create once…", type="primary"' in panel
    assert "Go to Jobs" in panel
    assert "Go to Capture" in panel
    assert EMPTY_NO_JOB_COPY
    assert "Bind by sticky id" in panel
    assert "Linking sticky" in panel or "LOADING_LINK" in panel
    app = (_REPO_ROOT / "gomjobbar/ui/app.py").read_text(encoding="utf-8")
    assert "Continue with open asks" in app
    assert "Stay on Fit" in app
    assert 'st.button("Submit' not in panel
    assert "never auto-submit" in app.lower() or "Never auto-submit" in app
    assert "Pick selected" in panel
    assert "NEAR_PENDING_COPY" in panel
    assert "map_candidates" in panel
    assert "has_near_candidates" in panel


def test_single_near_does_not_auto_reuse() -> None:
    """Divergent fingerprint + one near sticky → miss, candidates, empty draft (design 27)."""
    jb = _jb()
    _seed(jb)
    created = jb.asks_create(
        "u",
        answer_text="Production Go services and on-call.",
        category="languages",
        prompt_text="Can you cite production Go services?",
    )
    sty_id = created["sticky"]["id"]
    journal = jb.get_journal("u") or {}
    _a, stickies, _c = asks_mod.load_lists(journal)
    ask = {
        "id": "ask_near",
        "prompt_text": "Can you cite Go?",
        "prompt_fingerprint": fingerprint("Can you cite Go?"),
        "status": "open",
        "draft_text": "",
        "mapped_fact_refs": [],
    }
    mapped = map_ask(ask, stickies, journal)
    assert mapped["map_status"] == "miss"
    assert has_near_candidates(mapped)
    ids = [c["id"] for c in mapped["map_candidates"]]
    assert sty_id in ids
    assert not (mapped.get("draft_text") or "").strip()
    assert mapped.get("mapped_fact_refs") == []
    assert mapped.get("map_note") == NEAR_PENDING_COPY


def test_work_auth_paraphrase_cliff_issue_7() -> None:
    """Rev b / issue #7: Work authorization / visa? vs paraphrase sticky — near, not silent fill."""
    paraphrase = "Are you authorized to work remotely in the United States?"
    assert is_near_candidate("Work authorization / visa?", paraphrase)
    jb = _jb()
    _seed(jb)
    created = jb.asks_create(
        "u",
        answer_text="Yes — authorized to work remotely in the United States.",
        category="visa",
        prompt_text=paraphrase,
    )
    assert created["ok"]
    sty_id = created["sticky"]["id"]
    ident = jb.asks_identify(
        "u",
        {
            "id": "job-visa",
            "title": "Staff Platform",
            "description": "On-call Kubernetes. Work authorization required.",
        },
        score={},
    )
    assert ident["ok"]
    row = next(a for a in ident["asks"] if a["prompt_text"] == "Work authorization / visa?")
    assert row["map_status"] == "miss"
    assert has_near_candidates(row)
    ids = [c["id"] for c in row["map_candidates"]]
    assert sty_id in ids
    assert not (row.get("draft_text") or "").strip()
    assert row.get("mapped_fact_refs") == []
    silent = jb.asks_fill("u", row["id"])
    assert silent["ok"] is False
    assert FAIL_NEAR_FILL_COPY in str(silent.get("error") or "")
    assert not (silent.get("ask") or {}).get("draft_text")
    picked = jb.asks_fill("u", row["id"], sticky_id=sty_id)
    assert picked["ok"] is True
    ask = picked["ask"]
    assert ask["status"] == "drafted"
    assert ask["map_status"] == "reuse"
    assert ask["mapped_fact_refs"] == [f"sticky:{sty_id}"]
    assert "authorized to work remotely" in ask["draft_text"]
    assert sticky_id_from_refs(ask["mapped_fact_refs"]) == sty_id


def test_exact_fingerprint_still_auto_reuses() -> None:
    jb = _jb()
    _seed(jb)
    jb.asks_create(
        "u",
        answer_text="CKA, expires 2028.",
        category="certs",
        prompt_text="Can you cite Kubernetes?",
    )
    ident = jb.asks_identify(
        "u",
        {"id": "j-k8s", "title": "SRE", "description": "k8s"},
        score={"missing_skills": ["Kubernetes"]},
    )
    row = next(a for a in ident["asks"] if a["map_status"] == "reuse")
    assert "Kubernetes" in row["prompt_text"]
    assert (row.get("draft_text") or "").startswith("CKA")
    filled = jb.asks_fill("u", row["id"])
    assert filled["ok"] is True
    assert "CKA" in filled["ask"]["draft_text"]


def test_fill_without_sticky_id_near_only_fails() -> None:
    jb = _jb()
    _seed(jb)
    jb.asks_create(
        "u",
        answer_text="Yes — authorized remotely.",
        category="visa",
        prompt_text="Are you authorized to work remotely in the United States?",
    )
    journal = jb.get_journal("u") or {}
    _a, stickies, _c = asks_mod.load_lists(journal)
    ask = {
        "id": "ask_fill_near",
        "job_id": "jx",
        "prompt_text": "Work authorization / visa?",
        "prompt_fingerprint": fingerprint("Work authorization / visa?"),
        "status": "open",
        "draft_text": "",
        "mapped_fact_refs": [],
        "map_status": "miss",
        "map_candidates": [],
    }
    journal.setdefault("asks", []).append(ask)
    jb.update_journal("u", journal)
    res = jb.asks_fill("u", "ask_fill_near")
    assert res["ok"] is False
    assert FAIL_NEAR_FILL_COPY in str(res.get("error") or "")
    listed = jb.asks_list("u")
    row = next(a for a in listed["asks"] if a["id"] == "ask_fill_near")
    assert row["map_status"] == "miss"
    assert not (row.get("draft_text") or "").strip()


def test_ui_near_strip_reads_library_map_candidates() -> None:
    """Fit+Tailor near strip must consume the same map_candidates the library emits (rev b GUI)."""
    panel = (_REPO_ROOT / "gomjobbar/ui/asks_panel.py").read_text(encoding="utf-8")
    assert "ask.get(\"map_candidates\")" in panel or "ask.get('map_candidates')" in panel
    assert "_near_row_ctas" in panel
    assert "Pick selected" in panel
    assert "NEAR_PENDING_COPY" in panel
    assert "sticky_id=" in panel
    chrome = (_REPO_ROOT / "gomjobbar/ui/chrome.py").read_text(encoding="utf-8")
    assert "Near stickies need --sticky-id" in chrome
