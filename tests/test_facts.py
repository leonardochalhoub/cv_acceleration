from datetime import date

import pytest
from conftest import FDE, SDE, edit

from cvkit.facts import check_facts, check_parity, experience_years, numbers
from cvkit.models import CvError, load_bundle


def problems(root, language="en", role=FDE):
    bundle = load_bundle(root, role)
    return check_facts(bundle, language) + check_parity(bundle, language)


@pytest.mark.parametrize("role", [FDE, SDE])
@pytest.mark.parametrize("language", ["en", "pt-br"])
def test_examples_are_traceable(root, role, language):
    assert problems(root, language, role) == []


def test_roles_select_different_content(root):
    def ids(role):
        cv = load_bundle(root, role).cvs["en"]
        return {i for e in cv.experiences for b in e.bullets for i in b.facts}

    assert ids(FDE) != ids(SDE)


@pytest.mark.parametrize(
    ("headline", "blocked"),
    [("Engenheiro de IA", True), ("Forward Deployed Engineer | Engenharia Agêntica com IA", False)],
)
def test_forward_deployed_engineer_is_never_translated(root, headline, blocked):
    edit(root / "cv" / FDE / "en.yaml", lambda d: d.update(headline="Forward Deployed Engineer"))
    edit(root / "cv" / FDE / "pt-br.yaml", lambda d: d.update(headline=headline))
    found = "headline: keep 'Forward Deployed Engineer' in English" in problems(root, "pt-br")
    assert found is blocked


def first_bullet(data):
    return data["experiences"][0]["bullets"][0]


@pytest.mark.parametrize(
    ("suffix", "expected"),
    [
        (" Saved 99% of costs.", "number 99"),
        (" Used Airflow.", "term 'Airflow'"),
        (" Applied Guardrails.", "term 'Guardrails'"),
        (" Used Airflow/Kafka.", "term 'Airflow'"),
    ],
)
def test_unsupported_claims_rejected(root, suffix, expected):
    edit(
        root / "cv" / FDE / "en.yaml",
        lambda d: first_bullet(d).update(text=first_bullet(d)["text"] + suffix),
    )
    assert any(expected in p for p in problems(root))


def test_fact_from_another_experience_rejected(root):
    edit(root / "cv" / FDE / "en.yaml", lambda d: first_bullet(d).update(facts=["ct-model"]))
    assert any("facts not in" in p for p in problems(root))


def test_unknown_skill_rejected(root):
    edit(root / "cv" / FDE / "en.yaml", lambda d: d["skills"].append("Kubernetes"))
    assert any("Kubernetes" in p for p in problems(root))


def test_summary_number_must_come_from_facts(root):
    edit(root / "cv" / FDE / "en.yaml", lambda d: d.update(summary="Engineer with 15 years."))
    assert "summary: unsupported number 15" in problems(root)


def test_translation_cannot_drop_or_change_facts(root):
    edit(root / "cv" / FDE / "pt-br.yaml", lambda d: d["experiences"][0]["bullets"].pop())
    assert any("fact references differ" in p for p in problems(root, "pt-br"))


def test_translation_cannot_change_numbers(root):
    path = root / "cv" / FDE / "pt-br.yaml"
    path.write_text(path.read_text().replace("para 8 minutos", "para 30 minutos"))
    assert "fde-triage: numbers differ from en.yaml" in problems(root, "pt-br")


def test_translation_requires_english(root):
    (root / "cv" / FDE / "en.yaml").unlink()
    assert problems_for_translation_only(root) == ["en.yaml is missing: write the English CV first"]


def problems_for_translation_only(root):
    return check_parity(load_bundle(root, FDE), "pt-br")


def test_number_formats_match():
    assert numbers("1,5 and 10.000") == numbers("1.5 and 10,000")
    assert numbers("75%") != numbers("75")


@pytest.mark.parametrize(
    ("field", "text"),
    [
        ("summary", "Engineer with 12 years of experience."),
        ("headline", "Engineer | 10+ years"),
        ("summary", "Engineer who mentored 75 engineers."),
    ],
)
def test_numbers_cannot_be_borrowed_from_other_facts(root, field, text):
    edit(root / "cv" / FDE / "en.yaml", lambda d: d.update({field: text}))
    assert any(p.startswith(f"{field}: unsupported number") for p in problems(root))


def test_percentage_is_not_a_head_count(root):
    edit(
        root / "cv" / SDE / "en.yaml",
        lambda d: d["experiences"][1]["bullets"][3].update(text="Mentored 75 junior engineers."),
    )
    assert "sde-mentor: unsupported number 75" in problems(root, role=SDE)


@pytest.mark.parametrize(
    "text",
    [
        "Engineer with 5 years of experience, on call 24/7.",
        "Engineer certified in 2023, with 40 hours of courses.",
        "Engineer ready to go-live, from R&D to the C-suite.",
    ],
)
def test_honest_summaries_pass(root, text):
    edit(root / "profile" / "career.yaml", lambda d: d["technologies"].extend(["Go", "R", "C"]))
    edit(root / "cv" / FDE / "en.yaml", lambda d: d.update(summary=text))
    assert problems(root) == []


def test_short_technology_name_still_checked(root):
    edit(root / "profile" / "career.yaml", lambda d: d["technologies"].append("Go"))
    edit(
        root / "cv" / FDE / "en.yaml",
        lambda d: first_bullet(d).update(text="Built services in Go."),
    )
    assert "fde-triage: unsupported term 'Go'" in problems(root)


def test_years_count_overlaps_once(root):
    profile = load_bundle(root, FDE).profile
    assert experience_years(profile, date(2026, 11, 1)) == 7


def test_posting_name_missing_from_profile_blocked_without_keyword(root):
    posting = root / "cv" / FDE / "posting.md"
    posting.write_text(posting.read_text() + "\n- We run everything on Kubernetes.\n")
    edit(
        root / "cv" / FDE / "en.yaml",
        lambda d: first_bullet(d).update(text=first_bullet(d)["text"] + " Ran it on Kubernetes."),
    )
    assert "fde-triage: 'Kubernetes' is in the posting but not in the profile" in problems(root)


def test_declared_gap_is_blocked(root):
    (root / "cv" / FDE / "posting.md").unlink()
    edit(root / "cv" / FDE / "role.yaml", lambda d: d.update(gaps=[{"term": "Terraform"}]))
    edit(root / "cv" / FDE / "en.yaml", lambda d: d.update(summary="Engineer using Terraform."))
    assert "summary: unsupported term 'Terraform'" in problems(root)


def test_translated_title_cannot_add_numbers(root):
    edit(
        root / "cv" / FDE / "pt-br.yaml",
        lambda d: d["education"][0].update(title="Doutorado nota 10"),
    )
    assert "title:bsc: unsupported number 10" in problems(root, "pt-br")


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["languages"][0].update(level="Nativo"),
        lambda d: d["certifications"][0].update(title="Outra"),
    ],
)
def test_levels_and_certification_names_cannot_be_overridden(root, change):
    edit(root / "cv" / FDE / "pt-br.yaml", change)
    with pytest.raises(CvError):
        load_bundle(root, FDE)
