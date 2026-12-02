"""Name release assets, replace older files per role, and publish with the GitHub CLI."""

import json
import os
import re
import shutil
import tempfile
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from cvkit.models import CvError, load_bundle, role_names
from cvkit.render import run_tool
from cvkit.score import check_language

TAG = "cv-latest"
_SPELLED = str.maketrans(
    {
        "Ł": "L",
        "ł": "l",
        "Ø": "O",
        "ø": "o",
        "Æ": "AE",
        "æ": "ae",
        "Ð": "D",
        "ð": "d",
        "Þ": "Th",
        "þ": "th",
        "ß": "ss",
        "ı": "i",
        "Đ": "D",
        "đ": "d",
        "Œ": "OE",
        "œ": "oe",
        "Ħ": "H",
        "ħ": "h",
        "Ŧ": "T",
        "ŧ": "t",
        "Ŋ": "N",
        "ŋ": "n",
    }
)


@dataclass(frozen=True)
class RoleCheck:
    role: str
    pdfs: dict[str, Path]
    reports: list[str]
    errors: list[str]
    token: str = ""
    name: str = ""

    @property
    def releasable(self) -> bool:
        return bool(self.pdfs) and not self.errors


def _words(value: str) -> list[str]:
    spelled = value.translate(_SPELLED)
    ascii_text = unicodedata.normalize("NFKD", spelled).encode("ascii", "ignore").decode()
    words = re.findall(r"[A-Za-z0-9]+", ascii_text)
    if not words:
        raise CvError(f"cannot build a file name from {value!r}; use Latin letters")
    return words


def role_token(label: str) -> str:
    return "-".join(_words(label))


def asset_name(day: str, person: str, label: str, language: str) -> str:
    code = language.replace("-", "").upper()
    return f"{day}_CV_{'_'.join(_words(person))}_{role_token(label)}_{code}.pdf"


def replaced_assets(existing: list[str], token: str, uploaded: list[str]) -> list[str]:
    pattern = re.compile(rf"^\d{{4}}-\d{{2}}-\d{{2}}_CV_.+_{re.escape(token)}_[A-Z0-9]+\.pdf$")
    return [name for name in existing if pattern.match(name) and name not in uploaded]


def check_roles(root: Path, directory: Path) -> list[RoleCheck]:
    checks = []
    for role in role_names(root):
        token, person, pdfs, reports, errors = None, None, {}, [], []
        try:
            bundle = load_bundle(root, role)
            token = role_token(bundle.role.label)
            person = bundle.profile.person.name
            if "en" not in bundle.cvs:
                raise CvError(f"{bundle.path / 'en.yaml'}: file not found; write English first")
            for language in bundle.cvs:
                try:
                    report, pdf = check_language(bundle, language, directory)
                    reports.append(report.markdown())
                    if report.passed:
                        pdfs[language] = pdf
                    else:
                        errors.append(f"{role} [{language}]: blocked at {report.total:g}/100")
                except CvError as error:
                    errors.append(str(error))
        except CvError as error:
            errors.append(str(error))
        checks.append(RoleCheck(role, pdfs, reports, errors, token or "", person or ""))
    tokens = [c.token for c in checks if c.token]
    duplicated = {t for t in tokens if tokens.count(t) > 1}
    if duplicated:
        raise CvError(f"role labels must be unique; duplicated: {sorted(duplicated)}")
    return checks


def _gh(*arguments: str) -> str:
    result = run_tool(["gh", *arguments])
    if result.returncode != 0:
        raise CvError(f"gh {' '.join(arguments[:2])} failed: {result.stderr.strip()}")
    return result.stdout


def _assets() -> list[str]:
    data = json.loads(_gh("release", "view", TAG, "--json", "assets"))
    return [asset["name"] for asset in data["assets"]]


def _ensure_release() -> None:
    releases = json.loads(_gh("release", "list", "--limit", "1000", "--json", "tagName"))
    if not any(r["tagName"] == TAG for r in releases):
        _gh("release", "create", TAG, "--title", "CV (latest)", "--notes", "Built by cvkit.")


def upload_role(check: RoleCheck, directory: Path, day: str) -> list[str]:
    """Upload first and delete afterwards, so a failed upload keeps the old files."""
    if not (check.name and check.token):
        raise CvError(f"{check.role}: cannot release a role that did not load")
    names = []
    for language, pdf in check.pdfs.items():
        name = asset_name(day, check.name, check.token.replace("-", " "), language)
        shutil.copy(pdf, directory / name)
        names.append(name)
    _gh("release", "upload", TAG, *(str(directory / n) for n in names), "--clobber")
    for old in replaced_assets(_assets(), check.token, names):
        _gh("release", "delete-asset", TAG, old, "--yes")
    return names


def summarize(text: str) -> None:
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")


def publish(root: Path) -> int:
    if not role_names(root):
        print("No roles under cv/; nothing to release.")
        return 0
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        checks = check_roles(root, directory)
        releasable = [c for c in checks if c.releasable]
        if releasable:
            _ensure_release()
        day = datetime.now(UTC).date().isoformat()
        for check in checks:
            for report in check.reports:
                print(report)
                summarize(report)
            for error in check.errors:
                print(f"BLOCKED {error}")
                summarize(f"**BLOCKED** {error}")
        for check in releasable:
            for name in upload_role(check, directory, day):
                print(f"Released {name}")
    return 0 if all(c.releasable for c in checks) else 1
