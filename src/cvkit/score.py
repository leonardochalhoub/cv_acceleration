"""Score a CV: code computes every number; the agent only supplies yes/no judgments."""

import math
import re
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path

import yaml

from cvkit.facts import (
    check_facts,
    check_parity,
    digest,
    digit_terms,
    experience_years,
    has_result_number,
)
from cvkit.models import (
    COMPACT_MARGINS,
    TOOL_ROOT,
    CvError,
    Judgment,
    Judgments,
    RoleBundle,
    Rubric,
    count_term,
    load,
    load_labels,
)
from cvkit.pdfcheck import PdfFacts, inspect, ligatures, missing_in_order
from cvkit.render import (
    TEMPLATE,
    Document,
    build_document,
    compile_pdf,
    languages_line,
    render_tex,
    skills_line,
)

RUBRIC = TOOL_ROOT / "rubric" / "rubric.yaml"
DEGREE = re.compile(r"\b(MSc|M\.Sc|MBA|PhD|Ph\.D|Master|Mestrado|Doctor|Doutorado)\b", re.I)
BULLET_FIELDS = ("action_verb", "result", "relevant", "concise")
_LAYOUT_BREAKERS = r"tabular|multicol|minipage|textblock|\\twocolumn|\\includegraphics"
_SMALL_FONTS = r"\\(small|footnotesize|scriptsize|tiny)(?![a-zA-Z])"


@dataclass(frozen=True)
class Result:
    id: str
    name: str
    points: float
    maximum: int
    gate: bool
    passed: bool
    details: list[str] = field(default_factory=list)


def _points(result: "Result") -> str:
    return f"{round(result.points, 1):g}/{result.maximum}" if result.maximum else "-"


@dataclass(frozen=True)
class Report:
    role: str
    language: str
    results: list[Result]
    truth_problems: list[str]
    missing_keywords: list[str]
    keyword_source: str
    warnings: list[str]
    threshold: int
    gaps: list[str] = field(default_factory=list)

    @property
    def total(self) -> float:
        """Rounded down to one decimal, so a displayed 90 is never really 89.96."""
        exact = sum(r.points for r in self.results)
        return math.floor(exact * 10 + 1e-9) / 10

    @property
    def passed(self) -> bool:
        gates = all(r.passed for r in self.results if r.gate)
        exact = sum(r.points for r in self.results)
        return gates and not self.truth_problems and exact + 1e-9 >= self.threshold

    def markdown(self) -> str:
        verdict = "PASS" if self.passed else "BLOCKED"
        lines = [
            f"## {self.role} [{self.language}]: {self.total:g}/100 {verdict} "
            f"(needs {self.threshold} and every gate)",
            "",
            "| ID | Criterion | Points | Gate |",
            "|----|-----------|--------|------|",
        ]
        lines += [
            f"| {r.id} | {r.name} | {_points(r)} | "
            f"{('ok' if r.passed else 'FAIL') if r.gate else ''} |"
            for r in self.results
        ]
        lines.append(f"| T1 | Truthfulness | - | {'FAIL' if self.truth_problems else 'ok'} |")
        issues = [f"{r.id}: {d}" for r in self.results for d in r.details]
        issues += [f"T1: {p}" for p in self.truth_problems]
        if issues:
            lines += ["", "What is missing:", *(f"- {i}" for i in issues)]
        if self.missing_keywords:
            lines += [
                "",
                f"Keywords from the {self.keyword_source} not in the CV (add only if true): "
                + ", ".join(self.missing_keywords),
            ]
        if self.gaps:
            lines += [
                "",
                "In the posting but not in your profile (gaps, never to be added unless true): "
                + ", ".join(self.gaps),
            ]
        lines += ["", *(f"Warning: {w}" for w in self.warnings)]
        return "\n".join(lines).rstrip() + "\n"


def load_rubric() -> Rubric:
    return load(RUBRIC, Rubric)


def _role_fingerprint(bundle: RoleBundle, language: str) -> dict[str, object]:
    """What a judgment can depend on in role.yaml: not the gaps or other languages."""
    return {
        "label": bundle.role.label,
        "keywords": [
            [k.term, k.aliases, k.translations.get(language)] for k in bundle.role.keywords
        ],
    }


def items_to_judge(bundle: RoleBundle, language: str) -> dict[str, tuple[str, bool, str]]:
    """Map item id to (current text, is_bullet, fingerprint).

    The fingerprint covers what a judgment depends on: the text, the profile material
    behind it, the role and, for translations, the English text.
    """
    cv, profile = bundle.cvs[language], bundle.profile
    english = bundle.cvs.get("en", cv)
    role = _role_fingerprint(bundle, language)
    background = profile.model_dump(exclude={"person"})
    owners = {e.id: e for e in [*profile.experiences, *profile.projects]}
    source = {b.id: b.text for e in [*english.experiences, *english.projects] for b in e.bullets}
    source |= {
        "headline": english.headline,
        "summary": english.summary,
        "courses-summary": english.courses_summary or "",
        "skills": ", ".join(english.skills),
    }
    items: dict[str, tuple[str, bool, str]] = {}

    person = profile.person
    gender = [person.grammatical_gender, person.gender_wording] if language != "en" else None

    def add(item: str, text: str, bullet: bool, context: object) -> None:
        items[item] = (text, bullet, digest([text, context, role, source.get(item), gender]))

    add("headline", cv.headline, False, background)
    add("summary", cv.summary, False, background)
    if cv.courses_summary:
        add("courses-summary", cv.courses_summary, False, background)
    every = {f.id: f.model_dump() for f in profile.all_facts()}
    for note in cv.notes:
        add(note.id, " . ".join(note.lines), False, [every[i] for i in note.facts])
    for entry in [*cv.experiences, *cv.projects]:
        owner = owners[entry.id]
        facts = {f.id: f.model_dump() for f in owner.facts}
        for b in entry.bullets:
            context = [owner.model_dump(exclude={"facts"}), [facts[i] for i in b.facts]]
            add(b.id, b.text, True, context)
    records = {
        r.id: r.model_dump() for r in [*owners.values(), *profile.education, *profile.languages]
    }
    for item in [*cv.experiences, *cv.projects, *cv.education, *cv.languages]:
        if item.title:
            add(f"title:{item.id}", item.title, False, records[item.id])
    if language != "en":
        labels = load_labels(language)
        if cv.skills or cv.skill_groups:
            add("skills", skills_line(cv, labels, person.grammatical_gender), False, None)
        if cv.languages:
            spoken = [s.model_dump() for s in profile.languages]
            add("languages", languages_line(profile, cv, labels), False, spoken)
    return items


def _require_valid(bundle: RoleBundle, language: str) -> None:
    if language not in bundle.cvs:
        raise CvError(f"{bundle.path / (language + '.yaml')}: file not found")
    problems = check_facts(bundle, language) + check_parity(bundle, language)
    if problems:
        raise CvError(f"{bundle.path} [{language}]:\n" + "\n".join(problems))


def judgment_template(bundle: RoleBundle, language: str) -> list[Judgment]:
    """One entry per item; stored judgments are kept where nothing they depend on changed."""
    _require_valid(bundle, language)
    path = score_path(bundle, language)
    stored: dict[str, Judgment] = {}
    if path.is_file():
        try:
            stored = {j.item: j for j in load(path, Judgments).judgments}
        except CvError:
            stored = {}
    template = []
    for item, (text, _, fingerprint) in items_to_judge(bundle, language).items():
        old = stored.get(item)
        if old and old.fingerprint == fingerprint:
            template.append(old)
        else:
            template.append(Judgment(item=item, text=text, fingerprint=fingerprint))
    return template


def check_judgments(bundle: RoleBundle, language: str, judgments: list[Judgment]) -> None:
    expected = items_to_judge(bundle, language)
    given = [j.item for j in judgments]
    problems = [f"missing judgment: {i}" for i in expected if i not in given]
    problems += [f"unknown item: {i}" for i in given if i not in expected]
    problems += [f"duplicate judgment: {i}" for i in sorted(set(given)) if given.count(i) > 1]
    for judgment in judgments:
        if judgment.item not in expected:
            continue
        _, is_bullet, fingerprint = expected[judgment.item]
        if judgment.fingerprint != fingerprint:
            problems.append(f"{judgment.item}: changed since it was judged")
        required = ("supported", *(BULLET_FIELDS if is_bullet else ()))
        unanswered = [f for f in required if getattr(judgment, f) is None]
        if unanswered:
            problems.append(f"{judgment.item}: unanswered: {', '.join(unanswered)}")
    if problems:
        raise CvError(
            f"{bundle.path} [{language}]: score is stale or incomplete; run /cv-score\n"
            + "\n".join(problems)
        )


NUMERAL_WORDS = "Phase|Tier|Level|Type|Class|Grade|Stage|Part|Title|Division|Schedule|Section"


def first_person_used(prose: str, pronouns: list[str]) -> list[str]:
    """Pronouns match in any case, except "I" (a capital, not a numeral) and all-capital
    acronyms such as ME or EU."""
    words = re.sub(r"\S*/\S*|\b[Ii]\.[Ee]\.", " ", prose)
    words = re.sub(rf"\b({NUMERAL_WORDS}) I\b", r"\1", words)
    found = []
    for w in pronouns:
        if w == "I":
            hit = re.search(r"(?<![\w-])I(?![\w-])", words)
        else:
            matches = re.finditer(rf"(?<!\w){re.escape(w)}(?!\w)", words, re.IGNORECASE)
            hit = next((m for m in matches if not (len(w) > 1 and m.group().isupper())), None)
        if hit:
            found.append(w)
    return found


def template_font_problems(template: str) -> list[str]:
    size = re.search(r"\\documentclass\[(\d+)pt", template)
    problems = []
    if not size or int(size.group(1)) < 10 or re.search(_SMALL_FONTS, template):
        problems.append("template uses a font below 10 pt")
    return problems


def evaluate(
    bundle: RoleBundle,
    language: str,
    document: Document,
    pdf: PdfFacts,
    judgments: list[Judgment],
) -> Report:
    rubric = load_rubric()
    cv, labels = bundle.cvs[language], load_labels(language)
    results: list[Result] = []

    def add(key: str, share: float, details: list[str]) -> None:
        spec = rubric.criteria[key]
        share = max(0.0, min(1.0, share))
        results.append(
            Result(
                key,
                spec.name,
                spec.points * share,
                spec.points,
                spec.gate,
                share == 1.0,
                [] if share == 1.0 else details,
            )
        )

    def check(key: str, problems: list[str]) -> None:
        add(key, 0.0 if problems else 1.0, problems)

    template = TEMPLATE.read_text(encoding="utf-8")
    check("P1", [f"not extracted: {s}" for s in missing_in_order(pdf.text, document.strings())])
    check("P2", ["ligature characters in PDF text"] if ligatures(pdf.text) else [])
    layout = ["template uses tables, columns, boxes or graphics"]
    check(
        "P3",
        (layout if re.search(_LAYOUT_BREAKERS, template) else [])
        + ([f"{pdf.images} image(s) in PDF"] if pdf.images else []),
    )
    limit = rubric.max_pages
    check("P4", [f"{pdf.pages} pages, limit is {limit}"] if pdf.pages > limit else [])
    check("P5", template_font_problems(template))
    jobs = {e.id: e for e in bundle.profile.experiences}
    order = [(jobs[e.id].end or "9999-99", jobs[e.id].start) for e in cv.experiences]
    check(
        "P6",
        ["experiences are not newest first"] if order != sorted(order, reverse=True) else [],
    )

    text = " . ".join(document.strings())
    bullets = [b for e in [*cv.experiences, *cv.projects] for b in e.bullets]
    prose = " . ".join(
        [cv.headline, cv.summary, cv.courses_summary or "", *(b.text for b in bullets)]
    )
    counts, repeated = {}, {}
    for keyword in bundle.role.keywords:
        translated = keyword.translations.get(language)
        variants = [keyword.term, *keyword.aliases, *([translated] if translated else [])]
        counts[keyword.term] = count_term(text, variants)
        repeated[keyword.term] = count_term(prose, variants)
    missing = [term for term, count in counts.items() if count == 0]
    coverage = 1 - len(missing) / len(counts)
    full = rubric.keyword_full_coverage
    add("C1", coverage / full, [f"coverage {coverage:.0%}, full points at {full:.0%}"])
    repeats = rubric.keyword_max_repeats
    check("C2", [f"'{t}' appears {c} times" for t, c in repeated.items() if c > repeats])

    by_item = {j.item: j for j in judgments}

    def judged(key: str, attribute: str) -> None:
        failed = [b.id for b in bullets if not getattr(by_item[b.id], attribute)]
        add(key, 1 - len(failed) / len(bullets), [f"failed: {i}" for i in failed])

    judged("C3", "action_verb")
    names = digit_terms(bundle)
    quantified = [
        e for e in cv.experiences if any(has_result_number(b.text, names) for b in e.bullets)
    ]
    share = len(quantified) / len(cv.experiences)
    needed = rubric.quantified_full_share
    add(
        "C4",
        share / needed,
        [f"no number: {e.id}" for e in cv.experiences if e not in quantified],
    )
    check("C5", [f"'{w}'" for w in first_person_used(prose, labels.first_person)])
    check("C6", [f"'{w}'" for w in labels.vague if count_term(prose, [w])])
    judged("C7", "result")
    judged("C8", "relevant")
    judged("C9", "concise")

    truth = check_facts(bundle, language) + check_parity(bundle, language)
    truth += [
        f"{j.item}: marked unsupported" + (f" ({j.reason})" if j.reason else "")
        for j in judgments
        if not j.supported
    ]

    warnings = []
    margins = document.margins
    if min(margins.side, margins.vertical) < 1.27:
        why = "set in role.yaml" if bundle.role.margins else "made compact to fit"
        warnings.append(f"margins below 0.5 in, {why} (not scored)")
    advanced = any(DEGREE.search(e.degree) for e in bundle.profile.education)
    if pdf.pages > 1 and experience_years(bundle.profile) < 10 and not advanced:
        warnings.append(
            "MIT's checklist advises 1 page without an advanced degree or 10+ years (not scored)"
        )
    return Report(
        bundle.name,
        language,
        results,
        truth,
        missing,
        "job posting" if bundle.posting else "role profile",
        warnings,
        rubric.threshold,
        [k.term for k in bundle.role.gaps],
    )


def build_pdf(bundle: RoleBundle, language: str, directory: Path) -> tuple[Path, Document]:
    _require_valid(bundle, language)
    document = build_document(bundle, language)
    stem = f"{bundle.name}.{language}"
    pdf = compile_pdf(render_tex(document), directory, stem)
    if bundle.role.margins is None and inspect(pdf).pages > load_rubric().max_pages:
        document = replace(document, margins=COMPACT_MARGINS)
        pdf = compile_pdf(render_tex(document), directory, stem)
    return pdf, document


def score_path(bundle: RoleBundle, language: str) -> Path:
    return bundle.path / f"{language}.score.yaml"


def write_judgments(path: Path, judgments: list[Judgment]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = Judgments(judgments=judgments).model_dump(exclude_none=True)
    path.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8"
    )


def record_score(bundle: RoleBundle, language: str, judgments_file: Path) -> Report:
    judgments = load(judgments_file, Judgments).judgments
    with tempfile.TemporaryDirectory() as directory:
        pdf, document = build_pdf(bundle, language, Path(directory))
        check_judgments(bundle, language, judgments)
        report = evaluate(bundle, language, document, inspect(pdf), judgments)
    write_judgments(score_path(bundle, language), judgments)
    return report


def check_language(bundle: RoleBundle, language: str, directory: Path) -> tuple[Report, Path]:
    """Build and verify one CV against its committed judgments."""
    pdf, document = build_pdf(bundle, language, directory)
    path = score_path(bundle, language)
    if not path.is_file():
        raise CvError(f"{path}: no score; run /cv-score")
    judgments = load(path, Judgments).judgments
    check_judgments(bundle, language, judgments)
    return evaluate(bundle, language, document, inspect(pdf), judgments), pdf
