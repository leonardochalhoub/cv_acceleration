"""Grammatical gender in translations."""

import pytest
from conftest import FDE, edit

from cvkit.models import CvError, load_bundle, load_labels
from cvkit.render import build_document, languages_line, skills_line


def labels():
    return load_labels("pt-br")


def test_language_level_agrees_with_the_profile(root):
    bundle = load_bundle(root, FDE)
    cv = bundle.cvs["pt-br"]
    assert "Português: Intermediário" in languages_line(bundle.profile, cv, labels())
    edit(
        root / "profile" / "career.yaml",
        lambda d: d["person"].update(grammatical_gender="feminine"),
    )
    bundle = load_bundle(root, FDE)
    assert "Português: Intermediária" in languages_line(bundle.profile, cv, labels())


def test_gender_is_required_where_the_language_marks_it(root):
    edit(root / "profile" / "career.yaml", lambda d: d["person"].pop("grammatical_gender"))
    with pytest.raises(
        CvError, match=r"career.yaml: person.grammatical_gender: required for 'pt-br'"
    ):
        load_bundle(root, FDE)


def test_gender_is_not_required_where_the_language_does_not_mark_it(root, monkeypatch):
    from cvkit import models

    plain = load_labels("pt-br").model_copy(
        update={"marks_gender": False, "levels": {"Fluent": "Sujv", "Intermediate": "Sujx"}}
    )
    monkeypatch.setattr(models, "load_labels", lambda _: plain)
    edit(root / "profile" / "career.yaml", lambda d: d["person"].pop("grammatical_gender"))
    assert load_bundle(root, FDE).cvs["pt-br"].language == "pt-br"


def test_gendered_wording_needs_marks_gender():
    from cvkit.models import Labels

    data = load_labels("pt-br").model_dump()
    data["marks_gender"] = False
    with pytest.raises(ValueError, match="marks_gender must be true"):
        Labels.model_validate(data)


def test_english_only_users_never_need_it(root):
    edit(root / "profile" / "career.yaml", lambda d: d["person"].pop("grammatical_gender"))
    (root / "cv" / FDE / "pt-br.yaml").unlink()
    assert build_document(load_bundle(root, FDE), "en").name == "John Doe"


def test_skill_names_use_the_labels_file(root):
    bundle = load_bundle(root, FDE)
    line = skills_line(bundle.cvs["pt-br"], labels(), "masculine")
    assert "Engenharia Agêntica com IA" in line


def test_changing_gender_makes_translated_judgments_stale(root, tmp_path):
    from cvkit.score import check_language

    edit(
        root / "profile" / "career.yaml",
        lambda d: d["person"].update(grammatical_gender="feminine"),
    )
    with pytest.raises(CvError, match="changed since it was judged"):
        check_language(load_bundle(root, FDE), "pt-br", tmp_path)
    check_language(load_bundle(root, FDE), "en", tmp_path)


def test_unknown_gender_value_is_rejected(root):
    edit(root / "profile" / "career.yaml", lambda d: d["person"].update(grammatical_gender="other"))
    with pytest.raises(CvError, match="grammatical_gender"):
        load_bundle(root, FDE)


def test_neutral_needs_a_neutral_form_in_the_labels(root):
    edit(
        root / "profile" / "career.yaml", lambda d: d["person"].update(grammatical_gender="neutral")
    )
    bundle = load_bundle(root, FDE)
    with pytest.raises(CvError, match="add a 'neutral' form"):
        languages_line(bundle.profile, bundle.cvs["pt-br"], labels())


def test_neutral_form_is_used_when_the_labels_have_one(root):
    edit(
        root / "profile" / "career.yaml", lambda d: d["person"].update(grammatical_gender="neutral")
    )
    bundle = load_bundle(root, FDE)
    custom = labels().model_copy(
        update={
            "levels": {
                "Fluent": "Fluente",
                "Intermediate": {
                    "masculine": "Intermediário",
                    "feminine": "Intermediária",
                    "neutral": "Intermediárie",
                },
            }
        }
    )
    assert "Português: Intermediárie" in languages_line(bundle.profile, bundle.cvs["pt-br"], custom)


def test_reference_table_is_valid_and_broad():
    from cvkit.models import TOOL_ROOT, LanguageTable, load

    table = load(TOOL_ROOT / "templates" / "languages.yaml", LanguageTable).languages
    assert len(table) >= 60
    for code in ("pt-br", "es", "fr", "de", "pl", "it", "ro", "cs"):
        assert table[code].gender == "marked", code
    for code in ("en", "fi", "hu", "tr", "id", "sv", "vi"):
        assert table[code].gender == "unmarked", code
    assert table["ru"].supported is False


@pytest.mark.parametrize(
    ("language", "expected"),
    [("es-419", True), ("fi", False), ("en", False), ("de", True)],
)
def test_requirement_comes_from_the_reference_when_labels_are_silent(language, expected):
    from cvkit.models import requires_gender

    assert requires_gender(language, None) is expected


def test_labels_override_the_reference():
    from cvkit.models import requires_gender

    assert requires_gender("fi", load_labels("pt-br")) is True


@pytest.mark.parametrize("language", ["nl", "xx"])
def test_partial_or_unlisted_languages_must_decide(language):
    from cvkit.models import requires_gender

    with pytest.raises(CvError, match="set marks_gender"):
        requires_gender(language, None)


def test_a_script_the_font_cannot_show_is_refused(root):
    import shutil

    shutil.copy(root / "cv" / FDE / "en.yaml", root / "cv" / FDE / "ru.yaml")
    edit(root / "cv" / FDE / "ru.yaml", lambda d: d.update(language="ru"))
    with pytest.raises(CvError, match="Cyrillic script"):
        load_bundle(root, FDE)
