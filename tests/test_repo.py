import re
import subprocess

import pytest
import yaml
from conftest import REPO

from cvkit.models import load_bundle, load_labels
from cvkit.render import skills_line

SKILLS = ["cv-interview", "cv-tailor", "cv-score", "cv-translate", "cv-release"]
TEMPLATE_PARTS = {
    "src",
    "tests",
    "templates",
    "rubric",
    "docs",
    "examples",
    "scripts",
    ".claude",
    ".github",
}


def published_files():
    """Files the template owns; a user's own profile/, cv/ and notes are not checked."""
    names = [p.name for p in REPO.iterdir() if p.is_file() and p.suffix in {".md", ".yml", ".toml"}]
    found = [REPO / n for n in names]
    for part in TEMPLATE_PARTS:
        base = REPO / part
        if base.is_dir():
            found += [
                p
                for p in base.rglob("*")
                if p.is_file() and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts
            ]
    return found


@pytest.mark.parametrize("skill", SKILLS)
def test_skill_has_frontmatter(skill):
    text = (REPO / ".claude" / "skills" / skill / "SKILL.md").read_text()
    assert text.startswith("---\n") and f"name: {skill}\n" in text


@pytest.mark.parametrize("agent", ["cv-scorer", "cv-translator", "page-fitter"])
def test_agents_run_on_sonnet(agent):
    text = (REPO / ".claude" / "agents" / "custom" / f"{agent}.md").read_text()
    assert f"name: {agent}\n" in text and "model: sonnet\n" in text


@pytest.mark.parametrize(
    "path",
    ["LICENSE", "examples/LICENSE", "tests/fixtures/LICENSE", "SECURITY.md", "CONTRIBUTING.md"],
)
def test_required_files_exist(path):
    assert (REPO / path).is_file()


@pytest.mark.parametrize(
    "role, term",
    [("forward-deployed-engineer", "Documentation"), ("senior-data-engineer", "Cost optimization")],
)
def test_example_translation_prints_the_skill_in_portuguese(role, term):
    bundle = load_bundle(REPO / "examples" / "john-doe", role)
    gender = bundle.profile.person.grammatical_gender
    assert term not in skills_line(bundle.cvs["pt-br"], load_labels("pt-br"), gender)


def test_no_binaries_are_published():
    suffixes = {".pdf", ".png", ".jpg", ".jpeg", ".docx", ".epub", ".zip"}
    assert [p for p in published_files() if p.suffix.lower() in suffixes] == []


def test_only_example_emails():
    found = []
    for path in published_files():
        for domain in re.findall(r"[\w.+-]+@([\w-]+\.[\w.]*[a-z])", path.read_text("utf-8")):
            if domain not in {"example.com", "anthropic.com"} and path.name != "test_models.py":
                found.append((path.name, domain))
    assert found == []


def test_data_files_have_no_phone_numbers():
    data = [p for p in published_files() if "examples" in p.parts or "fixtures" in p.parts]
    assert [p.name for p in data if re.search(r"^\s*phone:\s*\S*\d", p.read_text(), re.M)] == []


@pytest.mark.parametrize("name", ["setup.sh", "maintainer/publish.sh"])
def test_scripts_are_executable_and_valid_bash(name):
    script = REPO / "scripts" / name
    assert script.stat().st_mode & 0o111
    subprocess.run(["bash", "-n", str(script)], check=True)


def test_claude_md_stays_short():
    assert len((REPO / "CLAUDE.md").read_text().splitlines()) <= 150


def test_settings_json_is_valid_and_denies_network_tools():
    import json

    settings = json.loads((REPO / ".claude" / "settings.json").read_text())
    assert "Bash(curl:*)" in settings["permissions"]["deny"]


def test_workflows_parse_and_pin_actions_by_sha():
    for path in (REPO / ".github" / "workflows").glob("*.yml"):
        yaml.safe_load(path.read_text())
        for use in re.findall(r"uses: (\S+)", path.read_text()):
            assert re.search(r"@[0-9a-f]{40}$", use), f"{path.name}: {use} is not pinned"


def test_docs_name_only_commands_and_files_that_exist():
    from cvkit import cli  # noqa: F401

    commands = {"validate", "build", "judgments-template", "score", "check", "publish"}
    texts = [REPO / "README.md", REPO / "CLAUDE.md", REPO / "CONTRIBUTING.md"]
    texts += list((REPO / ".claude" / "skills").glob("*/SKILL.md"))
    texts += list((REPO / ".claude" / "agents" / "custom").glob("*.md"))
    for path in texts:
        text = path.read_text()
        for command in re.findall(r"python -m cvkit ([a-z][a-z-]*)", text):
            assert command in commands, f"{path.name}: unknown command {command}"
        for name in re.findall(r"`((?:scripts|docs|rubric|templates)/[\w./-]+\w)`", text):
            if "<" not in name:
                assert (REPO / name).exists(), f"{path.name}: {name} does not exist"
        for skill in re.findall(r"`/(cv-[a-z]+)`", text):
            assert skill in SKILLS, f"{path.name}: unknown skill {skill}"
