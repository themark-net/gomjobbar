"""Tailor draft uses roles and answers that match the posting."""

from gomjobbar.draft_sources import draft_context, matching_answers, matching_roles
from gomjobbar.intelligence import offline_resume_from_experiences

JOB = {
    "title": "Staff Platform Engineer",
    "description": "Build Kubernetes platforms with Python. Observability required.",
    "source_url": "https://example.com/jobs/1",
}

JOURNAL = {
    "name": "Alex Example",
    "skills": [{"name": "Python"}, {"name": "Baking"}],
    "experiences": [
        {
            "title": "Senior Platform Engineer",
            "company": "Acme Labs",
            "description": "Owned Kubernetes and CI/CD.",
            "achievements": ["Ran multi-cluster Kubernetes"],
            "skills": ["Python", "Kubernetes"],
        },
        {
            "title": "Barista",
            "company": "Corner Cafe",
            "description": "Pulled espresso for the morning rush.",
            "achievements": ["Learned latte art"],
        },
    ],
    "field_fills": [
        {"label": "Field of Study", "value": "Information Technology"},
        {"label": "Mobile", "value": "5de71570f274477ebecabcf64d65cd31"},
        {"label": "Consent", "value": "yes"},
    ],
    "applications": [
        {
            "url": "https://example.com/jobs/1",
            "host": "example.com",
            "pages": [
                {
                    "url": "https://example.com/jobs/1/apply",
                    "fields": [
                        {"label": "School or University", "value": "Western Governors University"},
                        {"label": "Select One", "value": "f849e708faa910de7f86ee0486b8002c"},
                    ],
                }
            ],
        }
    ],
}


def test_append_role_then_matches_the_posting() -> None:
    from gomjobbar.draft_sources import append_role

    journal: dict = {"experiences": []}
    missing = append_role(journal, title="  ")
    assert missing["ok"] is False
    added = append_role(journal, title="Staff Platform Engineer", company="Example Corp")
    assert added["created"] is True
    again = append_role(journal, title="Staff Platform Engineer", company="Example Corp")
    assert again["created"] is False
    assert len(journal["experiences"]) == 1
    roles = matching_roles(journal, JOB)
    assert [exp["title"] for exp in roles] == ["Staff Platform Engineer"]


def test_sentence_is_asked_only_when_every_match_is_empty() -> None:
    from gomjobbar.draft_sources import first_role_needing_sentence, set_role_sentence

    journal = {
        "experiences": [
            {"title": "Staff Platform Engineer", "company": "Example", "description": "", "achievements": []},
        ]
    }
    role = first_role_needing_sentence(journal, JOB)
    assert role is not None
    assert role["title"] == "Staff Platform Engineer"
    short = set_role_sentence(journal, title="Staff Platform Engineer", company="Example", sentence="short")
    assert short["ok"] is False
    saved = set_role_sentence(
        journal,
        title="Staff Platform Engineer",
        company="Example",
        sentence="Owned the Kubernetes platform and the on-call rotation.",
    )
    assert saved["ok"] is True
    assert first_role_needing_sentence(journal, JOB) is None
    journal["experiences"].append(
        {"title": "Platform Lead", "company": "Other", "description": "", "achievements": ["Ran Kubernetes"]}
    )
    assert first_role_needing_sentence(journal, JOB) is None


def test_draft_keeps_the_matching_role_and_drops_the_other() -> None:
    roles = matching_roles(JOURNAL, JOB)
    assert [exp["title"] for exp in roles] == ["Senior Platform Engineer"]
    md = offline_resume_from_experiences(JOURNAL, JOB)
    assert "Acme Labs" in md
    assert "Barista" not in md
    assert "Corner Cafe" not in md
    assert "Python" in md
    assert "Baking" not in md


def test_answers_skip_yes_and_opaque_ids() -> None:
    answers = {row["label"]: row["value"] for row in matching_answers(JOURNAL, JOB)}
    assert answers["School or University"] == "Western Governors University"
    assert "Mobile" not in answers
    assert "Select One" not in answers
    assert "Consent" not in answers
    assert "Field of Study" not in answers  # label is not in this posting
    text = draft_context(JOURNAL, JOB)["text"]
    assert "Acme Labs" in text
    assert "Barista" not in text
    assert "Western Governors University" in text
    assert "5de71570" not in text
