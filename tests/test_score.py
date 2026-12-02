import pytest
import yaml
from conftest import FDE, SDE, answer_all, edit

from cvkit import score
from cvkit.models import CvError, load_bundle
from cvkit.score import (
    check_language,
    judgment_template,
    record_score,
    template_font_problems,
    write_judgments,
)


def run(root, tmp_path, change=None, role=FDE):
    bundle = load_bundle(root, role)
    return record_score(bundle, "en", answer_all(bundle, "en", tmp_path / "j.yaml", change))


def result(report, key):
    return next(r for r in report.results if r.id == key)


@pytest.mark.parametrize("role", [FDE, SDE])
@pytest.mark.parametrize("language", ["en", "pt-br"])
def test_examples_reach_threshold(root, tmp_path, role, language):
    bundle = load_bundle(root, role)
    path = answer_all(bundle, language, tmp_path / "j.yaml")
    report = record_score(bundle, language, path)
    assert report.passed and report.total >= 90, report.markdown()


@pytest.mark.parametrize("role", [FDE, SDE])
@pytest.mark.parametrize("language", ["en", "pt-br"])
def test_committed_example_scores_are_current(root, tmp_path, role, language):
    report, _ = check_language(load_bundle(root, role), language, tmp_path)
    assert report.passed, report.markdown()


def test_rubric_points_sum_to_100_and_match_docs():
    rubric = yaml.safe_load(score.RUBRIC.read_text())["criteria"]
    assert sum(c["points"] for c in rubric.values()) == 100
    assert all(c["points"] == 0 for c in rubric.values() if c["gate"])
    docs = (score.TOOL_ROOT / "docs" / "rubric.md").read_text().splitlines()
    for key, spec in rubric.items():
        row = next(line for line in docs if line.startswith(f"| {key} |"))
        assert row.split("|")[3].strip() == str(spec["points"] or "-")


def test_non_data_role_scores(operations_root, tmp_path):
    report = run(operations_root, tmp_path, role="operations-manager")
    assert report.passed, report.markdown()


def test_low_score_blocks_and_lists_reasons(root, tmp_path):
    def fail(items):
        for item in items:
            if "result" in item:
                item.update(result=False, relevant=False)

    report = run(root, tmp_path, fail)
    assert report.total == 75 and not report.passed
    assert "failed: fde-triage" in report.markdown()


def test_unsupported_judgment_blocks_and_shows_reason(root, tmp_path):
    report = run(root, tmp_path, lambda i: i[0].update(supported=False, reason="too senior"))
    assert report.total == 100 and not report.passed
    assert "too senior" in report.markdown()


def test_missing_keyword_is_reported(root, tmp_path):
    edit(root / "cv" / FDE / "role.yaml", lambda d: d["keywords"].append({"term": "Kubernetes"}))
    (root / "cv" / FDE / "posting.md").unlink()
    report = run(root, tmp_path)
    assert report.missing_keywords == ["Kubernetes"]
    assert "role profile" in report.markdown()


def test_order_stuffing_quantity_and_vague_word_failures(root, tmp_path):
    def change(data):
        data["experiences"].reverse()
        for entry in data["experiences"]:
            for bullet in entry["bullets"]:
                bullet["text"] = "Built various tools."
        data["summary"] = "Engineer. " + "RAG " * 7

    edit(root / "cv" / FDE / "en.yaml", change)
    report = run(root, tmp_path)
    for key in ("P6", "C2", "C4", "C6"):
        assert result(report, key).points == 0, key


def test_forbidden_layout_fails_gate(root, tmp_path, monkeypatch):
    template = tmp_path / "t.tex.j2"
    template.write_text(score.TEMPLATE.read_text() + "% tabular")
    monkeypatch.setattr(score, "TEMPLATE", template)
    report = run(root, tmp_path)
    assert not result(report, "P3").passed and not report.passed


@pytest.mark.parametrize(
    "change",
    [
        lambda items: items.pop(),
        lambda items: items[0].update(fingerprint="old"),
        lambda items: items[-1].pop("concise"),
        lambda items: items[0].pop("supported"),
    ],
)
def test_incomplete_or_outdated_judgments_rejected(root, tmp_path, change):
    with pytest.raises(CvError, match="stale or incomplete"):
        run(root, tmp_path, change)


@pytest.mark.parametrize(
    ("file", "change"),
    [
        (
            "profile/career.yaml",
            lambda d: d["experiences"][0]["facts"][0]["technologies"].append("Linux"),
        ),
        (f"cv/{FDE}/role.yaml", lambda d: d.update(label="Engineer")),
        (f"cv/{FDE}/en.yaml", lambda d: d.update(headline="Engineer")),
    ],
)
def test_changed_input_makes_score_stale(root, tmp_path, file, change):
    edit(root / file, change)
    with pytest.raises(CvError, match="stale"):
        check_language(load_bundle(root, FDE), "en", tmp_path)


def test_template_change_needs_no_new_judgments(root, tmp_path, monkeypatch):
    from cvkit import render

    template = tmp_path / "templates"
    template.mkdir()
    copy = template / render.TEMPLATE.name
    copy.write_text(render.TEMPLATE.read_text() + "% comment\n")
    monkeypatch.setattr(render, "TEMPLATE", copy)
    report, _ = check_language(load_bundle(root, FDE), "en", tmp_path)
    assert report.passed


def test_template_keeps_answers_for_unchanged_items(root, tmp_path):
    def change(data):
        data["experiences"][0]["bullets"][0]["text"] += " Reviewed weekly."

    edit(root / "cv" / FDE / "en.yaml", change)
    template = judgment_template(load_bundle(root, FDE), "en")
    assert [j.item for j in template if j.supported is None] == ["fde-triage"]
    write_judgments(tmp_path / "j.yaml", template)
    with pytest.raises(CvError, match="fde-triage: unanswered"):
        record_score(load_bundle(root, FDE), "en", tmp_path / "j.yaml")


def test_english_change_makes_translation_judgment_stale(root, tmp_path):
    edit(root / "cv" / FDE / "en.yaml", lambda d: d.update(headline="Engineer"))
    with pytest.raises(CvError, match="headline: changed"):
        check_language(load_bundle(root, FDE), "pt-br", tmp_path)


def test_missing_score_blocks(root, tmp_path):
    (root / "cv" / FDE / "en.score.yaml").unlink()
    with pytest.raises(CvError, match="/cv-score"):
        check_language(load_bundle(root, FDE), "en", tmp_path)


@pytest.mark.parametrize(
    ("suffix", "passes"), [(" Tuned I/O, i.e. disks.", True), (" I led it.", False)]
)
def test_first_person_check(root, tmp_path, suffix, passes):
    edit(root / "cv" / FDE / "en.yaml", lambda d: d.update(summary=d["summary"] + suffix))
    assert result(run(root, tmp_path), "C5").passed is passes


@pytest.mark.parametrize(
    "template",
    [
        r"\documentclass[9pt]{article} margin=2cm",
        r"\documentclass[10pt]{article} margin=1cm",
        r"\documentclass[10pt]{article} margin=2cm \small",
    ],
)
def test_small_fonts_and_margins_detected(template):
    assert template_font_problems(template)
