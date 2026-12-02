"""Command line: validate, build, judgments-template, score, check, publish."""

import argparse
import sys
import tempfile
from pathlib import Path

from cvkit.facts import check_facts, check_parity
from cvkit.models import CvError, Profile, load, load_bundle, role_names
from cvkit.pdfcheck import inspect
from cvkit.release import check_roles, publish
from cvkit.score import (
    build_pdf,
    judgment_template,
    load_rubric,
    record_score,
    write_judgments,
)


def _validate(root: Path) -> int:
    load(root / "profile" / "career.yaml", Profile)
    problems = []
    for role in role_names(root):
        bundle = load_bundle(root, role)
        for language in bundle.cvs:
            found = check_facts(bundle, language) + check_parity(bundle, language)
            problems += [f"{bundle.path} [{language}] {p}" for p in found]
    print("\n".join(problems) or "Valid.")
    return 1 if problems else 0


def _build(root: Path, role: str, language: str, out: Path) -> int:
    pdf, _ = build_pdf(load_bundle(root, role), language, out)
    pages, limit = inspect(pdf).pages, load_rubric().max_pages
    if pages > limit:
        print(f"{pdf}: {pages} pages, limit is {limit}. Cut or tighten content.", file=sys.stderr)
        return 1
    print(f"{pdf} ({pages} pages)")
    return 0


def _check(root: Path) -> int:
    with tempfile.TemporaryDirectory() as directory:
        checks = check_roles(root, Path(directory))
    if not checks:
        print("No roles under cv/.")
    for check in checks:
        print("\n".join([*check.reports, *(f"BLOCKED {e}" for e in check.errors)]))
    return 0 if all(c.releasable for c in checks) else 1


def main(argv: list[str] | None = None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, default=Path("."), help="holds profile/ and cv/")
    parser = argparse.ArgumentParser(prog="cvkit")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "check", "publish"):
        commands.add_parser(name, parents=[common])
    build = commands.add_parser("build", parents=[common])
    score = commands.add_parser("score", parents=[common])
    template = commands.add_parser("judgments-template", parents=[common])
    for command in (build, score, template):
        command.add_argument("--role", required=True)
    for command in (build, score, template):
        command.add_argument("--lang", default="en")
    build.add_argument("--out", type=Path, default=Path("output"))
    score.add_argument("--judgments", type=Path, help="default: output/<role>.<lang>...")
    template.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.command == "validate":
            return _validate(args.root)
        if args.command == "check":
            return _check(args.root)
        if args.command == "publish":
            return publish(args.root)
        if args.command == "build":
            return _build(args.root, args.role, args.lang, args.out)
        bundle = load_bundle(args.root, args.role)
        default = Path("output") / f"{args.role}.{args.lang}.judgments.yaml"
        if args.command == "judgments-template":
            judgments = judgment_template(bundle, args.lang)
            path = args.out or default
            write_judgments(path, judgments)
            open_items = [j.item for j in judgments if j.supported is None]
            print(f"{path}: {len(open_items)} of {len(judgments)} items need judgment")
            return 0
        report = record_score(bundle, args.lang, args.judgments or default)
        print(report.markdown())
        return 0 if report.passed else 1
    except CvError as error:
        print(error, file=sys.stderr)
        return 1
