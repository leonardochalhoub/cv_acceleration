"""Realistic honest text that must pass, and the checks that must still hold."""

import pytest
from conftest import FDE, answer_all, edit

from cvkit.facts import check_facts, check_parity
from cvkit.models import CvError, Profile, load, load_bundle, load_labels
from cvkit.render import Document, Part, compile_pdf, render_tex
from cvkit.score import first_person_used, items_to_judge, record_score

OPS = "operations-manager"


@pytest.mark.parametrize(
    "contact",
    [
        [
            "john.doe@example.com",
            "Springfield",
            "LinkedIn: https://www.linkedin.com/in/john-doe-example-123456",
            "GitHub: https://github.com/john-doe-example",
        ],
        [
            "maria.silva@example.com",
            "+55 11 90000-0000",
            "São Paulo, SP",
            "LinkedIn: https://www.linkedin.com/in/maria-silva-exemplo",
            "Portfólio: https://example.com/maria-silva/portfolio",
        ],
    ],
)
def test_long_contact_lines_wrap(tmp_path, contact):
    document = Document("Maria Silva", "Analista", [[Part(c) for c in contact]], [])
    assert compile_pdf(render_tex(document), tmp_path, "t").is_file()


def test_margin_error_shows_the_text(tmp_path):
    with pytest.raises(CvError, match="near: .*xxxx"):
        compile_pdf(render_tex(Document("n", "x" * 200, [], [])), tmp_path, "t")


def ops_problems(root, text):
    edit(
        root / "profile" / "career.yaml",
        lambda d: d["technologies"].extend(["Excel", "Teams", "Access"]),
    )
    posting = root / "cv" / OPS / "posting.md"
    posting.write_text(posting.read_text() + "\nYou will give Support to senior Partners.\n")
    edit(root / "cv" / OPS / "en.yaml", lambda d: d.update(summary=text))
    return check_facts(load_bundle(root, OPS), "en")


def test_ordinary_words_are_not_tools(operations_root):
    text = "Leads 2 shifts and teams that excel, with access to support partners."
    found = ops_problems(operations_root, text)
    assert [p for p in found if "term" in p or "posting" in p] == []


@pytest.mark.parametrize("name", ["Excel", "Partners"])
def test_capitalized_names_are_still_checked(operations_root, name):
    found = ops_problems(operations_root, f"Operations supervisor using {name}.")
    if name == "Excel":
        assert found == []
    else:
        assert any("'Partners' is in the posting" in p for p in found)


@pytest.mark.parametrize("years", ["7 años", "7 ans", "7 Jahren"])
def test_translated_year_words_are_not_blocked(root, years):
    for language in ("en", "pt-br"):
        word = "7 years" if language == "en" else years
        edit(
            root / "cv" / FDE / f"{language}.yaml",
            lambda d, w=word: d.update(summary=f"Engineer, {w}."),
        )
    bundle = load_bundle(root, FDE)
    assert check_facts(bundle, "pt-br") + check_parity(bundle, "pt-br") == []


@pytest.mark.parametrize(
    "prose",
    ["We built it.", "My team shipped.", "Our results.", "Me and the team.", "Then I led it."],
)
def test_pronouns_found_in_any_case(prose):
    assert first_person_used(prose, load_labels("en").first_person)


def test_portuguese_pronouns_found_at_sentence_start():
    assert first_person_used("Eu liderei. Nós entregamos.", load_labels("pt-br").first_person)


@pytest.mark.parametrize(
    "prose", ["Ran Phase I trials.", "Tier I support.", "I.e. disks.", "Tuned I/O."]
)
def test_numerals_and_abbreviations_are_not_pronouns(prose):
    assert first_person_used(prose, load_labels("en").first_person) == []


def test_translated_label_values_are_judged(root):
    items = items_to_judge(load_bundle(root, FDE), "pt-br")
    assert "Português: Intermediário" in items["languages"][0]
    assert "Prototipagem" in items["skills"][0]
    assert "skills" not in items_to_judge(load_bundle(root, FDE), "en")


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [("levels", "Intermediate", "Nativo"), ("terms", "Python", "Python especialista")],
)
def test_changing_a_label_value_needs_new_judgment(
    root, tmp_path, monkeypatch, section, key, value
):
    from cvkit import facts, render, score

    bundle = load_bundle(root, FDE)
    path = answer_all(bundle, "pt-br", tmp_path / "j.yaml")
    changed = load_labels("pt-br").model_copy(deep=True)
    getattr(changed, section)[key] = value
    for module in (facts, render, score):
        monkeypatch.setattr(module, "load_labels", lambda _: changed)
    with pytest.raises(CvError, match="changed since it was judged"):
        record_score(bundle, "pt-br", path)


def test_label_cannot_add_a_number(root, monkeypatch):
    from cvkit import facts

    changed = load_labels("pt-br").model_copy(deep=True)
    changed.terms["Python"] = "Python, 15 anos"
    monkeypatch.setattr(facts, "load_labels", lambda _: changed)
    assert "skills: translation of 'Python' adds a number" in check_facts(
        load_bundle(root, FDE), "pt-br"
    )


@pytest.mark.parametrize("prose", ["Filed I-9 forms.", "Title I support.", "Division I sports."])
def test_i_with_hyphen_or_title_is_not_a_pronoun(prose):
    assert first_person_used(prose, load_labels("en").first_person) == []


def test_short_names_use_the_same_boundaries_in_text_and_support(operations_root):
    def change(data):
        data["technologies"].append("AI")
        data["experiences"][0]["facts"][2]["text"] = "Applied Lean to the AI-powered picking route"

    edit(operations_root / "profile" / "career.yaml", change)
    edit(
        operations_root / "cv" / OPS / "en.yaml",
        lambda d: d["experiences"][0]["bullets"][2].update(
            text="Applied Lean to the AI-powered picking route, cutting picking time by 18%."
        ),
    )
    assert check_facts(load_bundle(operations_root, OPS), "en") == []


def test_posting_in_the_translation_language_does_not_block(root):
    posting = root / "cv" / FDE / "posting.md"
    posting.write_text(posting.read_text() + "\n- Comunicação fluente em Inglês e Português.\n")
    bundle = load_bundle(root, FDE)
    assert check_facts(bundle, "pt-br") == []


def test_experiences_cannot_be_none(root):
    path = root / "profile" / "career.yaml"
    edit(path, lambda d: d.update(experiences=[], topics_none=["experiences"]))
    with pytest.raises(CvError, match="cannot be 'none'"):
        load(path, Profile)


@pytest.mark.parametrize("prose", ["Based in Portland, ME.", "Worked for the EU office."])
def test_acronyms_are_not_pronouns(prose):
    assert first_person_used(prose, ["me", "eu"]) == []
    assert first_person_used("Send me the file.", ["me"]) == ["me"]


def test_french_thousands_match_english():
    from cvkit.facts import numbers

    assert numbers("40 000 users") == numbers("40,000 users")
    assert numbers("5 100 000") == numbers("5,100,000")
    assert numbers("3 months, 100 tickets") != numbers("3100 tickets")


def test_english_skills_ignore_labels(root):
    from cvkit.render import skills_line

    cv = load_bundle(root, FDE).cvs["en"]
    labels = load_labels("pt-br").model_copy(update={"terms": {"Python": "Py (10 years)"}})
    assert skills_line(cv, labels, None) == ", ".join(cv.skills)
