"""Fixes from the fourth review: rounding, decoding, digits in names, posting names."""

import os
import stat
import subprocess

import pytest
from conftest import FDE, REPO, SDE, answer_all, edit

from cvkit import release
from cvkit.cli import main
from cvkit.facts import check_facts, digit_terms, has_result_number, numbers, quantities
from cvkit.models import CvError, Rubric, count_term, load_bundle, load_labels
from cvkit.score import Report, Result, load_rubric


def report(points, threshold=90):
    results = [Result("X", "x", p, 100, False, True) for p in points]
    return Report("r", "en", results, [], [], "posting", [], threshold)


def test_total_just_below_threshold_is_not_a_pass():
    below = report([89.96])
    assert below.total == 89.9 and not below.passed
    assert report([90.0]).passed and report([90.0]).total == 90.0


def test_non_utf8_posting_is_a_clear_error(root):
    (root / "cv" / FDE / "posting.md").write_bytes(b"caf\xe9 \xff")
    with pytest.raises(CvError, match="posting.md: not UTF-8"):
        load_bundle(root, FDE)


def test_rubric_must_sum_to_100():
    data = load_rubric().model_dump()
    data["criteria"]["C1"]["points"] += 1
    with pytest.raises(ValueError, match="sum to 100"):
        Rubric.model_validate(data)


@pytest.mark.parametrize(
    ("fact", "bullet"),
    [
        ("Migrated logs to S3 storage", "Moved logs into S3 buckets"),
        ("Cut EC2 spot costs", "Reduced EC2 costs"),
        ("Rolled out Office 365 to staff", "Led the Office 365 adoption"),
        ("Passed ISO 27001 audits", "Prepared ISO 27001 evidence"),
    ],
)
def test_digits_inside_names_are_not_quantities(operations_root, fact, bullet):
    def change(data):
        data["technologies"] += ["S3", "EC2", "Office 365", "ISO 27001"]
        data["experiences"][0]["facts"][0]["text"] = fact

    edit(operations_root / "profile" / "career.yaml", change)
    edit(
        operations_root / "cv" / "operations-manager" / "en.yaml",
        lambda d: d["experiences"][0]["bullets"][0].update(text=bullet),
    )
    found = check_facts(load_bundle(operations_root, "operations-manager"), "en")
    assert [p for p in found if "number" in p] == []


def test_result_number_ignores_years_and_names(root):
    names = digit_terms(load_bundle(root, FDE))
    assert not has_result_number("Used AWS S3 and Python 3 since 2019", {"S3", "Python 3"})
    assert has_result_number("Cut cost by 20%", names)
    assert has_result_number("Saved 6 hours a week", names)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("5 people", "5-person"),
        ("6 hrs", "6 hours"),
        ("$2M", "$2 million"),
        ("12 min", "12 minutes"),
    ],
)
def test_common_unit_variants_are_equal(a, b):
    assert quantities(a)[0].words == quantities(b)[0].words


def test_nbsp_thousands_and_hyphenated_compounds():
    assert numbers("40\u00a0000 users") == numbers("40,000 users")
    assert numbers("40\u202f000 users") == numbers("40,000 users")
    assert numbers("3 100-person teams") != numbers("3100 teams")


@pytest.mark.parametrize(
    "variant", ["PowerBI", "Power-BI", "Power BI", "Power\u00a0BI", "power  bi"]
)
def test_multiword_terms_match_spelling_variants(variant):
    assert count_term(f"Built {variant} dashboards", ["Power BI"]) == 1


def test_since_year_from_experience_dates_is_allowed(root):
    edit(root / "cv" / FDE / "en.yaml", lambda d: d.update(summary="Engineer since 2019."))
    problems = check_facts(load_bundle(root, FDE), "en")
    assert "summary: unsupported number 2019" not in problems


def test_vendor_prefix_from_posting_is_not_a_missing_name(root):
    posting = root / "cv" / FDE / "posting.md"
    posting.write_text(posting.read_text() + "\n- Run Apache Spark and Apache Airflow jobs.\n")
    edit(
        root / "cv" / FDE / "en.yaml",
        lambda d: d["experiences"][0]["bullets"][3].update(
            text="Built Apache Spark and SQL pipelines on Databricks with Delta Lake for the agent "
            "knowledge base, moving data refresh from daily to hourly."
        ),
    )
    found = check_facts(load_bundle(root, FDE), "en")
    assert not any("'Apache'" in p for p in found)


def test_posting_name_after_colon_is_detected(root):
    posting = root / "cv" / FDE / "posting.md"
    posting.write_text(
        posting.read_text() + "\nRequirements: Terraform and Helm (e.g. Snowflake).\n"
    )
    edit(
        root / "cv" / FDE / "en.yaml",
        lambda d: d["experiences"][0]["bullets"][0].update(
            text=d["experiences"][0]["bullets"][0]["text"] + " Used Snowflake."
        ),
    )
    found = check_facts(load_bundle(root, FDE), "en")
    assert any("'Snowflake' is in the posting" in p for p in found)


def test_role_gaps_and_other_languages_do_not_stale_judgments(root, tmp_path):
    from cvkit.score import check_language

    posting = root / "cv" / FDE / "posting.md"
    posting.write_text(posting.read_text() + "\n- Run it on Kubernetes.\n")
    edit(root / "cv" / FDE / "role.yaml", lambda d: d.update(gaps=[{"term": "Kubernetes"}]))
    bundle = load_bundle(root, FDE)
    report, _ = check_language(bundle, "en", tmp_path)
    assert report.gaps == ["Kubernetes"] and "Kubernetes" in report.markdown()


def test_a_new_keyword_translation_only_stales_that_language(root, tmp_path):
    from cvkit.score import check_language

    edit(
        root / "cv" / SDE / "role.yaml",
        lambda d: d["keywords"][0].update(translations={"es": "chispa"}),
    )
    check_language(load_bundle(root, SDE), "en", tmp_path)
    check_language(load_bundle(root, SDE), "pt-br", tmp_path)


def test_languages_with_regions_are_accepted(root):
    from cvkit.models import Cv

    cv = load_bundle(root, FDE).cvs["en"].model_dump()
    for code in ("es-419", "sr-latn", "fil"):
        Cv.model_validate({**cv, "language": code, "experiences": cv["experiences"]})


def test_cli_judgments_template_and_score(root, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = ["--root", str(root), "--role", FDE, "--lang", "en"]
    assert main(["judgments-template", *args]) == 0
    path = tmp_path / "output" / f"{FDE}.en.judgments.yaml"
    answer_all(load_bundle(root, FDE), "en", path)
    assert main(["score", *args]) == 0


def test_cli_reports_a_broken_profile(tmp_path, capsys):
    assert main(["validate", "--root", str(tmp_path)]) == 1
    assert "career.yaml: file not found" in capsys.readouterr().err


def fake_conda(tmp_path, env_exists=True, with_claude=True):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    conda = bin_dir / "conda"
    listing = "cvkit /x" if env_exists else "base /y"
    conda.write_text(
        "#!/bin/sh\n"
        f'if [ "$1" = env ]; then echo "{listing}"; exit 0; fi\n'
        'if [ "$1" = run ]; then exit 0; fi\n'
        "exit 0\n"
    )
    scripts = [conda]
    if with_claude:
        claude = bin_dir / "claude"
        claude.write_text("#!/bin/sh\nexit 0\n")
        scripts.append(claude)
    for script in scripts:
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return bin_dir


def run_setup(tmp_path, *args, env_exists=True, with_claude=True):
    bin_dir = fake_conda(tmp_path, env_exists, with_claude)
    env = {**os.environ, "PATH": f"{bin_dir}:/usr/bin:/bin"}
    return subprocess.run(
        ["bash", str(REPO / "scripts" / "setup.sh"), *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_setup_check_passes_with_everything_present(tmp_path):
    result = run_setup(tmp_path, "--check")
    assert result.returncode == 0 and "MISSING" not in result.stdout


def test_setup_check_reports_a_missing_environment(tmp_path):
    result = run_setup(tmp_path, "--check", env_exists=False)
    assert result.returncode == 1 and "MISSING  conda environment" in result.stdout


@pytest.mark.parametrize("flag", ["--chek", "--install"])
def test_setup_rejects_unknown_flags(tmp_path, flag):
    result = run_setup(tmp_path, flag)
    assert result.returncode == 2 and "Usage:" in result.stderr


def test_setup_help_exits_cleanly(tmp_path):
    assert run_setup(tmp_path, "--help").returncode == 0


def test_lowercase_keyword_is_checked_but_a_gap_word_is_not_confused(operations_root):
    path = operations_root / "cv" / "operations-manager"
    (path / "posting.md").write_text((path / "posting.md").read_text() + "\nTeams and Access.\n")
    edit(path / "role.yaml", lambda d: d.update(gaps=[{"term": "Teams"}, {"term": "Access"}]))
    summary = "Supervised shift teams with access to stock counts."
    edit(path / "en.yaml", lambda d: d.update(summary=summary))
    assert check_facts(load_bundle(operations_root, "operations-manager"), "en") == []
    edit(path / "role.yaml", lambda d: d["keywords"].append({"term": "Forecasting"}))
    (path / "posting.md").write_text((path / "posting.md").read_text() + " Forecasting.")
    edit(path / "en.yaml", lambda d: d.update(summary="Led demand forecasting for shifts."))
    found = check_facts(load_bundle(operations_root, "operations-manager"), "en")
    assert "summary: unsupported term 'Forecasting'" in found


def test_vendor_prefix_is_excused_only_as_a_pair(root):
    posting = root / "cv" / FDE / "posting.md"
    posting.write_text(posting.read_text() + "\n- Deploy agents with Terraform Cloud.\n")
    bullet = lambda d: d["experiences"][0]["bullets"][0]  # noqa: E731
    edit(
        root / "cv" / FDE / "en.yaml",
        lambda d: bullet(d).update(text=bullet(d)["text"] + " Deployed with Terraform."),
    )
    found = check_facts(load_bundle(root, FDE), "en")
    assert any("'Terraform' is in the posting" in p for p in found)


def test_a_course_name_with_digits_does_not_hide_invented_numbers(root):
    edit(
        root / "profile" / "career.yaml",
        lambda d: d["courses"].append(
            {
                "id": "sql10",
                "name": "SQL in 10 Minutes",
                "provider": "Example Academy",
                "year": 2022,
            }
        ),
    )
    edit(
        root / "cv" / FDE / "en.yaml",
        lambda d: d["experiences"][1]["bullets"][0].update(
            text="Migrated 12 nightly batch jobs to Spark on Databricks, restoring failed runs "
            "in 10 minutes."
        ),
    )
    found = check_facts(load_bundle(root, FDE), "en")
    assert "fde-migration: unsupported number 10" in found


def test_release_replaces_old_files_for_codes_with_digits():
    old = "2026-11-01_CV_John_Doe_Role_ES419.pdf"
    new = "2026-12-02_CV_John_Doe_Role_ES419.pdf"
    assert release.replaced_assets([old, new], "Role", [new]) == [old]


@pytest.mark.parametrize("text", ["Processed 2,000 orders a day.", "Handled 1,950 tickets."])
def test_large_round_numbers_are_not_years(text):
    assert has_result_number(text)


def test_years_written_plainly_are_still_not_results():
    assert not has_result_number("Joined in 2019 and left in 2023.")


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("40k users", "40,000 users"),
        ("$2M", "$2,000,000"),
        ("40 percent", "40%"),
        ("3 bn", "3,000,000,000"),
    ],
)
def test_magnitude_words_fold_into_the_number(a, b):
    assert numbers(a) == numbers(b)


def test_keyword_text_has_a_length_limit(root):
    edit(root / "cv" / FDE / "role.yaml", lambda d: d["keywords"][0].update(term="x" * 200))
    with pytest.raises(CvError, match="term"):
        load_bundle(root, FDE)


def test_setup_check_does_not_fail_when_claude_is_not_installed(tmp_path):
    result = run_setup(tmp_path, "--check", with_claude=False)
    assert result.returncode == 0 and "TODO     claude" in result.stdout


def test_magnitudes_and_percent_follow_the_language():
    labels = load_labels("pt-br")

    def pt(text):
        return numbers(text, labels.magnitudes, labels.percent_words)

    assert pt("US$ 2 milhões") == numbers("$2M")
    assert pt("40 mil usuários") == numbers("40k users")
    assert pt("40 por cento") == numbers("40 percent")
    assert numbers("$1.25M") == numbers("1,250,000")
    assert numbers("$1.50M") == numbers("$1.5M")
    assert numbers("300 m") == {("300", False)}


def test_a_prefix_before_a_known_tool_is_fine(root):
    posting = root / "cv" / FDE / "posting.md"
    posting.write_text(posting.read_text() + "\n- Run Microsoft Azure jobs.\n")
    edit(root / "profile" / "career.yaml", lambda d: d["technologies"].append("Excel"))
    edit(root / "cv" / FDE / "en.yaml", lambda d: d.update(summary="Built Microsoft Excel models."))
    found = check_facts(load_bundle(root, FDE), "en")
    assert not any("'Microsoft'" in p for p in found)


def test_pair_excuse_ends_at_a_word_boundary(root):
    posting = root / "cv" / FDE / "posting.md"
    posting.write_text(posting.read_text() + "\n- Run Apache Spark jobs.\n")
    edit(
        root / "cv" / FDE / "en.yaml", lambda d: d.update(summary="Built Apache Sparkling things.")
    )
    found = check_facts(load_bundle(root, FDE), "en")
    assert any("'Apache'" in p for p in found)


def test_four_digit_counts_with_a_unit_are_results():
    assert has_result_number("Processed 2000 orders a day")
    assert not has_result_number("Joined in 2019")


def test_role_aliases_cannot_hide_numbers(root):
    edit(root / "cv" / FDE / "role.yaml", lambda d: d["keywords"][0].update(aliases=["Top 10"]))
    assert "Top 10" not in digit_terms(load_bundle(root, FDE))


def test_publish_dry_run_prints_the_whole_plan(tmp_path):
    result = subprocess.run(
        [str(REPO / "scripts" / "maintainer" / "publish.sh"), "status"],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode != 0 and "gh" in (result.stdout + result.stderr)


def test_publish_script_can_run_cvkit_without_installing_it():
    script = (REPO / "scripts" / "maintainer" / "publish.sh").read_text()
    assert 'export PYTHONPATH="$PWD/src' in script
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    probe = subprocess.run(
        [
            "bash",
            "-c",
            'cd "$0" && export PYTHONPATH="$PWD/src" && python -m cvkit --help',
            str(REPO),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert probe.returncode == 0 and "validate" in probe.stdout


def test_ci_can_be_started_by_hand_for_force_pushed_history():
    text = (REPO / ".github" / "workflows" / "ci.yml").read_text()
    assert "workflow_dispatch" in text
    script = (REPO / "scripts" / "maintainer" / "publish.sh").read_text()
    assert 'gh workflow run CI --repo "$REPO"' in script
