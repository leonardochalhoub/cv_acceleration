import pytest
from conftest import FDE, edit

from cvkit.models import CvError, Profile, load, load_bundle


def test_example_loads(root):
    assert set(load_bundle(root, FDE).cvs) == {"en", "pt-br"}


def test_error_names_file_and_field(root):
    path = root / "profile" / "career.yaml"
    edit(path, lambda d: d["person"].update(email="nope"))
    with pytest.raises(CvError, match=r"career\.yaml: person\.email"):
        load(path, Profile)


def test_every_topic_needs_content_or_explicit_none(root):
    path = root / "profile" / "career.yaml"
    edit(path, lambda d: d.update(courses=[]))
    with pytest.raises(CvError, match="courses"):
        load(path, Profile)
    edit(path, lambda d: d.update(topics_none=["courses"]))
    assert load(path, Profile).courses == []


@pytest.mark.parametrize("value", ["two\nlines", "bell\x07"])
def test_control_characters_rejected(root, value):
    path = root / "profile" / "career.yaml"
    edit(path, lambda d: d["person"].update(name=value))
    with pytest.raises(CvError, match="person.name"):
        load(path, Profile)


def test_keyword_must_be_in_posting(root):
    path = root / "cv" / FDE / "role.yaml"
    edit(path, lambda d: d["keywords"].append({"term": "Kubernetes"}))
    with pytest.raises(CvError, match="Kubernetes"):
        load_bundle(root, FDE)


def test_english_cannot_override_titles(root):
    path = root / "cv" / FDE / "en.yaml"
    edit(path, lambda d: d["experiences"][0].update(title="Chief Officer"))
    with pytest.raises(CvError, match="overrides"):
        load_bundle(root, FDE)


def test_role_directory_name_is_validated(root):
    with pytest.raises(CvError, match="invalid role"):
        load_bundle(root, "../profile")
