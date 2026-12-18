"""Phase H fill packs (Decision 0020). Offline."""

from __future__ import annotations

from pathlib import Path

from gomjobbar import ExperienceJournalDB, GomJobbar
from gomjobbar import packs as packs_mod
from gomjobbar.packs import (
    HITL_GATE_COPY,
    HITL_NEVER_SUBMIT,
    MAP_NEAR_PENDING,
    SOURCE_EMPTY,
    SOURCE_STICKY,
    STATUS_DRAFT,
    STATUS_WRITTEN,
    pack_review_state,
    suggest_platform,
)
from gomjobbar.ui.loop import (
    CLI_BY_PLACE,
    CONSUMABLE_NAMES,
    NAV_PLACES,
    PACK_CONSUMABLE_NAMES,
    refuse_sacred_write,
    write_consumables,
)


_REPO_ROOT = Path(__file__).resolve().parents[1]

def _jb(tmp_path: Path | None = None) -> GomJobbar:
    if tmp_path is None:
        return GomJobbar(db=ExperienceJournalDB(":memory:"))
    return GomJobbar(db=ExperienceJournalDB(str(tmp_path / "journal.db")))


def _seed_contact(jb: GomJobbar, user: str = "u") -> None:
    jb.update_journal(
        user,
        {
            "name": "Alex Example",
            "email": "alex@example.com",
            "skills": [{"name": "Python"}],
            "experiences": [
                {
                    "title": "SRE",
                    "company": "Acme",
                    "description": "On-call for platform.",
                    "achievements": ["Led P1 incident bridge."],
                }
            ],
        },
    )


def _job_gh() -> dict:
    return {
        "id": "job-gh",
        "title": "Staff SRE",
        "company": "Acme",
        "url": "https://boards.greenhouse.io/acme/jobs/42",
        "description": "Kubernetes. Work authorization required.",
    }


def test_suggest_platform_from_greenhouse_url() -> None:
    plat, hint = suggest_platform(_job_gh())
    assert plat == "greenhouse"
    assert "URL" in hint or "url" in hint.lower()


def test_assemble_filed_sticky_fills_slot() -> None:
    jb = _jb()
    _seed_contact(jb)
    created = jb.asks_create(
        "u",
        answer_text="US citizen, no sponsorship needed.",
        category="work-auth",
        prompt_text="Work authorization / visa?",
    )
    assert created["ok"]
    res = jb.packs_assemble("u", _job_gh(), platform="greenhouse")
    assert res["ok"] is True
    pack = res["pack"]
    assert pack["status"] == STATUS_DRAFT
    assert pack["platform"] == "greenhouse"
    visa = next(s for s in pack["slots"] if s["slot_key"] == "work_auth.visa_status")
    assert visa["source"] == SOURCE_STICKY
    assert "US citizen" in visa["value_text"]
    assert any(str(r).startswith("sticky:") for r in visa["source_refs"])
    name = next(s for s in pack["slots"] if s["slot_key"] == "core_contact.full_name")
    assert name["value_text"] == "Alex Example"
    assert name["source"] == "fact"


def test_assemble_near_only_does_not_auto_fill() -> None:
    jb = _jb()
    _seed_contact(jb)
    jb.asks_create(
        "u",
        answer_text="Yes — authorized to work remotely in the US.",
        category="work-auth",
        prompt_text="Are you authorized to work remotely in the US?",
    )
    res = jb.packs_assemble(
        "u",
        _job_gh(),
        platform="generic",
        module_ids=["work_auth"],
    )
    assert res["ok"]
    visa = res["pack"]["slots"][0]
    assert visa["slot_key"] == "work_auth.visa_status"
    assert visa["value_text"] == ""
    assert visa["source"] == SOURCE_EMPTY
    assert visa["map_status"] == MAP_NEAR_PENDING
    assert visa["map_candidates"]
    sid = str(visa["map_candidates"][0]["id"])
    picked = jb.packs_pick("u", res["pack"]["id"], visa["slot_key"], sid)
    assert picked["ok"] is True
    assert "authorized to work remotely" in picked["slot"]["value_text"]
    assert picked["slot"]["source"] == SOURCE_STICKY
    assert picked["slot"]["map_status"] == "reuse"


def test_assemble_no_stickies_miss_honesty() -> None:
    jb = _jb()
    jb.update_journal("u", {"skills": []})
    res = jb.packs_assemble("u", {"id": "j-empty", "title": "SRE"}, platform="generic", module_ids=["work_auth"])
    assert res["ok"]
    visa = res["pack"]["slots"][0]
    assert visa["value_text"] == ""
    assert visa["required"] is True
    assert visa["map_status"] == "miss"
    review = pack_review_state(res["pack"])
    assert review["open_required"] >= 1
    assert review["can_write_clean"] is False


def test_ats_generic_form_pulls_identified_asks() -> None:
    jb = _jb()
    _seed_contact(jb)
    job = {"id": "job-asks", "title": "SRE", "description": "why this company matters for our mission"}
    ident = jb.asks_identify("u", job, score={"missing_skills": ["public cloud cert"]})
    assert ident["ok"]
    assert ident["asks"]
    res = jb.packs_assemble("u", job, platform="generic", module_ids=["ats_generic_form"])
    assert res["ok"]
    keys = [s["slot_key"] for s in res["pack"]["slots"]]
    assert keys
    assert all(k.startswith("ats_generic_form.") for k in keys)
    prompts = [s["prompt_text"] for s in res["pack"]["slots"]]
    assert any("cloud cert" in p or "Why this company" in p for p in prompts)


def test_module_add_generic_form_after_defaults() -> None:
    jb = _jb()
    _seed_contact(jb)
    job = {"id": "job-mod", "title": "SRE", "description": "why this company"}
    jb.asks_identify("u", job, score={"missing_skills": ["Go"]})
    first = jb.packs_assemble("u", job, platform="greenhouse")
    assert first["ok"]
    assert "ats_generic_form" not in first["pack"]["module_ids"]
    mods = list(first["pack"]["module_ids"]) + ["ats_generic_form"]
    added = jb.packs_set_modules("u", first["pack"]["id"], mods, job=job)
    assert added["ok"]
    assert "ats_generic_form" in added["pack"]["module_ids"]
    assert any(s["slot_key"].startswith("ats_generic_form.") for s in added["pack"]["slots"])


def test_write_emits_pack_and_existing_three(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    _seed_contact(jb)
    jb.asks_create(
        "u",
        answer_text="Authorized. US citizen.",
        category="work-auth",
        prompt_text="Work authorization / visa?",
    )
    assembled = jb.packs_assemble("u", _job_gh(), platform="greenhouse")
    dest = tmp_path / "artifacts" / "job"
    written = jb.packs_write(
        "u",
        dest,
        pack_id=assembled["pack"]["id"],
        job=_job_gh(),
        package={
            "targeted_resume_md": "# resume",
            "career_ops_report_seed": "# seed",
            "tracker_addition": {"role": "SRE", "company": "Acme"},
        },
        career_ops_path=tmp_path / "career-ops",
    )
    assert written["ok"] is True
    paths = written["written"]
    assert (dest / "fill_pack.json").is_file()
    assert (dest / "fill_pack.md").is_file()
    assert (dest / "tracker_addition.tsv").is_file()
    assert (dest / "tailored_resume.md").is_file()
    assert (dest / "report_seed.md").is_file()
    assert "fill_pack.json" in paths
    assert "tracker_addition.tsv" in paths
    assert "tailored_resume.md" in paths
    pack_json = (dest / "fill_pack.json").read_text(encoding="utf-8")
    assert "never_submit" in pack_json
    assert "Authorized" in pack_json
    assert written["pack"]["status"] == STATUS_WRITTEN
    listed = jb.packs_list("u", job_id="job-gh")
    assert listed["packs"][0]["status"] == STATUS_WRITTEN


def test_write_open_required_needs_continue_warn(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    jb.update_journal("u", {"skills": []})
    assembled = jb.packs_assemble(
        "u",
        {"id": "j-open", "title": "SRE"},
        platform="generic",
        module_ids=["work_auth"],
    )
    dest = tmp_path / "out"
    blocked = jb.packs_write("u", dest, pack_id=assembled["pack"]["id"], job={"id": "j-open", "title": "SRE"})
    assert blocked["ok"] is False
    assert "required" in (blocked.get("error") or "").lower()
    assert not (dest / "fill_pack.json").exists()
    warned = jb.packs_write(
        "u",
        dest,
        pack_id=assembled["pack"]["id"],
        job={"id": "j-open", "title": "SRE"},
        continue_warn=True,
        career_ops_path=tmp_path / "career-ops",
    )
    assert warned["ok"] is True
    assert (dest / "fill_pack.json").is_file()
    assert (dest / "tracker_addition.tsv").is_file()
    assert warned["pack"].get("continue_warn") is True


def test_write_consumables_without_pack_still_writes_three(tmp_path: Path) -> None:
    dest = tmp_path / "handoff"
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
    assert "tailored_resume.md" in written
    assert "report_seed.md" in written
    assert "fill_pack.json" not in written
    assert CONSUMABLE_NAMES[0] == "tracker_addition.tsv"
    assert "fill_pack.json" in PACK_CONSUMABLE_NAMES


def test_sacred_pack_write_refused(tmp_path: Path) -> None:
    cop = tmp_path / "career-ops"
    cop.mkdir()
    cv = cop / "cv.md"
    cv.write_text("# sacred cv\n", encoding="utf-8")
    jb = _jb(tmp_path)
    _seed_contact(jb)
    jb.asks_create("u", answer_text="yes", category="visa", prompt_text="Work authorization / visa?")
    assembled = jb.packs_assemble("u", _job_gh(), platform="greenhouse")
    err = refuse_sacred_write(cop / "reports", cop)
    assert err is not None
    res = jb.packs_write(
        "u",
        cop / "reports",
        pack_id=assembled["pack"]["id"],
        job=_job_gh(),
        continue_warn=True,
        career_ops_path=cop,
    )
    assert res["ok"] is False
    assert "Permission" in (res.get("error") or "") or "Refusing" in (res.get("error") or "") or "career-ops" in (
        res.get("error") or ""
    ).lower()
    assert cv.read_text(encoding="utf-8") == "# sacred cv\n"


def test_no_submit_control_and_no_packs_nav() -> None:
    src = (_REPO_ROOT / "gomjobbar/ui/simple.py").read_text(encoding="utf-8")
    panel = (_REPO_ROOT / "gomjobbar/ui/packs_panel.py").read_text(encoding="utf-8")
    packs = (_REPO_ROOT / "gomjobbar/packs.py").read_text(encoding="utf-8")
    assert "packs" not in NAV_PLACES
    assert NAV_PLACES == ("today", "setup", "journal", "catch", "jobs", "fit", "tailor", "handoff")
    assert 'title="Packs"' not in src
    assert 'st.button("Submit' not in src
    assert 'st.button("Submit' not in panel
    assert "Apply-to-employer" in panel
    assert "never auto-submit" in src
    assert "auto_submit" not in src
    assert "auto_submit" not in packs
    assert "never_submit" in packs
    assert HITL_NEVER_SUBMIT
    assert "submit control" in HITL_GATE_COPY.lower() or "no submit" in HITL_GATE_COPY.lower()
    assert "packs assemble" in CLI_BY_PLACE["handoff"]
    assert "packs list" in CLI_BY_PLACE["handoff"]
    assert "packs show" in CLI_BY_PLACE["handoff"]
    assert "packs write" in CLI_BY_PLACE["handoff"]
    auto = (_REPO_ROOT / "gomjobbar/ui/autorun.py").read_text(encoding="utf-8")
    assert "packs_assemble" in auto
    assert "write_home_artifacts" in src
    assert "Check mail" in src
    assert "Use this lead" not in src


def test_schema_grows_without_atlas_release() -> None:
    jb = _jb()
    _seed_contact(jb)
    added = jb.packs_add_module(
        "u",
        module_id="ats_custom_board",
        name="Custom board extras",
        slot_defs=[
            {
                "slot_key": "ats_custom_board.foo",
                "prompt_text": "Custom foo field",
                "required": False,
            }
        ],
    )
    assert added["ok"]
    assert "ats_custom_board" in added["catalog_ids"]
    job = {"id": "j-grow", "title": "SRE"}
    res = jb.packs_assemble("u", job, platform="generic", module_ids=["core_contact", "ats_custom_board"])
    assert res["ok"]
    keys = [s["slot_key"] for s in res["pack"]["slots"]]
    assert "ats_custom_board.foo" in keys
    listed = jb.packs_list("u")
    custom_ids = [m["id"] for m in listed["modules"]]
    assert "ats_custom_board" in custom_ids
    assert "core_contact" in custom_ids


def test_capture_land_still_works_with_packs(tmp_path: Path) -> None:
    jb = _jb(tmp_path)
    _seed_contact(jb)
    note = tmp_path / "note.txt"
    note.write_text("Alex Example notes about SRE on-call.", encoding="utf-8")
    landed = jb.capture_land("u", source_path=note, filename="note.txt")
    assert landed["ok"] is True
    jb.asks_create(
        "u",
        answer_text="Alex Example notes about SRE on-call.",
        category="contact",
        prompt_text="Full name",
    )
    res = jb.packs_assemble("u", {"id": "j-cap", "title": "SRE"}, module_ids=["core_contact"])
    assert res["ok"]
    name = next(s for s in res["pack"]["slots"] if s["slot_key"] == "core_contact.full_name")
    assert name["value_text"]
    listed = jb.capture_list("u")
    assert listed["counts"]["total"] >= 1


def test_durable_pack_round_trip(tmp_path: Path) -> None:
    jb1 = _jb(tmp_path)
    _seed_contact(jb1)
    jb1.asks_create("u", answer_text="yes visa", category="visa", prompt_text="Work authorization / visa?")
    jb1.packs_assemble("u", _job_gh(), platform="greenhouse")
    jb2 = GomJobbar(db=ExperienceJournalDB(str(tmp_path / "journal.db")))
    shown = jb2.packs_show("u", job_id="job-gh")
    assert shown["ok"]
    assert shown["pack"]["platform"] == "greenhouse"
    assert shown["pack"]["slots"]


def test_platform_change_confirms_reset() -> None:
    jb = _jb()
    _seed_contact(jb)
    jb.asks_create("u", answer_text="yes", category="visa", prompt_text="Work authorization / visa?")
    first = jb.packs_assemble("u", _job_gh(), platform="greenhouse")
    assert "ats_greenhouse_basics" in first["pack"]["module_ids"]
    blocked = jb.packs_set_platform("u", first["pack"]["id"], "lever", job=_job_gh())
    assert blocked["ok"] is False
    assert blocked.get("needs_confirm") is True
    confirmed = jb.packs_set_platform("u", first["pack"]["id"], "lever", confirm=True, job=_job_gh())
    assert confirmed["ok"] is True
    assert confirmed["pack"]["platform"] == "lever"
    assert "ats_greenhouse_basics" not in confirmed["pack"]["module_ids"]


def test_tailor_narrative_slot() -> None:
    jb = _jb()
    _seed_contact(jb)
    package = {"tailored_summary": "SRE who owns on-call and Ceph.", "targeted_resume_md": "# resume"}
    res = jb.packs_assemble(
        "u",
        {"id": "j-nar", "title": "SRE"},
        module_ids=["experience_narrative"],
        package=package,
    )
    assert res["ok"]
    summary = next(s for s in res["pack"]["slots"] if "summary" in s["slot_key"])
    assert summary["source"] == "tailor"
    assert "Ceph" in summary["value_text"]


def test_starter_covers_h0_without_separate_atlas() -> None:
    ids = {m["id"] for m in packs_mod.STARTER_MODULES}
    assert "core_contact" in ids
    assert "work_auth" in ids
    assert "ats_generic_form" in ids
    assert "ats_greenhouse_basics" in ids
