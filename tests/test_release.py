import pytest
from conftest import FDE, SDE, edit

from cvkit import release
from cvkit.cli import main
from cvkit.models import CvError

OLD = "2026-01-01_CV_John_Doe_{}_EN.pdf"


def test_asset_name():
    name = release.asset_name("2026-12-01", "José da Silva", "Senior Data Engineer", "pt-br")
    assert name == "2026-12-01_CV_Jose_da_Silva_Senior-Data-Engineer_PTBR.pdf"


def test_replacement_touches_only_that_role():
    existing = [OLD.format(r) for r in ("Data", "Data-Engineer", "Senior-Data")] + ["notes.txt"]
    assert release.replaced_assets(existing, "Data", []) == [OLD.format("Data")]


def test_publish_without_roles_succeeds(tmp_path):
    assert release.publish(tmp_path) == 0


def test_publish_releases_passing_role_and_reports_blocked(root, monkeypatch):
    edit(root / "cv" / SDE / "en.yaml", lambda d: d.update(headline="Engineer"))
    calls = []
    existing = [OLD.format("Forward-Deployed-Engineer"), OLD.format("Senior-Data-Engineer")]

    def fake_gh(*args):
        calls.append(args)
        if args[:2] == ("release", "list"):
            return '[{"tagName": "cv-latest"}]'
        if args[:2] == ("release", "view"):
            import json

            return json.dumps({"assets": [{"name": n} for n in existing]})
        return ""

    monkeypatch.setattr(release, "_gh", fake_gh)
    assert release.publish(root) == 1
    uploads = [c for c in calls if c[1] == "upload"]
    deletes = [c for c in calls if c[1] == "delete-asset"]
    assert len(uploads) == 1 and sum(a.endswith(".pdf") for a in uploads[0]) == 2
    assert [d[3] for d in deletes] == [OLD.format("Forward-Deployed-Engineer")]
    assert calls.index(uploads[0]) < calls.index(deletes[0])


def test_failed_upload_deletes_nothing(root, monkeypatch):
    calls = []

    def fake_gh(*args):
        calls.append(args[1])
        if args[1] == "list":
            return '[{"tagName": "cv-latest"}]'
        raise CvError("upload failed")

    monkeypatch.setattr(release, "_gh", fake_gh)
    with pytest.raises(CvError):
        release.publish(root)
    assert "delete-asset" not in calls


def test_duplicate_role_labels_rejected(root, tmp_path):
    edit(root / "cv" / SDE / "role.yaml", lambda d: d.update(label="Forward Deployed Engineer"))
    with pytest.raises(CvError, match="unique"):
        release.check_roles(root, tmp_path)


def test_hidden_folders_and_stray_yaml_are_ignored(root, tmp_path):
    (root / "cv" / ".ipynb_checkpoints").mkdir()
    (root / "cv" / FDE / "notes.yaml").write_text("a: 1")
    assert all(c.releasable for c in release.check_roles(root, tmp_path))


def test_validate_and_check_commands(root):
    assert main(["validate", "--root", str(root)]) == 0
    assert main(["check", "--root", str(root)]) == 0


def test_names_with_letters_that_do_not_decompose():
    name = release.asset_name("2026-12-01", "Søren Ærø Łukasz", "Role", "en")
    assert name == "2026-12-01_CV_Soren_AEro_Lukasz_Role_EN.pdf"
