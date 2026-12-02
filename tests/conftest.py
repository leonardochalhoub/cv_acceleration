import shutil
from pathlib import Path

import pytest
import yaml

from cvkit.score import items_to_judge

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "tests" / "fixtures" / "john-doe"
FDE = "forward-deployed-engineer"
SDE = "senior-data-engineer"


@pytest.fixture(autouse=True)
def pinned_labels(monkeypatch):
    """Tests use their own copy of the labels, so editing templates/labels never breaks CI."""
    from cvkit import facts, models, render, score

    def load(language):
        copy = REPO / "tests" / "fixtures" / "labels" / f"{language}.yaml"
        if copy.is_file():
            return models.load(copy, models.Labels)
        return models.load_labels(language)

    for module in (facts, render, score):
        monkeypatch.setattr(module, "load_labels", load)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    if not EXAMPLE.is_dir():
        pytest.skip("the example fixture was removed")
    return Path(shutil.copytree(EXAMPLE, tmp_path / "root"))


@pytest.fixture
def operations_root(tmp_path: Path) -> Path:
    source = REPO / "tests" / "fixtures" / "operations-manager"
    target = tmp_path / "ops"
    role = target / "cv" / "operations-manager"
    role.mkdir(parents=True)
    (target / "profile").mkdir()
    shutil.copy(source / "career.yaml", target / "profile" / "career.yaml")
    for name in ("role.yaml", "posting.md", "en.yaml"):
        shutil.copy(source / name, role / name)
    return target


def answer_all(bundle, language, path: Path, change=None) -> Path:
    """Write a judgments file answering yes to everything, optionally altered."""
    items = items_to_judge(bundle, language)
    judgments = []
    for item, (text, bullet, fingerprint) in items.items():
        entry = {"item": item, "text": text, "fingerprint": fingerprint, "supported": True}
        if bullet:
            entry.update(action_verb=True, result=True, relevant=True, concise=True)
        judgments.append(entry)
    if change:
        change(judgments)
    path.write_text(yaml.safe_dump({"judgments": judgments}, allow_unicode=True))
    return path


def edit(path: Path, change) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
