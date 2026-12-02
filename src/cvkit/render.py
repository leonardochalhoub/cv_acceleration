"""Turn a selected CV into an ordered document, LaTeX and finally a PDF."""

import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

import jinja2

from cvkit.models import (
    DEFAULT_MARGINS,
    TOOL_ROOT,
    Cv,
    CvError,
    Entry,
    Labels,
    Margins,
    Note,
    Profile,
    RoleBundle,
    load_labels,
    pick_label,
)

TEMPLATE = TOOL_ROOT / "templates" / "cv.tex.j2"
_LATEX = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "-": "-{}",
    ",": ",{}",
    "[": "{[}",
    "]": "{]}",
    "'": r"\textquotesingle{}",
    '"': r"\textquotedbl{}",
    "`": r"\textasciigrave{}",
    "<": r"\textless{}",
    ">": r"\textgreater{}",
}
_DOWNLOAD_ERRORS = re.compile(
    r"status(?: code)?:? 429|429 too many|error sending request|failed to download|timed out",
    re.IGNORECASE,
)
_MISSING_GLYPH = re.compile(r"Missing character: There is no (.+?) in font")
_OVERFULL = re.compile(r"Overfull \\hbox \(([\d.]+)pt too wide\)[^\n]*\n([^\n]*)")


class Raw(str):
    """Already safe for LaTeX; skipped by the escaping step."""


@dataclass(frozen=True)
class Part:
    text: str
    url: str | None = None


@dataclass(frozen=True)
class Block:
    title: str | None = None
    detail: str | None = None
    text: str | None = None
    bullets: list[str] = field(default_factory=list)
    rule: bool = False
    right: str | None = None
    footer: tuple[str, str] | None = None


@dataclass(frozen=True)
class Section:
    heading: str
    blocks: list[Block]


@dataclass(frozen=True)
class Document:
    name: str
    headline: str
    contact: list[list[Part]]
    sections: list[Section]
    margins: Margins = field(default_factory=lambda: DEFAULT_MARGINS)

    def strings(self) -> list[str]:
        """Every visible string, in the order the template prints it."""
        out = [self.name, self.headline, *(p.text for line in self.contact for p in line)]
        for section in self.sections:
            out.append(section.heading)
            for block in section.blocks:
                head = (block.title, block.detail, block.right, block.text)
                out += [s for s in head if s]
                out += block.bullets
                if block.footer:
                    out += [f"{block.footer[0]}:", block.footer[1]]
        return out


def latex_escape(value: object) -> str:
    if isinstance(value, Raw):
        return value
    return "".join(_LATEX.get(char, char) for char in str(value))


def link_target(url: str) -> Raw:
    return Raw(url.replace("%", r"\%").replace("#", r"\#"))


def _shown(url: str) -> str:
    return url.removeprefix("https://").rstrip("/")


def _month(value: str, labels: Labels) -> str:
    year, _, month = value.partition("-")
    return f"{labels.months[int(month) - 1]} {year}" if month else year


def _period(start: str | None, end: str | None, labels: Labels) -> str | None:
    if not start:
        return _month(end, labels) if end else None
    return f"{_month(start, labels)} – {_month(end, labels) if end else labels.present}"


def _joined(*parts: str | None) -> str:
    return " | ".join(p for p in parts if p)


def localized(value: str | None, cv: Cv, labels: Labels, gender: str | None) -> str | None:
    """Translate the words of a profile line (a location, "(client: ...)") listed in the
    labels' terms; names that are not listed print as written."""
    if value is None or cv.language == "en":
        return value

    def word(match: re.Match[str]) -> str:
        found = labels.terms.get(match[0])
        return pick_label(found, gender, cv.language) if found else match[0]

    return re.sub(r"[^\s,/|():]+", word, value)


def employer_line(value: str, cv: Cv, labels: Labels, gender: str | None) -> str:
    """Only the "(client:" marker is translated; employer and client names never are."""

    def marker(match: re.Match[str]) -> str:
        return f"({localized(match[1], cv, labels, gender)}:"

    return re.sub(r"\((clients?):", marker, value)


def company(employer: str) -> str:
    """'Acme (client: Beta)' and 'Acme (client: Gamma)' are the same company."""
    return employer.split(" (")[0]


def skills_line(cv: Cv, labels: Labels, gender: str | None) -> str:
    """Everything in the skills section as one string."""
    if cv.skill_groups:
        return "; ".join(
            f"{g.name}: {_terms(g.skills, cv, labels, gender)}" for g in cv.skill_groups
        )
    return _terms(cv.skills, cv, labels, gender)


def _terms(values: list[str], cv: Cv, labels: Labels, gender: str | None) -> str:
    """English terms print as written; only translations use the labels file."""
    if cv.language == "en":
        return ", ".join(values)
    return ", ".join(pick_label(labels.terms.get(s, s), gender, cv.language) for s in values)


def languages_line(profile: Profile, cv: Cv, labels: Labels) -> str:
    """Spoken languages as printed; translated levels come from the labels file."""
    known = {s.id: s for s in profile.languages}

    def level(value: str) -> str:
        if cv.language == "en":
            return value
        if value not in labels.levels:
            raise CvError(f"templates/labels/{cv.language}.yaml: levels: add '{value}'")
        return pick_label(labels.levels[value], profile.person.grammatical_gender, cv.language)

    return "; ".join(
        f"{p.title or known[p.id].name}: {level(known[p.id].level)}" for p in cv.languages
    )


def build_document(bundle: RoleBundle, language: str) -> Document:
    """Combine selections with profile facts. Call after facts.check_facts passes."""
    profile, cv, labels = bundle.profile, bundle.cvs[language], load_labels(language)
    person = profile.person
    plain_email = re.fullmatch(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", person.email)
    place = localized(person.location, cv, labels, person.grammatical_gender)
    reach = [Part(v) for v in (place, person.phone) if v]
    reach.append(Part(person.email, f"mailto:{person.email}" if plain_email else None))
    online = [Part(link.label or _shown(link.url), link.url) for link in person.links]
    contact = [line for line in (reach, online) if line]

    def bullets(entry: Entry) -> list[str]:
        return [b.text for b in entry.bullets]

    jobs = {e.id: e for e in profile.experiences}
    projects = {p.id: p for p in profile.projects}
    education = {e.id: e for e in profile.education}
    certifications = {c.id: c for c in profile.certifications}
    courses = {c.id: c for c in profile.courses}

    gender = person.grammatical_gender
    tech_label = labels.headings.get("tech", "Tech")

    def experience_blocks() -> list[Block]:
        """Jobs with a client sit under one employer header; others stay on one line."""
        found: list[Block] = []
        chosen = [(e, jobs[e.id]) for e in cv.experiences]
        for i, (entry, job) in enumerate(chosen):
            new = i == 0 or company(job.employer) != company(chosen[i - 1][1].employer)
            name = employer_line(job.employer, cv, labels, gender)
            place = localized(job.location, cv, labels, gender)
            period = _period(job.start, job.end, labels)
            tech = (tech_label, _terms(entry.tech, cv, labels, gender)) if entry.tech else None
            if job.client:
                if new:
                    group = []
                    for _, other in chosen[i:]:
                        if company(other.employer) != company(job.employer):
                            break
                        group.append(other)
                    ends = [o.end for o in group]
                    latest = None if None in ends else max(e for e in ends if e)
                    span = _period(min(o.start for o in group), latest, labels)
                    found.append(
                        Block(
                            title=name,
                            detail=f"| {place}" if place else None,
                            right=span,
                            rule=i > 0,
                        )
                    )
                title, detail, rule = entry.title or job.title, f"| {job.client}", False
                alone = (
                    len([o for _, o in chosen if company(o.employer) == company(job.employer)]) == 1
                )
                period = None if alone else period
            else:
                title, rule = entry.title or job.title, i > 0 and new
                detail = "| " + _joined(name, place)
            found.append(
                Block(
                    title=title,
                    detail=detail,
                    right=period,
                    rule=rule,
                    bullets=bullets(entry),
                    footer=tech,
                )
            )
        return found

    blocks = {
        "summary": [Block(text=cv.summary)],
        "skills": [
            Block(footer=(g.name, _terms(g.skills, cv, labels, gender))) for g in cv.skill_groups
        ]
        or ([Block(text=skills_line(cv, labels, gender))] if cv.skills else []),
        "experiences": experience_blocks(),
        "projects": [
            Block(
                title=e.title or projects[e.id].name,
                detail=f"| {projects[e.id].url}" if projects[e.id].url else None,
                bullets=bullets(e),
            )
            for e in cv.projects
        ],
        "education": [
            Block(
                title=p.title or education[p.id].degree,
                detail="| "
                + _joined(
                    education[p.id].institution,
                    _period(education[p.id].start, education[p.id].end, labels),
                ),
            )
            for p in cv.education
        ],
        "certifications": [
            Block(
                text=f"{certifications[p.id].name} | {certifications[p.id].issuer} | "
                f"{certifications[p.id].year}"
            )
            for p in cv.certifications
        ],
        "courses": [
            Block(text=f"{courses[p.id].name} | {courses[p.id].provider} | {courses[p.id].year}")
            for p in cv.courses
        ]
        + ([Block(text=cv.courses_summary)] if cv.courses_summary else []),
        "languages": [Block(text=languages_line(profile, cv, labels))] if cv.languages else [],
    }
    missing = [key for key in blocks if key not in labels.headings]
    if missing:
        raise CvError(f"templates/labels/{language}.yaml: headings missing: {missing}")

    def note_section(note: Note) -> Section:
        """A line such as "Databricks: ..." prints its label in bold."""
        found = []
        for line in note.lines:
            label = re.match(r"([^:.()]{2,32}): (.+)", line)
            found.append(Block(footer=(label[1], label[2])) if label else Block(text=line))
        return Section(note.heading, found)

    sections = []
    for key, value in blocks.items():
        if value:
            sections.append(Section(labels.headings[key], value))
        sections += [note_section(n) for n in cv.notes if n.after == key]
    sections += [note_section(n) for n in cv.notes if n.after is None]
    margins = bundle.role.margins or DEFAULT_MARGINS
    return Document(person.name, cv.headline, contact, sections, margins)


def render_tex(document: Document) -> str:
    environment = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE.parent),
        block_start_string="((*",
        block_end_string="*))",
        variable_start_string="(((",
        variable_end_string=")))",
        comment_start_string="((=",
        comment_end_string="=))",
        finalize=latex_escape,
        undefined=jinja2.StrictUndefined,
        autoescape=False,
        trim_blocks=True,
    )
    environment.filters["link_target"] = link_target
    return environment.get_template(TEMPLATE.name).render(doc=document)


def run_tool(command: list[str], timeout: int = 900) -> subprocess.CompletedProcess[str]:
    if shutil.which(command[0]) is None:
        raise CvError(f"'{command[0]}' is not installed; see the README setup section")
    try:
        return subprocess.run(command, capture_output=True, text=True, check=False, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise CvError(f"'{command[0]}' did not finish within {timeout} s") from error


def check_log(log: Path) -> None:
    text = log.read_text(encoding="utf-8", errors="replace")
    missing = sorted(set(_MISSING_GLYPH.findall(text)))
    if missing:
        raise CvError(f"the font cannot show: {', '.join(missing)}; replace these characters")
    for width, line in _OVERFULL.findall(text):
        if float(width) > 1:
            shown = re.sub(r"\\\S+ ", "", line).replace("{}", "")
            raise CvError(
                f"{log.stem}: text runs into the margin; shorten the long word or URL near: {shown}"
            )


def compile_pdf(tex: str, directory: Path, stem: str, attempts: int = 3) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    source = directory / f"{stem}.tex"
    source.write_text(tex, encoding="utf-8")
    for attempt in range(1, attempts + 1):
        result = run_tool(
            ["tectonic", "--untrusted", "--keep-logs", "--outdir", str(directory), str(source)]
        )
        if result.returncode == 0:
            check_log(directory / f"{stem}.log")
            return directory / f"{stem}.pdf"
        transient = _DOWNLOAD_ERRORS.search(result.stderr)
        if not transient or attempt == attempts:
            break
        time.sleep(20)
    raise CvError(f"{source}: Tectonic failed:\n{result.stderr[-2000:]}")
