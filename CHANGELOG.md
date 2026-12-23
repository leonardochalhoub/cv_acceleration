# Changelog

All notable changes. Versions follow [semantic versioning](https://semver.org/).

## 0.3.0 - 2026-12-23
- Every company has its own header line, with its roles under it.
- The John Doe example is rewritten from scratch and has all four CVs again.
- "Documentation" and "Cost optimization" are now translated in Portuguese CVs.

## 0.2.0 - 2026-12-02
- One layout: uppercase section headings with a rule, tight spacing, 1.3 cm margins.
- A CV that would go over 2 pages is rebuilt with compact margins (1.2 cm sides, 0.6 cm top
  and bottom). `margins` in `role.yaml` turns this off. Gate P5 now checks the font only.
- "Forward Deployed Engineer" must stay in English in translations.
- The example person is now John Doe (`examples/john-doe/`), with grouped skills, clients
  under employers, tech lines and notes.

## 0.1.0 - 2026-12-02
First version: structured profile, role tailoring, fact and translation checks, a sourced
rubric (90 of 100 and gates), English and Portuguese example, release workflow, five skills
and three agents.
