"""Schemas for the profile, role, CV, score and label files, and their loading."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal, TypeVar

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

TOOL_ROOT = Path(__file__).resolve().parents[2]
SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"
LANG = r"^[a-z]{2,3}(-[a-z0-9]{2,4})?$"

Line = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00-\x1f\x7f]+$"),
]
Id = Annotated[str, StringConstraints(pattern=SLUG)]
Month = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
YearOrMonth = Annotated[str, StringConstraints(pattern=r"^\d{4}(-(0[1-9]|1[0-2]))?$")]
Email = Annotated[str, StringConstraints(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Url = Annotated[str, StringConstraints(pattern=r"^https://[A-Za-z0-9._~:/?#@!&=+,;%-]+$")]
Language = Annotated[str, StringConstraints(pattern=LANG)]


class CvError(Exception):
    """A problem the user can fix; the message names the file or tool."""


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _unique(values: Iterable[str], what: str) -> None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            raise ValueError(f"duplicate {what}: {value}")
        seen.add(value)


class Link(Strict):
    label: Line | None = None
    url: Url


class Person(Strict):
    name: Line
    grammatical_gender: Literal["masculine", "feminine", "neutral"] | None = None
    gender_wording: Line | None = None
    email: Email
    phone: Line | None = None
    location: Line | None = None
    links: list[Link] = []


class Record(Strict):
    id: Id


class Fact(Record):
    text: Line
    result: Line | None = None
    technologies: list[Line] = []


class WithFacts(Record):
    facts: list[Fact] = Field(min_length=1)


class Experience(WithFacts):
    employer: Line
    client: Line | None = Field(default=None, exclude_if=lambda v: v is None)
    title: Line
    location: Line | None = None
    start: Month
    end: Month | None = None


class Project(WithFacts):
    name: Line
    url: Url | None = None


class Education(Record):
    institution: Line
    degree: Line
    start: YearOrMonth | None = None
    end: YearOrMonth | None = None


class Course(Record):
    name: Line
    provider: Line
    year: int
    hours: int | None = None


class Certification(Record):
    name: Line
    issuer: Line
    year: int


class SpokenLanguage(Record):
    name: Line
    level: Line


class Profile(Strict):
    person: Person
    experiences: list[Experience] = []
    projects: list[Project] = []
    technologies: list[Line] = []
    education: list[Education] = []
    courses: list[Course] = []
    certifications: list[Certification] = []
    languages: list[SpokenLanguage] = []
    action_verbs: list[Line] = []
    target_roles: list[Line] = []
    topics_none: list[str] = []

    def all_facts(self) -> list[Fact]:
        return [fact for entry in [*self.experiences, *self.projects] for fact in entry.facts]

    def all_technologies(self) -> set[str]:
        return {*self.technologies, *(t for fact in self.all_facts() for t in fact.technologies)}

    @model_validator(mode="after")
    def check_topics_and_ids(self) -> "Profile":
        topics = {
            "experiences": self.experiences,
            "technologies": self.technologies,
            "action_verbs": self.action_verbs,
            "results": [fact for fact in self.all_facts() if fact.result],
            "education": self.education,
            "courses": self.courses,
            "certifications": self.certifications,
            "languages": self.languages,
            "target_roles": self.target_roles,
        }
        unknown = set(self.topics_none) - set(topics)
        if unknown:
            raise ValueError(f"topics_none has unknown topics: {sorted(unknown)}")
        if "experiences" in self.topics_none:
            raise ValueError(
                "experiences cannot be 'none': record internships, volunteering, projects "
                "or coursework as experiences"
            )
        unanswered = [k for k, v in topics.items() if not v and k not in self.topics_none]
        if unanswered:
            raise ValueError(
                f"topics not covered (add content or list in topics_none): {unanswered}"
            )
        entries = [
            *self.experiences,
            *self.projects,
            *self.education,
            *self.courses,
            *self.certifications,
            *self.languages,
        ]
        _unique((item.id for item in [*entries, *self.all_facts()]), "id")
        return self


class Keyword(Strict):
    term: Line = Field(max_length=60)
    aliases: list[Annotated[Line, Field(max_length=60)]] = []
    translations: dict[Language, Line] = {}


class Margins(Strict):
    """Page margins in cm. Below 1.27 (0.5 in) is warned about."""

    side: float = Field(ge=0.5, le=3)
    vertical: float = Field(ge=0.5, le=3)


DEFAULT_MARGINS = Margins(side=1.3, vertical=1.3)
# Used automatically when the default margins would go over the page limit.
COMPACT_MARGINS = Margins(side=1.2, vertical=0.6)


class Role(Strict):
    label: Line
    margins: Margins | None = Field(default=None, exclude_if=lambda v: v is None)
    keywords: list[Keyword] = Field(min_length=8)
    gaps: list[Keyword] = []

    @model_validator(mode="after")
    def check_unique(self) -> "Role":
        _unique((k.term.casefold() for k in [*self.keywords, *self.gaps]), "keyword")
        return self


class Bullet(Strict):
    id: Id
    facts: list[Id] = Field(min_length=1)
    text: Line


class Selected(Strict):
    id: Id
    title: Line | None = None


class Entry(Selected):
    bullets: list[Bullet] = Field(min_length=1)
    tech: list[Line] = []


class Pick(Selected):
    pass


class SkillGroup(Strict):
    name: Line
    skills: list[Line] = Field(min_length=1)


class Note(Strict):
    """A short titled paragraph (earlier career, publications) backed by profile facts."""

    id: Id
    heading: Line
    after: Literal["experiences", "education"] | None = None
    lines: list[Line] = Field(min_length=1)
    facts: list[Id] = Field(min_length=1)


class Cv(Strict):
    language: Language
    headline: Line
    summary: Line
    skills: list[Line] = []
    skill_groups: list[SkillGroup] = []
    notes: list[Note] = []
    experiences: list[Entry] = Field(min_length=1)
    projects: list[Entry] = []
    education: list[Pick] = []
    certifications: list[Pick] = []
    courses: list[Pick] = []
    courses_summary: Line | None = None
    languages: list[Pick] = []

    @model_validator(mode="after")
    def check_ids(self) -> "Cv":
        entries = [*self.experiences, *self.projects]
        picks = [*self.education, *self.certifications, *self.courses, *self.languages]
        _unique((item.id for item in [*entries, *picks]), "selected id")
        bullet_ids = [b.id for e in entries for b in e.bullets]
        reserved = ["headline", "summary", "courses-summary", "skills", "languages"]
        _unique([*bullet_ids, *(n.id for n in self.notes), *reserved], "bullet id")
        if self.skills and self.skill_groups:
            raise ValueError("use either skills or skill_groups")
        fixed = [p.id for p in [*self.certifications, *self.courses] if p.title]
        if fixed:
            raise ValueError(f"certification and course names cannot be overridden: {fixed}")
        overridden = [i.id for i in [*entries, *picks] if i.title]
        if self.language == "en" and overridden:
            raise ValueError(f"title overrides are for translations only: {overridden}")
        return self


class Criterion(Strict):
    points: int = Field(ge=0)
    gate: bool
    name: Line
    sources: list[Line]


class Rubric(Strict):
    threshold: int = Field(ge=1, le=100)
    max_pages: int = Field(ge=1)
    keyword_full_coverage: float = Field(gt=0, le=1)
    keyword_max_repeats: int = Field(ge=1)
    quantified_full_share: float = Field(gt=0, le=1)
    criteria: dict[str, Criterion]

    @model_validator(mode="after")
    def check_points(self) -> "Rubric":
        total = sum(c.points for c in self.criteria.values())
        if total != 100:
            raise ValueError(f"criteria points must sum to 100, found {total}")
        return self


class LanguageInfo(Strict):
    name: Line
    script: Line
    supported: bool
    gender: Literal["marked", "unmarked", "partial"]
    where: Line
    neutral: Line


class LanguageTable(Strict):
    languages: dict[Line, LanguageInfo]


def language_info(code: str) -> LanguageInfo | None:
    """The reference entry for a language code, falling back to its base ('es-419' to 'es')."""
    table = load(TOOL_ROOT / "templates" / "languages.yaml", LanguageTable).languages
    return table.get(code) or table.get(code.split("-")[0])


def requires_gender(language: str, labels: "Labels | None") -> bool:
    """Is person.grammatical_gender mandatory? The labels file decides when it says so;
    otherwise the reference table does, and a partial or unlisted language must say so."""
    if language == "en":
        return False
    if labels is not None and labels.marks_gender is not None:
        return labels.marks_gender
    info = language_info(language)
    if info is not None and info.gender != "partial":
        return info.gender == "marked"
    raise CvError(
        f"templates/labels/{language}.yaml: set marks_gender: true or false; the language is "
        + ("only partly gendered" if info else "not in templates/languages.yaml")
    )


class Judgment(Strict):
    item: Line
    text: Line
    fingerprint: str
    supported: bool | None = None
    reason: str | None = None
    action_verb: bool | None = None
    result: bool | None = None
    relevant: bool | None = None
    concise: bool | None = None


class Judgments(Strict):
    judgments: list[Judgment]


Gendered = Line | dict[Literal["masculine", "feminine", "neutral"], Line]


class Labels(Strict):
    marks_gender: bool | None = None
    magnitudes: dict[Line, int] = {}
    percent_words: list[Line] = []
    headings: dict[str, Line]
    months: list[Line] = Field(min_length=12, max_length=12)
    present: Line
    first_person: list[Line]
    vague: list[Line]
    levels: dict[Line, Gendered] = {}
    terms: dict[Line, Gendered] = {}

    @model_validator(mode="after")
    def check_gendered_wording(self) -> "Labels":
        gendered = [k for k, v in {**self.levels, **self.terms}.items() if not isinstance(v, str)]
        if gendered and self.marks_gender is False:
            raise ValueError(
                f"marks_gender must be true when wording changes with gender: {gendered}"
            )
        return self


@dataclass(frozen=True)
class RoleBundle:
    name: str
    path: Path
    profile: Profile
    role: Role
    posting: str | None
    cvs: dict[str, Cv]


Model = TypeVar("Model", bound=BaseModel)


def read_yaml(path: Path) -> object:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise CvError(f"{path}: file not found") from error
    except (yaml.YAMLError, UnicodeDecodeError) as error:
        raise CvError(f"{path}: invalid YAML: {error}") from error


def load(path: Path, model: type[Model]) -> Model:
    try:
        return model.model_validate(read_yaml(path))
    except ValidationError as error:
        lines = [
            f"{path}: {'.'.join(str(p) for p in item['loc']) or '(file)'}: {item['msg']}"
            for item in error.errors()
        ]
        raise CvError("\n".join(lines)) from error


def label_variants(value: str | Mapping[Any, str]) -> list[str]:
    return [value] if isinstance(value, str) else list(value.values())


def pick_label(value: str | Mapping[Any, str], gender: str | None, language: str) -> str:
    """A label that agrees with the person; it needs person.grammatical_gender when gendered."""
    if isinstance(value, str):
        return value
    if gender is None:
        raise CvError(
            f"templates/labels/{language}.yaml has wording that changes with gender: "
            "set person.grammatical_gender in profile/career.yaml"
        )
    if gender not in value:
        raise CvError(f"templates/labels/{language}.yaml: add a '{gender}' form to {dict(value)}")
    return value[gender]


def load_labels(language: str) -> Labels:
    return load(TOOL_ROOT / "templates" / "labels" / f"{language}.yaml", Labels)


def role_names(root: Path) -> list[str]:
    directory = root / "cv"
    if not directory.is_dir():
        return []
    return sorted(p.name for p in directory.iterdir() if p.is_dir() and not p.name.startswith("."))


def contains_term(text: str, term: str, *, literal: bool = False) -> bool:
    return count_term(text, [term], literal=literal) > 0


def _term_pattern(variant: str) -> str:
    """Words of a multi-word term may be joined by spaces, hyphens or nothing."""
    parts = [p for p in re.split(r"[\s-]+", variant) if p]
    return r"[\s\u00a0-]*".join(re.escape(p) for p in parts)


def count_term(text: str, variants: Iterable[str], *, literal: bool = False) -> int:
    """Count whole-term matches; overlapping matches count once.

    Short names such as Go, R or Lean are matched case-sensitively so that ordinary
    words ("go-live", "lean team") are not read as technologies. With `literal`, any
    capitalized one-word name is matched as written ("Excel", not "excel").
    """
    spans: list[tuple[int, int]] = []
    for variant in set(variants):
        proper = len(variant) == 4 and variant[0].isupper() and " " not in variant
        named = literal and " " not in variant and variant[:1].isupper()
        strict = len(variant) <= 3 or proper or named
        blocked = r"\w+#&-" if len(variant) <= 2 else r"\w+#"
        pattern = rf"(?<![{blocked}]){_term_pattern(variant)}(?![{blocked}])"
        flags = 0 if strict else re.IGNORECASE
        spans += [m.span() for m in re.finditer(pattern, text, flags)]
    total, reached = 0, -1
    for start, end in sorted(spans):
        if start >= reached:
            total += 1
        reached = max(reached, end)
    return total


def load_bundle(root: Path, name: str) -> RoleBundle:
    if not re.match(SLUG, name):
        raise CvError(f"invalid role directory name: {name!r}")
    path = root / "cv" / name
    profile = load(root / "profile" / "career.yaml", Profile)
    role = load(path / "role.yaml", Role)
    posting_path = path / "posting.md"
    try:
        posting = posting_path.read_text(encoding="utf-8") if posting_path.is_file() else None
    except UnicodeDecodeError as error:
        raise CvError(f"{posting_path}: not UTF-8 text; save it as UTF-8") from error
    if posting is not None:
        flat = " ".join(posting.split())
        absent = [
            k.term
            for k in [*role.keywords, *role.gaps]
            if not any(contains_term(flat, v) for v in [k.term, *k.aliases])
        ]
        if absent:
            raise CvError(f"{path / 'role.yaml'}: keywords not found in posting.md: {absent}")
    cvs: dict[str, Cv] = {}
    for file in sorted(path.glob("*.yaml")):
        if not re.match(LANG, file.stem):
            continue
        cv = load(file, Cv)
        if cv.language != file.stem:
            raise CvError(f"{file}: language: must match the file name '{file.stem}'")
        cvs[cv.language] = cv
    for language in cvs:
        info = language_info(language)
        if info is not None and not info.supported:
            raise CvError(
                f"{path / (language + '.yaml')}: {info.name} uses the {info.script} script, "
                "which the template font does not cover"
            )
        labels_file = TOOL_ROOT / "templates" / "labels" / f"{language}.yaml"
        labels = load_labels(language) if labels_file.is_file() else None
        if requires_gender(language, labels) and not profile.person.grammatical_gender:
            raise CvError(
                f"{root / 'profile' / 'career.yaml'}: person.grammatical_gender: required for "
                f"'{language}', where titles and adjectives agree with the person; write "
                "masculine, feminine or neutral"
            )
    return RoleBundle(name, path, profile, role, posting, cvs)
