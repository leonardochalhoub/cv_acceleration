"""Traceability of CV text to profile facts, and parity between translations."""

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cvkit.models import (
    Entry,
    Fact,
    Profile,
    RoleBundle,
    contains_term,
    label_variants,
    load_labels,
)

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_GROUPED = re.compile(r"(?<![\d,.])\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?!\d)(?!-[^\W\d_])")
_NAME_WITH_DIGITS = re.compile(r"[^\W\d_]+[- ]?\d+[\w.]*")
_STOP = {
    "a",
    "an",
    "and",
    "at",
    "by",
    "for",
    "from",
    "in",
    "into",
    "of",
    "on",
    "or",
    "per",
    "the",
    "to",
    "with",
    "within",
}
_UNITS = {
    "people": "person",
    "persons": "person",
    "hrs": "hour",
    "hr": "hour",
    "min": "minute",
    "mins": "minute",
    "yrs": "year",
    "yr": "year",
    "x": "time",
    "times": "time",
    "mo": "month",
    "mos": "month",
}
_YEAR_WORDS = {"year"}
# Job titles that are never translated.
_FIXED_TITLES = ("Forward Deployed Engineer",)
_ENGLISH_MAGNITUDES = {
    "k": 10**3,
    "thousand": 10**3,
    "million": 10**6,
    "bn": 10**9,
    "billion": 10**9,
}
_ENGLISH_PERCENT = ("percent",)


@dataclass(frozen=True)
class Quantity:
    value: str
    percent: bool
    words: tuple[str, ...]
    plain: bool = True


def digest(parts: object) -> str:
    canonical = json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _unit(word: str) -> str:
    word = _UNITS.get(word, word)
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def digit_terms(bundle: RoleBundle) -> set[str]:
    """Tool and credential names that contain digits (S3, EC2, Office 365, ISO 27001)."""
    profile, role = bundle.profile, bundle.role
    names = [
        *profile.all_technologies(),
        *(c.name for c in profile.certifications),
        *(c.name for c in profile.courses),
        *(v for k in role.gaps for v in [k.term, *k.aliases]),
    ]
    found = (m for name in names for m in _NAME_WITH_DIGITS.findall(name))
    return {m for m in found if any(c.isupper() for c in m)}


def quantities(
    text: str,
    names: set[str] | frozenset[str] = frozenset(),
    magnitudes: Mapping[str, int] | None = None,
    percent_words: Iterable[str] = _ENGLISH_PERCENT,
) -> list[Quantity]:
    """Each number with its percent sign and the words that follow it.

    Digits inside tool names and attached to letters (S3, v2) are not quantities.
    `magnitudes` maps words such as "thousand" or "mil" to their size; `percent_words` are
    the language's words for percent. Both default to English; a capital M or B right after a
    number or currency sign also reads as million or billion ("$2M").
    """
    scale = {**_ENGLISH_MAGNITUDES, **(magnitudes or {})}
    percent_set = {w.casefold() for w in percent_words}
    text = re.sub(r"(?<=\d)\s?(?:MM?)(?![\w])", " million", text)
    text = re.sub(r"(?<=[$€£]\d)B(?![\w])", " billion", text)
    for name in sorted(names, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", text, flags=re.IGNORECASE)
    text = text.replace("24/7", " ")
    text = _GROUPED.sub(lambda m: re.sub(r"[ \u00a0\u202f]", "", m.group()), text)
    found = []
    for match in _NUMBER.finditer(text):
        if match.start() and text[match.start() - 1].isalpha():
            continue
        token = match.group()
        plain = token.isdigit()
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", token):
            token = re.sub(r"[.,]", "", token)
        else:
            token = token.replace(",", ".")
        after = text[match.end() :]
        percent = after.lstrip().startswith("%")
        phrase = re.split(r"[.;:,()|\d]", after.lstrip(" %+-"))[0]
        raw = [w.casefold() for w in re.findall(r"[^\W\d_]+", phrase)[:4]]
        if raw and raw[0] in scale and not percent:
            token = format((Decimal(token) * scale[raw[0]]).normalize(), "f")
            raw, plain = raw[1:], False
        if raw[:2] == ["por", "cento"] or (raw and raw[0] in percent_set):
            percent, raw = True, raw[2:] if raw[:2] == ["por", "cento"] else raw[1:]
        words = tuple(_unit(w) for w in raw)
        found.append(Quantity(token, percent, words, plain))
    return found


def numbers(
    text: str, magnitudes: Mapping[str, int] | None = None, percent_words: Iterable[str] = ()
) -> set[tuple[str, bool]]:
    words = (*_ENGLISH_PERCENT, *percent_words)
    return {(q.value, q.percent) for q in quantities(text, frozenset(), magnitudes, words)}


def has_result_number(text: str, names: set[str] | frozenset[str] = frozenset()) -> bool:
    """A quantity that is not a year and not part of a tool name."""

    def is_year(q: Quantity) -> bool:
        counted = bool(q.words) and q.words[0] not in _STOP
        return q.plain and q.value.isdigit() and 1900 <= int(q.value) <= 2100 and not counted

    return any(q.percent or not is_year(q) for q in quantities(text, names))


def experience_years(profile: Profile, today: date | None = None) -> int:
    """Whole years covered by the experiences, counting overlaps once."""
    now = today or date.today()
    months: set[int] = set()
    for entry in profile.experiences:
        first, last = (
            int(v[:4]) * 12 + int(v[5:]) - 1
            for v in (entry.start, entry.end or f"{now.year}-{now.month:02}")
        )
        months.update(range(first, last + 1))
    return len(months) // 12


def _unsupported_numbers(text: str, sources: str, names: set[str], years: int = 0) -> list[str]:
    """English only: translations must carry the same numbers as English (check_parity)."""
    known = quantities(sources, names)
    problems = []
    for item in quantities(text, names):
        unit = item.words[0] if item.words else None
        if unit in _YEAR_WORDS and item.value.isdigit() and int(item.value) <= years:
            continue
        same = [k for k in known if (k.value, k.percent) == (item.value, item.percent)]
        if not same:
            problems.append(f"number {item.value}{'%' if item.percent else ''}")
        elif not item.percent and unit and unit not in _STOP:
            if not any(not k.words or k.words[0] in _STOP or unit in k.words for k in same):
                problems.append(f"number {item.value} with '{unit}'")
    return problems


def _fact_text(facts: list[Fact]) -> str:
    return " . ".join(" . ".join([f.text, f.result or "", *f.technologies]) for f in facts)


def _strings(value: object) -> list[str]:
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return [value] if isinstance(value, str) else []


def posting_names(posting: str) -> dict[str, set[str]]:
    """Capitalized words inside posting sentences (likely products, tools, credentials),
    each with the tool-like words that follow it ("Apache" before "Spark")."""
    found: dict[str, set[str]] = {}
    for line in posting.splitlines():
        if line.lstrip().startswith("#"):
            continue
        line = re.sub(r"\b(?:e\.g|i\.e)\.", ",", line.strip().lstrip("-*0123456789. "))
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            words = re.findall(r"[^\W\d_][\w+#./-]*", sentence)
            for index, word in enumerate(words):
                if index == 0 or not any(c.isupper() for c in word):
                    continue
                following = words[index + 1] if index + 1 < len(words) else ""
                follows = {following.rstrip("./-")} if re.search(r"[A-Z\d]", following) else set()
                found.setdefault(word.rstrip("./-"), set()).update(follows)
    return {n: f for n, f in found.items() if len(n) > 1}


def _vocabulary(bundle: RoleBundle) -> list[tuple[set[str], bool]]:
    """Groups of spellings of one tool or skill, and whether capitalized names are read
    literally. Keywords match in any case ("budgeting" is a keyword however it is written).
    Gaps and profile tools match as written, so that "teams" is not Microsoft Teams."""
    role = bundle.role
    groups = [({k.term, *k.aliases, *k.translations.values()}, False) for k in role.keywords]
    groups += [({k.term, *k.aliases, *k.translations.values()}, True) for k in role.gaps]
    known = {v.casefold() for group, _ in groups for v in group}
    others = [t for t in bundle.profile.all_technologies() if t.casefold() not in known]
    return groups + [({t}, True) for t in others]


def _unsupported_terms(
    text: str, support: str, vocabulary: list[tuple[set[str], bool]]
) -> list[str]:
    problems = []
    for group, literal in vocabulary:
        used = [v for v in sorted(group) if contains_term(text, v, literal=literal)]
        if used and not any(contains_term(support, v) for v in group):
            problems.append(f"term '{used[0]}'")
    return problems


def check_facts(bundle: RoleBundle, language: str) -> list[str]:
    profile, cv = bundle.profile, bundle.cvs[language]
    vocabulary, english = _vocabulary(bundle), language == "en"
    digit_names = digit_terms(bundle)
    problems: list[str] = []
    texts: list[tuple[str, str]] = []
    for section, entries, selected in (
        ("experiences", profile.experiences, cv.experiences),
        ("projects", profile.projects, cv.projects),
    ):
        by_id = {e.id: e for e in entries}
        for entry in selected:
            if entry.id not in by_id:
                problems.append(f"{section}: unknown id '{entry.id}'")
                continue
            facts = {f.id: f for f in by_id[entry.id].facts}
            for bullet in entry.bullets:
                texts.append((bullet.id, bullet.text))
                foreign = [i for i in bullet.facts if i not in facts]
                if foreign:
                    problems.append(f"{bullet.id}: facts not in '{entry.id}': {foreign}")
                    continue
                support = _fact_text([facts[i] for i in bullet.facts])
                found = _unsupported_numbers(bullet.text, support, digit_names) if english else []
                found += _unsupported_terms(bullet.text, support, vocabulary)
                problems += [f"{bullet.id}: unsupported {p}" for p in found]
    for section, known, picks in (
        ("education", profile.education, cv.education),
        ("certifications", profile.certifications, cv.certifications),
        ("courses", profile.courses, cv.courses),
        ("languages", profile.languages, cv.languages),
    ):
        ids = {item.id for item in known}
        problems += [f"{section}: unknown id '{p.id}'" for p in picks if p.id not in ids]
    technologies = {t.casefold() for t in profile.all_technologies()}
    listed = [*cv.skills, *(s for g in cv.skill_groups for s in g.skills)]
    problems += [
        f"skills: '{s}' is not in the profile" for s in listed if s.casefold() not in technologies
    ]
    owners = {e.id: e for e in [*profile.experiences, *profile.projects]}
    for entry in [*cv.experiences, *cv.projects]:
        if entry.id in owners:
            own = {t.casefold() for f in owners[entry.id].facts for t in f.technologies}
            problems += [
                f"{entry.id}: tech '{t}' is not in its facts"
                for t in entry.tech
                if t.casefold() not in own
            ]
    every = {f.id: f for f in profile.all_facts()}
    for note in cv.notes:
        unknown = [i for i in note.facts if i not in every]
        if unknown:
            problems.append(f"{note.id}: unknown facts {unknown}")
            continue
        joined = " . ".join(note.lines)
        texts.append((note.id, joined))
        support = _fact_text([every[i] for i in note.facts])
        found = _unsupported_numbers(joined, support, digit_names) if english else []
        found += _unsupported_terms(joined, support, vocabulary)
        problems += [f"{note.id}: unsupported {p}" for p in found]

    originals = {
        item.id: " . ".join(_strings(item.model_dump(exclude={"id", "facts"})))
        for item in [
            *profile.experiences,
            *profile.projects,
            *profile.education,
            *profile.languages,
        ]
    }
    for chosen in [*cv.experiences, *cv.projects, *cv.education, *cv.languages]:
        if chosen.title:
            texts.append((f"title:{chosen.id}", chosen.title))
            extra = numbers(chosen.title) - numbers(originals.get(chosen.id, ""))
            found = [f"number {value}{'%' if percent else ''}" for value, percent in extra]
            problems += [f"title:{chosen.id}: unsupported {p}" for p in found]

    if not english:
        labels = load_labels(language)
        levels = {s.id: s.level for s in profile.languages}
        printed = [
            ("skills", s, v) for s in cv.skills for v in label_variants(labels.terms.get(s, s))
        ]
        printed += [
            ("languages", levels[p.id], v)
            for p in cv.languages
            if p.id in levels
            for v in label_variants(labels.levels.get(levels[p.id], ""))
        ]
        problems += [
            f"{item}: translation of '{before}' adds a number"
            for item, before, after in printed
            if numbers(after) - numbers(before)
        ]

    facts_text = _fact_text(profile.all_facts())
    credentials = " . ".join(
        [
            *(e.title for e in profile.experiences),
            *(e.degree for e in profile.education),
            *(f"{c.name} . {c.year}" for c in profile.certifications),
            *(f"{c.name} . {c.year} . {c.hours or ''} hours" for c in profile.courses),
            *(f"{s.name} {s.level}" for s in profile.languages),
        ]
    )
    support = " . ".join([facts_text, credentials, *profile.technologies])
    years = experience_years(profile)
    for item, text in (
        ("headline", cv.headline),
        ("summary", cv.summary),
        ("courses-summary", cv.courses_summary),
    ):
        if text:
            texts.append((item, text))
            dates = " . ".join(f"{e.start[:4]} . {(e.end or '')[:4]}" for e in profile.experiences)
            sources = f"{facts_text} . {credentials} . {dates}"
            found = _unsupported_numbers(text, sources, digit_names, years) if english else []
            found += _unsupported_terms(text, support, vocabulary)
            problems += [f"{item}: unsupported {p}" for p in found]

    if bundle.posting and english:
        everything = " . ".join(_strings(profile.model_dump()))
        absent = [
            name
            for name in sorted(posting_names(bundle.posting))
            if not contains_term(everything, name)
        ]
        for item, text in texts:
            for tool in absent:
                bare = re.sub(
                    rf"(?<!\w){re.escape(tool)}[\s-]+([\w+#.]+)(?!\w)",
                    lambda m: " " if contains_term(everything, m.group(1)) else m.group(0),
                    text,
                )
                if contains_term(bare, tool, literal=True):
                    problems.append(f"{item}: '{tool}' is in the posting but not in the profile")
    return problems


def _shape(entries: list[Entry]) -> list[tuple[str, dict[str, tuple[str, ...]]]]:
    return [(e.id, {b.id: tuple(sorted(b.facts)) for b in e.bullets}) for e in entries]


def check_parity(bundle: RoleBundle, language: str) -> list[str]:
    if language == "en":
        return []
    english = bundle.cvs.get("en")
    if english is None:
        return ["en.yaml is missing: write the English CV first"]
    cv = bundle.cvs[language]
    problems = []
    for section in ("experiences", "projects"):
        if _shape(getattr(cv, section)) != _shape(getattr(english, section)):
            problems.append(f"{section}: entries, bullets or fact references differ from en.yaml")
    for section in ("education", "certifications", "courses", "languages"):
        if [p.id for p in getattr(cv, section)] != [p.id for p in getattr(english, section)]:
            problems.append(f"{section}: selection differs from en.yaml")
    if [len(g.skills) for g in cv.skill_groups] != [len(g.skills) for g in english.skill_groups]:
        problems.append("skill_groups: must group the same skills as en.yaml")
    if [(n.id, n.facts) for n in cv.notes] != [(n.id, n.facts) for n in english.notes]:
        problems.append("notes: ids or fact references differ from en.yaml")
    if [len(e.tech) for e in cv.experiences] != [len(e.tech) for e in english.experiences]:
        problems.append("tech: must list the same items as en.yaml")
    if Counter(cv.skills) != Counter(english.skills):
        problems.append("skills: must list the same terms as en.yaml")
    if bool(cv.courses_summary) != bool(english.courses_summary):
        problems.append("courses_summary: present in only one language")
    source = {b.id: b.text for e in [*english.experiences, *english.projects] for b in e.bullets}
    pairs = [
        (b.id, source.get(b.id, ""), b.text)
        for e in [*cv.experiences, *cv.projects]
        for b in e.bullets
    ]
    notes = {n.id: " . ".join(n.lines) for n in english.notes}
    pairs += [(n.id, notes.get(n.id, ""), " . ".join(n.lines)) for n in cv.notes]
    pairs += [
        ("headline", english.headline, cv.headline),
        ("summary", english.summary, cv.summary),
        ("courses-summary", english.courses_summary or "", cv.courses_summary or ""),
    ]
    originals = {e.id: e.title for e in bundle.profile.experiences}
    titles = [
        (f"title:{e.id}", originals.get(e.id, ""), e.title) for e in cv.experiences if e.title
    ]
    problems += [
        f"{item}: keep '{name}' in English"
        for item, before, after in [*pairs, *titles]
        for name in _FIXED_TITLES
        if contains_term(before, name) and not contains_term(after, name)
    ]
    labels = load_labels(language)
    problems += [
        f"{item}: numbers differ from en.yaml"
        for item, before, after in pairs
        if numbers(before) != numbers(after, labels.magnitudes, labels.percent_words)
    ]
    return problems
